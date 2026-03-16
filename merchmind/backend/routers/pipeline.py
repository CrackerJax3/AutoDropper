"""Pipeline orchestrator and status endpoints."""
import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import (
    ActivityLog, Design, Idea, Listing, PipelineRun, Settings, get_db, utcnow,
)
import services.scanner as scanner
import services.scorer as scorer
import services.designer as designer
import services.printful as printful
import services.etsy as etsy_service
import services.seo as seo_service
import config

logger = logging.getLogger(__name__)
router = APIRouter()

# Global current run state
_current_run: dict[str, Any] = {}
_pipeline_lock = asyncio.Lock()
_active_connections: list = []  # WebSocket connections for activity streaming


def register_ws_connection(ws):
    _active_connections.append(ws)


def unregister_ws_connection(ws):
    if ws in _active_connections:
        _active_connections.remove(ws)


async def _broadcast_log(entry: dict):
    dead = []
    for ws in _active_connections:
        try:
            await ws.send_json(entry)
        except Exception:
            dead.append(ws)
    for ws in dead:
        unregister_ws_connection(ws)


def _log(db: Session, source: str, message: str, level: str = "ok"):
    entry = ActivityLog(
        timestamp=utcnow(),
        level=level,
        source=source,
        message=message,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    payload = {
        "id": entry.id,
        "timestamp": entry.timestamp.isoformat(),
        "level": entry.level,
        "source": entry.source,
        "message": entry.message,
    }
    asyncio.create_task(_broadcast_log(payload))
    logger.info(f"[{source}] {message}")


def _get_setting(db: Session, key: str, default: str) -> str:
    row = db.query(Settings).filter_by(key=key).first()
    return row.value if row else default


async def run_pipeline(mode: str = "auto", db: Session = None):
    """Full pipeline orchestration."""
    close_db = False
    if db is None:
        from database import SessionLocal
        db = SessionLocal()
        close_db = True

    run = PipelineRun(mode=mode, status="running", started_at=utcnow())
    db.add(run)
    db.commit()
    db.refresh(run)

    global _current_run
    _current_run = {
        "id": run.id,
        "mode": mode,
        "status": "running",
        "current_step": "scan",
        "steps_completed": [],
        "ideas_found": 0,
        "designs_generated": 0,
        "listings_posted": 0,
    }

    errors = []

    try:
        # Step 1: Scan
        _log(db, "PIPELINE", f"Starting pipeline run #{run.id} in {mode} mode")
        _current_run["current_step"] = "scan"
        ideas_raw = await scanner.scan_all_sources()
        _log(db, "SCAN", f"{len(ideas_raw)} raw trends found")
        run.add_step("scan")
        _current_run["steps_completed"].append("scan")

        # Step 2: Score & filter
        _current_run["current_step"] = "score"
        threshold = float(_get_setting(db, "auto_approve_threshold", str(config.AUTO_APPROVE_THRESHOLD)))
        approved_count = 0

        for raw in ideas_raw:
            try:
                scored = await scorer.score_idea(raw)
                trademark = scored.get("trademark_risk", "low")
                score_val = float(scored.get("score", 0))

                if trademark == "high" or score_val < 5.0:
                    _log(db, "SCAN",
                         f"Skipped '{raw['title'][:60]}' — score {score_val:.1f}, trademark: {trademark}",
                         level="warn")
                    status = "skipped"
                elif score_val >= threshold and mode in ("auto", "scheduled"):
                    status = "approved"
                    approved_count += 1
                    _log(db, "SCAN",
                         f"Auto-approved '{raw['title'][:60]}' score {score_val:.1f}")
                else:
                    status = "new"

                idea = Idea(
                    source=raw.get("source", "unknown"),
                    raw_title=raw.get("title", ""),
                    raw_url=raw.get("url", ""),
                    score=score_val,
                    merch_type=scored.get("merch_type", "shirt"),
                    style_direction=scored.get("style_direction", ""),
                    image_prompt=scored.get("image_prompt", ""),
                    seo_angle=scored.get("seo_angle", ""),
                    trademark_risk=trademark,
                    scorer_reasoning=scored.get("reasoning", ""),
                    status=status,
                )
                db.add(idea)
                db.commit()
            except Exception as e:
                err = f"Scoring failed for '{raw.get('title', '')[:60]}': {e}"
                logger.error(err)
                errors.append(err)
                _log(db, "SCAN", err, level="error")

        run.ideas_found = len(ideas_raw)
        _current_run["ideas_found"] = len(ideas_raw)
        run.add_step("score")
        _current_run["steps_completed"].append("score")
        db.commit()

        # In manual mode, stop here
        if mode == "manual":
            _log(db, "PIPELINE", f"Manual mode: {approved_count} ideas pending review. Pipeline paused.")
            run.status = "completed"
            run.completed_at = utcnow()
            db.commit()
            _current_run["status"] = "paused"
            _current_run["current_step"] = "awaiting_approval"
            return

        # Step 3: Generate designs
        _current_run["current_step"] = "design"
        approved_ideas = db.query(Idea).filter_by(status="approved").all()
        designs_generated = 0

        for idea in approved_ideas:
            try:
                idea.status = "generating"
                db.commit()
                design = Design(idea_id=idea.id, status="generating")
                db.add(design)
                db.commit()
                db.refresh(design)

                result = await designer.generate_design(idea.id, idea.image_prompt or "")
                design.image_path = result["image_path"]
                design.prompt_used = result["prompt_used"]
                design.status = "ready"
                idea.status = "designed"
                db.commit()
                designs_generated += 1
                _log(db, "DESIGN", f"PNG generated: {result['image_path']}")
            except Exception as e:
                err = f"Design generation failed for idea {idea.id}: {e}"
                logger.error(err)
                errors.append(err)
                _log(db, "DESIGN", err, level="error")
                if design:
                    design.status = "failed"
                    db.commit()

        run.designs_generated = designs_generated
        _current_run["designs_generated"] = designs_generated
        run.add_step("design")
        _current_run["steps_completed"].append("design")
        db.commit()

        # Step 4: Upload to Printful
        _current_run["current_step"] = "printful"
        ready_designs = db.query(Design).filter_by(status="ready").all()

        for design in ready_designs:
            try:
                idea = db.query(Idea).filter_by(id=design.idea_id).first()
                merch_type = idea.merch_type if idea else "shirt"
                price = _get_setting(db, "default_price", "29.99")

                public_url = (
                    f"{config.APP_BASE_URL}/designs/{design.image_path.split('/')[-1]}"
                    if design.image_path
                    else None
                )
                product = await printful.create_product(
                    name=idea.raw_title[:100] if idea else "MerchMind Design",
                    image_path=design.image_path or "",
                    merch_type=merch_type,
                    retail_price=price,
                    public_url=public_url,
                )
                design.printful_product_id = product["sync_product_id"]
                design.variant_ids = product["variant_ids"]
                design.mockup_url = product.get("mockup_url", "")
                design.status = "uploaded"
                db.commit()
                _log(db, "PRINTFUL",
                     f"Product created, ID {product['sync_product_id']}")
            except Exception as e:
                err = f"Printful upload failed for design {design.id}: {e}"
                logger.error(err)
                errors.append(err)
                _log(db, "PRINTFUL", err, level="error")
                design.status = "failed"
                db.commit()

        run.add_step("printful")
        _current_run["steps_completed"].append("printful")
        db.commit()

        # Step 5: SEO + Etsy
        _current_run["current_step"] = "etsy"
        uploaded_designs = db.query(Design).filter_by(status="uploaded").all()
        listings_posted = 0

        for design in uploaded_designs:
            try:
                idea = db.query(Idea).filter_by(id=design.idea_id).first()
                if not idea:
                    continue

                seo = await seo_service.generate_seo(
                    style_direction=idea.style_direction or "",
                    title=idea.raw_title,
                    merch_type=idea.merch_type or "shirt",
                    seo_angle=idea.seo_angle or "",
                )

                listing_result = await etsy_service.create_listing(
                    title=seo["title"],
                    description=seo["description"],
                    tags=seo["tags"],
                    price=seo.get("price_suggestion", 27.99),
                    merch_type=idea.merch_type or "shirt",
                    printful_product_id=design.printful_product_id,
                )

                # Upload mockup image to Etsy
                if design.mockup_url:
                    await etsy_service.upload_listing_image(
                        listing_result["etsy_listing_id"],
                        design.mockup_url,
                    )

                listing = Listing(
                    design_id=design.id,
                    etsy_listing_id=listing_result["etsy_listing_id"],
                    title=seo["title"],
                    description=seo["description"],
                    price=seo.get("price_suggestion", 27.99),
                    product_type=idea.merch_type or "shirt",
                    status="live",
                    etsy_url=listing_result["etsy_url"],
                )
                listing.tags_list = seo["tags"]
                db.add(listing)
                db.commit()
                listings_posted += 1
                _log(db, "ETSY",
                     f"Posted '{seo['title'][:60]}' — listing #{listing_result['etsy_listing_id']}")
            except Exception as e:
                err = f"Etsy listing failed for design {design.id}: {e}"
                logger.error(err)
                errors.append(err)
                _log(db, "ETSY", err, level="error")

        run.listings_posted = listings_posted
        _current_run["listings_posted"] = listings_posted
        run.add_step("etsy")
        _current_run["steps_completed"].append("etsy")
        db.commit()

        run.status = "completed"
        run.completed_at = utcnow()
        run.error_log = json.dumps(errors) if errors else None
        db.commit()
        _current_run["status"] = "completed"
        _current_run["current_step"] = "done"
        _log(db, "PIPELINE",
             f"Pipeline #{run.id} completed: {len(ideas_raw)} ideas, "
             f"{designs_generated} designs, {listings_posted} listings")

    except Exception as e:
        err = f"Pipeline fatal error: {e}"
        logger.error(err, exc_info=True)
        errors.append(err)
        run.status = "failed"
        run.error_log = json.dumps(errors)
        run.completed_at = utcnow()
        db.commit()
        _current_run["status"] = "failed"
        _current_run["current_step"] = "failed"
        _log(db, "PIPELINE", err, level="error")
    finally:
        if close_db:
            db.close()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

class PipelineRequest(BaseModel):
    mode: str = "auto"


@router.post("/pipeline/run")
async def trigger_pipeline(req: PipelineRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    if _pipeline_lock.locked():
        raise HTTPException(status_code=409, detail="Pipeline already running")
    background_tasks.add_task(_run_locked, req.mode)
    return {"status": "started", "mode": req.mode}


async def _run_locked(mode: str):
    async with _pipeline_lock:
        await run_pipeline(mode)


@router.get("/pipeline/status")
async def get_pipeline_status():
    return _current_run or {"status": "idle", "current_step": None}
