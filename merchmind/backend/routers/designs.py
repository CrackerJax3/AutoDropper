"""Design endpoints."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from database import Design, Idea, get_db

router = APIRouter()


@router.get("/designs")
async def list_designs(
    status: str | None = None,
    page: int = 1,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    q = db.query(Design)
    if status:
        q = q.filter(Design.status == status)
    total = q.count()
    items = q.order_by(Design.created_at.desc()).offset((page - 1) * limit).limit(limit).all()
    return {
        "total": total,
        "page": page,
        "limit": limit,
        "items": [_serialize_design(d) for d in items],
    }


@router.post("/designs/{design_id}/generate")
async def trigger_design_generation(
    design_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    design = db.query(Design).filter_by(id=design_id).first()
    if not design:
        raise HTTPException(404, "Design not found")
    idea = db.query(Idea).filter_by(id=design.idea_id).first()
    if not idea:
        raise HTTPException(404, "Associated idea not found")
    background_tasks.add_task(_regen_design, design_id, idea.image_prompt or "")
    return {"status": "generating", "design_id": design_id}


async def _regen_design(design_id: int, prompt: str):
    from database import SessionLocal
    import services.designer as designer
    db = SessionLocal()
    try:
        design = db.query(Design).filter_by(id=design_id).first()
        if not design:
            return
        design.status = "generating"
        db.commit()
        result = await designer.generate_design(design.idea_id, prompt)
        design.image_path = result["image_path"]
        design.prompt_used = result["prompt_used"]
        design.status = "ready"
        db.commit()
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Regen design {design_id} failed: {e}")
        design.status = "failed"
        db.commit()
    finally:
        db.close()


def _serialize_design(design: Design) -> dict:
    return {
        "id": design.id,
        "idea_id": design.idea_id,
        "prompt_used": design.prompt_used,
        "image_path": design.image_path,
        "printful_product_id": design.printful_product_id,
        "mockup_url": design.mockup_url,
        "status": design.status,
        "created_at": design.created_at.isoformat() if design.created_at else None,
    }
