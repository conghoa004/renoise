# RENOISE Studio — Speech & Vocal Noise Reduction

**English** | [Tiếng Việt](README_VI.md)

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-MVC-009688.svg)](https://fastapi.tiangolo.com/)
[![Model](https://img.shields.io/badge/Model-MossFormer2__SE__48K-brightgreen.svg)](https://github.com/modelscope/ClearerVoice-Studio)
[![Audio](https://img.shields.io/badge/Audio-48kHz%20Full--Band-orange.svg)](#)
[![License](https://img.shields.io/badge/License-Apache%202.0-lightgrey.svg)](#)

A full-stack **FastAPI MVC** web application and modular pipeline for high-fidelity speech enhancement and background noise suppression at **48 kHz**. Built with **Tailwind CSS**, **Font Awesome**, and **Google Fonts** (`Plus Jakarta Sans` & `JetBrains Mono`), supporting both **[ClearVoice](https://github.com/modelscope/ClearerVoice-Studio)** deep learning models (`MossFormer2_SE_48K`) and a built-in **Spectral Gate DSP** engine.

---

## Key Features

- **Modern MVC Web Studio**: Clean separation of Models, Services, Controllers, and Jinja2 Views styled with Tailwind CSS, Font Awesome 6, and Google Fonts.
- **Real-Time A/B Audio Comparator**: Dual synchronized waveform canvases (input vs. denoised output) with click-to-seek scrubbing and seamless mid-playback A/B switching.
- **Flexible Audio Input**: Drag-and-drop file upload (`.wav`, `.mp3`, `.flac`, `.ogg`, `.m4a`, `.webm` up to 100 MB) plus live **Browser Microphone Recording** (`MediaRecorder`).
- **Automatic Format Normalization**: Uses `imageio-ffmpeg` / `ffmpeg` to convert uploaded or recorded audio into standard PCM WAV before processing.
- **Dual Processing Engines**:
  - **ClearVoice AI**: `MossFormer2_SE_48K`, `FRCRN_SE_16K`, and `MossFormerGAN_SE_16K`.
  - **Spectral_DSP_48K (Built-in)**: Zero-GPU 75 Hz high-pass filter + adaptive STFT spectral gating in `SciPy`/`NumPy` (works immediately and serves as an automatic fallback when `clearvoice` is not installed).
- **Persistent Job History**: Stores job metadata, audio telemetry (`sample_rate`, `RMS dB`, `peak dB`, duration), and output WAV files with a dedicated `/history` management view.
- **Notebook Support**: Includes [remove_noise.ipynb](remove_noise.ipynb) for standalone JupyterLab or Google Colab workflows.

---

## Project Structure

```text
RENOISE/
├── main.py                              # FastAPI / Uvicorn entry point
├── requirements.txt                     # Python dependencies
├── remove_noise.ipynb                   # Standalone Jupyter notebook (Colab / Local)
├── README.md                            # English documentation
├── README_VI.md                         # Vietnamese documentation
├── app/
│   ├── __init__.py                      # FastAPI app factory & static/router wiring
│   ├── config.py                        # Paths, upload limits, allowed formats & defaults
│   ├── dependencies.py                  # Shared repository & audio_service instances
│   ├── audio_service.py                 # Audio conversion, metadata, waveforms & denoising
│   ├── models/
│   │   ├── __init__.py
│   │   └── audio.py                     # Pydantic schemas & JSON-backed JobRepository
│   ├── controllers/
│   │   ├── __init__.py
│   │   ├── web_controller.py            # HTML view routes (/ and /history)
│   │   └── api_controller.py            # REST API (/api/denoise, /api/jobs, /api/audio...)
│   ├── views/
│   │   ├── base.html                    # Base layout (Tailwind, Font Awesome, Google Fonts)
│   │   ├── index.html                   # Main Studio & A/B Comparator view
│   │   └── history.html                 # Processing history management view
│   └── static/
│       └── js/
│           └── studio.js                # Upload, mic capture, polling & waveform player
└── storage/                             # Auto-created runtime storage
    ├── uploads/                         # Original & normalized WAV inputs
    ├── outputs/                         # Cleaned WAV outputs (*_clean.wav)
    └── jobs.json                        # Persistent job history store
```

---

## Quick Start

### 1. Prerequisites

- Python 3.10+ (tested on Python 3.12)
- `ffmpeg` (bundled automatically via `imageio-ffmpeg` in `requirements.txt`)
- *(Optional)* CUDA-enabled GPU for faster ClearVoice neural inference

### 2. Installation

```bash
pip install -r requirements.txt
```

*(Optional)* Install `clearvoice` to enable deep learning models (`MossFormer2_SE_48K`, `FRCRN_SE_16K`, `MossFormerGAN_SE_16K`):

```bash
pip install clearvoice
```

> **Note**: Without `clearvoice`, the web app runs out of the box using the built-in **Spectral_DSP_48K** engine.

### 3. Run the Web Application

```bash
python main.py
```

Or run via Uvicorn directly:

```bash
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Open in your browser:
- **Studio**: `http://127.0.0.1:8000/`
- **History**: `http://127.0.0.1:8000/history`
- **Swagger API Docs**: `http://127.0.0.1:8000/docs`

---

## REST API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Check `clearvoice`, `ffmpeg` readiness, and available models. |
| `POST` | `/api/denoise` | Upload audio (`multipart/form-data`) and enqueue background denoising (`202 Accepted`). |
| `GET` | `/api/jobs` | List recent denoising jobs. |
| `GET` | `/api/jobs/{job_id}` | Get job status, audio metadata, and downsampled waveform peaks. |
| `GET` | `/api/audio/{kind}/{job_id}` | Stream `input` or `output` audio for A/B playback. |
| `GET` | `/api/download/{job_id}` | Download the cleaned WAV file (`<filename>_clean.wav`). |
| `DELETE` | `/api/jobs/{job_id}` | Delete a job record and its stored audio files. |

---

## Supported Models

| Model ID | Engine | Sample Rate | Description |
| :--- | :--- | :--- | :--- |
| `MossFormer2_SE_48K` | ClearVoice AI | 48 kHz | Studio-grade full-band speech enhancement model (requires `clearvoice`). |
| `FRCRN_SE_16K` | ClearVoice AI | 16 kHz | Lightweight, fast speech denoising model (requires `clearvoice`). |
| `MossFormerGAN_SE_16K` | ClearVoice AI | 16 kHz | GAN-based enhancement for harsh background noise (requires `clearvoice`). |
| `Spectral_DSP_48K` | Built-in DSP | 48 kHz | Pure SciPy/NumPy high-pass + STFT spectral gating, ready out of the box. |

---

## Jupyter Notebook (`remove_noise.ipynb`)

For batch or cloud GPU execution on **Google Colab** or **JupyterLab**, open [remove_noise.ipynb](remove_noise.ipynb) and run cells sequentially to install `clearvoice`, configure paths, load `MossFormer2_SE_48K`, denoise, export, and preview audio.

---

## References & License

- **ClearerVoice-Studio**: [ModelScope ClearerVoice Studio GitHub](https://github.com/modelscope/ClearerVoice-Studio)
- **MossFormer2 Paper**: *MossFormer2: Combining Recurrent and Self-Attention Mechanisms for Speech Enhancement and Separation.*
- **License**: Apache 2.0. Refer to the ClearVoice upstream repository for model weight licensing terms.
