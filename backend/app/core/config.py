"""
SocialRadar Backend — Core Configuration.

Centralizes all settings, API keys, and tunable parameters.
Uses pydantic-settings for env var loading.
"""

from pydantic_settings import BaseSettings
from typing import List, Optional
import os


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # ── Server ──
    APP_NAME: str = "SocialRadar API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # ── CORS ──
    CORS_ORIGINS: List[str] = ["*"]

    # ── Rate Limiting ──
    RATE_LIMIT_SEARCHES_PER_HOUR: int = 30
    RATE_LIMIT_SEARCHES_PER_MINUTE: int = 5

    # ── Search Timeouts (seconds) ──
    USERNAME_SEARCH_TIMEOUT: int = 120
    EMAIL_SEARCH_TIMEOUT: int = 60
    NAME_SEARCH_TIMEOUT: int = 45
    IMAGE_SEARCH_TIMEOUT: int = 90

    # ── Maigret Settings ──
    MAIGRET_TIMEOUT_PER_SITE: int = 10
    MAIGRET_MAX_CONNECTIONS: int = 50

    # ── External API Keys (optional, for enhanced search) ──
    GOOGLE_CSE_API_KEY: Optional[str] = None
    GOOGLE_CSE_CX: Optional[str] = None
    SERPAPI_KEY: Optional[str] = None

    # ── Supported Platforms ──
    # These are the priority platforms we'll always check
    PRIORITY_PLATFORMS: List[str] = [
        "Instagram",
        "TikTok",
        "Twitter",
        "Snapchat",
        "Facebook",
        "LinkedIn",
        "YouTube",
        "Reddit",
        "Pinterest",
        "Telegram",
        "Discord",
        "Twitch",
        "GitHub",
        "Spotify",
        "SoundCloud",
        "VK",
        "Tumblr",
        "Medium",
        "Quora",
        "Steam",
    ]

    # ── Platform URL Templates ──
    # Used for quick custom checks when Maigret is slow
    PLATFORM_URL_TEMPLATES: dict = {
        "Instagram": "https://www.instagram.com/{username}/",
        "TikTok": "https://www.tiktok.com/@{username}",
        "Twitter": "https://twitter.com/{username}",
        "GitHub": "https://github.com/{username}",
        "Reddit": "https://www.reddit.com/user/{username}",
        "Pinterest": "https://www.pinterest.com/{username}/",
        "Telegram": "https://t.me/{username}",
        "YouTube": "https://www.youtube.com/@{username}",
        "Twitch": "https://www.twitch.tv/{username}",
        "Steam": "https://steamcommunity.com/id/{username}",
        "Spotify": "https://open.spotify.com/user/{username}",
        "SoundCloud": "https://soundcloud.com/{username}",
        "Medium": "https://medium.com/@{username}",
        "VK": "https://vk.com/{username}",
        "Tumblr": "https://{username}.tumblr.com",
        "LinkedIn": "https://www.linkedin.com/in/{username}",
        "Facebook": "https://www.facebook.com/{username}",
        "Snapchat": "https://www.snapchat.com/add/{username}",
        "Discord": None,  # No public profile URL
        "Quora": "https://www.quora.com/profile/{username}",
    }

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# Global settings instance
settings = Settings()
