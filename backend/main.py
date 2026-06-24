import os
import re
import json
import base64

import fitz  # PyMuPDF
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from ollama import Client

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
MODEL_NAME = "qwen2.5vl:3b"
ALLOWED_EXTENSIONS = (".pdf", ".png", ".jpg", ".jpeg")
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB

# ---------------------------------------------------------------------------
# Ollama client
# ---------------------------------------------------------------------------
ollama_client = Client(host=OLLAMA_HOST, timeout=300.0)

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(title="Invoice AI Pilot", version="0.1.0")
app.mount("/static", StaticFiles(directory="static"), name="static")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def pdf_page1_to_base64(file_bytes: bytes) -> str:
    """Convert the first page of a PDF to a base64-encoded PNG string."""
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    page = doc.load_page(0)
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for clarity
    img_bytes = pix.tobytes("png")
    doc.close()
    return base64.b64encode(img_bytes).decode("utf-8")


def image_to_base64(file_bytes: bytes) -> str:
    """Encode raw image bytes to base64."""
    return base64.b64encode(file_bytes).decode("utf-8")


def parse_llm_json(raw: str) -> dict:
    """Extract JSON from LLM output, stripping markdown fences if present."""
    # Try to pull JSON out of ```json ... ``` blocks
    match = re.search(r"```(?:json)?\s*(.*?)\s*```", raw, re.DOTALL)
    if match:
        raw = match.group(1)
    return json.loads(raw.strip())


def call_ollama(base64_image: str) -> dict:
    """Send the image to Ollama and return parsed JSON."""
    prompt = (
        "Analyze this invoice image and extract the data into JSON:\n"
        "{\n"
        '  "vendor_name": "string",\n'
        '  "invoice_date": "YYYY-MM-DD",\n'
        '  "invoice_number": "string",\n'
        '  "total_amount": number,\n'
        '  "currency": "string",\n'
        '  "line_items": [\n'
        '    {"description": "string", "quantity": number, '
        '"unit_price": number, "total": number}\n'
        "  ]\n"
        "}\n"
        "Return ONLY valid JSON. No explanation, no markdown."
    )

    response = ollama_client.chat(
        model=MODEL_NAME,
        messages=[
            {
                "role": "user",
                "content": prompt,
                "images": [base64_image],
            }
        ],
        format="json",
    )

    raw_text = response.message.content
    return parse_llm_json(raw_text)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    """Serve the minimal upload UI."""
    with open("static/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.get("/health")
def health_check():
    return {"status": "operational"}


@app.post("/api/v1/extract-invoice")
async def extract_invoice(file: UploadFile = File(...)):
    # Validate extension
    filename = file.filename or ""
    if not filename.lower().endswith(ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    # Read and validate size
    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File exceeds 20 MB limit.")

    try:
        # Convert to base64 image
        if filename.lower().endswith(".pdf"):
            b64_image = pdf_page1_to_base64(contents)
        else:
            b64_image = image_to_base64(contents)

        # Call Ollama
        extracted = call_ollama(b64_image)

        return {"status": "success", "data": extracted}

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=502,
            detail="LLM returned invalid JSON. Try again or use a clearer invoice image.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
