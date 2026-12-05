"""HTML View Controller for RENOISE web pages."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.config import DEFAULT_MODEL, MAX_UPLOAD_SIZE_MB, VIEWS_DIR
from app.dependencies import audio_service, job_repository


router = APIRouter(tags=["Web Views"])
templates = Jinja2Templates(directory=str(VIEWS_DIR))


@router.get("/", response_class=HTMLResponse, name="studio_home")
async def studio_home(request: Request) -> HTMLResponse:
    """Render the main RENOISE Audio Denoising Studio view."""
    models = audio_service.get_available_models()
    recent_jobs = job_repository.list_all(limit=10)
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "active_page": "studio",
            "models": models,
            "default_model": DEFAULT_MODEL,
            "clearvoice_installed": audio_service.clearvoice_available,
            "ffmpeg_available": audio_service.ffmpeg_available,
            "max_upload_mb": MAX_UPLOAD_SIZE_MB,
            "recent_jobs": [j.model_dump(mode="json") for j in recent_jobs],
        },
    )


@router.get("/history", response_class=HTMLResponse, name="history_page")
async def history_page(request: Request) -> HTMLResponse:
    """Render the processing history management view."""
    jobs = job_repository.list_all(limit=50)
    return templates.TemplateResponse(
        request=request,
        name="history.html",
        context={
            "active_page": "history",
            "clearvoice_installed": audio_service.clearvoice_available,
            "ffmpeg_available": audio_service.ffmpeg_available,
            "jobs": [j.model_dump(mode="json") for j in jobs],
        },
    )
