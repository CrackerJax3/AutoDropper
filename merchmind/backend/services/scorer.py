"""Claude-based idea scorer."""
import asyncio
import json
import logging
from typing import Any

import anthropic

import config

logger = logging.getLogger(__name__)

_client: anthropic.AsyncAnthropic | None = None

SYSTEM_PROMPT = """You are a merch trend analyst. Given a trending topic or phrase, evaluate its potential as print-on-demand merchandise (hats and t-shirts).
Return ONLY valid JSON with this exact shape:
{
  "score": <float 0.0-10.0>,
  "merch_type": "<shirt|hat|both>",
  "style_direction": "<brief description of visual/text style, e.g. 'bold distressed text on chest' or 'minimal embroidered text on front panel'>",
  "image_prompt": "<detailed Ideogram/DALL-E prompt for a transparent-background PNG design, 2400x2400, print-ready>",
  "seo_angle": "<brief SEO angle or target audience>",
  "trademark_risk": "<none|low|medium|high>",
  "reasoning": "<2 sentences max>"
}
Score 8+ only for ideas that are: timely, memeable, not trademark-infringing, and would look good on a shirt or hat.
Score below 5 if: it references a specific celebrity name, copyrighted character, sports team, or has high trademark risk."""


def get_client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client


async def score_idea(raw: dict[str, Any]) -> dict[str, Any]:
    """Score a raw trend dict. Returns the raw dict enriched with scorer fields."""
    if not config.ANTHROPIC_API_KEY:
        logger.warning("ANTHROPIC_API_KEY not set — returning mock score")
        return {**raw, "score": 5.0, "merch_type": "shirt", "style_direction": "N/A",
                "image_prompt": "", "seo_angle": "", "trademark_risk": "low", "reasoning": "Mock score"}

    user_msg = (
        f'Trend: "{raw["title"]}" | '
        f'Source: {raw["source"]} | '
        f'Context: {raw.get("url", "")}'
    )

    for attempt in range(3):
        try:
            client = get_client()
            response = await client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=512,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_msg}],
            )
            text = response.content[0].text.strip()
            # Strip markdown code fences if present
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            parsed = json.loads(text)
            return {**raw, **parsed}
        except json.JSONDecodeError as e:
            logger.warning(f"Scorer JSON parse error (attempt {attempt+1}): {e}")
        except anthropic.RateLimitError:
            wait = 2 ** attempt * 2
            logger.warning(f"Anthropic rate limit — waiting {wait}s")
            await asyncio.sleep(wait)
        except Exception as e:
            wait = 2 ** attempt * 2
            logger.error(f"Scorer error (attempt {attempt+1}): {e}")
            if attempt < 2:
                await asyncio.sleep(wait)

    logger.error(f"Scoring failed for: {raw['title']}")
    return {**raw, "score": 0.0, "merch_type": "shirt", "style_direction": "",
            "image_prompt": "", "seo_angle": "", "trademark_risk": "high",
            "reasoning": "Scoring failed after retries"}
