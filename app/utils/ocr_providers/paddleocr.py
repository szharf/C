# BankAgent Engine - PaddleOCR Provider

"""
PaddleOCR provider for local OCR processing.

Features:
- Local processing (no API calls)
- Excellent Chinese text recognition
- Supports multiple languages
- Free and open source
"""

import logging
import os
from pathlib import Path
from typing import Optional

from .base import OCRProvider, OCRResult

logger = logging.getLogger(__name__)


class PaddleOCRProvider(OCRProvider):
    """
    PaddleOCR provider for local text extraction.

    Uses PaddleOCR library for on-device OCR processing.
    Falls back to mock mode if PaddleOCR is not installed.
    """

    def __init__(self, use_angle_cls: bool = True, lang: str = "ch"):
        """
        Initialize PaddleOCR provider.

        Args:
            use_angle_cls: Whether to use angle classification
            lang: Language code ('ch' for Chinese, 'en' for English)
        """
        self._use_angle_cls = use_angle_cls
        self._lang = lang
        self._ocr_engine = None
        self._is_mock_mode = False
        self._initialize_engine()

    def _initialize_engine(self) -> None:
        """
        Initialize PaddleOCR engine.

        Falls back to mock mode if PaddleOCR is not installed.
        """
        try:
            from paddleocr import PaddleOCR

            # Initialize PaddleOCR with det_limit_side_len for better performance
            self._ocr_engine = PaddleOCR(
                use_angle_cls=self._use_angle_cls,
                lang=self._lang,
                use_gpu=False,  # CPU mode for compatibility
                show_log=False,  # Suppress PaddleOCR logs
                det_limit_side_len=960,  # Detection limit
            )
            self._is_mock_mode = False
            logger.info(
                f"PaddleOCR provider initialized in REAL mode. "
                f"Language: {self._lang}"
            )
        except ImportError as e:
            logger.warning(
                f"PaddleOCR not installed: {e}. "
                f"Falling back to mock mode. "
                f"Install with: pip install paddleocr paddlepaddle"
            )
            self._is_mock_mode = True
        except Exception as e:
            logger.warning(f"Failed to initialize PaddleOCR: {e}. Falling back to mock mode.")
            self._is_mock_mode = True

    @property
    def provider_name(self) -> str:
        """Return provider name"""
        return "paddleocr"

    @property
    def is_mock_mode(self) -> bool:
        """Check if running in mock mode"""
        return self._is_mock_mode

    async def extract_text(self, file_path: str) -> OCRResult:
        """
        Extract text from file path.

        Args:
            file_path: Path to image or PDF file

        Returns:
            OCRResult with extracted text
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if self._is_mock_mode:
            return self._mock_result(str(path.name))

        try:
            # Run OCR
            result = self._ocr_engine.ocr(str(path), cls=self._use_angle_cls)

            # Process results
            text_parts = []
            confidences = []

            if result and result[0]:
                for line in result[0]:
                    if line and len(line) >= 2:
                        # line[0] = box coordinates, line[1] = (text, confidence)
                        text_info = line[1]
                        if text_info:
                            text_parts.append(text_info[0])
                            confidences.append(text_info[1])

            full_text = "\n".join(text_parts)
            avg_confidence = self._calculate_average_confidence(confidences)

            logger.info(
                f"PaddleOCR extracted {len(text_parts)} lines "
                f"from {path.name} (confidence: {avg_confidence:.1f}%)"
            )

            return OCRResult(
                text=full_text,
                confidence=avg_confidence,
                provider=self.provider_name,
                pages=1,
                metadata={
                    "source_file": str(path.name),
                    "lines_count": len(text_parts),
                }
            )

        except Exception as e:
            logger.error(f"PaddleOCR extraction failed: {e}")
            # Return mock result on error
            return self._mock_result(str(path.name), error_message=str(e))

    async def extract_text_from_bytes(
        self,
        data: bytes,
        filename: str
    ) -> OCRResult:
        """
        Extract text from byte stream.

        Args:
            data: File content as bytes
            filename: Original filename

        Returns:
            OCRResult with extracted text
        """
        if not data:
            raise ValueError("Empty byte data provided")

        if self._is_mock_mode:
            return self._mock_result(filename)

        try:
            # Save bytes to temp file and process
            import tempfile

            with tempfile.NamedTemporaryFile(
                delete=False,
                suffix=Path(filename).suffix or ".png"
            ) as temp_file:
                temp_file.write(data)
                temp_path = temp_file.name

            try:
                result = await self.extract_text(temp_path)
                result.metadata["source_file"] = filename
                return result
            finally:
                # Clean up temp file
                if os.path.exists(temp_path):
                    os.unlink(temp_path)

        except Exception as e:
            logger.error(f"PaddleOCR byte extraction failed: {e}")
            return self._mock_result(filename, error_message=str(e))

    def _mock_result(
        self,
        filename: str,
        error_message: Optional[str] = None
    ) -> OCRResult:
        """
        Generate mock OCR result for testing/fallback.

        Args:
            filename: Source filename
            error_message: Optional error message

        Returns:
            Mock OCRResult
        """
        mock_text = f"""[Mock OCR Result - PaddleOCR not installed]
File: {filename}

商业发票示例文本
发票号码: INV-2026-001
发票日期: 2026-03-01
受益人: ABC Trading Co. Ltd
申请人: XYZ Bank Ltd
金额: USD 50,000.00
货物描述: Computer components - 1000 units

Bill of Lading No: BOL-2026-001
装运港: SHANGHAI
卸货港: HAMBURG
船名: MSC OSCAR
航次: MSC123
"""

        if error_message:
            mock_text += f"\n[Error: {error_message}]"

        return OCRResult(
            text=mock_text,
            confidence=85.0,
            provider=f"{self.provider_name}_mock",
            pages=1,
            metadata={
                "source_file": filename,
                "mock_mode": True,
                "error": error_message,
            }
        )
