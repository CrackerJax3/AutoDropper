import json
from datetime import datetime, timezone
from enum import Enum as PyEnum

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text,
    create_engine, event
)
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker

from config import DATABASE_URL


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
)


@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    if "sqlite" in DATABASE_URL:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Idea(Base):
    __tablename__ = "ideas"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String(50))          # reddit / twitter / google / tiktok
    raw_title = Column(Text)
    raw_url = Column(Text)
    score = Column(Float, nullable=True)
    merch_type = Column(String(20), nullable=True)   # shirt / hat / both
    style_direction = Column(Text, nullable=True)
    image_prompt = Column(Text, nullable=True)
    seo_angle = Column(Text, nullable=True)
    trademark_risk = Column(String(20), nullable=True)
    scorer_reasoning = Column(Text, nullable=True)
    status = Column(String(20), default="new")       # new/approved/skipped/generating/designed
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    designs = relationship("Design", back_populates="idea")


class Design(Base):
    __tablename__ = "designs"

    id = Column(Integer, primary_key=True, index=True)
    idea_id = Column(Integer, ForeignKey("ideas.id"), nullable=False)
    prompt_used = Column(Text, nullable=True)
    image_path = Column(Text, nullable=True)
    printful_product_id = Column(String(100), nullable=True)
    printful_variant_ids = Column(Text, nullable=True)  # JSON string
    mockup_url = Column(Text, nullable=True)
    status = Column(String(20), default="generating")  # generating/ready/uploaded/failed
    created_at = Column(DateTime, default=utcnow)

    idea = relationship("Idea", back_populates="designs")
    listings = relationship("Listing", back_populates="design")

    @property
    def variant_ids(self):
        if self.printful_variant_ids:
            return json.loads(self.printful_variant_ids)
        return []

    @variant_ids.setter
    def variant_ids(self, value):
        self.printful_variant_ids = json.dumps(value)


class Listing(Base):
    __tablename__ = "listings"

    id = Column(Integer, primary_key=True, index=True)
    design_id = Column(Integer, ForeignKey("designs.id"), nullable=False)
    etsy_listing_id = Column(String(100), nullable=True)
    title = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    tags = Column(Text, nullable=True)  # JSON array
    price = Column(Float, nullable=True)
    product_type = Column(String(50), nullable=True)
    status = Column(String(20), default="draft")  # draft/pending/live/failed
    etsy_url = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    design = relationship("Design", back_populates="listings")

    @property
    def tags_list(self):
        if self.tags:
            return json.loads(self.tags)
        return []

    @tags_list.setter
    def tags_list(self, value):
        self.tags = json.dumps(value)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id = Column(Integer, primary_key=True, index=True)
    mode = Column(String(20))           # auto / manual / scheduled
    status = Column(String(20), default="running")  # running/completed/failed
    steps_completed = Column(Text, default="[]")    # JSON list of step names
    ideas_found = Column(Integer, default=0)
    designs_generated = Column(Integer, default=0)
    listings_posted = Column(Integer, default=0)
    started_at = Column(DateTime, default=utcnow)
    completed_at = Column(DateTime, nullable=True)
    error_log = Column(Text, nullable=True)

    @property
    def steps(self):
        return json.loads(self.steps_completed or "[]")

    def add_step(self, step: str):
        steps = self.steps
        if step not in steps:
            steps.append(step)
        self.steps_completed = json.dumps(steps)


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=utcnow)
    level = Column(String(10), default="ok")   # ok / warn / error
    source = Column(String(30))                # SCAN/DESIGN/PRINTFUL/ETSY/SEO/PIPELINE
    message = Column(Text)


class Settings(Base):
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True, index=True)
    value = Column(Text)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    Base.metadata.create_all(bind=engine)
    # Seed default settings
    db = SessionLocal()
    try:
        defaults = {
            "pipeline_mode": "manual",
            "pipeline_interval_minutes": "60",
            "auto_approve_threshold": "7.5",
            "shirt_taxonomy_id": "68887665",
            "hat_taxonomy_id": "68887573",
            "shirt_printful_product_id": "71",
            "hat_printful_product_id": "392",
            "default_price": "29.99",
            "scheduler_enabled": "false",
        }
        for key, val in defaults.items():
            existing = db.query(Settings).filter_by(key=key).first()
            if not existing:
                db.add(Settings(key=key, value=val))
        db.commit()
    finally:
        db.close()
