# BankAgent Engine - DeepSeek Client (Hybrid Mode)

"""
DeepSeek API client with hybrid mode support.

When deepseek_api_key is configured:
- Uses real ChatOpenAI client for API calls
- Supports JSON format output
- Tracks token usage

When deepseek_api_key is not configured:
- Returns mock data for testing/development
- Provides realistic mock responses for different operators
"""

import logging
from typing import Dict, Any, Optional, List
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.messages import BaseMessage

from ..config import settings

logger = logging.getLogger(__name__)


class MockResponse:
    """
    Mock response generator for development/testing.

    Provides realistic mock data for different operator types.
    """

    @staticmethod
    def mock_ocr_response() -> Dict[str, Any]:
        """Generate mock OCR response for MultiModalParser operator"""
        return {
            "documents": [
                {
                    "filename": "commercial_invoice.pdf",
                    "document_type": "Commercial Invoice",
                    "extracted_data": {
                        "invoice_number": "INV-2026-001",
                        "invoice_date": "2026-03-01",
                        "beneficiary": "ABC Trading Co. Ltd",
                        "applicant": "XYZ Bank Ltd",
                        "amount": "50000.00",
                        "currency": "USD",
                        "goods_description": "Computer components - 1000 units"
                    }
                },
                {
                    "filename": "bill_of_lading.pdf",
                    "document_type": "Bill of Lading",
                    "extracted_data": {
                        "bol_number": "BOL-2026-001",
                        "shipment_date": "2026-02-28",
                        "port_of_loading": "SHANGHAI",
                        "port_of_discharge": "HAMBURG",
                        "vessel_name": "MSC OSCAR",
                        "voyage_number": "MSC123"
                    }
                }
            ],
            "ocr_details": [
                {"filename": "commercial_invoice.pdf", "confidence": 95.5},
                {"filename": "bill_of_lading.pdf", "confidence": 92.3}
            ],
            "average_ocr_confidence": 93.9
        }

    @staticmethod
    def mock_rule_extraction() -> Dict[str, Any]:
        """Generate mock rule extraction response for RuleExtractor operator"""
        return {
            "rules": [
                {
                    "id": "Rule_45A",
                    "field": "45A",
                    "logic": "MUST_MATCH",
                    "text": "COMPUTER COMPONENTS - 1000 UNITS MODEL XYZ-123",
                    "description": "货物描述必须完全匹配"
                },
                {
                    "id": "Rule_46A",
                    "field": "46A",
                    "logic": "MUST_PRESENT",
                    "text": "COMMERCIAL INVOICE IN 3 COPIES, BILL OF LADING, PACKING LIST",
                    "description": "必须提交所有要求的单据"
                },
                {
                    "id": "Rule_44C",
                    "field": "44C",
                    "logic": "MUST_ON_OR_BEFORE",
                    "text": "260331",
                    "description": "装运日期不得晚于规定日期",
                    "value": "2026-03-31"
                },
                {
                    "id": "Rule_31D",
                    "field": "31D",
                    "logic": "VALID_BEFORE",
                    "text": "260430",
                    "description": "单据必须在有效期内提交",
                    "value": "2026-04-30"
                }
            ],
            "lc_number": "LC2026001",
            "issuing_bank": "BANK OF CHINA, SHANGHAI BRANCH"
        }

    @staticmethod
    def mock_risk_scan() -> Dict[str, Any]:
        """Generate mock risk scan response for RiskScanner operator"""
        return {
            "hits": [],
            "risk_level": "low",
            "scanned_count": 3,
            "scan_details": {
                "sanction_lists_checked": ["OFAC_SDN", "UN_SANCTIONS", "EU_SANCTIONS"],
                "ports_checked": ["SHANGHAI", "HAMBURG"],
                "entities": [
                    {"name": "ABC Trading Co. Ltd", "country": "CN", "type": "beneficiary"},
                    {"name": "XYZ Bank Ltd", "country": "DE", "type": "applicant"},
                    {"name": "SHANGHAI", "country": "CN", "type": "port"}
                ]
            }
        }

    @staticmethod
    def mock_generic_response() -> Dict[str, Any]:
        """Generate generic mock response for unknown operators"""
        return {
            "result": "Mock response - DeepSeek API not configured",
            "message": "Running in mock mode. Configure deepseek_api_key for real API calls.",
            "mock_mode": True,
            "operator": "generic"
        }


class DeepSeekClient:
    """
    DeepSeek API client with hybrid mode support.

    Hybrid mode:
    - With API key: Real ChatOpenAI client
    - Without API key: Mock data for testing

    Attributes:
        is_mock_mode: True if running in mock mode (no API key)
        _llm: ChatOpenAI instance (None in mock mode)
    """

    # Operator to mock response mapping
    _MOCK_RESPONSE_MAP = {
        "MultiModalParser": MockResponse.mock_ocr_response,
        "RuleExtractor": MockResponse.mock_rule_extraction,
        "RiskScanner": MockResponse.mock_risk_scan,
    }

    def __init__(self):
        """Initialize DeepSeek client based on settings"""
        self._llm: Optional[ChatOpenAI] = None
        self._is_mock_mode: bool = False
        self._initialize_client()

    def _initialize_client(self) -> None:
        """
        Initialize LLM client based on configuration.

        Sets up ChatOpenAI if API key is configured,
        otherwise runs in mock mode.
        """
        if settings.deepseek_api_key:
            try:
                self._llm = ChatOpenAI(
                    model=settings.deepseek_model,
                    api_key=settings.deepseek_api_key,
                    base_url=settings.deepseek_base_url,
                    temperature=0.0,
                )
                self._is_mock_mode = False
                logger.info(
                    f"DeepSeek client initialized in REAL mode. "
                    f"Model: {settings.deepseek_model}"
                )
            except Exception as e:
                logger.warning(f"Failed to initialize ChatOpenAI: {e}. Falling back to mock mode.")
                self._is_mock_mode = True
        else:
            self._is_mock_mode = True
            logger.info("DeepSeek client initialized in MOCK mode (no API key configured)")

    @property
    def is_mock_mode(self) -> bool:
        """Check if client is running in mock mode"""
        return self._is_mock_mode

    async def generate(
        self,
        prompt: ChatPromptTemplate,
        variables: Dict[str, Any],
        response_format: Any = "text",
        operator_name: str = "generic",
    ) -> Dict[str, Any]:
        """
        Generate response using DeepSeek API or mock data.

        Args:
            prompt: ChatPromptTemplate for formatting messages
            variables: Variables to fill in the prompt template
            response_format: Response format ("text", "json", or {"type": "json_object"})
            operator_name: Name of the calling operator (for mock routing)

        Returns:
            Dict containing the generated response

        Raises:
            Exception: If real API call fails
        """
        # 统一 response_format 格式
        if isinstance(response_format, dict):
            format_type = response_format.get("type", "text")
        else:
            format_type = response_format

        logger.info("=" * 60)
        logger.info(f"🤖 LLM 调用开始 - Operator: {operator_name}")
        logger.info(f"   模式: {'Mock 模式' if self._is_mock_mode else 'Real API 模式'}")
        logger.info(f"   响应格式: {response_format}")

        if self._is_mock_mode:
            result = await self._mock_response(operator_name)
            logger.info(f"✅ Mock 返回 - 键: {list(result.keys())}")
            return result
        else:
            result = await self._real_call(prompt, variables, response_format)
            logger.info(f"✅ API 返回 - 键: {list(result.keys())}")
            return result

    async def _real_call(
        self,
        prompt: ChatPromptTemplate,
        variables: Dict[str, Any],
        response_format: Any,
    ) -> Dict[str, Any]:
        """
        Make real API call to DeepSeek.

        Args:
            prompt: ChatPromptTemplate for formatting messages
            variables: Variables to fill in the prompt template
            response_format: Response format ("text", "json", or {"type": "json_object"})

        Returns:
            Dict containing the API response

        Raises:
            Exception: If API call fails
        """
        # 统一 response_format 格式
        if isinstance(response_format, dict):
            format_type = response_format.get("type", "text")
        else:
            format_type = str(response_format)
        if self._llm is None:
            raise RuntimeError("LLM client not initialized")

        # ========== 输入变量（INFO 级别以便查看）==========
        logger.info("=" * 60)
        logger.info("📤 LLM 输入变量:")
        for key, value in variables.items():
            if isinstance(value, str):
                if len(value) > 300:
                    logger.info(f"  {key}: {value[:300]}... (总长度: {len(value)} 字符)")
                else:
                    logger.info(f"  {key}: {value}")
            elif isinstance(value, dict) or isinstance(value, list):
                import json
                value_str = json.dumps(value, ensure_ascii=False, indent=2)
                if len(value_str) > 300:
                    logger.info(f"  {key}: {value_str[:300]}... (总长度: {len(value_str)} 字符)")
                else:
                    logger.info(f"  {key}: {value_str}")
            else:
                logger.info(f"  {key}: {value}")

        try:
            # Format the prompt with variables
            formatted_prompt: List[BaseMessage] = prompt.format_messages(**variables)

            # ========== 格式化后的 Prompt（INFO 级别）==========
            logger.info("=" * 60)
            logger.info("📤 LLM 格式化后的 Prompt:")
            for i, msg in enumerate(formatted_prompt):
                msg_type = msg.__class__.__name__
                content = msg.content
                if isinstance(content, str) and len(content) > 500:
                    logger.info(f"  [{i+1}/{len(formatted_prompt)}] {msg_type}: {content[:500]}... (总长度: {len(content)} 字符)")
                else:
                    logger.info(f"  [{i+1}/{len(formatted_prompt)}] {msg_type}: {content}")

            # Invoke the LLM
            logger.info("=" * 60)
            logger.info("⏳ 正在调用 DeepSeek API...")
            response = await self._llm.ainvoke(formatted_prompt)

            # ========== LLM 原始返回（INFO 级别）==========
            raw_content = response.content
            logger.info("=" * 60)
            logger.info("📥 LLM 原始返回:")
            if isinstance(raw_content, str) and len(raw_content) > 1000:
                logger.info(f"  内容: {raw_content[:1000]}... (总长度: {len(raw_content)} 字符)")
            else:
                logger.info(f"  内容: {raw_content}")

            # Track token usage if available
            if hasattr(response, 'response_metadata'):
                token_usage = response.response_metadata.get('token_usage', {})
                if token_usage:
                    logger.info(f"  Token 使用: {token_usage}")
                if hasattr(response, 'response_metadata'):
                    logger.info(f"  响应元数据: {response.response_metadata}")

            # Parse result
            if format_type == "json" or format_type == "json_object":
                # Try to parse as JSON
                try:
                    import json
                    import re

                    content = response.content
                    if isinstance(content, str):
                        # 尝试去除 markdown 代码块标记（```json ... ```）
                        json_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
                        json_match = re.search(json_pattern, content, re.DOTALL)
                        if json_match:
                            # 找到代码块，提取其中的 JSON
                            clean_content = json_match.group(1).strip()
                            logger.info(f"   检测到 Markdown 代码块，已提取 JSON 内容")
                            logger.debug(f"   提取的内容长度: {len(clean_content)} 字符")
                            logger.debug(f"   提取的内容前100字符: {clean_content[:100]}")
                        else:
                            # 没有代码块标记，直接使用原内容
                            clean_content = content.strip()
                            logger.info(f"   未检测到 Markdown 代码块，直接解析原内容")

                        logger.info(f"   准备解析的内容长度: {len(clean_content)} 字符")
                        result = json.loads(clean_content)
                    else:
                        result = {"content": str(content)}

                    # ========== 解析后的 JSON 结果（INFO 级别）==========
                    logger.info("=" * 60)
                    logger.info("📥 LLM 解析后的 JSON 结果:")
                    logger.info(f"  结果键列表: {list(result.keys())}")
                    for key, value in result.items():
                        if isinstance(value, dict):
                            logger.info(f"  {key}: <字典> (键: {list(value.keys())[:5]}...)")
                        elif isinstance(value, list):
                            logger.info(f"  {key}: <列表> (长度: {len(value)})")
                        elif isinstance(value, str):
                            if len(value) > 200:
                                logger.info(f"  {key}: \"{value[:200]}...\" (总长度: {len(value)})")
                            else:
                                logger.info(f"  {key}: \"{value}\"")
                        else:
                            logger.info(f"  {key}: {value}")
                except json.JSONDecodeError as e:
                    logger.error("=" * 60)
                    logger.error(f"❌ JSON 解析失败: {e}")
                    logger.error(f"   原始内容: {str(response.content)[:500]}...")
                    result = {"content": str(response.content)}
            else:
                result = {"content": str(response.content)}

            # ========== 最终返回结果摘要 ==========
            logger.info("=" * 60)
            logger.info("✅ LLM 调用完成 - 返回结果摘要:")
            logger.info(f"  返回键列表: {list(result.keys())}")
            if isinstance(result, dict):
                for key, value in result.items():
                    if isinstance(value, dict):
                        logger.info(f"  {key}: <字典，{len(value)} 个键>")
                    elif isinstance(value, list):
                        logger.info(f"  {key}: <列表，{len(value)} 项>")
                    elif isinstance(value, str):
                        logger.info(f"  {key}: <字符串，{len(value)} 字符>")
                    else:
                        logger.info(f"  {key}: <{type(value).__name__}>")
            logger.info("=" * 60)

            return result

        except Exception as e:
            logger.error("=" * 60)
            logger.error(f"❌ DeepSeek API 调用失败: {e}")
            logger.error("=" * 60)
            raise

    async def _mock_response(self, operator_name: str) -> Dict[str, Any]:
        """
        Return mock response based on operator name.

        Args:
            operator_name: Name of the calling operator

        Returns:
            Dict containing the mock response
        """
        mock_func = self._MOCK_RESPONSE_MAP.get(operator_name, MockResponse.mock_generic_response)
        result = mock_func()

        logger.debug(
            f"Returning mock response for operator '{operator_name}'. "
            f"Keys: {list(result.keys())}"
        )

        return result


# Global singleton instance
_deepseek_client: Optional[DeepSeekClient] = None


def get_deepseek_client() -> DeepSeekClient:
    """
    Get the global DeepSeek client instance.

    Creates a new instance if one doesn't exist.

    Returns:
        DeepSeekClient: The global client instance
    """
    global _deepseek_client
    if _deepseek_client is None:
        _deepseek_client = DeepSeekClient()
    return _deepseek_client


def reset_deepseek_client() -> None:
    """
    Reset the global DeepSeek client instance.

    Useful for testing or when configuration changes.
    """
    global _deepseek_client
    _deepseek_client = None
    logger.debug("DeepSeek client instance reset")
