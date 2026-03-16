"""Claude-based Etsy SEO copy generator."""
import asyncio
import json
import logging
from typing import Any

import anthropic

import config

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert Etsy SEO copywriter specializing in print-on-demand merchandise.
Generate titles, descriptions, and tags that rank highly in Etsy search.

Rules:
- Title: 140 chars max, front-load most important keywords, readable as a sentence
- Description: 400-600 words, include keywords naturally, mention: material, fit, care instructions, gift occasions, size guide note
- Tags: exactly 13 tags, max 20 chars each, mix of broad (funny shirt) and specific (we are so back tee), no repeated words across tags
- Never use trademarked terms, celebrity names, or copyrighted phrases

Return ONLY valid JSON:
{
  "title": "...",
  "description": "...",
  "tags": ["tag1", "tag2", ..., "tag13"],
  "price_suggestion": 27.99
}"""


async def generate_seo(
    style_direction: str,
    title: str,
    merch_type: str,
    seo_angle: str,
) -> dict[str, Any]:
    if not config.ANTHROPIC_API_KEY:
        return {
            "title": title[:140],
            "description": f"Funny {merch_type} featuring {title}. Great gift idea.",
            "tags": ["funny shirt", "meme tee", "graphic tee", "gift idea",
                     "novelty shirt", "humor tee", "cool shirt", "trendy tee",
                     "unisex shirt", "statement tee", "pop culture", "internet meme", "viral tee"],
            "price_suggestion": 27.99,
        }

    user_msg = (
        f"Design concept: {style_direction}\n"
        f"Trend phrase: {title}\n"
        f"Merch type: {merch_type}\n"
        f"SEO angle: {seo_angle}"
    )

    client = anthropic.AsyncAnthropic(api_key=config.ANTHROPIC_API_KEY)
    for attempt in range(3):
        try:
            response = await client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_msg}],
            )
            text = response.content[0].text.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            parsed = json.loads(text)
            # Enforce constraints
            parsed["title"] = parsed["title"][:140]
            parsed["tags"] = [t[:20] for t in parsed["tags"][:13]]
            return parsed
        except json.JSONDecodeError as e:
            logger.warning(f"SEO JSON parse error (attempt {attempt+1}): {e}")
        except anthropic.RateLimitError:
            wait = 2 ** attempt * 2
            logger.warning(f"Anthropic rate limit — waiting {wait}s")
            await asyncio.sleep(wait)
        except Exception as e:
            wait = 2 ** attempt * 2
            logger.error(f"SEO generation error (attempt {attempt+1}): {e}")
            if attempt < 2:
                await asyncio.sleep(wait)

    logger.error(f"SEO generation failed for: {title}")
    return {
        "title": title[:140],
        "description": f"Funny {merch_type} featuring {title}.",
        "tags": ["funny shirt", "meme tee", "graphic tee", "gift idea",
                 "novelty shirt", "humor tee", "cool shirt", "trendy tee",
                 "unisex shirt", "statement tee", "pop culture", "internet meme", "viral tee"],
        "price_suggestion": 27.99,
    }
