# BankAgent Engine - ZhipuAI GLM-4V Provider

"""
ZhipuAI provider for OCR using GLM-4V multimodal model.

Features:
- Cloud-based OCR via ZhipuAI API
- Excellent understanding of document layouts
- Supports images and PDFs
- Free tier available
"""

import base64
import logging
import tempfile
from pathlib import Path
from typing import Optional

from .base import OCRProvider, OCRResult

logger = logging.getLogger(__name__)


class ZhipuAIProvider(OCRProvider):
    """
    ZhipuAI GLM-4V provider for OCR processing.

    Uses ZhipuAI's multimodal API for text extraction.
    Falls back to mock mode if API key is not configured.
    """

    def __init__(self, api_key: str = "", model: str = "glm-4.6v-flash", thinking_enabled: bool = False):
        """
        Initialize ZhipuAI provider.

        Args:
            api_key: ZhipuAI API key
            model: Model name (glm-4.6v-flash for free tier, latest version)
            thinking_enabled: Whether to enable thinking mode for better reasoning
        """
        self._api_key = api_key
        self._model = model
        self._thinking_enabled = thinking_enabled
        self._client = None
        self._is_mock_mode = False
        self._initialize_client()

    def _initialize_client(self) -> None:
        """
        Initialize ZhipuAI client.

        Falls back to mock mode if:
        - API key is not provided
        - zhipuai package is not installed
        """
        if not self._api_key:
            self._is_mock_mode = True
            logger.info(
                "ZhipuAI provider initialized in MOCK mode "
                "(no API key configured)"
            )
            return

        try:
            from zhipuai import ZhipuAI

            self._client = ZhipuAI(api_key=self._api_key)
            self._is_mock_mode = False
            logger.info(
                f"ZhipuAI provider initialized in REAL mode. "
                f"Model: {self._model}, Thinking: {'enabled' if self._thinking_enabled else 'disabled'}"
            )
        except ImportError as e:
            logger.warning(
                f"zhipuai not installed: {e}. "
                f"Falling back to mock mode. "
                f"Install with: pip install zhipuai"
            )
            self._is_mock_mode = True
        except Exception as e:
            logger.warning(f"Failed to initialize ZhipuAI: {e}. Falling back to mock mode.")
            self._is_mock_mode = True

    @property
    def provider_name(self) -> str:
        """Return provider name"""
        return "zhipuai"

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
            # Read and encode image
            with open(path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            return await self._call_api(image_data, str(path.name))

        except Exception as e:
            logger.error(f"ZhipuAI extraction failed: {e}")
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
            # Encode bytes to base64
            image_data = base64.b64encode(data).decode("utf-8")
            return await self._call_api(image_data, filename)

        except Exception as e:
            logger.error(f"ZhipuAI byte extraction failed: {e}")
            return self._mock_result(filename, error_message=str(e))

    async def _call_api(
        self,
        base64_image: str,
        filename: str
    ) -> OCRResult:
        """
        Call ZhipuAI API for OCR.

        Args:
            base64_image: Base64-encoded image data
            filename: Source filename

        Returns:
            OCRResult with extracted text
        """
        if self._client is None:
            return self._mock_result(filename)

        # ========== 调试日志：API 请求 ==========
        logger.debug("=" * 60)
        logger.debug(f"📤 ZhipuAI OCR API 请求 - 文件: {filename}")
        logger.debug(f"   模型: {self._model}")
        logger.debug(f"   思考模式: {'启用' if self._thinking_enabled else '禁用'}")
        logger.debug(f"   图片大小: {len(base64_image)} 字符 (base64)")
        logger.debug(f"   提示词: 请提取图片中的所有文本内容...")

        try:
            # 构建请求参数
            request_params = {
                "model": self._model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}
                            },
                            {
                                "type": "text",
                                "text": (
                                    "请提取图片中的所有文本内容，以markdown格式返回。"
                                    "如果是中文文档，请保持中文。"
                                    "如果是表格，请尽可能以markdown格式保持表格结构。"
                                    "只返回提取的文本，不要添加任何解释或说明。"
                                )
                            }
                        ]
                    }
                ],
                "temperature": 0.1,
            }

            # 只在启用思考模式时添加 thinking 参数
            if self._thinking_enabled:
                request_params["thinking"] = {"type": "enabled"}

            response = self._client.chat.completions.create(**request_params)

            # ========== 调试日志：API 原始响应 ==========
            logger.debug("=" * 60)
            logger.debug(f"📥 ZhipuAI OCR API 原始响应 - 文件: {filename}")

            # 响应基本信息
            if hasattr(response, 'id'):
                logger.debug(f"   响应ID: {response.id}")
            if hasattr(response, 'model'):
                logger.debug(f"   使用模型: {response.model}")
            if hasattr(response, 'created'):
                logger.debug(f"   创建时间: {response.created}")

            # Token 使用情况
            if hasattr(response, 'usage') and response.usage:
                usage = response.usage
                logger.debug(f"   Token 使用:")
                logger.debug(f"      prompt_tokens: {usage.prompt_tokens}")
                logger.debug(f"      completion_tokens: {usage.completion_tokens}")
                logger.debug(f"      total_tokens: {usage.total_tokens}")

            # 提取文本内容
            text = response.choices[0].message.content or ""

            # ========== 调试日志：提取的文本 ==========
            logger.debug("=" * 60)
            logger.debug(f"📝 ZhipuAI OCR 提取结果 - 文件: {filename}")
            logger.debug(f"   文本长度: {len(text)} 字符")

            # 显示文本内容（如果太长则截断）
            if text:
                display_length = 500
                if len(text) <= display_length:
                    logger.debug(f"   完整文本:\n{text}")
                else:
                    logger.debug(f"   文本预览 (前 {display_length} 字符):\n{text[:display_length]}...")
                    logger.debug(f"   文本后缀 (最后 200 字符):\n...{text[-200:]}")

                # 统计信息
                lines = text.split('\n')
                logger.debug(f"   文本行数: {len(lines)}")
                logger.debug(f"   非空行数: {sum(1 for line in lines if line.strip())}")
                logger.debug(f"   中文字符数: {sum(1 for c in text if '\u4e00' <= c <= '\u9fff')}")
                logger.debug(f"   英文字符数: {sum(1 for c in text if c.isalpha() and c <= 'z')}")
            else:
                logger.warning(f"   ⚠️ 未提取到任何文本!")

            logger.debug("=" * 60)

            # 信息级别日志（简化版）
            logger.info(
                f"ZhipuAI extracted text from {filename} "
                f"(length: {len(text)} chars, lines: {len(text.split(chr(10))) if text else 0})"
            )

            return OCRResult(
                text=text,
                confidence=95.0,  # ZhipuAI doesn't return confidence
                provider=self.provider_name,
                pages=1,
                metadata={
                    "source_file": filename,
                    "model": self._model,
                    "thinking_enabled": self._thinking_enabled,
                    "response_id": getattr(response, 'id', ''),
                    "total_tokens": getattr(response.usage, 'total_tokens', 0) if hasattr(response, 'usage') and response.usage else 0,
                }
            )

        except Exception as e:
            logger.error("=" * 60)
            logger.error(f"❌ ZhipuAI API 调用失败 - 文件: {filename}")
            logger.error(f"   错误类型: {type(e).__name__}")
            logger.error(f"   错误信息: {e}")
            logger.error("=" * 60)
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
        mock_text = f"""[Mock OCR Result - ZhipuAI not configured]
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
            confidence=90.0,
            provider=f"{self.provider_name}_mock",
            pages=1,
            metadata={
                "source_file": filename,
                "mock_mode": True,
                "error": error_message,
            }
        )
