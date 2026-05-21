"""Main FastAPI application entry point."""

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import os

from app.config import settings
from app.database import init_db

# Route imports
from app.routes import (
    project_routes,
    analysis_routes,
    upload_routes,
    agent_stream_routes,
    comprehensive_analysis_routes,
    git_routes,
    version_routes,
    execution_routes,
    help_routes,
    bug2pr_routes,
)

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    logger.info("Starting AI Debugging Copilot backend...")
    init_db()
    logger.info("Database initialized")
    yield
    logger.info("Shutting down...")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Multi-Agent AI system for automated log and code analysis",
    lifespan=lifespan,
    redirect_slashes=False,  # Prevent 307 redirects on missing trailing slashes
)

# CORS middleware — must be added before any routes
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # Broad during dev; restrict in production
    allow_credentials=False,       # Must be False when allow_origins=["*"]
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Mount uploads as static files
if os.path.exists(settings.UPLOADS_DIR):
    app.mount("/uploads", StaticFiles(directory=settings.UPLOADS_DIR), name="uploads")

# Register routers
app.include_router(project_routes.router, prefix="/projects", tags=["Projects"])
app.include_router(analysis_routes.router, prefix="/analysis", tags=["Analysis"])
app.include_router(upload_routes.router, prefix="/upload", tags=["Upload"])
app.include_router(agent_stream_routes.router, prefix="/ws", tags=["WebSocket"])
app.include_router(
    comprehensive_analysis_routes.router,
    prefix="/comprehensive",
    tags=["Comprehensive Analysis"],
)
app.include_router(git_routes.router, prefix="/git", tags=["Git"])
app.include_router(version_routes.router, prefix="/versions", tags=["Versions"])
app.include_router(execution_routes.router, prefix="/execution", tags=["Execution"])
app.include_router(help_routes.router, prefix="/help", tags=["Help"])
app.include_router(bug2pr_routes.router, prefix="/bug2pr", tags=["Bug2PR"])


# Paths known to trip the Pydantic 2.13 + UploadFile ForwardRef issue.
# When OpenAPI generation fails, we skip these so /docs still loads.
_PROBLEMATIC_PATH_PREFIXES = ("/upload/zip", "/upload/logs")


def custom_openapi():
    """
    Override the default OpenAPI generation to gracefully handle
    Pydantic v2 + FastAPI's UploadFile ForwardRef issue.
    """
    if app.openapi_schema:
        return app.openapi_schema

    try:
        app.openapi_schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        return app.openapi_schema
    except Exception as e:
        logger.warning(f"OpenAPI generation failed on full route set ({e}); retrying without upload routes")

    # Retry without the known-bad upload routes
    safe_routes = [
        r for r in app.routes
        if not (hasattr(r, "path") and any(r.path.startswith(p) for p in _PROBLEMATIC_PATH_PREFIXES))
    ]
    try:
        app.openapi_schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=safe_routes,
        )
    except Exception as e2:
        logger.error(f"Fallback OpenAPI also failed: {e2}")
        app.openapi_schema = {
            "openapi": "3.1.0",
            "info": {
                "title": app.title,
                "version": app.version,
                "description": app.description or "",
            },
            "paths": {},
        }
    return app.openapi_schema


app.openapi = custom_openapi


@app.get("/", tags=["Health"])
async def root():
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "healthy", "version": settings.APP_VERSION}
