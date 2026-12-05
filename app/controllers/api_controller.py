"""REST API Controller for audio upload, denoising jobs, streaming, and downloads."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import List

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.config import (
    ALLOWED_EXTENSIONS,
    DEFAULT_MODEL,
    MAX_UPLOAD_SIZE_BYTES,
    MAX_UPLOAD_SIZE_MB,
    OUTPUT_DIR,
    UPLOAD_DIR,
)
from app.dependencies import audio_service, job_repository
from app.models.audio import DenoiseJob, JobStatus, SystemHealthResponse


router = APIRouter(prefix="/api", tags=["Audio API"])


def _safe_filename(raw_name: str) -> str:
    """Sanitize uploaded filename while keeping extension."""
    base = Path(raw_name or "audio.wav").name
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", base).strip("._")
    return cleaned or "recording.wav"


@router.get("/health", response_model=SystemHealthResponse)
async def get_health() -> SystemHealthResponse:
    """Return runtime status of ClearVoice, FFmpeg, and available models."""
    return SystemHealthResponse(
        status="ok",
        clearvoice_installed=audio_service.clearvoice_available,
        ffmpeg_available=audio_service.ffmpeg_available,
        models=audio_service.get_available_models(),
    )


@router.get("/jobs", response_model=List[DenoiseJob])
async def list_jobs(limit: int = 30) -> List[DenoiseJob]:
    """Return recent denoising jobs."""
    safe_limit = max(1, min(limit, 100))
    return job_repository.list_all(limit=safe_limit)


@router.get("/jobs/{job_id}", response_model=DenoiseJob)
async def get_job(job_id: str) -> DenoiseJob:
    """Retrieve job status, audio metadata, and waveform peaks."""
    job = job_repository.get(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tác vụ xử lý âm thanh.",
        )
    return job


@router.post(
    "/denoise",
    response_model=DenoiseJob,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_denoise_job(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    model_name: str = Form(DEFAULT_MODEL),
    strength: float = Form(0.75),
    auto_fallback: bool = Form(True),
) -> DenoiseJob:
    """Accept an uploaded audio file and schedule background denoising."""
    original_name = _safe_filename(file.filename or "recording.wav")
    ext = Path(original_name).suffix.lower() or ".wav"
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Định dạng '{ext}' chưa được hỗ trợ. "
                f"Hỗ trợ: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            ),
        )

    valid_model_ids = {m.id for m in audio_service.get_available_models()}
    if model_name not in valid_model_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Mô hình '{model_name}' không hợp lệ.",
        )

    clamped_strength = max(0.1, min(1.0, float(strength)))
    job_id = uuid.uuid4().hex[:12]
    stored_input_name = f"{job_id}_raw{ext}"
    dest_path = UPLOAD_DIR / stored_input_name

    total_written = 0
    try:
        with dest_path.open("wb") as buffer:
            while chunk := await file.read(1024 * 1024):
                total_written += len(chunk)
                if total_written > MAX_UPLOAD_SIZE_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Kích thước file vượt quá giới hạn {MAX_UPLOAD_SIZE_MB} MB.",
                    )
                buffer.write(chunk)
    except HTTPException:
        if dest_path.exists():
            dest_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    if total_written == 0:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File âm thanh tải lên bị rỗng.",
        )

    job = DenoiseJob(
        id=job_id,
        original_filename=original_name,
        input_filename=stored_input_name,
        requested_model=model_name,
        strength=clamped_strength,
        auto_fallback=auto_fallback,
        status=JobStatus.PENDING,
        status_message="Đã nhận file, chuẩn bị xử lý...",
    )
    created = job_repository.create(job)
    background_tasks.add_task(audio_service.process_job, created.id)
    return created


@router.get("/audio/{kind}/{job_id}")
async def stream_audio(kind: str, job_id: str) -> FileResponse:
    """Stream either 'input' (noisy) or 'output' (clean) audio for A/B playback."""
    job = job_repository.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ.")

    if kind == "input":
        file_path = UPLOAD_DIR / job.input_filename
    elif kind == "output":
        if not job.output_filename or job.status != JobStatus.COMPLETED:
            raise HTTPException(status_code=404, detail="File đầu ra chưa sẵn sàng.")
        file_path = OUTPUT_DIR / job.output_filename
    else:
        raise HTTPException(status_code=400, detail="Tham số kind phải là 'input' hoặc 'output'.")

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy file âm thanh trên đĩa.")

    media_type = "audio/wav" if file_path.suffix.lower() == ".wav" else "application/octet-stream"
    return FileResponse(path=str(file_path), media_type=media_type)


@router.get("/download/{job_id}")
async def download_clean_audio(job_id: str) -> FileResponse:
    """Download the denoised WAV audio with a friendly filename."""
    job = job_repository.get(job_id)
    if job is None or not job.output_filename or job.status != JobStatus.COMPLETED:
        raise HTTPException(status_code=404, detail="File khử nhiễu chưa sẵn sàng để tải.")

    file_path = OUTPUT_DIR / job.output_filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File đầu ra không tồn tại.")

    stem = Path(job.original_filename).stem
    download_name = f"{stem}_clean.wav"
    return FileResponse(
        path=str(file_path),
        media_type="audio/wav",
        filename=download_name,
    )


@router.delete("/jobs/{job_id}")
async def delete_job(job_id: str) -> dict:
    """Delete a job record and its associated audio files."""
    removed = job_repository.delete(job_id)
    if removed is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ để xóa.")
    audio_service.cleanup_job_files(removed)
    return {"deleted": True, "id": job_id}
