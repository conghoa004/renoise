"""Domain models, schemas, and job repository for the RENOISE MVC app."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from app.config import JOBS_DB_PATH


class JobStatus(str, Enum):
    """Lifecycle states of an audio denoising job."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class EngineType(str, Enum):
    """Backend processing engine used to denoise audio."""

    CLEARVOICE = "clearvoice"
    SPECTRAL_DSP = "spectral_dsp"


class ModelOption(BaseModel):
    """Metadata describing an available speech enhancement model."""

    id: str
    name: str
    engine: EngineType
    sample_rate_hz: int
    badge: str
    description: str
    available: bool = True
    recommended: bool = False


class AudioMetadata(BaseModel):
    """Technical properties extracted from an audio file."""

    sample_rate: int
    channels: int
    duration_sec: float
    file_size_bytes: int
    rms_db: float
    peak_db: float
    format_name: str = "WAV"


class DenoiseJob(BaseModel):
    """Complete record for an uploaded & processed audio denoising task."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    original_filename: str
    input_filename: str
    output_filename: Optional[str] = None
    requested_model: str
    model_used: Optional[str] = None
    engine_used: Optional[EngineType] = None
    strength: float = Field(default=0.75, ge=0.1, le=1.0)
    auto_fallback: bool = True
    status: JobStatus = JobStatus.PENDING
    status_message: str = "Đang chờ xử lý..."
    error_message: Optional[str] = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    processing_time_sec: Optional[float] = None
    input_meta: Optional[AudioMetadata] = None
    output_meta: Optional[AudioMetadata] = None
    waveform_before: List[float] = Field(default_factory=list)
    waveform_after: List[float] = Field(default_factory=list)


class SystemHealthResponse(BaseModel):
    """Capabilities and runtime readiness reported by /api/health."""

    status: str
    clearvoice_installed: bool
    ffmpeg_available: bool
    models: List[ModelOption]


class JobRepository:
    """Thread-safe JSON-backed persistence store for DenoiseJob records."""

    def __init__(self, db_path: Path = JOBS_DB_PATH) -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        self._jobs: Dict[str, DenoiseJob] = {}
        self._load()

    def _load(self) -> None:
        if not self._db_path.exists():
            return
        try:
            raw = json.loads(self._db_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                for item in raw:
                    job = DenoiseJob.model_validate(item)
                    # Recover stale in-flight jobs after an unexpected restart
                    if job.status in (JobStatus.PENDING, JobStatus.PROCESSING):
                        job.status = JobStatus.FAILED
                        job.status_message = "Tác vụ bị gián đoạn do máy chủ khởi động lại."
                        job.error_message = "Server restarted before job completed."
                    self._jobs[job.id] = job
        except (OSError, ValueError):
            self._jobs = {}

    def _save_unlocked(self) -> None:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        ordered = sorted(
            self._jobs.values(), key=lambda j: j.created_at, reverse=True
        )
        payload = [job.model_dump(mode="json") for job in ordered]
        tmp_path = self._db_path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        tmp_path.replace(self._db_path)

    def create(self, job: DenoiseJob) -> DenoiseJob:
        """Persist a newly created job."""
        with self._lock:
            self._jobs[job.id] = job
            self._save_unlocked()
            return job.model_copy(deep=True)

    def update(self, job_id: str, **changes: object) -> Optional[DenoiseJob]:
        """Update specific fields of an existing job atomically."""
        with self._lock:
            existing = self._jobs.get(job_id)
            if existing is None:
                return None
            updated = existing.model_copy(update=changes)
            self._jobs[job_id] = updated
            self._save_unlocked()
            return updated.model_copy(deep=True)

    def get(self, job_id: str) -> Optional[DenoiseJob]:
        """Retrieve a single job by ID."""
        with self._lock:
            job = self._jobs.get(job_id)
            return job.model_copy(deep=True) if job else None

    def list_all(self, limit: int = 50) -> List[DenoiseJob]:
        """Return jobs sorted from newest to oldest."""
        with self._lock:
            ordered = sorted(
                self._jobs.values(), key=lambda j: j.created_at, reverse=True
            )
            return [job.model_copy(deep=True) for job in ordered[:limit]]

    def delete(self, job_id: str) -> Optional[DenoiseJob]:
        """Remove a job from the repository and return the deleted record."""
        with self._lock:
            removed = self._jobs.pop(job_id, None)
            if removed is not None:
                self._save_unlocked()
            return removed
