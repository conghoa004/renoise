# RENOISE Studio — Khử Nhiễu Giọng Nói & Tách Tạp Âm

[English](README.md) | **Tiếng Việt**

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-MVC-009688.svg)](https://fastapi.tiangolo.com/)
[![Model](https://img.shields.io/badge/M%C3%B4%20h%C3%ACnh-MossFormer2__SE__48K-brightgreen.svg)](https://github.com/modelscope/ClearerVoice-Studio)
[![Audio](https://img.shields.io/badge/%C3%82m%20thanh-48kHz%20Full--Band-orange.svg)](#)
[![License](https://img.shields.io/badge/Gi%E1%BA%A5y%20ph%C3%A9p-Apache%202.0-lightgrey.svg)](#)

Ứng dụng web và quy trình xử lý khử nhiễu giọng nói, lọc tạp âm nền độ trung thực cao ở tần số lấy mẫu **48 kHz**. Dự án kết hợp **FastAPI** theo kiến trúc **MVC**, giao diện **Tailwind CSS + Font Awesome + Google Fonts**, cùng hai chế độ xử lý: mô hình học sâu **[ClearVoice](https://github.com/modelscope/ClearerVoice-Studio)** (`MossFormer2_SE_48K`) và bộ lọc phổ **Spectral Gate DSP** tích hợp sẵn.

---

## Tính Năng Nổi Bật

- **Giao diện Studio hiện đại (MVC)**: Xây dựng trên FastAPI + Jinja2 Templates, Tailwind CSS, Font Awesome 6 và Google Fonts (`Plus Jakarta Sans` & `JetBrains Mono`).
- **So sánh A/B theo thời gian thực**: Hiển thị song song 2 biểu đồ sóng âm (trước & sau khử nhiễu), cho phép tua trực tiếp trên sóng âm và chuyển đổi nghe A/B ngay trong lúc phát mà không bị gián đoạn vị trí phát.
- **Đa dạng nguồn âm thanh đầu vào**: Hỗ trợ kéo-thả file (`.wav`, `.mp3`, `.flac`, `.ogg`, `.m4a`, `.webm` tối đa 100 MB) và **thu âm trực tiếp từ Micro** trên trình duyệt.
- **Chuyển đổi định dạng tự động**: Tích hợp `imageio-ffmpeg` / `ffmpeg` tự động chuẩn hóa mọi định dạng đầu vào về PCM WAV trước khi xử lý.
- **Hai cơ chế khử nhiễu linh hoạt**:
  - **AI Deep Learning (ClearVoice)**: Hỗ trợ `MossFormer2_SE_48K`, `FRCRN_SE_16K`, `MossFormerGAN_SE_16K`.
  - **Spectral Gate DSP 48K (Built-in)**: Bộ lọc High-pass 75 Hz + STFT Spectral Gating chạy thuần bằng `SciPy`/`NumPy`, hoạt động ngay lập tức không cần GPU hay tải checkpoint (và tự động làm fallback nếu chưa cài `clearvoice`).
- **Quản lý lịch sử xử lý**: Lưu trạng thái tác vụ, thông số kỹ thuật (`sample_rate`, `RMS dB`, `peak dB`, thời lượng) tại `storage/jobs.json`, hỗ trợ nghe nhanh, tải file `_clean.wav` và xóa bản ghi tại trang `/history`.
- **Hỗ trợ Jupyter Notebook**: Giữ nguyên [remove_noise.ipynb](remove_noise.ipynb) để chạy trực tiếp trên VS Code, JupyterLab hoặc Google Colab.

---

## Cấu Trúc Thư Mục

```text
RENOISE/
├── main.py                              # Điểm khởi chạy máy chủ FastAPI / Uvicorn
├── requirements.txt                     # Danh sách thư viện Python cần thiết
├── remove_noise.ipynb                   # Notebook chạy khử nhiễu độc lập (Colab / Local)
├── README.md                            # Tài liệu hướng dẫn (Tiếng Anh)
├── README_VI.md                         # Tài liệu hướng dẫn (Tiếng Việt)
├── app/
│   ├── __init__.py                      # FastAPI app factory & mount static/routers
│   ├── config.py                        # Cấu hình đường dẫn, định dạng, model mặc định
│   ├── dependencies.py                  # Khởi tạo singleton repository & audio_service
│   ├── audio_service.py                 # Service xử lý âm thanh (FFmpeg, ClearVoice, DSP)
│   ├── models/
│   │   ├── __init__.py
│   │   └── audio.py                     # Schema Pydantic & JobRepository (JSON store)
│   ├── controllers/
│   │   ├── __init__.py
│   │   ├── web_controller.py            # Route trả về HTML Views (/ và /history)
│   │   └── api_controller.py            # REST API (/api/denoise, /api/jobs, /api/audio...)
│   ├── views/
│   │   ├── base.html                    # Layout chung (Tailwind, Font Awesome, Google Fonts)
│   │   ├── index.html                   # Trang Studio chính & bộ so sánh A/B
│   │   └── history.html                 # Trang quản lý lịch sử xử lý
│   └── static/
│       └── js/
│           └── studio.js                # Logic upload, ghi âm micro, polling & vẽ sóng âm
└── storage/                             # Thư mục runtime tự tạo khi chạy app
    ├── uploads/                         # File âm thanh gốc & file WAV đã chuẩn hóa
    ├── outputs/                         # File âm thanh đã khử nhiễu (*_clean.wav)
    └── jobs.json                        # Cơ sở dữ liệu lịch sử tác vụ
```

---

## Cài Đặt & Chạy Ứng Dụng Web

### 1. Yêu cầu hệ thống

- Python 3.10+ (tương thích tốt với Python 3.12)
- `ffmpeg` (đã có sẵn thông qua gói `imageio-ffmpeg` trong `requirements.txt`)
- *(Tùy chọn)* GPU NVIDIA hỗ trợ CUDA nếu sử dụng thêm gói AI `clearvoice`

### 2. Cài đặt thư viện

```bash
pip install -r requirements.txt
```

*(Tùy chọn)* Nếu muốn bật thêm các mô hình Deep Learning của ClearVoice (`MossFormer2_SE_48K`, `FRCRN_SE_16K`, `MossFormerGAN_SE_16K`):

```bash
pip install clearvoice
```

> **Lưu ý**: Nếu chưa cài `clearvoice`, ứng dụng vẫn chạy đầy đủ mọi tính năng thông qua bộ lọc **Spectral_DSP_48K** tích hợp sẵn.

### 3. Khởi chạy Web App

Chạy trực tiếp bằng Python:

```bash
python main.py
```

Hoặc chạy bằng `uvicorn`:

```bash
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Sau khi máy chủ khởi động, truy cập trình duyệt tại:
- **Studio khử nhiễu**: `http://127.0.0.1:8000/`
- **Lịch sử xử lý**: `http://127.0.0.1:8000/history`
- **Tài liệu API tự động (Swagger)**: `http://127.0.0.1:8000/docs`

---

## Danh Sách REST API

| Phương thức | Endpoint | Mô tả |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Kiểm tra trạng thái `clearvoice`, `ffmpeg` và danh sách mô hình. |
| `POST` | `/api/denoise` | Tải lên file âm thanh (`multipart/form-data`) và chạy khử nhiễu nền (`202 Accepted`). |
| `GET` | `/api/jobs` | Lấy danh sách tác vụ gần đây. |
| `GET` | `/api/jobs/{job_id}` | Xem trạng thái xử lý, thông số audio và mảng đỉnh sóng âm (`waveform_before`/`after`). |
| `GET` | `/api/audio/{kind}/{job_id}` | Stream file âm thanh `input` hoặc `output` phục vụ phát A/B. |
| `GET` | `/api/download/{job_id}` | Tải xuống file WAV đã làm sạch (`<tên_file>_clean.wav`). |
| `DELETE` | `/api/jobs/{job_id}` | Xóa tác vụ và dọn dẹp file âm thanh trên đĩa. |

---

## Các Mô Hình Hỗ Trợ

| ID Mô hình | Engine | Tần số | Mô tả |
| :--- | :--- | :--- | :--- |
| `MossFormer2_SE_48K` | ClearVoice AI | 48 kHz | Mô hình học sâu chất lượng phòng thu cho giọng nói & podcast (cần `clearvoice`). |
| `FRCRN_SE_16K` | ClearVoice AI | 16 kHz | Mô hình AI nhẹ, tốc độ nhanh cho hội thoại (cần `clearvoice`). |
| `MossFormerGAN_SE_16K` | ClearVoice AI | 16 kHz | Biến thể GAN tái tạo độ nét âm sắc trong môi trường ồn mạnh (cần `clearvoice`). |
| `Spectral_DSP_48K` | Built-in DSP | 48 kHz | Bộ lọc High-pass + STFT Spectral Gating chạy thuần SciPy/NumPy, sẵn sàng mặc định. |

---

## Sử Dụng Qua Jupyter Notebook (`remove_noise.ipynb`)

Nếu bạn muốn chạy khử nhiễu theo từng bước trên **Google Colab** hoặc **JupyterLab**:

1. Mở [remove_noise.ipynb](remove_noise.ipynb).
2. Chạy tuần tự các ô lệnh: cài đặt `clearvoice`, thiết lập `INPUT_FILE` / `OUTPUT_FILE` / `MODEL`, kiểm tra file, nạp model, chạy suy luận, xuất WAV và nghe thử trực tiếp trong notebook.

---

## Tham Khảo & Giấy Phép

- **ClearerVoice-Studio**: [ModelScope ClearerVoice Studio GitHub](https://github.com/modelscope/ClearerVoice-Studio)
- **MossFormer2 Paper**: *MossFormer2: Combining Recurrent and Self-Attention Mechanisms for Speech Enhancement and Separation.*
- **Giấy phép**: Apache 2.0. Chi tiết bản quyền trọng số mô hình vui lòng tham khảo kho lưu trữ gốc của ClearVoice.
