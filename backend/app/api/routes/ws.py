"""
ws.py — WebSocket Routes for Real-time Search Streaming.

Clients connect to /ws/search/{task_id} to receive live results
as platforms are checked during a search.
"""

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.routes.search import active_tasks
from app.models.schemas import SearchStatus, FoundProfile

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])

# Track active WebSocket connections per task
active_connections: dict[str, list[WebSocket]] = {}


@router.websocket("/ws/search/{task_id}")
async def websocket_search_stream(websocket: WebSocket, task_id: str):
    """
    WebSocket endpoint for real-time search result streaming.

    Clients connect after initiating a search and receive:
    - Progress updates: {"type": "progress", "platform": "...", "checked_count": N, "total_count": M}
    - Found results: {"type": "result", "platform": "...", "found": true, "profile": {...}}
    - Completion: {"type": "complete", "total_found": N, "total_checked": M}
    - Errors: {"type": "error", "message": "..."}
    """
    await websocket.accept()
    logger.info(f"WebSocket connected for task {task_id}")

    # Register connection
    if task_id not in active_connections:
        active_connections[task_id] = []
    active_connections[task_id].append(websocket)

    try:
        task = active_tasks.get(task_id)
        if not task:
            await websocket.send_json({
                "type": "error",
                "message": "Task not found",
            })
            return

        # Send any existing results first
        for profile in task.get("profiles", []):
            profile_dict = profile.model_dump() if isinstance(profile, FoundProfile) else profile
            await websocket.send_json({
                "type": "result",
                "platform": profile_dict.get("platform", "Unknown"),
                "found": True,
                "profile": profile_dict,
                "checked_count": task.get("total_checked", 0),
                "total_count": 0,
            })

        # Stream updates until search completes
        last_checked = task.get("total_checked", 0)
        last_found = task.get("total_found", 0)

        while task.get("status") in (SearchStatus.PENDING, SearchStatus.SEARCHING):
            await asyncio.sleep(0.5)  # Poll every 500ms

            # Re-fetch task state
            task = active_tasks.get(task_id)
            if not task:
                break

            current_checked = task.get("total_checked", 0)
            current_found = task.get("total_found", 0)

            # Send progress update
            if current_checked != last_checked:
                await websocket.send_json({
                    "type": "progress",
                    "checked_count": current_checked,
                    "total_count": 0,  # We don't know total ahead of time
                    "total_found": current_found,
                    "message": f"Checked {current_checked} platforms, found {current_found}...",
                })

            # Send new results
            if current_found > last_found:
                new_profiles = task["profiles"][last_found:]
                for profile in new_profiles:
                    profile_dict = profile.model_dump() if isinstance(profile, FoundProfile) else profile
                    await websocket.send_json({
                        "type": "result",
                        "platform": profile_dict.get("platform", "Unknown"),
                        "found": True,
                        "profile": profile_dict,
                        "checked_count": current_checked,
                        "total_count": 0,
                    })

            last_checked = current_checked
            last_found = current_found

        # Send completion message
        task = active_tasks.get(task_id, {})
        status = task.get("status", SearchStatus.COMPLETED)

        if status == SearchStatus.FAILED:
            await websocket.send_json({
                "type": "error",
                "message": task.get("error", "Search failed"),
            })
        else:
            await websocket.send_json({
                "type": "complete",
                "total_found": task.get("total_found", 0),
                "total_checked": task.get("total_checked", 0),
                "duration_seconds": task.get("duration", 0),
                "message": f"Search complete! Found {task.get('total_found', 0)} profiles.",
            })

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for task {task_id}")
    except Exception as e:
        logger.error(f"WebSocket error for task {task_id}: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e),
            })
        except Exception:
            pass
    finally:
        # Cleanup connection
        if task_id in active_connections:
            if websocket in active_connections[task_id]:
                active_connections[task_id].remove(websocket)
            if not active_connections[task_id]:
                del active_connections[task_id]
