"""Audio processing and speech enhancement service for RENOISE."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf
from scipy import signal

from app.config import FALLBACK_MODEL, OUTPUT_DIR, UPLOAD_DIR
from app.models.audio import (
    AudioMetadata,
    DenoiseJob,
    EngineType,
    JobRepository,
    JobStatus,
    ModelOption,
)


def _find_ffmpeg() -> Optional[str]:
    """Locate ffmpeg executable from PATH or imageio-ffmpeg."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def is_clearvoice_available() -> bool:
    """Return True when the clearvoice package can be imported."""
    return importlib.util.find_spec("clearvoice") is not None


class AudioService:
    """Handles audio conversion, metadata extraction, waveform peaks, and denoising."""

    def __init__(self, repository: JobRepository) -> None:
        self.repository = repository
        self._model_cache: Dict[str, Any] = {}
        self._model_lock = threading.Lock()
        self._ffmpeg_exe = _find_ffmpeg()

    @property
    def ffmpeg_available(self) -> bool:
        return self._ffmpeg_exe is not None

    @property
    def clearvoice_available(self) -> bool:
        return is_clearvoice_available()

    def get_available_models(self) -> List[ModelOption]:
        """Return catalog of supported denoising models and current availability."""
        cv_ready = self.clearvoice_available
        return [
            ModelOption(
                id="MossFormer2_SE_48K",
                name="MossFormer2 SE 48K",
                engine=EngineType.CLEARVOICE,
                sample_rate_hz=48000,
                badge="48 kHz Studio AI",
                description=(
                    "Mô hình Deep Learning chủ đạo (ClearVoice) cho giọng nói & podcast "
                    "độ trung thực cao toàn dải 48 kHz."
                ),
                available=cv_ready,
                recommended=cv_ready,
            ),
            ModelOption(
                id="FRCRN_SE_16K",
                name="FRCRN SE 16K",
                engine=EngineType.CLEARVOICE,
                sample_rate_hz=16000,
                badge="16 kHz Fast AI",
                description=(
                    "Mô hình ClearVoice nhẹ hơn, tối ưu tốc độ cho hội thoại & ghi âm 16 kHz."
                ),
                available=cv_ready,
                recommended=False,
            ),
            ModelOption(
                id="MossFormerGAN_SE_16K",
                name="MossFormerGAN SE 16K",
                engine=EngineType.CLEARVOICE,
                sample_rate_hz=16000,
                badge="16 kHz GAN",
                description=(
                    "Biến thể GAN tái tạo độ nét âm sắc khi khử nhiễu môi trường ồn mạnh."
                ),
                available=cv_ready,
                recommended=False,
            ),
            ModelOption(
                id=FALLBACK_MODEL,
                name="Spectral Gate DSP 48K",
                engine=EngineType.SPECTRAL_DSP,
                sample_rate_hz=48000,
                badge="Built-in DSP",
                description=(
                    "Bộ lọc phổ STFT + High-pass chạy trực tiếp bằng SciPy/NumPy, không cần GPU "
                    "hay tải checkpoint."
                ),
                available=True,
                recommended=not cv_ready,
            ),
        ]

    def _convert_to_wav(self, source_path: Path, target_wav_path: Path) -> Path:
        """Normalize uploaded audio into a standard PCM WAV file for reliable processing."""
        if source_path.suffix.lower() == ".wav":
            try:
                data, sr = sf.read(str(source_path), dtype="float32", always_2d=False)
                if len(data) > 0:
                    sf.write(str(target_wav_path), data, sr, subtype="PCM_16")
                    return target_wav_path
            except Exception:
                pass

        if not self._ffmpeg_exe:
            raise RuntimeError(
                f"Không thể đọc định dạng '{source_path.suffix}' vì chưa tìm thấy ffmpeg."
            )

        cmd = [
            self._ffmpeg_exe,
            "-y",
            "-i",
            str(source_path),
            "-vn",
            "-acodec",
            "pcm_s16le",
            str(target_wav_path),
        ]
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if result.returncode != 0 or not target_wav_path.exists():
            raise RuntimeError(
                f"Chuyển đổi âm thanh thất bại: {result.stderr.strip()[:300]}"
            )
        return target_wav_path

    @staticmethod
    def extract_metadata_and_peaks(
        audio_path: Path, num_bars: int = 120
    ) -> Tuple[AudioMetadata, List[float]]:
        """Extract technical metadata and downsampled RMS/peak envelope for UI canvas."""
        data, sr = sf.read(str(audio_path), dtype="float32", always_2d=True)
        total_samples, channels = data.shape
        duration_sec = round(total_samples / float(sr), 3) if sr > 0 else 0.0
        mono = np.mean(data, axis=1) if channels > 1 else data[:, 0]

        eps = 1e-9
        rms = float(np.sqrt(np.mean(np.square(mono)) + eps))
        peak = float(np.max(np.abs(mono)) + eps) if total_samples > 0 else eps
        rms_db = round(20.0 * np.log10(rms), 2)
        peak_db = round(20.0 * np.log10(peak), 2)

        peaks: List[float] = []
        if total_samples > 0:
            chunk_size = max(1, total_samples // num_bars)
            usable = mono[: chunk_size * num_bars]
            if len(usable) >= num_bars:
                reshaped = usable[: (len(usable) // num_bars) * num_bars].reshape(
                    num_bars, -1
                )
                bars = np.max(np.abs(reshaped), axis=1)
            else:
                bars = np.abs(mono)
            max_bar = float(np.max(bars))
            if max_bar > 0:
                bars = bars / max_bar
            peaks = [round(float(val), 4) for val in bars]

        meta = AudioMetadata(
            sample_rate=int(sr),
            channels=int(channels),
            duration_sec=duration_sec,
            file_size_bytes=audio_path.stat().st_size,
            rms_db=rms_db,
            peak_db=peak_db,
            format_name=audio_path.suffix.lstrip(".").upper() or "WAV",
        )
        return meta, peaks

    def _get_clearvoice_enhancer(self, model_name: str) -> Any:
        """Lazily load and cache a ClearVoice enhancer instance."""
        with self._model_lock:
            if model_name not in self._model_cache:
                from clearvoice import ClearVoice

                self._model_cache[model_name] = ClearVoice(
                    task="speech_enhancement",
                    model_names=[model_name],
                )
            return self._model_cache[model_name]

    def _run_clearvoice(
        self, input_wav: Path, output_wav: Path, model_name: str
    ) -> None:
        enhancer = self._get_clearvoice_enhancer(model_name)
        output_audio = enhancer(input_path=str(input_wav), online_write=False)
        enhancer.write(output_audio, output_path=str(output_wav))

    @staticmethod
    def _denoise_channel_dsp(
        channel: np.ndarray, sample_rate: int, strength: float
    ) -> np.ndarray:
        """Apply high-pass rumble removal + adaptive STFT spectral gating."""
        if len(channel) < 256:
            return channel

        # 1. Remove sub-75Hz wind/hum rumble via zero-phase Butterworth filter
        if sample_rate > 400:
            sos = signal.butter(4, 75.0, btype="highpass", fs=sample_rate, output="sos")
            filtered = signal.sosfiltfilt(sos, channel)
        else:
            filtered = channel.copy()

        # 2. STFT analysis
        nperseg = min(2048, max(256, int(0.032 * sample_rate)))
        noverlap = int(nperseg * 0.75)
        _, _, zxx = signal.stft(
            filtered,
            fs=sample_rate,
            window="hann",
            nperseg=nperseg,
            noverlap=noverlap,
        )
        mag = np.abs(zxx)
        phase = np.angle(zxx)

        # 3. Estimate stationary noise floor from lowest-energy 15% of frames per frequency bin
        frame_energy = np.mean(mag ** 2, axis=0)
        quiet_count = max(3, int(len(frame_energy) * 0.15))
        quiet_indices = np.argsort(frame_energy)[:quiet_count]
        noise_profile = np.median(mag[:, quiet_indices], axis=1, keepdims=True)
        noise_std = np.std(mag[:, quiet_indices], axis=1, keepdims=True)

        # 4. Compute smooth spectral gain mask scaled by user strength (0.1..1.0)
        threshold = noise_profile + (0.8 + 1.8 * strength) * noise_std
        floor_gain = max(0.03, 0.35 * (1.0 - 0.85 * strength))

        # Wiener-style smooth ratio
        ratio = np.maximum(mag - threshold * 0.85, 0.0) / (mag + 1e-8)
        raw_mask = np.clip(ratio + floor_gain * (1.0 - ratio), floor_gain, 1.0)

        # Temporal & frequency smoothing to prevent musical noise artifacts
        smooth_mask = signal.convolve2d(
            raw_mask,
            np.ones((3, 5), dtype=np.float32) / 15.0,
            mode="same",
            boundary="symm",
        )

        cleaned_stft = (mag * smooth_mask) * np.exp(1j * phase)
        _, reconstructed = signal.istft(
            cleaned_stft,
            fs=sample_rate,
            window="hann",
            nperseg=nperseg,
            noverlap=noverlap,
        )

        # Match original signal length
        if len(reconstructed) > len(channel):
            reconstructed = reconstructed[: len(channel)]
        elif len(reconstructed) < len(channel):
            reconstructed = np.pad(
                reconstructed, (0, len(channel) - len(reconstructed))
            )
        return reconstructed.astype(np.float32)

    def _run_spectral_dsp(
        self, input_wav: Path, output_wav: Path, strength: float
    ) -> None:
        data, sr = sf.read(str(input_wav), dtype="float32", always_2d=True)
        cleaned_channels = [
            self._denoise_channel_dsp(data[:, ch], sr, strength)
            for ch in range(data.shape[1])
        ]
        cleaned = np.stack(cleaned_channels, axis=1)

        # Gentle peak normalization (-1 dBFS ceiling) without clipping
        peak = float(np.max(np.abs(cleaned)))
        if peak > 0.89:
            cleaned = cleaned * (0.89 / peak)

        sf.write(str(output_wav), cleaned, sr, subtype="PCM_16")

    def process_job(self, job_id: str) -> None:
        """Execute a denoising job end-to-end and persist status updates."""
        job = self.repository.get(job_id)
        if job is None:
            return

        start_time = time.perf_counter()
        raw_upload_path = UPLOAD_DIR / job.input_filename
        normalized_wav_path = UPLOAD_DIR / f"{job.id}_normalized.wav"
        output_filename = f"{job.id}_clean.wav"
        output_wav_path = OUTPUT_DIR / output_filename

        try:
            self.repository.update(
                job_id,
                status=JobStatus.PROCESSING,
                status_message="Đang chuẩn hóa định dạng & phân tích phổ âm thanh...",
            )

            working_input = self._convert_to_wav(raw_upload_path, normalized_wav_path)
            if working_input != raw_upload_path:
                # Point input playback to normalized WAV for universal browser playback
                self.repository.update(job_id, input_filename=working_input.name)

            input_meta, waveform_before = self.extract_metadata_and_peaks(working_input)
            self.repository.update(
                job_id,
                input_meta=input_meta,
                waveform_before=waveform_before,
            )

            chosen_model = job.requested_model
            use_clearvoice = chosen_model != FALLBACK_MODEL

            if use_clearvoice and not self.clearvoice_available:
                if job.auto_fallback:
                    chosen_model = FALLBACK_MODEL
                    self.repository.update(
                        job_id,
                        status_message=(
                            "ClearVoice chưa cài đặt — tự động chuyển sang Spectral Gate DSP 48K..."
                        ),
                    )
                else:
                    raise RuntimeError(
                        "Thư viện 'clearvoice' chưa được cài đặt trong môi trường Python. "
                        "Hãy chạy 'pip install clearvoice' hoặc bật tự động chuyển sang Spectral DSP."
                    )

            if chosen_model == FALLBACK_MODEL:
                self.repository.update(
                    job_id,
                    status_message="Đang khử tạp âm bằng Spectral Gate DSP 48K...",
                )
                self._run_spectral_dsp(working_input, output_wav_path, job.strength)
                engine_used = EngineType.SPECTRAL_DSP
            else:
                self.repository.update(
                    job_id,
                    status_message=f"Đang khử tạp âm với mô hình AI {chosen_model}...",
                )
                self._run_clearvoice(working_input, output_wav_path, chosen_model)
                engine_used = EngineType.CLEARVOICE

            output_meta, waveform_after = self.extract_metadata_and_peaks(output_wav_path)
            elapsed = round(time.perf_counter() - start_time, 2)

            self.repository.update(
                job_id,
                status=JobStatus.COMPLETED,
                status_message="Hoàn tất khử nhiễu!",
                output_filename=output_filename,
                model_used=chosen_model,
                engine_used=engine_used,
                processing_time_sec=elapsed,
                output_meta=output_meta,
                waveform_after=waveform_after,
                error_message=None,
            )
        except Exception as exc:
            elapsed = round(time.perf_counter() - start_time, 2)
            self.repository.update(
                job_id,
                status=JobStatus.FAILED,
                status_message="Xử lý thất bại.",
                error_message=str(exc),
                processing_time_sec=elapsed,
            )

    def cleanup_job_files(self, job: DenoiseJob) -> None:
        """Delete stored input and output audio files belonging to a job."""
        candidates = [
            UPLOAD_DIR / job.input_filename,
            UPLOAD_DIR / f"{job.id}_normalized.wav",
        ]
        # Also remove any original raw upload matching job.id prefix
        for p in UPLOAD_DIR.glob(f"{job.id}_*"):
            candidates.append(p)
        if job.output_filename:
            candidates.append(OUTPUT_DIR / job.output_filename)

        for path in candidates:
            try:
                if path.exists() and path.is_file():
                    path.unlink()
            except OSError:
                pass
