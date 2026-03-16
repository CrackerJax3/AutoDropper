"""Etsy Open API v3 integration with OAuth 2.0 refresh flow."""
import asyncio
import logging
import os
from pathlib import Path
from typing import Any

import httpx

import config

logger = logging.getLogger(__name__)

ETSY_BASE = "https://openapi.etsy.com/v3"
TOKEN_URL = "https://api.etsy.com/v3/public/oauth/token"

# In-memory token cache (populated from env at startup)
_access_token: str = config.ETSY_ACCESS_TOKEN
_refresh_token: str = config.ETSY_REFRESH_TOKEN

# Rate limiting: 10 req/sec
_etsy_semaphore = asyncio.Semaphore(5)


def _auth_headers() -> dict[str, str]:
    return {
        "x-api-key": config.ETSY_API_KEY,
        "Authorization": f"Bearer {_access_token}",
        "Content-Type": "application/json",
    }


async def _refresh_access_token() -> None:
    global _access_token, _refresh_token
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": config.ETSY_API_KEY,
                "refresh_token": _refresh_token,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        _access_token = data["access_token"]
        _refresh_token = data.get("refresh_token", _refresh_token)
        # Persist tokens to .env file
        _update_env_tokens(_access_token, _refresh_token)
        logger.info("Etsy access token refreshed")


def _update_env_tokens(access: str, refresh: str):
    env_path = Path(".env")
    if not env_path.exists():
        return
    lines = env_path.read_text().splitlines()
    new_lines = []
    for line in lines:
        if line.startswith("ETSY_ACCESS_TOKEN="):
            new_lines.append(f"ETSY_ACCESS_TOKEN={access}")
        elif line.startswith("ETSY_REFRESH_TOKEN="):
            new_lines.append(f"ETSY_REFRESH_TOKEN={refresh}")
        else:
            new_lines.append(line)
    env_path.write_text("\n".join(new_lines) + "\n")


async def _request(method: str, path: str, retry_auth: bool = True, **kwargs) -> dict[str, Any]:
    async with _etsy_semaphore:
        await asyncio.sleep(0.1)  # 10 req/sec max
        url = f"{ETSY_BASE}{path}"
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=30) as client:
                    resp = await client.request(method, url, headers=_auth_headers(), **kwargs)
                    if resp.status_code == 401 and retry_auth:
                        await _refresh_access_token()
                        resp = await client.request(method, url, headers=_auth_headers(), **kwargs)
                    if resp.status_code == 429:
                        wait = 2 ** attempt * 2
                        logger.warning(f"Etsy rate limited — waiting {wait}s")
                        await asyncio.sleep(wait)
                        continue
                    resp.raise_for_status()
                    return resp.json()
            except httpx.HTTPStatusError as e:
                wait = 2 ** attempt * 2
                logger.error(f"Etsy HTTP {e.response.status_code} (attempt {attempt+1}): {e.response.text[:200]}")
                if attempt < 2:
                    await asyncio.sleep(wait)
            except Exception as e:
                wait = 2 ** attempt * 2
                logger.error(f"Etsy request error (attempt {attempt+1}): {e}")
                if attempt < 2:
                    await asyncio.sleep(wait)
    raise RuntimeError(f"Etsy request failed: {method} {path}")


async def create_listing(
    title: str,
    description: str,
    tags: list[str],
    price: float,
    merch_type: str,
    printful_product_id: str | None = None,
) -> dict[str, Any]:
    if not config.ETSY_SHOP_ID or not config.ETSY_API_KEY:
        raise RuntimeError("Etsy credentials not configured")

    from database import SessionLocal, Settings
    db = SessionLocal()
    try:
        def _s(key, default):
            row = db.query(Settings).filter_by(key=key).first()
            return row.value if row else default

        shirt_tax = _s("shirt_taxonomy_id", "68887665")
        hat_tax = _s("hat_taxonomy_id", "68887573")
        shipping_id = config.ETSY_SHIPPING_PROFILE_ID
        return_id = config.ETSY_RETURN_POLICY_ID
    finally:
        db.close()

    taxonomy_id = int(hat_tax) if merch_type == "hat" else int(shirt_tax)

    payload: dict[str, Any] = {
        "quantity": 999,
        "title": title[:140],
        "description": description,
        "price": round(price, 2),
        "who_made": "i_did",
        "when_made": "made_to_order",
        "taxonomy_id": taxonomy_id,
        "tags": tags[:13],
        "type": "physical",
        "is_digital": False,
        "processing_min": 3,
        "processing_max": 7,
    }
    if shipping_id:
        payload["shipping_profile_id"] = int(shipping_id)
    if return_id:
        payload["return_policy_id"] = int(return_id)
    if printful_product_id:
        payload["external_id"] = printful_product_id

    result = await _request(
        "POST",
        f"/application/shops/{config.ETSY_SHOP_ID}/listings",
        json=payload,
    )
    listing_id = result["listing_id"]
    etsy_url = f"https://www.etsy.com/listing/{listing_id}"
    return {"etsy_listing_id": str(listing_id), "etsy_url": etsy_url}


async def upload_listing_image(listing_id: str, image_url: str) -> None:
    """Upload a mockup image to an Etsy listing."""
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            img_resp = await client.get(image_url)
            img_resp.raise_for_status()
            img_bytes = img_resp.content

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{ETSY_BASE}/application/shops/{config.ETSY_SHOP_ID}/listings/{listing_id}/images",
                headers={
                    "x-api-key": config.ETSY_API_KEY,
                    "Authorization": f"Bearer {_access_token}",
                },
                files={"image": ("mockup.jpg", img_bytes, "image/jpeg")},
                data={"rank": 1, "overwrite": True},
            )
            resp.raise_for_status()
    except Exception as e:
        logger.error(f"Etsy image upload failed for listing {listing_id}: {e}")


def get_oauth_url(redirect_uri: str, state: str) -> str:
    """Build the Etsy OAuth authorization URL."""
    import urllib.parse
    params = {
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "scope": "listings_w listings_r",
        "client_id": config.ETSY_API_KEY,
        "state": state,
        "code_challenge": "challenge",  # PKCE — simplified
        "code_challenge_method": "plain",
    }
    return "https://www.etsy.com/oauth/connect?" + urllib.parse.urlencode(params)


async def exchange_code(code: str, redirect_uri: str, verifier: str) -> dict[str, str]:
    """Exchange authorization code for tokens."""
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": config.ETSY_API_KEY,
                "redirect_uri": redirect_uri,
                "code": code,
                "code_verifier": verifier,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        global _access_token, _refresh_token
        _access_token = data["access_token"]
        _refresh_token = data.get("refresh_token", "")
        _update_env_tokens(_access_token, _refresh_token)
        return {"access_token": _access_token, "refresh_token": _refresh_token}
