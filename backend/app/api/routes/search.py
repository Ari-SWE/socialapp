"""
search.py — Search API Routes.

All search endpoints: username, email, name, phone, image.
Each endpoint starts an async search task and returns a task_id
for WebSocket-based result streaming.
"""

import asyncio
import logging
import time
import uuid
from typing import Dict, Any, List, Optional

from fastapi import APIRouter, HTTPException, File, UploadFile, Form

from app.models.schemas import (
    UsernameSearchRequest,
    EmailSearchRequest,
    NameSearchRequest,
    PhoneSearchRequest,
    SearchTask,
    SearchResult,
    SearchType,
    SearchStatus,
    FoundProfile,
)
from app.services.username_search import search_username
from app.services.email_search import search_email
from app.services.name_search import search_name
from app.services.image_search import search_image

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/search", tags=["search"])

# ──────────────────────────────────────────────
# In-memory task storage
# (In production, use Redis)
# ──────────────────────────────────────────────
active_tasks: Dict[str, Dict[str, Any]] = {}

# Max upload size for images: 10MB
MAX_IMAGE_SIZE = 10 * 1024 * 1024


def _create_task(search_type: SearchType, query: str) -> str:
    """Create a new search task and return its ID."""
    task_id = str(uuid.uuid4())
    active_tasks[task_id] = {
        "task_id": task_id,
        "search_type": search_type,
        "query": query,
        "status": SearchStatus.PENDING,
        "profiles": [],
        "total_checked": 0,
        "total_found": 0,
        "start_time": time.time(),
        "error": None,
    }
    return task_id


# ──────────────────────────────────────────────
# Username Search
# ──────────────────────────────────────────────
@router.post("/username", response_model=SearchTask)
async def search_by_username(request: UsernameSearchRequest):
    """
    Search for a username across 400+ social media platforms.

    Starts an async background task and returns a task_id.
    Connect to WebSocket /ws/search/{task_id} for real-time results.
    """
    task_id = _create_task(SearchType.USERNAME, request.username)

    # Start search in background
    asyncio.create_task(_run_username_search(task_id, request.username, request.platforms))

    return SearchTask(
        task_id=task_id,
        search_type=SearchType.USERNAME,
        query=request.username,
        status=SearchStatus.PENDING,
    )


async def _run_username_search(task_id: str, username: str, platforms: Optional[List[str]]):
    """Background coroutine for username search."""
    task = active_tasks.get(task_id)
    if not task:
        return

    task["status"] = SearchStatus.SEARCHING

    try:
        async for result in search_username(username, platforms):
            task["total_checked"] += 1
            if result.get("found") and result.get("profile"):
                task["profiles"].append(result["profile"])
                task["total_found"] += 1

        task["status"] = SearchStatus.COMPLETED
    except Exception as e:
        logger.error(f"Username search failed: {e}")
        task["status"] = SearchStatus.FAILED
        task["error"] = str(e)
    finally:
        task["duration"] = time.time() - task["start_time"]


# ──────────────────────────────────────────────
# Email Search
# ──────────────────────────────────────────────
@router.post("/email", response_model=SearchTask)
async def search_by_email(request: EmailSearchRequest):
    """
    Search for accounts linked to an email address.

    Uses Holehe to check 120+ platforms.
    """
    task_id = _create_task(SearchType.EMAIL, request.email)
    asyncio.create_task(_run_email_search(task_id, request.email))

    return SearchTask(
        task_id=task_id,
        search_type=SearchType.EMAIL,
        query=request.email,
        status=SearchStatus.PENDING,
    )


async def _run_email_search(task_id: str, email: str):
    """Background coroutine for email search."""
    task = active_tasks.get(task_id)
    if not task:
        return

    task["status"] = SearchStatus.SEARCHING

    try:
        async for result in search_email(email):
            task["total_checked"] += 1
            if result.get("found") and result.get("profile"):
                task["profiles"].append(result["profile"])
                task["total_found"] += 1

        task["status"] = SearchStatus.COMPLETED
    except Exception as e:
        logger.error(f"Email search failed: {e}")
        task["status"] = SearchStatus.FAILED
        task["error"] = str(e)
    finally:
        task["duration"] = time.time() - task["start_time"]


# ──────────────────────────────────────────────
# Name Search
# ──────────────────────────────────────────────
@router.post("/name", response_model=SearchTask)
async def search_by_name(request: NameSearchRequest):
    """
    Search for a person by name across social media platforms.

    Uses DuckDuckGo and Google Custom Search (if configured).
    """
    task_id = _create_task(SearchType.NAME, request.name)
    asyncio.create_task(_run_name_search(task_id, request.name, request.location))

    return SearchTask(
        task_id=task_id,
        search_type=SearchType.NAME,
        query=request.name,
        status=SearchStatus.PENDING,
    )


async def _run_name_search(task_id: str, name: str, location: Optional[str]):
    """Background coroutine for name search."""
    task = active_tasks.get(task_id)
    if not task:
        return

    task["status"] = SearchStatus.SEARCHING

    try:
        async for result in search_name(name, location):
            task["total_checked"] += 1
            if result.get("found") and result.get("profile"):
                task["profiles"].append(result["profile"])
                task["total_found"] += 1

        task["status"] = SearchStatus.COMPLETED
    except Exception as e:
        logger.error(f"Name search failed: {e}")
        task["status"] = SearchStatus.FAILED
        task["error"] = str(e)
    finally:
        task["duration"] = time.time() - task["start_time"]


# ──────────────────────────────────────────────
# Image Search
# ──────────────────────────────────────────────
@router.post("/image", response_model=SearchTask)
async def search_by_image(image: UploadFile = File(...)):
    """
    Search for a person by photo using reverse image search.

    Accepts: image/jpeg, image/png, image/webp
    Max size: 10 MB
    """
    # Validate file type
    allowed_types = {"image/jpeg", "image/png", "image/webp", "image/jpg"}
    content_type = image.content_type or "application/octet-stream"
    if content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image type: {content_type}. Accepted: JPEG, PNG, WebP",
        )

    # Read image data
    image_data = await image.read()
    if len(image_data) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"Image too large. Maximum size: {MAX_IMAGE_SIZE // (1024*1024)} MB",
        )

    task_id = _create_task(SearchType.IMAGE, image.filename or "uploaded_image")
    asyncio.create_task(_run_image_search(task_id, image_data, image.filename or "search.jpg"))

    return SearchTask(
        task_id=task_id,
        search_type=SearchType.IMAGE,
        query=image.filename or "image_search",
        status=SearchStatus.PENDING,
    )


async def _run_image_search(task_id: str, image_data: bytes, filename: str):
    """Background coroutine for image search."""
    task = active_tasks.get(task_id)
    if not task:
        return

    task["status"] = SearchStatus.SEARCHING

    try:
        async for result in search_image(image_data, filename):
            task["total_checked"] += 1
            if result.get("found") and result.get("profile"):
                task["profiles"].append(result["profile"])
                task["total_found"] += 1

        task["status"] = SearchStatus.COMPLETED
    except Exception as e:
        logger.error(f"Image search failed: {e}")
        task["status"] = SearchStatus.FAILED
        task["error"] = str(e)
    finally:
        task["duration"] = time.time() - task["start_time"]


# ──────────────────────────────────────────────
# Task Status / Results
# ──────────────────────────────────────────────
@router.get("/{task_id}/status", response_model=SearchResult)
async def get_task_status(task_id: str):
    """
    Get the current status and results of a search task.

    Poll this endpoint or use WebSocket for real-time updates.
    """
    task = active_tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Convert FoundProfile objects to dicts if needed
    profiles = []
    for p in task["profiles"]:
        if isinstance(p, FoundProfile):
            profiles.append(p)
        elif isinstance(p, dict):
            profiles.append(FoundProfile(**p))

    return SearchResult(
        task_id=task_id,
        search_type=task["search_type"],
        query=task["query"],
        status=task["status"],
        total_found=task["total_found"],
        total_checked=task["total_checked"],
        profiles=profiles,
        search_duration_seconds=task.get("duration", time.time() - task["start_time"]),
        error=task.get("error"),
    )
