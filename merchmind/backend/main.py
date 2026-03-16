"""MerchMind FastAPI application."""
import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

import config
from database import ActivityLog, Design, Idea, Listing, PipelineRun, Settings, SessionLocal, get_db, init_db
from routers import ideas, designs, listings, settings as settings_router
from routers.pipeline import router as pipeline_router, register_ws_connection, unregister_ws_connection, run_pipeline
import scheduler as sched

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_db()
    logger.info("Database initialized")

    # Load scheduler settings
    db = SessionLocal()
    try:
        enabled_row = db.query(Settings).filter_by(key="scheduler_enabled").first()
        interval_row = db.query(Settings).filter_by(key="pipeline_interval_minutes").first()
        enabled = (enabled_row.value.lower() == "true") if enabled_row else False
        interval = int(interval_row.value) if interval_row else config.PIPELINE_INTERVAL_MINUTES
    finally:
        db.close()

    sched.set_pipeline_callback(run_pipeline)
    if enabled:
        sched.start_scheduler(interval)
        logger.info(f"Scheduler started ({interval}min)")

    # Ensure designs directory exists
    Path(config.DESIGNS_DIR).mkdir(parents=True, exist_ok=True)

    yield

    # Shutdown
    if sched.scheduler.running:
        sched.scheduler.shutdown(wait=False)


app = FastAPI(title="MerchMind", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_URL, "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve generated PNG files for Printful
designs_path = Path(config.DESIGNS_DIR)
designs_path.mkdir(parents=True, exist_ok=True)
app.mount("/designs", StaticFiles(directory=str(designs_path)), name="designs")

# Register API routers
app.include_router(ideas.router, prefix="/api")
app.include_router(designs.router, prefix="/api")
app.include_router(listings.router, prefix="/api")
app.include_router(settings_router.router, prefix="/api")
app.include_router(pipeline_router, prefix="/api")


# ---------------------------------------------------------------------------
# Dashboard stats
# ---------------------------------------------------------------------------

@app.get("/api/dashboard/stats")
async def dashboard_stats():
    db: Session = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        seven_days_ago = now - timedelta(days=7)
        thirty_days_ago = now - timedelta(days=30)

        ideas_7d = db.query(Idea).filter(Idea.created_at >= seven_days_ago).count()
        designs_total = db.query(Design).count()
        live_listings = db.query(Listing).filter_by(status="live").count()

        # Revenue estimate: sum of prices for live listings
        live = db.query(Listing).filter_by(status="live").all()
        revenue_30d = sum(
            (l.price or 0)
            for l in live
            if l.created_at and l.created_at >= thirty_days_ago
        )

        return {
            "ideas_7d": ideas_7d,
            "designs_total": designs_total,
            "live_listings": live_listings,
            "revenue_30d": round(revenue_30d, 2),
        }
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Activity log
# ---------------------------------------------------------------------------

@app.get("/api/activity-log")
async def get_activity_log(limit: int = 50):
    db: Session = SessionLocal()
    try:
        entries = (
            db.query(ActivityLog)
            .order_by(ActivityLog.timestamp.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": e.id,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
                "level": e.level,
                "source": e.source,
                "message": e.message,
            }
            for e in reversed(entries)
        ]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Etsy OAuth flow
# ---------------------------------------------------------------------------

_etsy_oauth_state: dict[str, str] = {}


@app.get("/api/etsy/auth")
async def etsy_auth_redirect():
    import secrets
    from services.etsy import get_oauth_url
    state = secrets.token_urlsafe(16)
    verifier = secrets.token_urlsafe(32)
    _etsy_oauth_state[state] = verifier
    redirect_uri = f"{config.APP_BASE_URL}/api/etsy/callback"
    url = get_oauth_url(redirect_uri, state)
    return JSONResponse({"auth_url": url})


@app.get("/api/etsy/callback")
async def etsy_callback(code: str, state: str):
    from services.etsy import exchange_code
    verifier = _etsy_oauth_state.pop(state, "challenge")
    redirect_uri = f"{config.APP_BASE_URL}/api/etsy/callback"
    tokens = await exchange_code(code, redirect_uri, verifier)
    return JSONResponse({
        "message": "Etsy OAuth complete! Tokens saved to .env",
        "access_token_preview": tokens["access_token"][:20] + "...",
    })


# ---------------------------------------------------------------------------
# WebSocket: real-time activity log
# ---------------------------------------------------------------------------

@app.websocket("/ws/activity")
async def ws_activity(websocket: WebSocket):
    await websocket.accept()
    register_ws_connection(websocket)
    try:
        # Send last 20 log entries on connect
        db: Session = SessionLocal()
        try:
            entries = (
                db.query(ActivityLog)
                .order_by(ActivityLog.timestamp.desc())
                .limit(20)
                .all()
            )
            for e in reversed(entries):
                await websocket.send_json({
                    "id": e.id,
                    "timestamp": e.timestamp.isoformat() if e.timestamp else None,
                    "level": e.level,
                    "source": e.source,
                    "message": e.message,
                })
        finally:
            db.close()

        # Keep connection alive
        while True:
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=30)
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping"})
    except WebSocketDisconnect:
        pass
    finally:
        unregister_ws_connection(websocket)


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "MerchMind"}
