"""
SocialRadar Backend — Main Application Entry Point.

FastAPI application that provides multi-modal social media
people search across 400+ platforms.
"""

import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routes import search, ws

# ──────────────────────────────────────────────
# Logging Configuration
# ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO if settings.DEBUG else logging.WARNING,
    format="%(asctime)s │ %(name)-22s │ %(levelname)-7s │ %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("social_radar")


# ──────────────────────────────────────────────
# FastAPI Application
# ──────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Multi-modal social media people search API. "
        "Find someone across Instagram, TikTok, Snapchat, Twitter, and 400+ other platforms "
        "by username, email, name, or photo."
    ),
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS — allow Flutter app to connect ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register Routers ──
app.include_router(search.router)
app.include_router(ws.router)


# ──────────────────────────────────────────────
# Health Check
# ──────────────────────────────────────────────
@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


# ──────────────────────────────────────────────
# Supported Platforms Info
# ──────────────────────────────────────────────
@app.get("/api/platforms")
async def get_platforms():
    """List all supported social media platforms."""
    from app.models.schemas import PLATFORM_METADATA

    platforms = []
    for name, meta in PLATFORM_METADATA.items():
        platforms.append({
            "name": name,
            "icon": meta.get("icon", ""),
            "category": meta.get("category", "other"),
            "color": meta.get("color", "#000000"),
        })

    return {
        "total": len(platforms),
        "platforms": platforms,
    }


# ──────────────────────────────────────────────
# Startup / Shutdown
# ──────────────────────────────────────────────
@app.on_event("startup")
async def startup_event():
    logger.info("═" * 55)
    logger.info(f"  {settings.APP_NAME} v{settings.APP_VERSION} — Starting Up")
    logger.info("═" * 55)
    logger.info("Endpoints:")
    logger.info("  GET  /api/health                — Health check")
    logger.info("  GET  /api/platforms              — Supported platforms")
    logger.info("  POST /api/v1/search/username     — Username search")
    logger.info("  POST /api/v1/search/email        — Email search")
    logger.info("  POST /api/v1/search/name         — Name search")
    logger.info("  POST /api/v1/search/image        — Image search")
    logger.info("  GET  /api/v1/search/{id}/status  — Task status")
    logger.info("  WS   /ws/search/{id}             — Live results stream")
    logger.info("═" * 55)


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("SocialRadar API shutting down...")
    # Cleanup temp directories
    for temp_dir in ["temp_images"]:
        path = os.path.join(os.path.dirname(__file__), "..", temp_dir)
        if os.path.exists(path):
            import shutil
            try:
                shutil.rmtree(path)
                logger.info(f"Cleaned up: {path}")
            except Exception as e:
                logger.warning(f"Cleanup failed for {path}: {e}")


# ──────────────────────────────────────────────
# Run directly
# ──────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
