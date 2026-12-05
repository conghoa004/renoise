"""FastAPI application factory for RENOISE (MVC Architecture)."""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import STATIC_DIR, ensure_directories
from app.controllers import api_router, web_router


def create_app() -> FastAPI:
    """Create and configure the FastAPI MVC application instance."""
    ensure_directories()
    STATIC_DIR.mkdir(parents=True, exist_ok=True)

    application = FastAPI(
        title="RENOISE Studio",
        description="Ứng dụng Web khử nhiễu giọng nói & tách tạp âm theo kiến trúc MVC",
        version="1.0.0",
    )

    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    application.include_router(web_router)
    application.include_router(api_router)
    return application


app = create_app()
