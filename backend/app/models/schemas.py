"""
SocialRadar Backend — Pydantic Models.

Defines request/response schemas for the search API.
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum
from datetime import datetime


# ──────────────────────────────────────────────
# Enums
# ──────────────────────────────────────────────
class SearchType(str, Enum):
    USERNAME = "username"
    EMAIL = "email"
    NAME = "name"
    PHONE = "phone"
    IMAGE = "image"


class SearchStatus(str, Enum):
    PENDING = "pending"
    SEARCHING = "searching"
    COMPLETED = "completed"
    FAILED = "failed"


class PlatformCategory(str, Enum):
    SOCIAL = "social"
    DATING = "dating"
    MESSAGING = "messaging"
    PROFESSIONAL = "professional"
    CREATIVE = "creative"
    GAMING = "gaming"
    OTHER = "other"


# ──────────────────────────────────────────────
# Request Models
# ──────────────────────────────────────────────
class UsernameSearchRequest(BaseModel):
    """Search for a username across platforms."""
    username: str = Field(..., min_length=1, max_length=100, description="Username to search for")
    platforms: Optional[List[str]] = Field(None, description="Filter to specific platforms (optional)")


class EmailSearchRequest(BaseModel):
    """Search for accounts linked to an email."""
    email: str = Field(..., description="Email address to search for")


class NameSearchRequest(BaseModel):
    """Search for a person by name."""
    name: str = Field(..., min_length=2, max_length=200, description="Full name or partial name")
    location: Optional[str] = Field(None, description="City, state, or country for narrowing results")


class PhoneSearchRequest(BaseModel):
    """Search for accounts linked to a phone number."""
    phone: str = Field(..., description="Phone number with country code")


# ──────────────────────────────────────────────
# Response Models
# ──────────────────────────────────────────────
class FoundProfile(BaseModel):
    """A single found social media profile."""
    platform: str = Field(..., description="Platform name (e.g., Instagram)")
    platform_icon: str = Field("", description="URL or icon identifier for the platform")
    category: PlatformCategory = Field(PlatformCategory.SOCIAL, description="Platform category")
    username: str = Field("", description="Username found on this platform")
    profile_url: str = Field(..., description="Direct URL to the profile")
    avatar_url: Optional[str] = Field(None, description="Profile picture URL if available")
    bio: Optional[str] = Field(None, description="Profile bio if available")
    followers: Optional[int] = Field(None, description="Follower count if available")
    is_verified: bool = Field(False, description="Whether the account is verified")
    confidence: float = Field(1.0, ge=0.0, le=1.0, description="Confidence score of the match")


class SearchTask(BaseModel):
    """Search task response with tracking ID."""
    task_id: str = Field(..., description="Unique task identifier for tracking")
    search_type: SearchType
    query: str = Field(..., description="The search query")
    status: SearchStatus = Field(SearchStatus.PENDING)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class SearchResult(BaseModel):
    """Complete search results."""
    task_id: str
    search_type: SearchType
    query: str
    status: SearchStatus
    total_found: int = 0
    total_checked: int = 0
    profiles: List[FoundProfile] = []
    search_duration_seconds: float = 0.0
    error: Optional[str] = None


class WebSocketMessage(BaseModel):
    """Message format for WebSocket streaming."""
    type: str = Field(..., description="Message type: 'progress', 'result', 'complete', 'error'")
    platform: Optional[str] = None
    found: Optional[bool] = None
    profile: Optional[FoundProfile] = None
    checked_count: int = 0
    total_count: int = 0
    message: Optional[str] = None


# ──────────────────────────────────────────────
# Platform Metadata
# ──────────────────────────────────────────────
PLATFORM_METADATA = {
    "Instagram": {"icon": "instagram", "category": PlatformCategory.SOCIAL, "color": "#E4405F"},
    "TikTok": {"icon": "tiktok", "category": PlatformCategory.SOCIAL, "color": "#000000"},
    "Twitter": {"icon": "twitter", "category": PlatformCategory.SOCIAL, "color": "#1DA1F2"},
    "X": {"icon": "twitter", "category": PlatformCategory.SOCIAL, "color": "#000000"},
    "Snapchat": {"icon": "snapchat", "category": PlatformCategory.SOCIAL, "color": "#FFFC00"},
    "Facebook": {"icon": "facebook", "category": PlatformCategory.SOCIAL, "color": "#1877F2"},
    "LinkedIn": {"icon": "linkedin", "category": PlatformCategory.PROFESSIONAL, "color": "#0A66C2"},
    "YouTube": {"icon": "youtube", "category": PlatformCategory.CREATIVE, "color": "#FF0000"},
    "Reddit": {"icon": "reddit", "category": PlatformCategory.SOCIAL, "color": "#FF4500"},
    "Pinterest": {"icon": "pinterest", "category": PlatformCategory.CREATIVE, "color": "#BD081C"},
    "Telegram": {"icon": "telegram", "category": PlatformCategory.MESSAGING, "color": "#26A5E4"},
    "Discord": {"icon": "discord", "category": PlatformCategory.MESSAGING, "color": "#5865F2"},
    "Twitch": {"icon": "twitch", "category": PlatformCategory.GAMING, "color": "#9146FF"},
    "GitHub": {"icon": "github", "category": PlatformCategory.PROFESSIONAL, "color": "#181717"},
    "Spotify": {"icon": "spotify", "category": PlatformCategory.CREATIVE, "color": "#1DB954"},
    "SoundCloud": {"icon": "soundcloud", "category": PlatformCategory.CREATIVE, "color": "#FF3300"},
    "Medium": {"icon": "medium", "category": PlatformCategory.CREATIVE, "color": "#000000"},
    "VK": {"icon": "vk", "category": PlatformCategory.SOCIAL, "color": "#0077FF"},
    "Tumblr": {"icon": "tumblr", "category": PlatformCategory.SOCIAL, "color": "#36465D"},
    "Steam": {"icon": "steam", "category": PlatformCategory.GAMING, "color": "#000000"},
    "Quora": {"icon": "quora", "category": PlatformCategory.SOCIAL, "color": "#B92B27"},
    "Tinder": {"icon": "tinder", "category": PlatformCategory.DATING, "color": "#FE3C72"},
    "Bumble": {"icon": "bumble", "category": PlatformCategory.DATING, "color": "#FFC629"},
    "OkCupid": {"icon": "okcupid", "category": PlatformCategory.DATING, "color": "#0500FF"},
}
