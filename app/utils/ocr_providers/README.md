# OCR Providers Module

Unified OCR abstraction for BankAgent Engine.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    OCR Client (ocr_client.py)                   │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │              OCR Provider Interface (base.py)             │  │
│  │  - extract_text(file_path) -> OCRResult                  │  │
│  │  - extract_text_from_bytes(data) -> OCRResult            │  │
│  └───────────────────────────────────────────────────────────┘  │
└───────────────┬─────────────────────────────────────────────────┘
                │
        ┌───────┴────────┐
        │                │
        ▼                ▼
┌──────────────┐  ┌──────────────┐
│  PaddleOCR   │  │   ZhipuAI    │
│  Provider    │  │   Provider   │
│  (本地)      │  │  (API)       │
└──────────────┘  └──────────────┘
```

## Providers

### PaddleOCR (`paddleocr.py`)

- **Type**: Local processing
- **Cost**: Free
- **Strengths**: Excellent Chinese recognition
- **Requirements**: `pip install paddleocr paddlepaddle`

### ZhipuAI (`zhipuai.py`)

- **Type**: Cloud API (GLM-4V)
- **Cost**: Free tier available
- **Strengths**: Excellent layout understanding
- **Requirements**: API key from https://open.bigmodel.cn

## Configuration

Set in `.env`:

```bash
# Choose provider
OCR_PROVIDER=paddleocr  # or zhipuai

# For ZhipuAI
ZHIPU_API_KEY=your_api_key_here
```

## Usage

```python
from app.utils.ocr_client import get_ocr_client

# Get client
ocr = get_ocr_client()

# Extract from file path
result = await ocr.extract_text("./document.png")
print(result.text)
print(result.confidence)

# Extract from bytes
with open("./document.png", "rb") as f:
    data = f.read()
result = await ocr.extract_text_from_bytes(data, "document.png")
```

## Mock Mode

Both providers support mock mode when dependencies are not available:
- PaddleOCR: Falls back if `paddleocr` not installed
- ZhipuAI: Falls back if `ZHIPU_API_KEY` not configured

## Testing

```bash
cd backend
python test_ocr.py
```
