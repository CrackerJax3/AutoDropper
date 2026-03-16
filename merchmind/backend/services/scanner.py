"""Trend scanner: Reddit, Google Trends, X/Twitter, TikTok."""
import asyncio
import logging
from typing import Any

import config

logger = logging.getLogger(__name__)

SUBREDDITS = [
    "memes", "dankmemes", "funny", "OutOfTheLoop",
    "explainlikeimfive", "teenagers", "AskReddit",
]

MERCH_KEYWORDS = ["funny shirt", "meme tee", "graphic tee", "hat merch"]


def _classify_merch_hint(title: str) -> str:
    t = title.lower()
    if any(w in t for w in ["hat", "cap", "dad hat", "snapback"]):
        return "hat"
    return "shirt"


# ---------------------------------------------------------------------------
# Reddit
# ---------------------------------------------------------------------------

async def scan_reddit() -> list[dict[str, Any]]:
    if not config.REDDIT_CLIENT_ID or not config.REDDIT_CLIENT_SECRET:
        logger.warning("Reddit credentials not set — skipping Reddit scan")
        return []
    try:
        import praw

        reddit = praw.Reddit(
            client_id=config.REDDIT_CLIENT_ID,
            client_secret=config.REDDIT_CLIENT_SECRET,
            user_agent=config.REDDIT_USER_AGENT,
        )
        results = []
        for sub_name in SUBREDDITS:
            try:
                sub = reddit.subreddit(sub_name)
                for post in sub.hot(limit=25):
                    if post.score >= 5000:
                        results.append({
                            "source": "reddit",
                            "title": post.title,
                            "url": f"https://reddit.com{post.permalink}",
                            "score_hint": min(10.0, post.score / 10000),
                            "merch_type_hint": _classify_merch_hint(post.title),
                            "meta": {
                                "upvotes": post.score,
                                "subreddit": sub_name,
                                "flair": post.link_flair_text,
                            },
                        })
                await asyncio.sleep(1)  # respect rate limits
            except Exception as e:
                logger.warning(f"Reddit scan error for r/{sub_name}: {e}")
        logger.info(f"Reddit: {len(results)} trending posts found")
        return results
    except Exception as e:
        logger.error(f"Reddit scanner failed: {e}")
        return []


# ---------------------------------------------------------------------------
# Google Trends
# ---------------------------------------------------------------------------

async def scan_google_trends() -> list[dict[str, Any]]:
    try:
        from pytrends.request import TrendReq

        pt = TrendReq(hl="en-US", tz=360)
        results = []

        # Daily trending searches
        try:
            trending_df = pt.trending_searches(pn="united_states")
            for title in trending_df[0].head(20).tolist():
                results.append({
                    "source": "google",
                    "title": title,
                    "url": f"https://trends.google.com/trends/explore?q={title.replace(' ', '+')}",
                    "score_hint": 6.0,
                    "merch_type_hint": _classify_merch_hint(title),
                    "meta": {},
                })
        except Exception as e:
            logger.warning(f"Google daily trends error: {e}")

        # Interest over time for merch keywords
        try:
            pt.build_payload(MERCH_KEYWORDS, timeframe="now 7-d", geo="US")
            iot = pt.interest_over_time()
            if not iot.empty:
                latest = iot.iloc[-1]
                for kw in MERCH_KEYWORDS:
                    if kw in latest and latest[kw] > 30:
                        results.append({
                            "source": "google",
                            "title": kw,
                            "url": f"https://trends.google.com/trends/explore?q={kw.replace(' ', '+')}",
                            "score_hint": latest[kw] / 100.0 * 10,
                            "merch_type_hint": _classify_merch_hint(kw),
                            "meta": {"interest": int(latest[kw])},
                        })
        except Exception as e:
            logger.warning(f"Google interest_over_time error: {e}")

        logger.info(f"Google Trends: {len(results)} topics found")
        return results
    except Exception as e:
        logger.error(f"Google Trends scanner failed: {e}")
        return []


# ---------------------------------------------------------------------------
# X / Twitter
# ---------------------------------------------------------------------------

async def scan_twitter() -> list[dict[str, Any]]:
    if not config.TWITTER_BEARER_TOKEN:
        logger.warning("Twitter bearer token not set — skipping Twitter scan")
        return []
    try:
        import tweepy

        client = tweepy.Client(bearer_token=config.TWITTER_BEARER_TOKEN)
        results = []

        # Recent tweets for merch hashtags
        queries = ["#mememerch", "#funnytshirt", "#graphictee"]
        for query in queries:
            try:
                resp = client.search_recent_tweets(
                    query=f"{query} -is:retweet lang:en",
                    max_results=10,
                    tweet_fields=["public_metrics"],
                )
                if resp.data:
                    for tweet in resp.data:
                        results.append({
                            "source": "twitter",
                            "title": tweet.text[:200],
                            "url": f"https://twitter.com/i/web/status/{tweet.id}",
                            "score_hint": 5.0,
                            "merch_type_hint": _classify_merch_hint(tweet.text),
                            "meta": {},
                        })
                await asyncio.sleep(2)
            except tweepy.TooManyRequests:
                logger.warning("Twitter rate limit reached — skipping remaining queries")
                break
            except Exception as e:
                logger.warning(f"Twitter query '{query}' failed: {e}")

        logger.info(f"Twitter: {len(results)} tweets found")
        return results
    except Exception as e:
        logger.error(f"Twitter scanner failed: {e}")
        return []


# ---------------------------------------------------------------------------
# TikTok (optional)
# ---------------------------------------------------------------------------

async def scan_tiktok() -> list[dict[str, Any]]:
    try:
        import requests
        from bs4 import BeautifulSoup

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        }
        resp = requests.get(
            "https://www.tiktok.com/trending",
            headers=headers,
            timeout=10,
        )
        if resp.status_code != 200:
            logger.warning(f"TikTok returned {resp.status_code} — skipping")
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        results = []
        for tag_el in soup.select("[data-e2e='challenge-item']")[:20]:
            title = tag_el.get_text(strip=True)
            if title:
                results.append({
                    "source": "tiktok",
                    "title": title,
                    "url": "https://www.tiktok.com/trending",
                    "score_hint": 5.5,
                    "merch_type_hint": _classify_merch_hint(title),
                    "meta": {},
                })
        logger.info(f"TikTok: {len(results)} trends found")
        return results
    except Exception as e:
        logger.warning(f"TikTok scanner failed (non-critical): {e}")
        return []


# ---------------------------------------------------------------------------
# Aggregate
# ---------------------------------------------------------------------------

async def scan_all_sources() -> list[dict[str, Any]]:
    tasks = [
        scan_reddit(),
        scan_google_trends(),
        scan_twitter(),
        scan_tiktok(),
    ]
    results_per_source = await asyncio.gather(*tasks, return_exceptions=True)
    all_results: list[dict] = []
    for r in results_per_source:
        if isinstance(r, Exception):
            logger.error(f"Scanner error: {r}")
        else:
            all_results.extend(r)

    # Deduplicate by lowercased title
    seen: set[str] = set()
    unique = []
    for item in all_results:
        key = item["title"].lower()[:80]
        if key not in seen:
            seen.add(key)
            unique.append(item)

    logger.info(f"Total unique trends found: {len(unique)}")
    return unique
