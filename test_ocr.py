#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OCR Provider Test Script

Tests ZhipuAI provider (PaddleOCR 已废弃，v1.1.0 起不在默认镜像中)。
"""

import asyncio
import sys
import tempfile
from pathlib import Path

# Set UTF-8 encoding for Windows
if sys.platform == "win32":
    import io
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from app.utils.ocr_client import OCRClient, get_ocr_client
from app.utils.ocr_providers.zhipuai import ZhipuAIProvider

# PaddleOCR 已废弃，需手动启用：见 app/utils/ocr_client.py 顶部说明
PADDLEOCR_AVAILABLE = False
try:
    from app.utils.ocr_providers.paddleocr import PaddleOCRProvider  # noqa: F401
    PADDLEOCR_AVAILABLE = True
except ImportError:
    PaddleOCRProvider = None  # type: ignore


# Test file name (uses mock mode if file doesn't exist)
TEST_FILE = "test_invoice.png"


def print_separator(title: str = ""):
    """Print visual separator"""
    print("\n" + "=" * 60)
    if title:
        print(f"  {title}")
        print("=" * 60)


async def test_paddleocr_direct():
    """Test PaddleOCR provider directly（v1.1.0 起已废弃，默认跳过）"""
    print_separator("Testing PaddleOCR Provider Directly")

    if not PADDLEOCR_AVAILABLE or PaddleOCRProvider is None:
        print("⏭️  PaddleOCR 未启用（默认跳过）")
        print("   如需测试，请按 app/utils/ocr_client.py 顶部说明启用。")
        return

    provider = PaddleOCRProvider()

    print(f"📌 Provider: {provider.provider_name}")
    print(f"📌 Mock mode: {provider.is_mock_mode}")

    # Test with mock result (not async)
    result = provider._mock_result(TEST_FILE)

    print(f"\n📄 Extracted text ({len(result.text)} chars):")
    print("-" * 40)
    print(result.text[:300] + "..." if len(result.text) > 300 else result.text)
    print("-" * 40)
    print(f"📊 Confidence: {result.confidence:.1f}%")
    print(f"📊 Provider: {result.provider}")
    print(f"📊 Metadata: {result.metadata}")


async def test_zhipuai_direct():
    """Test ZhipuAI provider directly"""
    print_separator("Testing ZhipuAI Provider Directly")

    # Import settings to check API key
    from app.config import settings

    provider = ZhipuAIProvider(api_key=settings.zhipu_api_key)

    print(f"📌 Provider: {provider.provider_name}")
    print(f"📌 Mock mode: {provider.is_mock_mode}")

    if provider.is_mock_mode:
        print("⚠️ ZhipuAI not configured (no API key), testing in mock mode")

    # Use mock result for testing (not async)
    result = provider._mock_result(TEST_FILE)

    print(f"\n📄 Extracted text ({len(result.text)} chars):")
    print("-" * 40)
    print(result.text[:300] + "..." if len(result.text) > 300 else result.text)
    print("-" * 40)
    print(f"📊 Confidence: {result.confidence:.1f}%")
    print(f"📊 Provider: {result.provider}")
    print(f"📊 Metadata: {result.metadata}")


async def test_ocr_client():
    """Test unified OCR client"""
    print_separator("Testing Unified OCR Client")

    # Import settings to check configured provider
    from app.config import settings

    print(f"📌 Configured provider: {settings.ocr_provider}")

    client = get_ocr_client()

    print(f"📌 Active provider: {client.provider_name}")
    print(f"📌 Mock mode: {client.is_mock_mode()}")

    # Use provider's mock result directly for testing (not async)
    result = client.provider._mock_result(TEST_FILE)

    print(f"\n📄 Extracted text ({len(result.text)} chars):")
    print("-" * 40)
    print(result.text[:300] + "..." if len(result.text) > 300 else result.text)
    print("-" * 40)
    print(f"📊 Confidence: {result.confidence:.1f}%")
    print(f"📊 Provider: {result.provider}")
    print(f"📊 Metadata: {result.metadata}")


async def test_multimodal_parser_integration():
    """Test MultiModalParser integration with OCR"""
    print_separator("Testing MultiModalParser Integration")

    from app.operator_sdk.operators.multimodal_parser import MultiModalParser
    from app.operator_sdk.base_operator import OperatorInput

    parser = MultiModalParser()

    # Test with plain text (doesn't require file)
    test_document = """
    商业发票
    发票号码: INV-2026-001
    发票日期: 2026-03-01
    受益人: ABC Trading Co. Ltd
    申请人: XYZ Bank Ltd
    金额: USD 50,000.00
    货物描述: Computer components - 1000 units
    """

    test_input = OperatorInput(
        task_id="test_task_001",
        trace_id="test_trace_001",
        payload={"document": test_document}
    )

    print("📌 Input: Plain text (no OCR required)")
    print(f"📌 Text length: {len(test_document)} chars")

    result = await parser.execute(test_input)

    print(f"\n✅ Execution complete")
    print(f"📊 Confidence: {result.confidence:.1f}%")
    print(f"📊 Fallback: {result.fallback_type}")
    print(f"📊 Cited rules: {result.cited_rules}")

    if result.audit_log:
        print(f"\n📋 Audit Log:")
        for key, value in result.audit_log.items():
            print(f"   {key}: {value}")

    print(f"\n📄 Result keys: {list(result.result.keys())}")


async def main():
    """Main test runner"""
    print_separator("OCR Provider Test Suite")

    tests = [
        ("1. PaddleOCR Direct", test_paddleocr_direct),
        ("2. ZhipuAI Direct", test_zhipuai_direct),
        ("3. OCR Client", test_ocr_client),
        ("4. MultiModalParser Integration", test_multimodal_parser_integration),
    ]

    for name, test_func in tests:
        print(f"\n{'=' * 60}")
        print(f"Running: {name}")
        print("=" * 60)
        try:
            await test_func()
            print(f"✅ {name} - PASSED")
        except Exception as e:
            print(f"❌ {name} - FAILED: {e}")

    print_separator("All Tests Complete")


if __name__ == "__main__":
    asyncio.run(main())
