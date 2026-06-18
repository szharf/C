# BankAgent Engine - OCR Provider Base Module

"""
OCR Provider abstract base class and result models.

Defines the interface for OCR providers:
- PaddleOCR: Local OCR with Chinese support
- ZhipuAI: GLM-4V multimodal API
"""

import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class OCRResult(BaseModel):
    """
    OCR parsing result model.

    Attributes:
        text: Extracted text content
        confidence: Average confidence score (0-100)
        provider: Provider name (paddleocr, zhipuai)
        pages: Number of pages processed
        metadata: Additional metadata from OCR
    """
    text: str
    confidence: float
    provider: str
    pages: int = 1
    metadata: Dict[str, Any] = {}

    class Config:
        json_encoders = {
            # Ensure all metadata is JSON serializable
            Dict[str, Any]: lambda v: str(v)
        }


class OCRProvider(ABC):
    """
    Abstract base class for OCR providers.

    All OCR providers must implement these methods:
    - extract_text: Extract text from file path
    - extract_text_from_bytes: Extract text from byte stream
    """

    @abstractmethod
    async def extract_text(self, file_path: str) -> OCRResult:
        """
        Extract text from a file path.

        Args:
            file_path: Path to the image/PDF file

        Returns:
            OCRResult with extracted text and metadata

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format is unsupported
        """
        pass

    @abstractmethod
    async def extract_text_from_bytes(
        self,
        data: bytes,
        filename: str
    ) -> OCRResult:
        """
        Extract text from byte stream.

        Args:
            data: File content as bytes
            filename: Original filename (for format detection)

        Returns:
            OCRResult with extracted text and metadata

        Raises:
            ValueError: If data is empty or format unsupported
        """
        pass

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the provider name"""
        pass

    def _calculate_average_confidence(
        self,
        confidences: list[float]
    ) -> float:
        """
        Calculate average confidence from a list of scores.

        Args:
            confidences: List of confidence scores (0-100)

        Returns:
            Average confidence, or 0 if list is empty
        """
        if not confidences:
            return 0.0
        return sum(confidences) / len(confidences)
