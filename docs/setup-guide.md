# Invoice AI Pilot — Setup & Deployment Guide

> **Version**: 0.2.0  
> **Last Updated**: June 2026  
> **Platform**: Windows 10/11 (x64)  
> **Target Hardware**: Any modern Intel/AMD CPU, minimum 16 GB RAM (32 GB recommended for smooth operation)

---

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture](#2-architecture)
3. [Prerequisites](#3-prerequisites)
4. [Project Setup](#4-project-setup)
5. [Configuration](#5-configuration)
6. [Build & Run](#6-build--run)
7. [Usage Guide](#7-usage-guide)
8. [API Reference](#8-api-reference)
9. [Project Structure](#9-project-structure)
10. [Troubleshooting](#10-troubleshooting)
11. [Stopping & Cleanup](#11-stopping--cleanup)
12. [Notes & Limitations](#12-notes--limitations)

---

## 1. Overview

The **Invoice AI Pilot** is a self-contained application that extracts structured data from invoice images and PDFs using AI vision models. It supports two providers:

| Provider | Type | Model | Speed | Internet Required |
|---|---|---|---|---|
| **Ollama** | Local (CPU) | `qwen2.5vl:3b` | 15–60 sec/invoice | No (after initial setup) |
| **Gemini** | Cloud API | `gemini-2.5-flash` | 5–15 sec/invoice | Yes |

**What it extracts:**
- Vendor name
- Invoice number & date
- Currency & total amount
- Line items (description, quantity, unit price, total)

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Docker Compose                     │
│                                                      │
│  ┌──────────────────┐     ┌───────────────────────┐ │
│  │   Ollama          │     │   FastAPI Backend      │ │
│  │   (LLM Engine)    │◄────│   (Python 3.11 + uv)  │ │
│  │                   │     │                        │ │
│  │  qwen2.5vl:3b     │     │  - PDF → Image convert│ │
│  │  Port: 11434      │     │  - Ollama integration  │ │
│  └──────────────────┘     │  - Gemini integration  │ │
│                            │  - Web UI (port 8000)  │ │
│                            └───────────────────────┘ │
│                                      │               │
│                                      ▼               │
│                              ┌──────────────┐        │
│                              │  Gemini Cloud │        │
│                              │  (optional)   │        │
│                              └──────────────┘        │
└─────────────────────────────────────────────────────┘
```

Both containers run locally. Ollama handles local AI inference; the FastAPI backend handles file uploads, PDF-to-image conversion, and serves the web UI. Gemini Cloud is an optional external API for faster, higher-accuracy extraction.

---

## 3. Prerequisites

Install the following software on a fresh Windows machine **in this order**.

### 3.1 Docker Desktop for Windows

Docker is the only required software. It runs both containers.

1. **Download** Docker Desktop from:  
   👉 https://www.docker.com/products/docker-desktop/

2. **Run the installer** (`Docker Desktop Installer.exe`)  
   - Accept defaults
   - When prompted, enable **WSL 2** (recommended) or Hyper-V backend
   - Restart the computer if prompted

3. **Verify installation** — open PowerShell and run:
   ```powershell
   docker --version
   ```
   Expected output (version may vary):
   ```
   Docker version 28.x.x, build xxxxxxx
   ```

4. **Verify Docker Compose** (bundled with Docker Desktop):
   ```powershell
   docker compose version
   ```
   Expected output:
   ```
   Docker Compose version v2.x.x
   ```

> **Important**: Docker Desktop must be **running** (look for the whale icon in the system tray) before proceeding to the next steps.

### 3.2 WSL 2 (if not already enabled)

Docker Desktop on Windows requires WSL 2. If the Docker installer didn't enable it automatically:

1. Open PowerShell **as Administrator**
2. Run:
   ```powershell
   wsl --install
   ```
3. Restart the computer
4. Launch Docker Desktop again

### 3.3 Git (Optional — for cloning the repository)

If the project is shared via Git:

1. Download from: https://git-scm.com/download/win
2. Install with default settings
3. Verify:
   ```powershell
   git --version
   ```

### 3.4 Gemini API Key (Optional — for cloud extraction)

If you want to use the Gemini Cloud provider:

1. Go to: https://aistudio.google.com/apikey
2. Sign in with a Google account
3. Click **"Create API Key"**
4. Copy the key — you'll need it in [Section 5](#5-configuration)

> **Note**: Gemini API has a free tier that is sufficient for pilot testing.

---

## 4. Project Setup

### 4.1 Get the Project Files

**Option A — Clone from Git** (if hosted in a repository):
```powershell
git clone <repository-url>
cd InvoiceDataExtractionSample
```

**Option B — Copy the project folder** to your desired location, e.g.:
```
D:\Projects\InvoiceDataExtractionSample
```

### 4.2 Verify the Folder Structure

Open PowerShell, navigate to the project root, and verify:

```powershell
cd D:\Projects\InvoiceDataExtractionSample
dir
```

You should see:

```
    Directory: D:\Projects\InvoiceDataExtractionSample

Mode          Name
----          ----
d-----        backend
d-----        docs
d-----        samples
-a----        .env
-a----        docker-compose.yml
```

Inside `backend/`:

```
    backend/
    ├── Dockerfile
    ├── main.py
    ├── pyproject.toml
    └── static/
        └── index.html
```

---

## 5. Configuration

### 5.1 Gemini API Key (Optional)

Open the `.env` file in the project root with any text editor (Notepad, VS Code, etc.):

```
GEMINI_API_KEY=YOUR_API_KEY_HERE
```

Replace `YOUR_API_KEY_HERE` with your actual Gemini API key:

```
GEMINI_API_KEY=AIzaSy1234567890abcdefghijklmnopqrstuvwx
```

**Save the file.**

> If you don't have a Gemini API key or don't want to use cloud extraction, leave the placeholder as-is. The Ollama (local) provider will work without it.

### 5.2 Port Configuration (Optional)

By default the application uses:
- **Port 8000** — Web UI & API
- **Port 11434** — Ollama (internal, not needed for end users)

If port 8000 is already in use on your machine, edit `docker-compose.yml` and change the left side of the port mapping:

```yaml
ports:
  - "127.0.0.1:9000:8000"  # Changed from 8000 to 9000
```

---

## 6. Build & Run

Open PowerShell and navigate to the project root:

```powershell
cd D:\Projects\InvoiceDataExtractionSample
```

### Step 1 — Build and Start Containers

```powershell
docker-compose up -d --build
```

**What this does:**
- Downloads the Ollama Docker image (~1.5 GB, first time only)
- Builds the FastAPI backend image (installs Python dependencies via `uv`)
- Starts both containers in the background

**Expected output:**
```
 ✔ Image ollama/ollama:latest                        Pulled
 ✔ Image invoicedataextractionsample-fastapi_backend  Built
 ✔ Container local_llm_engine                         Started
 ✔ Container invoice_api                              Started
```

**Estimated time:**
- First run: **2–5 minutes** (image downloads + dependency installation)
- Subsequent runs: **5–10 seconds** (cached layers)

### Step 2 — Download the AI Model (One-Time)

```powershell
docker exec -it local_llm_engine ollama pull qwen2.5vl:3b
```

**What this does:**
- Downloads the Qwen 2.5 VL 3B vision model (~3.2 GB)
- Stores it in a persistent Docker volume (survives container restarts)

**Expected output:**
```
pulling manifest
pulling e9758e589d44: 100% ▕██████████████████▏ 3.2 GB
pulling a242d8dfdc8f: 100% ▕██████████████████▏  487 B
...
success
```

**Estimated time:** 2–5 minutes depending on internet speed.

> **You only need to run this command once.** The model persists in the Docker volume.

### Step 3 — Verify Everything is Running

```powershell
docker-compose ps
```

Both containers should show `Up`:

```
NAME               STATUS
local_llm_engine   Up
invoice_api        Up
```

Check the health endpoint:

```powershell
curl http://localhost:8000/health
```

Expected:
```json
{"status":"operational","gemini_configured":true}
```

(`gemini_configured` will be `false` if no API key was set — this is fine.)

---

## 7. Usage Guide

### 7.1 Web Interface

1. Open a browser and go to: **http://localhost:8000**

2. **Select a provider** at the top:
   - 🦙 **Ollama — qwen2.5vl:3b** `LOCAL` — Runs entirely on your machine, no internet needed
   - ✨ **Gemini 2.5 Flash** `CLOUD` — Faster, requires internet + API key

3. **Upload an invoice:**
   - Drag and drop a file onto the upload area, **or**
   - Click the upload area to browse for a file
   - Supported formats: **PDF**, **PNG**, **JPG**, **JPEG** (max 20 MB)

4. **Click "Extract Invoice Data"**

5. **Wait for results:**
   - Ollama (local): 15–60 seconds (first call is slower as model loads into RAM)
   - Gemini (cloud): 5–15 seconds

6. **View results** in two tabs:
   - 📊 **Table** — Formatted invoice details + line items table
   - **{ } JSON** — Raw JSON output

### 7.2 Command-Line Testing (Optional)

Test with curl (PowerShell):

**Using Ollama (local):**
```powershell
curl -X POST "http://localhost:8000/api/v1/extract-invoice" `
  -F "file=@samples\your_invoice.png" `
  -F "provider=ollama"
```

**Using Gemini (cloud):**
```powershell
curl -X POST "http://localhost:8000/api/v1/extract-invoice" `
  -F "file=@samples\your_invoice.png" `
  -F "provider=gemini"
```

---

## 8. API Reference

### `GET /health`

Health check endpoint.

**Response:**
```json
{
  "status": "operational",
  "gemini_configured": true
}
```

### `POST /api/v1/extract-invoice`

Extract structured data from an invoice file.

**Request:**
- Content-Type: `multipart/form-data`
- Fields:
  - `file` (required): Invoice file (PDF, PNG, JPG, JPEG). Max 20 MB.
  - `provider` (optional): `"ollama"` (default) or `"gemini"`

**Success Response (200):**
```json
{
  "status": "success",
  "provider": "ollama",
  "data": {
    "vendor_name": "Acme Corp",
    "invoice_date": "2026-01-15",
    "invoice_number": "INV-2026-001",
    "total_amount": 1250.00,
    "currency": "USD",
    "line_items": [
      {
        "description": "Cloud Hosting (Monthly)",
        "quantity": 1,
        "unit_price": 1000.00,
        "total": 1000.00
      },
      {
        "description": "SSL Certificate",
        "quantity": 1,
        "unit_price": 250.00,
        "total": 250.00
      }
    ]
  }
}
```

**Error Response (400/500/502):**
```json
{
  "detail": "Error message describing what went wrong"
}
```

---

## 9. Project Structure

```
InvoiceDataExtractionSample/
│
├── .env                      # Environment variables (Gemini API key)
├── docker-compose.yml        # Container orchestration (Ollama + FastAPI)
│
├── backend/
│   ├── Dockerfile            # Python 3.11 + uv package manager
│   ├── pyproject.toml        # Python dependencies
│   ├── main.py               # FastAPI application (all logic)
│   └── static/
│       └── index.html        # Web UI (upload + results)
│
├── docs/
│   └── setup-guide.md        # This document
│
└── samples/
    └── README.md             # Place test invoices here
```

### Key Technologies

| Technology | Version | Purpose |
|---|---|---|
| Docker & Docker Compose | Latest | Container orchestration |
| Python | 3.11 | Backend runtime |
| uv | Latest | Python package manager (replaces pip) |
| FastAPI | ≥ 0.115 | Web framework & API |
| Uvicorn | ≥ 0.30 | ASGI server |
| PyMuPDF | ≥ 1.24 | PDF-to-image conversion |
| Ollama | ≥ 0.4 | Local LLM client |
| google-generativeai | ≥ 0.8 | Gemini Cloud SDK |
| Ollama (Docker) | Latest | Local LLM inference engine |
| Qwen 2.5 VL 3B | 3B params | Vision-Language model for OCR/extraction |
| Gemini 2.5 Flash | Cloud | Google's vision-language model |

---

## 10. Troubleshooting

### Container Issues

| Problem | Solution |
|---|---|
| `docker-compose` command not found | Use `docker compose` (without hyphen) on newer Docker Desktop versions |
| Containers won't start | Ensure Docker Desktop is running (whale icon in system tray) |
| `invoice_api` keeps restarting | Check logs: `docker-compose logs fastapi_backend` |
| Port 8000 already in use | Change the port in `docker-compose.yml` (see Section 5.2) |

### Model Issues

| Problem | Solution |
|---|---|
| `pull model manifest: file does not exist` | Use the correct model name: `qwen2.5vl:3b` (no hyphen before `vl`) |
| Model download is slow | Normal — the model is ~3.2 GB. Ensure stable internet connection |
| Model download interrupted | Run the pull command again — it resumes from where it stopped |

### Extraction Issues

| Problem | Solution |
|---|---|
| Request times out | Normal for Ollama on CPU. The timeout is set to 5 minutes. First request is slowest |
| "Connection refused" error | Model not pulled yet, or Ollama container not running. Check with `docker-compose ps` |
| "LLM returned invalid JSON" | The model struggled with the invoice layout. Try a clearer image or re-run |
| "GEMINI_API_KEY not set" | Add your API key to the `.env` file and restart: `docker-compose up -d fastapi_backend` |
| Gemini returns error | Verify your API key is valid and has not exceeded quota |

### Performance Tips

| Tip | Details |
|---|---|
| First request is slow | Ollama loads the model into RAM on the first call (~30 sec). Subsequent calls are faster |
| Use Gemini for speed | Cloud inference is 3–10x faster than local CPU |
| Keep containers running | Set `restart: always` (Ollama) / `restart: unless-stopped` (FastAPI) — already configured |
| RAM usage | Ollama will use ~4–6 GB of RAM when the model is loaded. Ensure at least 16 GB total |

### Viewing Logs

To see real-time logs from both containers:

```powershell
docker-compose logs -f
```

To see logs from a specific container:

```powershell
docker-compose logs -f fastapi_backend
docker-compose logs -f ollama
```

---

## 11. Stopping & Cleanup

### Stop Containers (preserves data)

```powershell
docker-compose down
```

### Restart Containers

```powershell
docker-compose up -d
```

### Full Cleanup (removes model data — ~3.2 GB)

```powershell
docker-compose down -v
```

> **Warning**: The `-v` flag removes Docker volumes, which deletes the downloaded AI model. You will need to re-pull it with `docker exec -it local_llm_engine ollama pull qwen2.5vl:3b`.

### Remove Docker Images (frees disk space)

```powershell
docker-compose down --rmi all -v
```

---

## 12. Notes & Limitations

### Current Limitations
- **PDF processing**: Only the first page of a PDF is processed
- **Accuracy**: Extraction quality depends on invoice clarity and layout complexity
- **Speed**: Local (Ollama) inference on CPU takes 15–60 seconds per invoice
- **Concurrency**: Designed for one extraction at a time (no batch processing)
- **Storage**: Results are in-memory only — refreshing the page clears previous results

### Security Notes
- Ports are bound to `127.0.0.1` (localhost only) — not accessible from other machines on the network
- The Gemini API key is stored in a `.env` file — do not commit this file to version control
- Add `.env` to your `.gitignore` file:
  ```
  .env
  ```

### Disk Space Requirements

| Component | Size |
|---|---|
| Docker Desktop | ~2 GB |
| Ollama Docker image | ~1.5 GB |
| FastAPI backend image | ~500 MB |
| Qwen 2.5 VL 3B model | ~3.2 GB |
| **Total** | **~7.2 GB** |

### Memory (RAM) Requirements

| State | RAM Usage |
|---|---|
| Idle (containers running, model not loaded) | ~500 MB |
| Model loaded (after first Ollama request) | ~4–6 GB |
| During inference | ~5–8 GB peak |
| **Recommended minimum** | **16 GB** |
| **Recommended** | **32 GB** |
