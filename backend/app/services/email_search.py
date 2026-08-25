"""
email_search.py — Email-based Account Lookup Engine.

Uses the Holehe library to check if an email address is registered
on 120+ websites, plus custom checks for major platforms.
"""

import asyncio
import logging
from typing import AsyncGenerator, Dict, Any, Optional, List

from app.models.schemas import FoundProfile, PlatformCategory, PLATFORM_METADATA

logger = logging.getLogger(__name__)


async def holehe_email_search(email: str) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Search for accounts linked to an email using Holehe.

    Holehe checks if an email is registered on 120+ platforms by
    attempting password reset flows (non-intrusive, no notification sent to user).

    Yields results as they're discovered.
    """
    try:
        import httpx
        import holehe.core as holehe_core

        if not holehe_core.is_email(email):
            logger.warning(f"Invalid email format: {email}")
            return

        logger.info(f"Starting Holehe search for email: {email[:3]}***")

        # Get all available modules from holehe
        modules = holehe_core.get_functions()

        # Create httpx client
        client = httpx.AsyncClient(timeout=15.0)
        out = []

        try:
            # Run all module checks
            tasks = [module(email, client, out) for module in modules]
            await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            await client.aclose()

        # Process results
        for result in out:
            site_name = result.get("name", "Unknown")
            exists = result.get("exists", False)
            rateLimit = result.get("rateLimit", False)

            if rateLimit:
                logger.debug(f"Rate limited on {site_name}")
                continue

            profile = None
            if exists:
                meta = PLATFORM_METADATA.get(site_name, {})
                domain = result.get("domain", "")
                profile_url = f"https://{domain}" if domain else ""

                profile = FoundProfile(
                    platform=site_name,
                    platform_icon=meta.get("icon", site_name.lower()),
                    category=meta.get("category", PlatformCategory.OTHER),
                    username=email.split("@")[0],  # Best guess
                    profile_url=profile_url,
                    confidence=0.90,
                )

            yield {
                "platform": site_name,
                "found": exists,
                "profile": profile,
            }

    except ImportError:
        logger.warning("Holehe not installed. Falling back to basic email checks.")
        # Fallback: basic email-to-platform checks
        async for result in basic_email_search(email):
            yield result
    except Exception as e:
        logger.error(f"Holehe search failed: {e}")


async def basic_email_search(email: str) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Basic email lookup fallback when Holehe isn't available.

    Uses Gravatar and basic web search to find accounts.
    """
    import hashlib
    import aiohttp

    email_lower = email.strip().lower()
    email_hash = hashlib.md5(email_lower.encode()).hexdigest()

    # Check Gravatar (linked to WordPress, GitHub, etc.)
    try:
        async with aiohttp.ClientSession() as session:
            gravatar_url = f"https://www.gravatar.com/{email_hash}.json"
            async with session.get(gravatar_url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get("entry"):
                        entry = data["entry"][0]
                        display_name = entry.get("displayName", "")
                        profile_url = entry.get("profileUrl", "")

                        # Extract linked accounts from Gravatar
                        accounts = entry.get("accounts", [])
                        for account in accounts:
                            shortname = account.get("shortname", "")
                            url = account.get("url", "")
                            username = account.get("username", "")
                            if shortname and url:
                                meta = PLATFORM_METADATA.get(shortname.title(), {})
                                yield {
                                    "platform": shortname.title(),
                                    "found": True,
                                    "profile": FoundProfile(
                                        platform=shortname.title(),
                                        platform_icon=meta.get("icon", shortname),
                                        category=meta.get("category", PlatformCategory.OTHER),
                                        username=username or display_name,
                                        profile_url=url,
                                        confidence=0.85,
                                    ),
                                }

                        yield {
                            "platform": "Gravatar",
                            "found": True,
                            "profile": FoundProfile(
                                platform="Gravatar",
                                platform_icon="gravatar",
                                category=PlatformCategory.OTHER,
                                username=display_name or email_lower.split("@")[0],
                                profile_url=profile_url or f"https://gravatar.com/{email_hash}",
                                avatar_url=f"https://www.gravatar.com/avatar/{email_hash}?s=200",
                                confidence=0.95,
                            ),
                        }
                else:
                    yield {"platform": "Gravatar", "found": False, "profile": None}

    except Exception as e:
        logger.debug(f"Gravatar check failed: {e}")


async def search_email(email: str) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Combined email search — Holehe + custom checks.

    Main entry point for email-based searches.
    """
    logger.info(f"Starting email search for: {email[:3]}***")

    checked_platforms = set()

    # Run Holehe search
    async for result in holehe_email_search(email):
        platform = result.get("platform", "").lower()
        if platform not in checked_platforms:
            checked_platforms.add(platform)
            yield result

    # Run basic checks for any platforms Holehe missed
    async for result in basic_email_search(email):
        platform = result.get("platform", "").lower()
        if platform not in checked_platforms:
            checked_platforms.add(platform)
            yield result

    logger.info(f"Email search complete: checked {len(checked_platforms)} platforms")
