# BankAgent Engine - OCR Providers Module

from .base import OCRProvider, OCRResult
from .paddleocr import PaddleOCRProvider
from .zhipuai import ZhipuAIProvider

__all__ = [
    "OCRProvider",
    "OCRResult",
    "PaddleOCRProvider",
    "ZhipuAIProvider",
]
