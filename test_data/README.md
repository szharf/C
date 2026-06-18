# OCR Test Data

This directory contains sample documents for OCR testing.

## Supported Formats

- PNG images
- JPEG/JPG images
- PDF documents

## Usage

Place test images here and reference them in tests:

```python
result = await ocr_client.extract_text("./test_data/sample_invoice.png")
```

## Sample Files

You can add sample documents here for testing:
- `sample_invoice.png` - Commercial invoice
- `sample_bol.png` - Bill of Lading
- `sample_lc.pdf` - Letter of Credit
