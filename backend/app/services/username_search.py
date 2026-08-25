"""
username_search.py — Username Enumeration Engine.

Searches for a username across 400+ social platforms using:
1. Fast custom HTTP checks for priority platforms (Instagram, TikTok, etc.)
2. Maigret library for comprehensive 2500+ site coverage

Results are yielded as they're found for real-time streaming.
"""

import asyncio
import logging
import re
from typing import AsyncGenerator, Dict, Any, Optional, Set

import aiohttp

from app.core.config import settings
from app.models.schemas import FoundProfile, PlatformCategory, PLATFORM_METADATA

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# Custom Fast Platform Checks
# ──────────────────────────────────────────────
# HTTP status codes that indicate a profile EXISTS
FOUND_STATUS_CODES = {200, 301, 302}
# Codes that indicate NOT FOUND
NOT_FOUND_STATUS_CODES = {404, 410}

# Platform-specific detection patterns
# Some platforms return 200 for all URLs but show a "user not found" page
PLATFORM_NOT_FOUND_PATTERNS = {
    "Instagram": [
        "Sorry, this page isn't available",
        '"HttpErrorPage"',
    ],
    "TikTok": [
        "Couldn't find this account",
        "couldn&#x27;t find this account",
    ],
    "Twitter": [
        "This account doesn't exist",
        "Account suspended",
    ],
    "Snapchat": [
        "could not be found",
    ],
    "GitHub": [
        "Not Found",
    ],
}

# Custom headers to avoid bot detection
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}


async def _check_platform(
    session: aiohttp.ClientSession,
    platform: str,
    username: str,
    url_template: str,
) -> Optional[FoundProfile]:
    """
    Check if a username exists on a specific platform via HTTP request.

    Uses HEAD/GET request + response analysis to determine if profile exists.
    """
    url = url_template.replace("{username}", username)

    try:
        async with session.get(
            url,
            timeout=aiohttp.ClientTimeout(total=settings.MAIGRET_TIMEOUT_PER_SITE),
            allow_redirects=True,
            ssl=False,
        ) as response:
            status = response.status
            final_url = str(response.url)

            # Quick check: 404 = not found
            if status in NOT_FOUND_STATUS_CODES:
                return None

            # Some platforms redirect to login/home when user doesn't exist
            if status in {301, 302, 303, 307, 308}:
                # Check if redirect goes to home/login page
                if any(p in final_url.lower() for p in ["/login", "/signup", "/home", "/explore"]):
                    return None

            if status == 200:
                # Read response body for pattern matching
                try:
                    body = await response.text(encoding="utf-8", errors="ignore")
                    body_snippet = body[:5000]  # Only check first 5KB

                    # Check for "not found" patterns
                    not_found_patterns = PLATFORM_NOT_FOUND_PATTERNS.get(platform, [])
                    for pattern in not_found_patterns:
                        if pattern.lower() in body_snippet.lower():
                            return None

                except Exception:
                    pass  # If we can't read body, assume profile exists based on status

                # Profile found!
                meta = PLATFORM_METADATA.get(platform, {})
                return FoundProfile(
                    platform=platform,
                    platform_icon=meta.get("icon", platform.lower()),
                    category=meta.get("category", PlatformCategory.SOCIAL),
                    username=username,
                    profile_url=url,
                    confidence=0.95,
                )

    except asyncio.TimeoutError:
        logger.debug(f"Timeout checking {platform} for {username}")
    except aiohttp.ClientError as e:
        logger.debug(f"HTTP error checking {platform}: {e}")
    except Exception as e:
        logger.debug(f"Unexpected error checking {platform}: {e}")

    return None


async def fast_username_search(
    username: str,
    platforms: Optional[list] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Fast custom HTTP-based username search across priority platforms.

    Yields results as they're discovered for real-time streaming.
    Each yield is a dict: {"platform": str, "found": bool, "profile": FoundProfile | None}
    """
    # Validate username format
    if not re.match(r'^[a-zA-Z0-9_.]{1,100}$', username):
        logger.warning(f"Invalid username format: {username}")
        return

    # Determine which platforms to check
    templates = settings.PLATFORM_URL_TEMPLATES
    if platforms:
        # Filter to requested platforms only
        check_platforms = {p: t for p, t in templates.items() if p in platforms and t is not None}
    else:
        check_platforms = {p: t for p, t in templates.items() if t is not None}

    logger.info(f"Fast search for '{username}' across {len(check_platforms)} platforms")

    # Create a single session for connection pooling
    connector = aiohttp.TCPConnector(limit=settings.MAIGRET_MAX_CONNECTIONS, ssl=False)
    async with aiohttp.ClientSession(headers=HEADERS, connector=connector) as session:
        # Create tasks for all platform checks
        tasks = {}
        for platform, template in check_platforms.items():
            task = asyncio.create_task(_check_platform(session, platform, username, template))
            tasks[task] = platform

        # Yield results as they complete (asyncio.as_completed pattern)
        for coro in asyncio.as_completed(list(tasks.keys())):
            try:
                result = await coro
                # Find which platform this task was for
                platform = None
                for task, p in tasks.items():
                    if task.done() and not task.cancelled():
                        try:
                            if task.result() is result:
                                platform = p
                                break
                        except Exception:
                            continue

                if platform is None:
                    # Fallback: use result's platform field
                    platform = result.platform if result else "Unknown"

                yield {
                    "platform": platform,
                    "found": result is not None,
                    "profile": result,
                }
            except Exception as e:
                logger.error(f"Task error: {e}")


async def maigret_username_search(
    username: str,
    platforms: Optional[list] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Deep username search using the Maigret library.

    Maigret checks 2500+ sites — this is the comprehensive search
    that runs after the fast custom checks.
    """
    try:
        # Import maigret (heavy import, do it lazily)
        import maigret
        from maigret.sites import MaigretDatabase

        logger.info(f"Starting Maigret deep search for '{username}'")

        # Load the sites database
        db = MaigretDatabase().load_from_path(maigret.resources.get_path("data.json"))
        sites = db.ranked_sites_dict()

        if platforms:
            # Filter to specific platforms if requested
            platform_lower = {p.lower() for p in platforms}
            sites = {k: v for k, v in sites.items() if k.lower() in platform_lower}

        # Run maigret search
        results = await maigret.search(
            username=username,
            site_dict=sites,
            timeout=settings.MAIGRET_TIMEOUT_PER_SITE,
            max_connections=settings.MAIGRET_MAX_CONNECTIONS,
        )

        for site_name, result_dict in results.items():
            if result_dict and result_dict.get("status"):
                status = result_dict["status"]
                if hasattr(status, "name"):
                    status = status.name

                found = str(status).lower() in ("claimed", "found", "available")

                profile = None
                if found:
                    url = result_dict.get("url_user", "")
                    meta = PLATFORM_METADATA.get(site_name, {})
                    profile = FoundProfile(
                        platform=site_name,
                        platform_icon=meta.get("icon", site_name.lower()),
                        category=meta.get("category", PlatformCategory.OTHER),
                        username=username,
                        profile_url=url,
                        confidence=0.85,
                    )

                yield {
                    "platform": site_name,
                    "found": found,
                    "profile": profile,
                }

    except ImportError:
        logger.warning("Maigret not installed, skipping deep search")
    except Exception as e:
        logger.error(f"Maigret search failed: {e}")


async def search_username(
    username: str,
    platforms: Optional[list] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Combined username search — runs fast checks first, then Maigret for deep coverage.

    This is the main entry point for username searches.
    Yields results in real-time as platforms are checked.
    """
    already_checked: Set[str] = set()

    # Phase 1: Fast custom checks (priority platforms, ~2-5 seconds)
    logger.info(f"Phase 1: Fast custom search for '{username}'")
    async for result in fast_username_search(username, platforms):
        platform = result.get("platform", "")
        already_checked.add(platform.lower())
        yield result

    # Phase 2: Maigret deep search (2500+ sites, ~30-120 seconds)
    logger.info(f"Phase 2: Maigret deep search for '{username}'")
    async for result in maigret_username_search(username, platforms):
        platform = result.get("platform", "")
        # Skip platforms already checked in Phase 1
        if platform.lower() not in already_checked:
            already_checked.add(platform.lower())
            yield result

    logger.info(f"Username search complete for '{username}': checked {len(already_checked)} platforms")
