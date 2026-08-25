"""
name_search.py — Name-based People Search Engine.

Searches for a person by name using:
1. DuckDuckGo web search with site-specific queries
2. Google Custom Search API (if API key is configured)
"""

import asyncio
import logging
import re
from typing import AsyncGenerator, Dict, Any, Optional, List
from urllib.parse import quote_plus

from app.core.config import settings
from app.models.schemas import FoundProfile, PlatformCategory, PLATFORM_METADATA

logger = logging.getLogger(__name__)


# Social media domains to search against
SOCIAL_DOMAINS = {
    "Instagram": "instagram.com",
    "TikTok": "tiktok.com",
    "Twitter": "twitter.com",
    "Facebook": "facebook.com",
    "LinkedIn": "linkedin.com",
    "YouTube": "youtube.com",
    "Reddit": "reddit.com",
    "Pinterest": "pinterest.com",
    "Snapchat": "snapchat.com",
    "GitHub": "github.com",
    "Twitch": "twitch.tv",
    "Medium": "medium.com",
    "Tumblr": "tumblr.com",
    "SoundCloud": "soundcloud.com",
    "VK": "vk.com",
}


def _extract_username_from_url(url: str, platform: str) -> str:
    """Extract the username from a social media profile URL."""
    try:
        patterns = {
            "Instagram": r"instagram\.com/([^/?#]+)",
            "TikTok": r"tiktok\.com/@([^/?#]+)",
            "Twitter": r"(?:twitter|x)\.com/([^/?#]+)",
            "Facebook": r"facebook\.com/([^/?#]+)",
            "LinkedIn": r"linkedin\.com/in/([^/?#]+)",
            "YouTube": r"youtube\.com/(?:@|channel/|user/|c/)([^/?#]+)",
            "Reddit": r"reddit\.com/(?:user|u)/([^/?#]+)",
            "Pinterest": r"pinterest\.com/([^/?#]+)",
            "GitHub": r"github\.com/([^/?#]+)",
            "Twitch": r"twitch\.tv/([^/?#]+)",
            "Medium": r"medium\.com/@?([^/?#]+)",
            "Tumblr": r"([^.]+)\.tumblr\.com",
            "SoundCloud": r"soundcloud\.com/([^/?#]+)",
            "VK": r"vk\.com/([^/?#]+)",
        }

        pattern = patterns.get(platform)
        if pattern:
            match = re.search(pattern, url, re.IGNORECASE)
            if match:
                return match.group(1)

        # Generic fallback
        parts = url.rstrip("/").split("/")
        return parts[-1] if parts else ""
    except Exception:
        return ""


async def ddg_name_search(
    name: str,
    location: Optional[str] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Search for a person's social profiles using DuckDuckGo.

    Performs site-specific searches like: "John Doe" site:instagram.com
    """
    try:
        from ddgs import DDGS
    except ImportError:
        logger.error("ddgs not installed")
        return

    query_base = f'"{name}"'
    if location:
        query_base += f" {location}"

    logger.info(f"DuckDuckGo name search: {query_base}")

    # Search each platform
    for platform, domain in SOCIAL_DOMAINS.items():
        try:
            query = f'{query_base} site:{domain}'

            loop = asyncio.get_event_loop()
            results = await loop.run_in_executor(
                None,
                lambda q=query: list(DDGS().text(q, max_results=3, region="wt-wt")),
            )

            found = False
            for result in results:
                url = result.get("href", result.get("link", ""))
                title = result.get("title", "")
                snippet = result.get("body", result.get("snippet", ""))

                if not url or domain not in url.lower():
                    continue

                # Skip non-profile URLs (e.g., tagged posts, stories)
                skip_patterns = ["/p/", "/reel/", "/stories/", "/status/", "/comments/"]
                if any(p in url.lower() for p in skip_patterns):
                    continue

                username = _extract_username_from_url(url, platform)
                if not username or username in ("explore", "search", "login", "signup", "help"):
                    continue

                meta = PLATFORM_METADATA.get(platform, {})
                profile = FoundProfile(
                    platform=platform,
                    platform_icon=meta.get("icon", platform.lower()),
                    category=meta.get("category", PlatformCategory.SOCIAL),
                    username=username,
                    profile_url=url,
                    bio=snippet[:200] if snippet else None,
                    confidence=0.70,
                )

                yield {
                    "platform": platform,
                    "found": True,
                    "profile": profile,
                }
                found = True
                break  # One result per platform

            if not found:
                yield {
                    "platform": platform,
                    "found": False,
                    "profile": None,
                }

            # Small delay to avoid rate limiting
            await asyncio.sleep(0.5)

        except Exception as e:
            logger.debug(f"DuckDuckGo search failed for {platform}: {e}")
            yield {"platform": platform, "found": False, "profile": None}


async def google_cse_name_search(
    name: str,
    location: Optional[str] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Search using Google Custom Search Engine API.

    Requires GOOGLE_CSE_API_KEY and GOOGLE_CSE_CX in settings.
    """
    if not settings.GOOGLE_CSE_API_KEY or not settings.GOOGLE_CSE_CX:
        logger.debug("Google CSE not configured, skipping")
        return

    try:
        import aiohttp

        query = f'"{name}"'
        if location:
            query += f" {location}"

        # Search across all social platforms in one query
        social_sites = " OR ".join([f"site:{d}" for d in list(SOCIAL_DOMAINS.values())[:5]])
        full_query = f"{query} ({social_sites})"

        params = {
            "key": settings.GOOGLE_CSE_API_KEY,
            "cx": settings.GOOGLE_CSE_CX,
            "q": full_query,
            "num": 10,
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(
                "https://www.googleapis.com/customsearch/v1",
                params=params,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    items = data.get("items", [])

                    for item in items:
                        url = item.get("link", "")
                        title = item.get("title", "")
                        snippet = item.get("snippet", "")

                        # Determine platform from URL
                        for platform, domain in SOCIAL_DOMAINS.items():
                            if domain in url.lower():
                                username = _extract_username_from_url(url, platform)
                                if username:
                                    meta = PLATFORM_METADATA.get(platform, {})
                                    yield {
                                        "platform": platform,
                                        "found": True,
                                        "profile": FoundProfile(
                                            platform=platform,
                                            platform_icon=meta.get("icon", platform.lower()),
                                            category=meta.get("category", PlatformCategory.SOCIAL),
                                            username=username,
                                            profile_url=url,
                                            bio=snippet[:200] if snippet else None,
                                            confidence=0.75,
                                        ),
                                    }
                                break
                else:
                    logger.warning(f"Google CSE returned {resp.status}")

    except Exception as e:
        logger.error(f"Google CSE search failed: {e}")


async def search_name(
    name: str,
    location: Optional[str] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Combined name search — Google CSE (if available) + DuckDuckGo fallback.

    Main entry point for name-based searches.
    """
    logger.info(f"Starting name search for: {name}")
    seen_profiles = set()

    # Try Google CSE first (faster, more accurate)
    async for result in google_cse_name_search(name, location):
        if result.get("found") and result.get("profile"):
            key = (result["profile"].platform, result["profile"].username.lower())
            if key not in seen_profiles:
                seen_profiles.add(key)
                yield result

    # Then DuckDuckGo for broader coverage
    async for result in ddg_name_search(name, location):
        if result.get("found") and result.get("profile"):
            key = (result["profile"].platform, result["profile"].username.lower())
            if key not in seen_profiles:
                seen_profiles.add(key)
                yield result
        elif not result.get("found"):
            yield result

    logger.info(f"Name search complete for '{name}': {len(seen_profiles)} profiles found")
