#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MultiModalParser OCR 测试脚本
测试 MultiModalParser 的图片 OCR 功能和文档处理能力

更新日期: 2026-03-18
- 支持多文档测试
- 兼容新的 OCR 结果结构
- 添加详细的调试输出
- 支持命令行参数指定测试目录
- 每个识别结果自动保存为 markdown 文件
- 保存原始 OCR API 返回的文本（送往 DeepSeek 分析前）
- OCR 调用间隔 3 秒

使用方法:
    python test_multimodal_ocr.py                    # 使用默认目录 test_data
    python test_multimodal_ocr.py -d test_data/C01   # 指定测试目录
    python test_multimodal_ocr.py -d my_images -o results  # 指定输入和输出目录

输出文件:
    - ocr_results/                       # MultiModalParser 完整分析结果
    - ocr_results/raw_ocr/               # OCR API 原始返回文本
"""

import asyncio
import sys
import logging
import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import List

# Set UTF-8 encoding for Windows
if sys.platform == "win32":
    import io
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 设置日志级别为 DEBUG，显示所有调试信息
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


def print_separator(title: str = ""):
    """Print visual separator"""
    print("\n" + "=" * 60)
    if title:
        print(f"  {title}")
        print("=" * 60)


def save_result_to_markdown(test_name: str, file_path: str, result, output_dir: str = "ocr_results"):
    """将 OCR 识别结果保存为 markdown 文件"""
    # 创建输出目录
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)

    # 生成文件名（使用时间戳和原文件名）
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    original_name = Path(file_path).stem if file_path else test_name
    filename = f"{test_name}_{original_name}_{timestamp}.md"
    file_full_path = output_path / filename

    # 构建 markdown 内容
    result_data = result.result
    md_content = f"""# OCR 识别结果

**测试名称**: {test_name}
**源文件**: {file_path}
**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

---

## 结果摘要

- **置信度**: {result.confidence:.1f}%
- **Fallback 类型**: {result.fallback_type.value if result.fallback_type else "none"}
- **Cited Rules**: {result.cited_rules}

## 文档解析结果

"""

    # 文档类型
    if "document_type" in result_data:
        md_content += f"- **文档类型**: {result_data.get('document_type', '未知')}\n"

    # 语言
    if "language" in result_data:
        md_content += f"- **语言**: {result_data.get('language', '未知')}\n"

    # OCR 详情
    if "ocr_details" in result_data:
        ocr_details = result_data["ocr_details"]
        md_content += f"""
## OCR 详情

- **平均 OCR 置信度**: {ocr_details.get('average_ocr_confidence', 'N/A')}%
- **OCR 提供者**: {ocr_details.get('provider', 'N/A')}
"""

    # 实体识别
    entities = result_data.get("entities", {})
    if entities:
        md_content += "\n## 识别的实体\n\n"
        for key, value in entities.items():
            if isinstance(value, str) and len(value) > 100:
                value = value[:100] + "..."
            md_content += f"- **{key}**: {value}\n"

    # 提取的文本
    extracted_text = result_data.get("extracted_text", "")
    if extracted_text:
        # 限制文本长度
        if len(extracted_text) > 2000:
            extracted_text = extracted_text[:2000] + "\n\n...(文本过长，已截断)"
        md_content += f"""

## 提取的文本

```
{extracted_text}
```
"""

    # 多文档信息
    if "documents_processed" in result_data:
        md_content += f"""

## 多文档处理

- **处理文档数**: {result_data['documents_processed']}
"""

    # 审计日志
    if result.audit_log:
        md_content += """

## 审计日志

```json
""" + json.dumps(result.audit_log, ensure_ascii=False, indent=2) + """
```
"""

    # 完整结果（JSON 格式）
    md_content += f"""

## 完整结果数据

```json
{json.dumps(result_data, ensure_ascii=False, indent=2)}
```

---

*本报告由 MultiModalParser 自动生成*
"""

    # 写入文件
    with open(file_full_path, "w", encoding="utf-8") as f:
        f.write(md_content)

    print(f"💾 结果已保存到: {file_full_path}")
    return str(file_full_path)


def save_raw_ocr_result(file_path: str, ocr_result, output_dir: str = "ocr_results"):
    """将原始 OCR 结果保存为 markdown 文件"""
    # 创建输出目录的子目录
    raw_output_path = Path(output_dir) / "raw_ocr"
    raw_output_path.mkdir(exist_ok=True, parents=True)

    # 生成文件名（使用时间戳和原文件名）
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    original_name = Path(file_path).stem
    filename = f"raw_ocr_{original_name}_{timestamp}.md"
    file_full_path = raw_output_path / filename

    # 构建 markdown 内容
    md_content = f"""# 原始 OCR 识别结果

**源文件**: {file_path}
**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

---

## OCR 结果摘要

- **OCR 提供者**: {ocr_result.provider}
- **置信度**: {ocr_result.confidence:.1f}%
- **页数**: {ocr_result.pages}
- **文本长度**: {len(ocr_result.text)} 字符

## OCR 元数据

```json
{json.dumps(ocr_result.metadata, ensure_ascii=False, indent=2)}
```

## 原始识别文本

```
{ocr_result.text}
```

---

*本报告包含 OCR API 返回的原始文本，未经 DeepSeek 分析和实体抽取*
"""

    # 写入文件
    with open(file_full_path, "w", encoding="utf-8") as f:
        f.write(md_content)

    print(f"💾 原始 OCR 结果已保存到: {file_full_path}")
    return str(file_full_path)


def list_test_images(directory: str = "test_data") -> List[Path]:
    """列出指定目录中的测试图片"""
    test_dir = Path(directory)
    images = []

    if test_dir.exists():
        for ext in [".png", ".jpg", ".jpeg", ".pdf"]:
            images.extend(test_dir.glob(f"*{ext}"))
        # 按文件名排序
        images.sort(key=lambda x: x.name)

    return images


async def test_single_document(file_path: str, output_dir: str = "ocr_results"):
    """测试单个文档处理"""
    print_separator(f"测试单个文档: {file_path}")

    # 1. 直接调用 OCR 客户端获取原始结果
    print(f"\n📌 第一步：获取原始 OCR 结果")
    from app.utils.ocr_client import get_ocr_client

    ocr_client = get_ocr_client()
    print(f"   OCR Provider: {ocr_client.provider_name}")
    print(f"   Mock 模式: {ocr_client.is_mock_mode()}")

    print(f"\n⏳ 正在调用 OCR API...")
    raw_ocr_result = await ocr_client.extract_text(file_path)

    print(f"\n✅ OCR 完成")
    print(f"   文本长度: {len(raw_ocr_result.text)} 字符")
    print(f"   置信度: {raw_ocr_result.confidence:.1f}%")

    # 保存原始 OCR 结果
    save_raw_ocr_result(file_path, raw_ocr_result, output_dir)

    # 2. 调用 MultiModalParser 进行完整处理
    print(f"\n📌 第二步：MultiModalParser 完整处理")
    from app.operator_sdk.operators.multimodal_parser import MultiModalParser
    from app.operator_sdk.base_operator import OperatorInput

    parser = MultiModalParser()

    print(f"   输入类型: 图片文件 (会触发 OCR)")
    print(f"   OCR Provider: {parser.ocr_client.provider_name}")
    print(f"   Mock 模式: {parser.ocr_client.is_mock_mode()}")

    test_input = OperatorInput(
        task_id="test_ocr_single",
        trace_id="trace_001",
        payload={"document": file_path}  # 单个文档
    )

    print(f"\n⏳ 正在处理...")
    result = await parser.execute(test_input)

    print(f"\n✅ 处理完成")
    print(f"📊 置信度: {result.confidence:.1f}%")
    print(f"📊 Fallback: {result.fallback_type}")
    print(f"📊 Cited Rules: {result.cited_rules}")

    # 显示审计日志
    if result.audit_log:
        print(f"\n📋 审计日志:")
        for key, value in result.audit_log.items():
            if key == "individual_results" and isinstance(value, list):
                print(f"   {key}: [{len(value)} items]")
                for idx, item in enumerate(value[:3], 1):  # 只显示前3个
                    print(f"      [{idx}] 文件: {item.get('file', 'N/A')}")
                    print(f"          置信度: {item.get('confidence', 'N/A')}%")
                    print(f"          元数据: {item.get('metadata', {})}")
            else:
                print(f"   {key}: {value}")

    # 显示解析结果
    print(f"\n📄 解析结果:")
    print("-" * 40)

    result_data = result.result

    # 多文档信息（如果有的话）
    if "documents_processed" in result_data:
        print(f"处理文档数: {result_data['documents_processed']}")

    # OCR 详情
    if "ocr_details" in result_data:
        ocr_details = result_data["ocr_details"]
        print(f"平均 OCR 置信度: {ocr_details.get('average_ocr_confidence', 'N/A')}%")
        print(f"OCR 提供者: {ocr_details.get('provider', 'N/A')}")

    # 文档类型
    doc_type = result_data.get("document_type", "未知")
    print(f"文档类型: {doc_type}")

    # 实体识别
    entities = result_data.get("entities", {})
    if entities:
        print(f"\n识别的实体:")
        for key, value in entities.items():
            if isinstance(value, str) and len(value) > 50:
                value = value[:50] + "..."
            print(f"   {key}: {value}")

    # 语言
    language = result_data.get("language", "未知")
    print(f"\n语言: {language}")

    print("-" * 40)

    # 保存结果到 markdown 文件
    save_result_to_markdown("single", file_path, result, output_dir)

    return result


async def test_multiple_documents(image_files: List[Path], output_dir: str = "ocr_results"):
    """测试多文档处理（新增功能）"""
    if len(image_files) < 2:
        print("\n⚠️  跳过多文档测试（需要至少2个图片文件）")
        return

    print_separator(f"测试多文档处理 ({len(image_files)} 个文件)")

    from app.operator_sdk.operators.multimodal_parser import MultiModalParser
    from app.operator_sdk.base_operator import OperatorInput

    parser = MultiModalParser()

    # 准备文档列表
    documents = [{"path": str(img)} for img in image_files]

    test_input = OperatorInput(
        task_id="test_ocr_multi",
        trace_id="trace_002",
        payload={"documents": documents}  # 多文档格式
    )

    print(f"📌 输入类型: 多文档列表 ({len(documents)} 个文件)")
    print(f"📌 OCR Provider: {parser.ocr_client.provider_name}")
    print(f"📌 Mock 模式: {parser.ocr_client.is_mock_mode()}")

    print(f"\n📋 文件列表:")
    for idx, doc in enumerate(documents, 1):
        print(f"   {idx}. {doc.get('path', doc)}")

    print(f"\n⏳ 正在处理...")
    result = await parser.execute(test_input)

    print(f"\n✅ 处理完成")
    print(f"📊 置信度: {result.confidence:.1f}%")
    print(f"📊 Fallback: {result.fallback_type}")

    # 显示审计日志
    if result.audit_log:
        print(f"\n📋 审计日志:")
        for key, value in result.audit_log.items():
            if key == "individual_results" and isinstance(value, list):
                print(f"   {key}: [{len(value)} items]")
                for idx, item in enumerate(value, 1):
                    print(f"      [{idx}/{len(value)}] {item.get('file', 'N/A')}")
                    print(f"          置信度: {item.get('confidence', 'N/A')}%")
            else:
                print(f"   {key}: {value}")

    # 显示解析结果摘要
    result_data = result.result
    print(f"\n📄 解析结果摘要:")
    print("-" * 40)

    if "documents_processed" in result_data:
        print(f"处理文档数: {result_data['documents_processed']}")

    if "ocr_details" in result_data:
        ocr_details = result_data["ocr_details"]
        print(f"平均 OCR 置信度: {ocr_details.get('average_ocr_confidence', 'N/A')}%")

    print("-" * 40)

    # 保存结果到 markdown 文件
    save_result_to_markdown("multi", ",".join(str(img) for img in image_files), result, output_dir)


async def test_with_text_input(output_dir: str = "ocr_results"):
    """使用纯文本测试（不触发 OCR）"""
    print_separator("测试纯文本输入（不触发 OCR）")

    from app.operator_sdk.operators.multimodal_parser import MultiModalParser
    from app.operator_sdk.base_operator import OperatorInput

    parser = MultiModalParser()

    test_text = """
    商业发票

    发票号码: INV-2026-001
    发票日期: 2026-03-12
    受益人: ABC Trading Co. Ltd
    申请人: XYZ Bank Ltd

    金额: USD 50,000.00
    货物描述: Computer components - 1000 units
    """

    print(f"📌 输入类型: 纯文本 (不触发 OCR)")
    print(f"📌 文本长度: {len(test_text)} 字符")

    test_input = OperatorInput(
        task_id="test_text_001",
        trace_id="trace_002",
        payload={"document": test_text}
    )

    print(f"\n⏳ 正在处理...")
    result = await parser.execute(test_input)

    print(f"\n✅ 处理完成")
    print(f"📊 置信度: {result.confidence:.1f}%")

    result_data = result.result
    print(f"📄 文档类型: {result_data.get('document_type', '未知')}")
    print(f"📄 语言: {result_data.get('language', '未知')}")

    if result.audit_log:
        print(f"📋 OCR Provider: {result.audit_log.get('ocr_provider', 'none')}")

    # 保存结果到 markdown 文件
    save_result_to_markdown("text_input", "纯文本测试", result, output_dir)

    return result


async def main():
    """主测试流程"""
    # 解析命令行参数
    parser = argparse.ArgumentParser(
        description="MultiModalParser OCR 测试脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python test_multimodal_ocr.py                    # 使用默认目录 test_data
  python test_multimodal_ocr.py -d test_data/C01   # 指定测试目录
  python test_multimodal_ocr.py -d my_images -o results  # 指定输入和输出目录
        """
    )
    parser.add_argument(
        "-d", "--directory",
        type=str,
        default="test_data",
        help="包含测试图片的目录路径（默认: test_data）"
    )
    parser.add_argument(
        "-o", "--output",
        type=str,
        default="ocr_results",
        help="保存结果的目录路径（默认: ocr_results）"
    )

    args = parser.parse_args()

    print_separator("MultiModalParser OCR 测试")

    # 检查配置
    from app.config import settings
    print(f"📌 当前 OCR Provider: {settings.ocr_provider}")
    print(f"📌 测试目录: {args.directory}")
    print(f"📌 结果输出目录: {args.output}")

    # 列出可用的测试图片
    print_separator("可用的测试图片")
    images = list_test_images(args.directory)

    if not images:
        print(f"❌ 未找到测试图片（目录: {args.directory}）")
        print("💡 请将图片文件放到指定目录")
        print("   支持格式: .png, .jpg, .jpeg, .pdf")
        print("\n💡 使用 -d 参数指定目录: python test_multimodal_ocr.py -d <目录名>")
        return

    for i, img in enumerate(images, 1):
        print(f"  {i}. {img}")

    print("\n" + "=" * 60)

    # OCR 调用间隔（秒）
    # 注意：每个图片会调用两次 OCR（原始结果 + MultiModalParser 内部调用）
    OCR_DELAY = 3

    # 单文档测试 - 逐个测试每个图片
    print_separator("单文档测试")
    for i, img in enumerate(images, 1):
        print(f"\n[{i}/{len(images)}] 处理文件: {img.name}")
        print(f"   ⏱️  每个图片包含 2 次 OCR 调用（原始结果 + MultiModalParser）")
        await test_single_document(str(img), args.output)
        if i < len(images):
            print(f"\n⏸️  等待 {OCR_DELAY} 秒后继续...")
            await asyncio.sleep(OCR_DELAY)

    # 多文档测试 - 测试所有图片（需要至少2个）
    if len(images) >= 2:
        print(f"\n⏸️  等待 {OCR_DELAY} 秒后继续多文档测试...")
        await asyncio.sleep(OCR_DELAY)
        await test_multiple_documents(images, args.output)

    # 测试纯文本输入
    print(f"\n⏸️  等待 {OCR_DELAY} 秒后继续文本测试...")
    await asyncio.sleep(OCR_DELAY)
    await test_with_text_input(args.output)

    print_separator("测试完成")
    print(f"✅ 所有测试完成！")
    print(f"💾 结果已保存到: {args.output}/")


if __name__ == "__main__":
    asyncio.run(main())
