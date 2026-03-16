"""Printful API v2 integration."""
import asyncio
import base64
import json
import logging
import time
from pathlib import Path
from typing import Any

import httpx

import config

logger = logging.getLogger(__name__)

PRINTFUL_BASE = "https://api.printful.com"

# Token bucket for rate limiting: 120 req/min
_tokens = 120
_last_refill = time.monotonic()
_RATE_LIMIT = 120
_INTERVAL = 60.0


async def _rate_limit():
    global _tokens, _last_refill
    now = time.monotonic()
    elapsed = now - _last_refill
    _tokens = min(_RATE_LIMIT, _tokens + elapsed * (_RATE_LIMIT / _INTERVAL))
    _last_refill = now
    if _tokens < 1:
        wait = (1 - _tokens) * (_INTERVAL / _RATE_LIMIT)
        await asyncio.sleep(wait)
        _tokens = 0
    else:
        _tokens -= 1


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {config.PRINTFUL_API_KEY}",
        "Content-Type": "application/json",
    }


async def _request(method: str, path: str, **kwargs) -> dict[str, Any]:
    await _rate_limit()
    url = f"{PRINTFUL_BASE}{path}"
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.request(method, url, headers=_headers(), **kwargs)
                if resp.status_code == 429:
                    wait = 2 ** attempt * 2
                    logger.warning(f"Printful rate limited — waiting {wait}s")
                    await asyncio.sleep(wait)
                    continue
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPStatusError as e:
            wait = 2 ** attempt * 2
            logger.error(f"Printful HTTP error {e.response.status_code} (attempt {attempt+1}): {e}")
            if attempt < 2:
                await asyncio.sleep(wait)
        except Exception as e:
            wait = 2 ** attempt * 2
            logger.error(f"Printful request error (attempt {attempt+1}): {e}")
            if attempt < 2:
                await asyncio.sleep(wait)
    raise RuntimeError(f"Printful request failed: {method} {path}")


async def upload_file(image_path: str, public_url: str | None = None) -> str:
    """Upload design to Printful. Returns file_id."""
    if public_url:
        payload = {"type": "default", "url": public_url}
    else:
        img_bytes = Path(image_path).read_bytes()
        b64 = base64.b64encode(img_bytes).decode()
        payload = {
            "type": "default",
            "url": f"data:image/png;base64,{b64}",
        }
    result = await _request("POST", "/files", json=payload)
    return str(result["result"]["id"])


def _build_shirt_variants(file_id: str, retail_price: str, product_id: str) -> list[dict]:
    """Build sync variant list for Gildan Softstyle T-Shirt."""
    # These are approximate variant IDs for product 71 (Gildan 64000)
    # Black: S=4012, M=4013, L=4014, XL=4015, 2XL=4017
    # White: S=4018, M=4019, L=4020, XL=4021, 2XL=4023
    variant_ids = [4012, 4013, 4014, 4015, 4017, 4018, 4019, 4020, 4021, 4023]
    return [
        {
            "retail_price": retail_price,
            "variant_id": vid,
            "files": [{"id": file_id, "type": "front"}],
        }
        for vid in variant_ids
    ]


def _build_hat_variants(file_id: str, retail_price: str, product_id: str) -> list[dict]:
    """Build sync variant list for Yupoong 6245CM Dad Cap."""
    # Black: 9942, Navy: 9943, White: 9944 (approximate IDs for product 392)
    variant_ids = [9942, 9943, 9944]
    return [
        {
            "retail_price": retail_price,
            "variant_id": vid,
            "files": [{"id": file_id, "type": "embroidery_front"}],
        }
        for vid in variant_ids
    ]


async def create_product(
    name: str,
    image_path: str,
    merch_type: str,
    retail_price: str,
    public_url: str | None = None,
) -> dict[str, Any]:
    """Create a Printful sync product. Returns {sync_product_id, variant_ids, mockup_url}."""
    if not config.PRINTFUL_API_KEY or not config.PRINTFUL_STORE_ID:
        raise RuntimeError("Printful credentials not configured")

    file_id = await upload_file(image_path, public_url)

    from database import SessionLocal, Settings
    db = SessionLocal()
    try:
        def _setting(key, default):
            row = db.query(Settings).filter_by(key=key).first()
            return row.value if row else default

        shirt_product_id = _setting("shirt_printful_product_id", "71")
        hat_product_id = _setting("hat_printful_product_id", "392")
        price = retail_price or _setting("default_price", "29.99")
    finally:
        db.close()

    is_hat = merch_type == "hat"
    product_id = hat_product_id if is_hat else shirt_product_id
    variants = (
        _build_hat_variants(file_id, price, product_id)
        if is_hat
        else _build_shirt_variants(file_id, price, product_id)
    )

    payload = {
        "sync_product": {"name": name, "thumbnail": public_url or ""},
        "sync_variants": variants,
    }
    result = await _request("POST", f"/store/products", json=payload)
    sync_product = result["result"]["sync_product"]
    sync_variants = result["result"]["sync_variants"]
    variant_ids = [v["id"] for v in sync_variants]
    mockup_url = sync_product.get("thumbnail_url", "")

    return {
        "sync_product_id": str(sync_product["id"]),
        "variant_ids": variant_ids,
        "mockup_url": mockup_url,
    }


async def get_mockup_url(task_key: str, timeout: int = 30) -> str | None:
    """Poll mockup generation task until completed."""
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        try:
            result = await _request("GET", f"/mockup-generator/tasks/{task_key}")
            if result.get("result", {}).get("status") == "completed":
                previews = result["result"].get("mockups", [])
                if previews:
                    return previews[0].get("mockup_url")
                return None
            await asyncio.sleep(3)
        except Exception as e:
            logger.warning(f"Mockup poll error: {e}")
            await asyncio.sleep(3)
    return None
