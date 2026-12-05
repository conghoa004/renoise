"""Shared application dependencies for MVC controllers."""

from app.audio_service import AudioService
from app.config import ensure_directories
from app.models.audio import JobRepository


ensure_directories()
job_repository = JobRepository()
audio_service = AudioService(repository=job_repository)
