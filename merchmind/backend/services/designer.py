"""Ideogram (primary) + DALL-E 3 (fallback) design generator."""
import asyncio
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from PIL import Image

import config

logger = logging.getLogger(__name__)

IDEOGRAM_SUFFIX = (
    " -- white or transparent background, flat vector style, "
    "print-ready, no photorealism, centered composition"
)


def _designs_dir() -> Path:
    d = Path(config.DESIGNS_DIR)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _ensure_2400(img: Image.Image) -> Image.Image:
    """Resize/pad image to 2400x2400 keeping transparency."""
    target = 2400
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    if img.size == (target, target):
        return img
    img.thumbnail((target, target), Image.LANCZOS)
    canvas = Image.new("RGBA", (target, target), (255, 255, 255, 0))
    offset = ((target - img.width) // 2, (target - img.height) // 2)
    canvas.paste(img, offset, img)
    return canvas


async def _download_image(url: str, save_path: Path) -> Path:
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        save_path.write_bytes(resp.content)
    # Ensure 2400x2400 PNG
    with Image.open(save_path) as img:
        final = _ensure_2400(img)
        final.save(save_path, "PNG")
    return save_path


async def _generate_ideogram(prompt: str, idea_id: int) -> Path | None:
    if not config.IDEOGRAM_API_KEY:
        return None
    full_prompt = prompt + IDEOGRAM_SUFFIX
    payload = {
        "image_request": {
            "prompt": full_prompt,
            "model": "V_2",
            "magic_prompt_option": "AUTO",
            "style_type": "DESIGN",
            "aspect_ratio": "ASPECT_1_1",
            "negative_prompt": "background, shadow, photorealistic face, blurry, watermark",
        }
    }
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(
                    "https://api.ideogram.ai/generate",
                    headers={"Api-Key": config.IDEOGRAM_API_KEY},
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                img_url = data["data"][0]["url"]
                ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
                save_path = _designs_dir() / f"{idea_id}_{ts}.png"
                return await _download_image(img_url, save_path)
        except Exception as e:
            wait = 2 ** attempt * 2
            logger.warning(f"Ideogram attempt {attempt+1} failed: {e}")
            if attempt < 2:
                await asyncio.sleep(wait)
    return None


async def _generate_dalle(prompt: str, idea_id: int) -> Path | None:
    if not config.OPENAI_API_KEY:
        return None
    try:
        import openai
        full_prompt = (
            prompt + " White or transparent background, flat vector style, "
            "print-ready, no photorealism, centered composition."
        )
        oaclient = openai.AsyncOpenAI(api_key=config.OPENAI_API_KEY)
        for attempt in range(3):
            try:
                response = await oaclient.images.generate(
                    model="dall-e-3",
                    prompt=full_prompt,
                    size="1024x1024",
                    quality="hd",
                    n=1,
                )
                img_url = response.data[0].url
                ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
                save_path = _designs_dir() / f"{idea_id}_dalle_{ts}.png"
                return await _download_image(img_url, save_path)
            except Exception as e:
                wait = 2 ** attempt * 2
                logger.warning(f"DALL-E attempt {attempt+1} failed: {e}")
                if attempt < 2:
                    await asyncio.sleep(wait)
    except ImportError:
        logger.warning("openai library not installed — DALL-E fallback unavailable")
    return None


async def generate_design(idea_id: int, image_prompt: str) -> dict[str, Any]:
    """Generate a PNG design. Returns dict with image_path and prompt_used."""
    prompt = image_prompt or "Funny minimalist graphic tee design"

    # Try Ideogram first
    path = await _generate_ideogram(prompt, idea_id)
    if path:
        logger.info(f"Ideogram design saved: {path}")
        return {"image_path": str(path), "prompt_used": prompt + IDEOGRAM_SUFFIX, "generator": "ideogram"}

    # Fallback to DALL-E
    logger.warning("Ideogram failed — falling back to DALL-E 3")
    path = await _generate_dalle(prompt, idea_id)
    if path:
        logger.info(f"DALL-E design saved: {path}")
        return {"image_path": str(path), "prompt_used": prompt, "generator": "dalle"}

    raise RuntimeError(f"All image generators failed for idea {idea_id}")
