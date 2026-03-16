"""Settings endpoints."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import Settings, get_db
import scheduler as sched

router = APIRouter()


@router.get("/settings")
async def get_settings(db: Session = Depends(get_db)):
    rows = db.query(Settings).all()
    return {r.key: r.value for r in rows}


class SettingsUpdate(BaseModel):
    pipeline_mode: str | None = None
    pipeline_interval_minutes: str | None = None
    auto_approve_threshold: str | None = None
    scheduler_enabled: str | None = None
    shirt_taxonomy_id: str | None = None
    hat_taxonomy_id: str | None = None
    shirt_printful_product_id: str | None = None
    hat_printful_product_id: str | None = None
    default_price: str | None = None


@router.post("/settings")
async def update_settings(body: SettingsUpdate, db: Session = Depends(get_db)):
    updates = body.model_dump(exclude_none=True)
    for key, val in updates.items():
        row = db.query(Settings).filter_by(key=key).first()
        if row:
            row.value = str(val)
        else:
            db.add(Settings(key=key, value=str(val)))
    db.commit()

    # Handle scheduler changes
    if "scheduler_enabled" in updates or "pipeline_interval_minutes" in updates:
        enabled_row = db.query(Settings).filter_by(key="scheduler_enabled").first()
        interval_row = db.query(Settings).filter_by(key="pipeline_interval_minutes").first()
        enabled = (enabled_row.value.lower() == "true") if enabled_row else False
        interval = int(interval_row.value) if interval_row else 60
        if enabled:
            sched.start_scheduler(interval)
        else:
            sched.stop_scheduler()

    return {"status": "ok", "updated": list(updates.keys())}
