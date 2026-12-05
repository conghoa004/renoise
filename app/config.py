"""Application configuration and directory paths for RENOISE."""

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BASE_DIR / "app"
VIEWS_DIR = APP_DIR / "views"
STATIC_DIR = APP_DIR / "static"

STORAGE_DIR = BASE_DIR / "storage"
UPLOAD_DIR = STORAGE_DIR / "uploads"
OUTPUT_DIR = STORAGE_DIR / "outputs"
JOBS_DB_PATH = STORAGE_DIR / "jobs.json"

ALLOWED_EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".webm"}
MAX_UPLOAD_SIZE_MB = 100
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024

DEFAULT_MODEL = "MossFormer2_SE_48K"
FALLBACK_MODEL = "Spectral_DSP_48K"


def ensure_directories() -> None:
    """Create required runtime storage directories if missing."""
    for directory in (STORAGE_DIR, UPLOAD_DIR, OUTPUT_DIR):
        directory.mkdir(parents=True, exist_ok=True)
