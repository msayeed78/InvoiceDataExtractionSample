import os
import re
import json
import base64

import fitz  # PyMuPDF
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from ollama import Client

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = "qwen2.5vl:3b"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash"
ALLOWED_EXTENSIONS = (".pdf", ".png", ".jpg", ".jpeg")
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB

# ---------------------------------------------------------------------------
# Ollama client
# ---------------------------------------------------------------------------
ollama_client = Client(host=OLLAMA_HOST, timeout=300.0)

# ---------------------------------------------------------------------------
# Gemini client (lazy init — only if API key is set)
# ---------------------------------------------------------------------------
gemini_model = None

def get_gemini_model():
    global gemini_model
    if gemini_model is None:
        if not GEMINI_API_KEY:
            raise HTTPException(
                status_code=500,
                detail="GEMINI_API_KEY environment variable is not set.",
            )
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
        gemini_model = genai.GenerativeModel(GEMINI_MODEL)
    return gemini_model

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(title="Invoice AI Pilot", version="0.2.0")
app.mount("/static", StaticFiles(directory="static"), name="static")

# ---------------------------------------------------------------------------
# Shared prompt
# ---------------------------------------------------------------------------
EXTRACTION_PROMPT = (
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


def pdf_page1_to_png_bytes(file_bytes: bytes) -> bytes:
    """Convert the first page of a PDF to raw PNG bytes."""
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    page = doc.load_page(0)
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
    img_bytes = pix.tobytes("png")
    doc.close()
    return img_bytes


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


def get_mime_type(filename: str) -> str:
    """Return MIME type based on file extension."""
    ext = filename.lower().rsplit(".", 1)[-1]
    return {
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "pdf": "application/pdf",
    }.get(ext, "image/png")


# ---------------------------------------------------------------------------
# Provider: Ollama (Local)
# ---------------------------------------------------------------------------
def call_ollama(base64_image: str) -> dict:
    """Send the image to Ollama and return parsed JSON."""
    response = ollama_client.chat(
        model=OLLAMA_MODEL,
        messages=[
            {
                "role": "user",
                "content": EXTRACTION_PROMPT,
                "images": [base64_image],
            }
        ],
        format="json",
    )
    raw_text = response.message.content
    return parse_llm_json(raw_text)


# ---------------------------------------------------------------------------
# Provider: Gemini (Cloud)
# ---------------------------------------------------------------------------
def call_gemini(image_bytes: bytes, mime_type: str) -> dict:
    """Send the image to Gemini and return parsed JSON."""
    model = get_gemini_model()

    response = model.generate_content(
        [
            EXTRACTION_PROMPT,
            {"mime_type": mime_type, "data": image_bytes},
        ],
        generation_config={"response_mime_type": "application/json"},
    )

    raw_text = response.text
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
    return {
        "status": "operational",
        "gemini_configured": bool(GEMINI_API_KEY),
    }


@app.post("/api/v1/extract-invoice")
async def extract_invoice(
    file: UploadFile = File(...),
    provider: str = Form("ollama"),
):
    # Validate provider
    if provider not in ("ollama", "gemini"):
        raise HTTPException(status_code=400, detail="Invalid provider. Use 'ollama' or 'gemini'.")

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
        if provider == "gemini":
            # Gemini path — send image bytes directly (or convert PDF first)
            if filename.lower().endswith(".pdf"):
                img_bytes = pdf_page1_to_png_bytes(contents)
                mime_type = "image/png"
            else:
                img_bytes = contents
                mime_type = get_mime_type(filename)

            extracted = call_gemini(img_bytes, mime_type)
        else:
            # Ollama path — needs base64
            if filename.lower().endswith(".pdf"):
                b64_image = pdf_page1_to_base64(contents)
            else:
                b64_image = image_to_base64(contents)

            extracted = call_ollama(b64_image)

        return {"status": "success", "provider": provider, "data": extracted}

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=502,
            detail="LLM returned invalid JSON. Try again or use a clearer invoice image.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
