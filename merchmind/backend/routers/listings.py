"""Listings endpoints."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import Listing, get_db

router = APIRouter()


@router.get("/listings")
async def list_listings(
    status: str | None = None,
    page: int = 1,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    q = db.query(Listing)
    if status:
        q = q.filter(Listing.status == status)
    total = q.count()
    items = q.order_by(Listing.created_at.desc()).offset((page - 1) * limit).limit(limit).all()
    return {
        "total": total,
        "page": page,
        "limit": limit,
        "items": [_serialize_listing(l) for l in items],
    }


def _serialize_listing(listing: Listing) -> dict:
    return {
        "id": listing.id,
        "design_id": listing.design_id,
        "etsy_listing_id": listing.etsy_listing_id,
        "title": listing.title,
        "description": listing.description,
        "tags": listing.tags_list,
        "price": listing.price,
        "product_type": listing.product_type,
        "status": listing.status,
        "etsy_url": listing.etsy_url,
        "created_at": listing.created_at.isoformat() if listing.created_at else None,
    }
