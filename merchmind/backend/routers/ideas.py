"""Ideas CRUD and approval endpoints."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from database import Design, Idea, get_db

router = APIRouter()


@router.get("/ideas")
async def list_ideas(
    status: str | None = None,
    page: int = 1,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    q = db.query(Idea)
    if status:
        q = q.filter(Idea.status == status)
    total = q.count()
    items = q.order_by(Idea.created_at.desc()).offset((page - 1) * limit).limit(limit).all()
    return {
        "total": total,
        "page": page,
        "limit": limit,
        "items": [_serialize_idea(i) for i in items],
    }


@router.post("/ideas/{idea_id}/approve")
async def approve_idea(idea_id: int, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    idea = db.query(Idea).filter_by(id=idea_id).first()
    if not idea:
        raise HTTPException(404, "Idea not found")
    idea.status = "approved"
    db.commit()
    # Trigger design generation in background
    background_tasks.add_task(_generate_design_for_idea, idea_id)
    return {"status": "approved", "idea_id": idea_id}


@router.post("/ideas/{idea_id}/skip")
async def skip_idea(idea_id: int, db: Session = Depends(get_db)):
    idea = db.query(Idea).filter_by(id=idea_id).first()
    if not idea:
        raise HTTPException(404, "Idea not found")
    idea.status = "skipped"
    db.commit()
    return {"status": "skipped", "idea_id": idea_id}


async def _generate_design_for_idea(idea_id: int):
    from database import SessionLocal
    import services.designer as designer
    db = SessionLocal()
    try:
        idea = db.query(Idea).filter_by(id=idea_id).first()
        if not idea:
            return
        idea.status = "generating"
        db.commit()
        design = Design(idea_id=idea_id, status="generating")
        db.add(design)
        db.commit()
        db.refresh(design)
        result = await designer.generate_design(idea_id, idea.image_prompt or "")
        design.image_path = result["image_path"]
        design.prompt_used = result["prompt_used"]
        design.status = "ready"
        idea.status = "designed"
        db.commit()
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Design generation failed for idea {idea_id}: {e}")
        if design:
            design.status = "failed"
            db.commit()
    finally:
        db.close()


def _serialize_idea(idea: Idea) -> dict:
    return {
        "id": idea.id,
        "source": idea.source,
        "raw_title": idea.raw_title,
        "raw_url": idea.raw_url,
        "score": idea.score,
        "merch_type": idea.merch_type,
        "style_direction": idea.style_direction,
        "seo_angle": idea.seo_angle,
        "trademark_risk": idea.trademark_risk,
        "reasoning": idea.scorer_reasoning,
        "status": idea.status,
        "created_at": idea.created_at.isoformat() if idea.created_at else None,
    }
