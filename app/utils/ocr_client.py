# BankAgent Engine - OCR Client (Unified Interface)

"""
Unified OCR client with provider abstraction.

Supports multiple OCR providers:
- PaddleOCR: Local processing, free, excellent Chinese support
- ZhipuAI: Cloud API via GLM-4V, free tier available

Provider selection based on settings.ocr_provider configuration.

Hybrid mode:
- With provider configured: Real OCR processing
- Without provider: Mock data for testing
"""

import logging
from typing import Optional

from .ocr_providers.base import OCRProvider, OCRResult
# PaddleOCR 已不再默认打包（v1.1.0）。如需使用本地 PaddleOCR：
#   1. pip install paddleocr paddlepaddle
#   2. 将 app/utils/ocr_providers/paddleocr.py.bak 重命名回 paddleocr.py
#   3. 取消下一行注释并设置 OCR_PROVIDER=paddleocr
# from .ocr_providers.paddleocr import PaddleOCRProvider
from .ocr_providers.zhipuai import ZhipuAIProvider
from ..config import settings

logger = logging.getLogger(__name__)


class OCRClient:
    """
    Unified OCR client with provider abstraction.

    Automatically selects provider based on configuration:
    - "paddleocr": Local PaddleOCR processing
    - "zhipuai": ZhipuAI GLM-4V API

    Attributes:
        provider: Active OCR provider instance
        provider_name: Name of active provider
    """

    # Supported providers
    SUPPORTED_PROVIDERS = ["zhipuai", "paddleocr"]  # paddleocr 已弃用，需手动启用

    def __init__(self, provider_name: Optional[str] = None):
        """
        Initialize OCR client with specified provider.

        Args:
            provider_name: Provider name (paddleocr, zhipuai).
                          If None, uses settings.ocr_provider
        """
        self._provider_name = provider_name or settings.ocr_provider
        self._provider: Optional[OCRProvider] = None
        self._initialize_provider()

    def _initialize_provider(self) -> None:
        """
        Initialize OCR provider based on configuration.

        Creates provider instance based on settings.ocr_provider.
        Logs warning if provider is not supported.
        """
        logger.info("=" * 60)
        logger.info(f"🔍 OCR Client Initialization")
        logger.info(f"   Requested provider: {self._provider_name}")

        if self._provider_name == "zhipuai":
            self._provider = ZhipuAIProvider(
                api_key=settings.zhipu_api_key,
                model=settings.zhipu_model,
                thinking_enabled=settings.zhipu_thinking_enabled
            )
        elif self._provider_name == "paddleocr":
            # PaddleOCR 已废弃，如需启用请参考模块顶部说明
            logger.warning(
                "PaddleOCR provider 已废弃（v1.1.0 起不再默认打包）。"
                "如需使用请手动安装 paddleocr paddlepaddle 并启用代码。"
                "自动回退到 ZhipuAI。"
            )
            self._provider = ZhipuAIProvider(
                api_key=settings.zhipu_api_key,
                model=settings.zhipu_model,
                thinking_enabled=settings.zhipu_thinking_enabled
            )
            self._provider_name = "zhipuai"
        else:
            logger.warning(
                f"Unknown provider '{self._provider_name}'. "
                f"Supported: {self.SUPPORTED_PROVIDERS}. "
                f"Falling back to zhipuai."
            )
            self._provider = ZhipuAIProvider(
                api_key=settings.zhipu_api_key,
                model=settings.zhipu_model,
                thinking_enabled=settings.zhipu_thinking_enabled
            )
            self._provider_name = "zhipuai"

        is_mock = getattr(self._provider, "is_mock_mode", False)
        mode = "Mock 模式" if is_mock else "Real 模式"

        logger.info(f"   Active provider: {self._provider.provider_name}")
        logger.info(f"   Mode: {mode}")
        logger.info("=" * 60)

    @property
    def provider(self) -> OCRProvider:
        """Get active provider instance"""
        if self._provider is None:
            raise RuntimeError("OCR provider not initialized")
        return self._provider

    @property
    def provider_name(self) -> str:
        """Get active provider name"""
        return self._provider.provider_name

    async def extract_text(self, file_path: str) -> OCRResult:
        """
        Extract text from file path.

        Args:
            file_path: Path to image or PDF file

        Returns:
            OCRResult with extracted text and metadata
        """
        logger.info(f"📄 OCR extraction from file: {file_path}")
        result = await self._provider.extract_text(file_path)
        logger.info(
            f"   Provider: {result.provider}, "
            f"Text length: {len(result.text)}, "
            f"Confidence: {result.confidence:.1f}%"
        )
        return result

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
            OCRResult with extracted text and metadata
        """
        logger.info(f"📄 OCR extraction from bytes: {filename}")
        result = await self._provider.extract_text_from_bytes(data, filename)
        logger.info(
            f"   Provider: {result.provider}, "
            f"Text length: {len(result.text)}, "
            f"Confidence: {result.confidence:.1f}%"
        )
        return result

    def is_mock_mode(self) -> bool:
        """Check if running in mock mode"""
        return getattr(self._provider, "is_mock_mode", False)


# Global singleton instance
_ocr_client: Optional[OCRClient] = None


def get_ocr_client(provider_name: Optional[str] = None) -> OCRClient:
    """
    Get the global OCR client instance.

    Args:
        provider_name: Optional provider override

    Returns:
        OCRClient: The global client instance
    """
    global _ocr_client
    if _ocr_client is None:
        _ocr_client = OCRClient(provider_name)
    return _ocr_client


def reset_ocr_client() -> None:
    """
    Reset the global OCR client instance.

    Useful for testing or when configuration changes.
    """
    global _ocr_client
    _ocr_client = None
    logger.debug("OCR client instance reset")
