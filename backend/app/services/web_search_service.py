import asyncio
import logging

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

TAVILY_URL = "https://api.tavily.com/search"
DUCKDUCKGO_ATTEMPTS = 2  # it often returns nothing once and works the next time


def _duckduckgo(query: str, limit: int) -> list[dict]:
    from ddgs import DDGS

    return [
        {"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")}
        for r in DDGS().text(query, max_results=limit)
    ]


async def _tavily(query: str, limit: int, api_key: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            TAVILY_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={"query": query, "max_results": limit},
        )
        response.raise_for_status()
    return [
        {"title": r.get("title", ""), "url": r.get("url", ""), "snippet": r.get("content", "")}
        for r in response.json().get("results", [])
    ]


async def search_web(query: str) -> list[dict]:
    """Return [{title, url, snippet}] from Tavily (if a key is set) or DuckDuckGo.

    Never raises: if the search fails the result is empty, so the agent can carry on.
    """
    settings = get_settings()
    limit = settings.web_search_results
    attempts = [("DuckDuckGo", lambda: asyncio.to_thread(_duckduckgo, query, limit))] * DUCKDUCKGO_ATTEMPTS
    if settings.tavily_api_key:
        attempts.insert(0, ("Tavily", lambda: _tavily(query, limit, settings.tavily_api_key)))

    for name, search in attempts:
        try:
            results = await search()
            if results:
                return results
            logger.warning("%s returned no results", name)
        except ImportError as exc:
            logger.error("%s search is not installed (%s). Run: pip install -r requirements.txt", name, exc)
            break
        except Exception as exc:
            logger.warning("%s search failed: %s", name, exc)
    return []
