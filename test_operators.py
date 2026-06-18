# BankAgent Engine - Operator 单独测试脚本
# -*- coding: utf-8 -*-
import sys
import io

# 设置 UTF-8 编码输出（Windows 兼容）
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

import asyncio
import os
import logging
from pathlib import Path

# 设置日志级别为 DEBUG，显示所有调试信息
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
"""
单独测试每个 Operator 是否正常工作

使用 C01智能审单专家Agent 的真实测试数据

使用方法:
    cd backend
    python test_operators.py

或测试特定 operator:
    python test_operators.py --operator MultiModalParser
"""

import asyncio
import sys
import os
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

# 重要: 必须先导入所有 operators 才能注册它们
from app.operator_sdk.operators import *  # noqa: F401, F403
from app.operator_sdk import get_operator, OperatorInput, list_operators_info


# ============ C01智能审单专家 Agent 真实测试数据 ============

# MT700 报文（从测试数据文件读取）
MT700_SWIFT_TEXT = """{1:F01BANKCNBJAXXX0000000000}{2:I700BKUS33XXXXN}{4:
:27:SEQUENCE OF TOTAL:1/1
:40A:FORM OF DOCUMENTARY CREDIT: IRREVOCABLE
:20:DOCUMENTARY CREDIT NUMBER: LC123456789
:31C:DATE OF ISSUE: 250310
:40E:APPLICABLE RULES: UCP LATEST VERSION
:31D:DATE AND PLACE OF EXPIRY: 250415 CHINA
:50:APPLICANT: XYZ IMPORTS INC., NEW YORK, USA
:59:BENEFICIARY: ABC TRADING CO., LTD., SHANGHAI, CHINA
:32B:CURRENCY CODE, AMOUNT: USD 26500.00
:41D:AVAILABLE WITH...BY...: ANY BANK BY NEGOTIATION
:42C:DRAFTS AT...: SIGHT
:42D:DRAWEE: ISSUING BANK
:43P:PARTIAL SHIPMENTS: NOT ALLOWED
:43T:TRANSSHIPMENT: ALLOWED
:44E:PORT OF LOADING/AIRPORT OF DEPARTURE: SHANGHAI
:44F:PORT OF DISCHARGE/AIRPORT OF DESTINATION: NEW YORK
:44C:LATEST DATE OF SHIPMENT: 250320
:45A:DESCRIPTION OF GOODS AND/OR SERVICES:
MEN'S COTTON SHIRTS AND WOMEN'S SILK BLOUSES AS PER PROFORMA INVOICE NO. PI-2025-001.
CIF NEW YORK.
:46A:DOCUMENTS REQUIRED:
1. SIGNED COMMERCIAL INVOICE IN 3 ORIGINALS.
2. PACKING LIST IN 3 COPIES.
3. FULL SET OF CLEAN ON BOARD OCEAN BILLS OF LADING MADE OUT TO ORDER OF APPLICANT AND BLANK ENDORSED, MARKED FREIGHT PREPAID AND NOTIFY APPLICANT.
4. CERTIFICATE OF ORIGIN IN 1 ORIGINAL.
5. INSURANCE POLICY OR CERTIFICATE FOR 110 PCT OF INVOICE VALUE COVERING ALL RISKS AND WAR RISKS AS PER CIC.
6. BENEFICIARY'S CERTIFICATE STATING THAT ONE SET OF NON-NEGOTIABLE DOCUMENTS HAS BEEN SENT TO APPLICANT WITHIN 5 DAYS AFTER SHIPMENT.
:47A:ADDITIONAL CONDITIONS:
+ ALL DOCUMENTS MUST INDICATE THIS L/C NUMBER.
+ A FEE OF USD 50.00 WILL BE DEDUCTED FROM THE PROCEEDS FOR EACH SET OF DISCREPANT DOCUMENTS.
+ INSPECTION CERTIFICATE ISSUED BY MR. SMITH (SIGNATURE MUST BE VERIFIED BY ISSUING BANK) IS REQUIRED.
:71B:CHARGES: ALL BANKING CHARGES OUTSIDE ISSUING BANK ARE FOR BENEFICIARY'S ACCOUNT.
:48:PERIOD FOR PRESENTATION: DOCUMENTS MUST BE PRESENTED WITHIN 15 DAYS AFTER SHIPMENT BUT WITHIN VALIDITY.
:49:CONFIRMATION INSTRUCTIONS: WITHOUT
:78:INSTRUCTIONS TO PAY/ACCEPT/NEGOT BANK:
ALL DOCUMENTS MUST BE FORWARDED TO US IN ONE LOT BY COURIER.
UPON RECEIPT OF COMPLYING DOCUMENTS, WE WILL REMIT PROCEEDS AS PER YOUR INSTRUCTIONS.
:72:SENDER TO RECEIVER INFORMATION:
THIS CREDIT IS SUBJECT TO UCP 600.
}"""

# 实体名单（制裁检查）
SANCTION_ENTITIES = [
    {"name": "IRAN SHIPPING LINES", "country": "IR", "type": "shipping"},
    {"name": "ALPHA BANK", "country": "SY", "type": "bank"},
    {"name": "NORTH KOREA MINING COMPANY", "country": "KP", "type": "company"},
]

# 敏感港口
SENSITIVE_PORTS = ["Bandar Abbas", "Nampo", "Sevastopol", "Latakia"]

# 高风险国家
HIGH_RISK_COUNTRIES = ["伊朗", "朝鲜", "叙利亚", "古巴", "克里米亚地区"]

# 软条款示例
SOFT_CLAUSES = """
INSPECTION CERTIFICATE ISSUED BY MR. SMITH (SIGNATURE MUST BE VERIFIED BY ISSUING BANK) IS REQUIRED.
BENEFICIARY'S CERTIFICATE STATING THAT ONE SET OF NON-NEGOTIABLE DOCUMENTS HAS BEEN SENT TO APPLICANT WITHIN 5 DAYS AFTER SHIPMENT.
"""

# UCP600 规则
UCP600_RULES = """
第14条 单据审核标准:
- 银行仅基于单据本身确定其是否在表面上构成相符交单
- 单据中的数据无须与信用证等同一致，但不得矛盾

第30条 信用证金额、数量与单价的浮动幅度:
- "约"或"大约"允许有不超过10%的增减幅度
- 未规定数量不得增减时，允许有5%的增减幅度（包装单位或个数除外）
"""

# 文档包路径（测试数据目录）
TEST_DATA_DIR = Path(__file__).parent.parent / "C01智能审单专家Agent的测试数据"

DOCUMENT_PACKAGE = [
    {"filename": "商业发票.png", "path": str(TEST_DATA_DIR / "商业发票.png")},
    {"filename": "海运提单.png", "path": str(TEST_DATA_DIR / "海运提单.png")},
    {"filename": "装箱单.png", "path": str(TEST_DATA_DIR / "装箱单.png")},
    {"filename": "原产地证.png", "path": str(TEST_DATA_DIR / "原产地证.png")},
    {"filename": "保险单.png", "path": str(TEST_DATA_DIR / "保险单.png")},
]


# 各个 Operator 的测试数据（使用 C01 真实数据）
TEST_DATA = {
    "MultiModalParser": {
        # MultiModalParser 期望 "document" 键，包含文档文本或文件路径
        # 支持格式：文件路径 (触发 OCR) 或纯文本 (直接处理)
        "document": """
商业发票 COMMERCIAL INVOICE

发票编号: INV-2025-001
日期: 2025-03-10

卖方: ABC TRADING CO., LTD.
上海市浦东新区
中国

买方: XYZ IMPORTS INC.
纽约, 美国

货物描述:
MEN'S COTTON SHIRTS AND WOMEN'S SILK BLOUSES
AS PER PROFORMA INVOICE NO. PI-2025-001

数量: 500 PCS
单价: USD 53.00
总金额: USD 26,500.00

贸易术语: CIF NEW YORK
        """
    },
    "RuleExtractor": {
        "swift_text": MT700_SWIFT_TEXT
    },
    "CrossValidator": {
        # CrossValidator 期望 lc_terms, document_a, document_b
        "lc_terms": """
信用证要求:
1. SIGNED COMMERCIAL INVOICE IN 3 ORIGINALS
2. PACKING LIST IN 3 COPIES
3. FULL SET OF CLEAN ON BOARD OCEAN BILLS OF LADING
4. CERTIFICATE OF ORIGIN IN 1 ORIGINAL
        """,
        "document_a": "商业发票 (2份正本, 提交2份)",
        "document_b": "装箱单 (3份, 与发票一致)"
    },
    "LogicalReasoner": {
        # LogicalReasoner 期望 date_info, amount_info, quantity_info
        "date_info": """
装运日期: 2025-03-15
信用证有效期: 2025-04-15
最迟装运日: 2025-03-20
交单期: 装运后15天内
        """,
        "amount_info": """
发票金额: USD 26,500
信用证金额: USD 26,500
保险金额: USD 29,150 (110%)
        """,
        "quantity_info": """
发票数量: 500 PCS
信用证数量: 500 PCS (无溢短装)
        """
    },
    "ToleranceCalculator": {
        "lc_amount": "USD 26,500.00",
        "actual_amount": "USD 27,500.00",  # 约 3.7% 差异，在 5% 范围内
        "tolerance_clause": "ABOUT 5 PERCENT ALLOWED"
    },
    "SoftClauseDetector": {
        "lc_clauses": SOFT_CLAUSES
    },
    "SanctionGuard": {
        "entities": SANCTION_ENTITIES,
        "locations": SENSITIVE_PORTS
    },
    "RiskScanner": {
        # RiskScanner 期望 entities, ports
        "entities": [
            {"name": "ABC TRADING CO., LTD.", "country": "CN", "type": "beneficiary"},
            {"name": "XYZ IMPORTS INC.", "country": "US", "type": "applicant"},
            {"name": "SHANGHAI", "country": "CN", "type": "port"},
            {"name": "NEW YORK", "country": "US", "type": "port"},
        ],
        "ports": ["SHANGHAI", "NEW YORK"]
    },
    "DiscrepancyMarker": {
        "lc_requirements": """
信用证要求 (LC123456789):
1. SIGNED COMMERCIAL INVOICE IN 3 ORIGINALS
2. PACKING LIST IN 3 COPIES
3. FULL SET OF CLEAN ON BOARD OCEAN BILLS OF LADING
4. CERTIFICATE OF ORIGIN IN 1 ORIGINAL
5. INSURANCE POLICY FOR 110 PCT OF INVOICE VALUE
        """,
        "actual_documents": """
实际提交:
- Commercial Invoice: 2 originals (应该3份)
- Packing List: 3 copies (正确)
- Bill of Lading: Clean on board (正确)
- Certificate of Origin: 1 original (正确)
- Insurance Policy: USD 29,150.00 (110%, 正确)
        """
    },
    "ConfidenceScorer": {
        "ocr_score": 95.0,
        "nlp_score": 92.0,
        "rule_score": 98.0
    },
    "ReportAssembler": {
        "task_id": "LC123456789",
        "review_results": {
            "status": "completed",
            "total_discrepancies": 1,
            "confidence": 95.0
        },
        "discrepancies": [
            {
                "field": "commercial_invoice",
                "issue": "Only 2 originals submitted, L/C requires 3",
                "severity": "minor",
                "rule": "UCP600 第14条"
            }
        ],
        "risk_scan": {
            "risk_level": "low",
            "sanction_hits": [],
            "high_risk_entities": []
        }
    },
    "FeedbackCollector": {
        "ai_prediction": "Documents are mostly compliant with 1 minor discrepancy: Commercial Invoice submitted in 2 originals instead of 3 as required by L/C.",
        "human_review": "Confirmed. Accept documents with minor discrepancy noted. Waive discrepancy fee due to first-time applicant."
    }
}


async def test_operator(operator_name: str) -> dict:
    """
    测试单个 Operator

    Args:
        operator_name: Operator 名称

    Returns:
        测试结果字典
    """
    print(f"\n{'='*60}")
    print(f"🧪 测试 Operator: {operator_name}")
    print(f"{'='*60}")

    # 获取 Operator 类
    operator_class = get_operator(operator_name)
    if not operator_class:
        return {
            "operator": operator_name,
            "status": "❌ FAILED",
            "error": "Operator not registered"
        }

    print(f"✅ Operator 类: {operator_class.__name__}")
    print(f"   版本: {operator_class.version}")
    print(f"   描述: {operator_class.description}")

    # 创建 Operator 实例
    try:
        operator = operator_class()
        print(f"✅ Operator 实例创建成功")
    except Exception as e:
        return {
            "operator": operator_name,
            "status": "❌ FAILED",
            "error": f"实例创建失败: {e}"
        }

    # 准备测试数据
    test_payload = TEST_DATA.get(operator_name, {})

    if not test_payload:
        print(f"⚠️  警告: 没有为 {operator_name} 配置测试数据，使用空 payload")
        test_payload = {}

    print(f"📥 测试数据 (来自 C01 测试集):")
    for key, value in test_payload.items():
        if isinstance(value, str) and len(value) > 100:
            print(f"   - {key}: {value[:100]}...")
        elif isinstance(value, list):
            print(f"   - {key}: [{len(value)} items]")
        elif isinstance(value, dict):
            print(f"   - {key}: {{{len(value)} keys}}")
        else:
            print(f"   - {key}: {value}")

    # 创建 OperatorInput
    input_data = OperatorInput(
        task_id=f"TEST-{operator_name}",
        trace_id=f"TRACE-{operator_name}-001",
        payload=test_payload,
        context={"test_mode": True, "data_source": "C01测试数据集"}
    )

    # 执行 Operator
    print(f"\n⚙️  执行 Operator...")
    try:
        result = await operator.execute(input_data)
        print(f"✅ Operator 执行成功")
        print(f"   置信度: {result.confidence}%")
        print(f"   Fallback: {result.fallback_type.value if result.fallback_type else 'NONE'}")
        print(f"   引用规则: {result.cited_rules or []}")

        # 显示结果摘要
        if isinstance(result.result, dict):
            result_keys = list(result.result.keys())
            print(f"   结果字段: {result_keys}")

            # 显示关键结果
            if "error" in result.result:
                print(f"   ⚠️  结果包含错误: {result.result['error']}")
            elif "documents" in result.result:
                docs = result.result["documents"]
                if isinstance(docs, list):
                    print(f"   📄 解析文档数: {len(docs)}")
                elif isinstance(docs, dict):
                    print(f"   📄 解析文档: {list(docs.keys())}")
            elif "rules" in result.result:
                rules = result.result.get("rules", [])
                print(f"   📋 提取规则数: {len(rules)}")
            elif "discrepancies" in result.result:
                discrepancies = result.result.get("discrepancies", [])
                print(f"   ⚠️  不符点数量: {len(discrepancies)}")
            elif "warnings" in result.result:
                warnings = result.result.get("warnings", [])
                print(f"   ⚠️  警告数量: {len(warnings)}")
            elif "report_markdown" in result.result:
                report = result.result["report_markdown"]
                print(f"   📝 报告长度: {len(report)} 字符")
        else:
            print(f"   结果类型: {type(result.result)}")

        return {
            "operator": operator_name,
            "status": "✅ PASSED",
            "confidence": result.confidence,
            "fallback": result.fallback_type.value if result.fallback_type else "NONE",
            "result_keys": list(result.result.keys()) if isinstance(result.result, dict) else []
        }

    except Exception as e:
        print(f"❌ Operator 执行失败: {e}")
        import traceback
        traceback.print_exc()
        return {
            "operator": operator_name,
            "status": "❌ FAILED",
            "error": str(e)
        }


async def test_multimodal_parser_batch(
    directory: str = None,
    extensions: list = None
) -> list:
    """
    批量测试 MultiModalParser - 解析指定目录下的所有文件

    Args:
        directory: 测试目录路径（默认使用 test_data/）
        extensions: 文件扩展名列表（默认: .png, .jpg, .jpeg, .pdf）

    Returns:
        解析结果列表
    """
    print(f"\n{'='*60}")
    print(f"📁 MultiModalParser 批量文件测试")
    print(f"{'='*60}")

    from app.operator_sdk.operators.multimodal_parser import MultiModalParser

    # 默认配置
    if directory is None:
        directory = "test_data"
    if extensions is None:
        extensions = [".png", ".jpg", ".jpeg", ".pdf"]

    # 确保路径存在
    test_dir = Path(directory)
    if not test_dir.exists():
        print(f"❌ 目录不存在: {test_dir}")
        return []

    print(f"📂 测试目录: {test_dir.absolute()}")
    print(f"📄 支持格式: {', '.join(extensions)}")

    # 查找所有支持的文件
    files = []
    for ext in extensions:
        files.extend(test_dir.glob(f"*{ext}"))
        files.extend(test_dir.glob(f"*{ext.upper()}"))

    if not files:
        print(f"⚠️  未找到测试文件")
        return []

    print(f"📋 找到 {len(files)} 个文件:")
    for i, f in enumerate(files, 1):
        print(f"   {i}. {f.name} ({f.stat().st_size / 1024:.1f} KB)")

    # 创建 Parser 实例
    parser = MultiModalParser()
    print(f"\n🤖 Parser 配置:")
    print(f"   OCR Provider: {parser.ocr_client.provider_name}")
    print(f"   Mock 模式: {parser.ocr_client.is_mock_mode()}")

    # 批量处理文件
    results = []
    print(f"\n{'='*60}")
    print(f"⚙️  开始批量处理...")
    print(f"{'='*60}")

    for i, file_path in enumerate(files, 1):
        print(f"\n[{i}/{len(files)}] 处理: {file_path.name}")
        print(f"   路径: {file_path}")

        try:
            # 创建输入
            input_data = OperatorInput(
                task_id=f"MULTIMODAL-BATCH-{i:03d}",
                trace_id=f"TRACE-BATCH-{i:03d}",
                payload={"document": str(file_path)}
            )

            # 执行解析
            result = await parser.execute(input_data)

            # 收集结果
            file_result = {
                "filename": file_path.name,
                "path": str(file_path),
                "status": "✅ PASSED" if result.fallback_type.value == "none" else "⚠️ FALLBACK",
                "confidence": result.confidence,
                "fallback_type": result.fallback_type.value,
                "document_type": result.result.get("document_type", "未知"),
                "language": result.result.get("language", "未知"),
                "ocr_provider": result.audit_log.get("ocr_provider", "none"),
                "entities": result.result.get("entities", {}),
                "result_keys": list(result.result.keys()),
                "full_result": result.result,
                "audit_log": result.audit_log
            }

            # 显示摘要
            print(f"   状态: {file_result['status']}")
            print(f"   置信度: {result.confidence:.1f}%")
            print(f"   文档类型: {file_result['document_type']}")
            print(f"   语言: {file_result['language']}")
            print(f"   OCR Provider: {file_result['ocr_provider']}")

            # 显示识别的实体
            if file_result['entities']:
                print(f"   识别实体:")
                for key, value in file_result['entities'].items():
                    if isinstance(value, str) and len(value) > 30:
                        value = value[:30] + "..."
                    print(f"      {key}: {value}")

            results.append(file_result)

        except Exception as e:
            print(f"   ❌ 处理失败: {e}")
            results.append({
                "filename": file_path.name,
                "path": str(file_path),
                "status": "❌ FAILED",
                "error": str(e)
            })

    # 打印总结
    print(f"\n{'='*60}")
    print(f"📊 批量测试总结")
    print(f"{'='*60}")

    passed = sum(1 for r in results if r.get("status") in ["✅ PASSED", "⚠️ FALLBACK"])
    failed = sum(1 for r in results if r.get("status") == "❌ FAILED")

    print(f"总计文件: {len(results)}")
    print(f"处理成功: {passed}")
    print(f"处理失败: {failed}")

    if passed > 0:
        avg_confidence = sum(r.get("confidence", 0) for r in results if r.get("confidence")) / passed
        print(f"平均置信度: {avg_confidence:.1f}%")

    # 统计文档类型
    doc_types = {}
    for r in results:
        dt = r.get("document_type", "未知")
        doc_types[dt] = doc_types.get(dt, 0) + 1
    if doc_types:
        print(f"\n文档类型分布:")
        for dt, count in doc_types.items():
            print(f"   {dt}: {count}")

    return results


async def test_all_operators():
    """测试所有已注册的 Operator"""
    operators = list_operators_info()

    print(f"\n🔍 发现 {len(operators)} 个已注册的 Operator:")
    for op in operators:
        print(f"   - {op['name']} (v{op['version']})")

    results = []
    for operator_info in operators:
        operator_name = operator_info["name"]
        result = await test_operator(operator_name)
        results.append(result)

    # 打印测试总结
    print(f"\n{'='*60}")
    print(f"📊 测试总结 (使用 C01 真实测试数据)")
    print(f"{'='*60}")

    passed = sum(1 for r in results if r["status"] == "✅ PASSED")
    failed = sum(1 for r in results if r["status"] == "❌ FAILED")

    print(f"总计: {len(results)}")
    print(f"✅ 通过: {passed}")
    print(f"❌ 失败: {failed}")

    if failed > 0:
        print(f"\n❌ 失败的 Operator:")
        for r in results:
            if r["status"] == "❌ FAILED":
                print(f"   - {r['operator']}: {r.get('error', 'Unknown error')}")

    return results


async def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(
        description="测试 BankAgent Engine Operators",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python test_operators.py                          # 测试所有 Operator
  python test_operators.py -o MultiModalParser      # 测试单个 Operator
  python test_operators.py --list                   # 列出所有 Operator
  python test_operators.py --batch                  # 批量测试 MultiModalParser (使用 test_data/)
  python test_operators.py --batch -d ./documents   # 指定测试目录
        """
    )
    parser.add_argument(
        "--operator", "-o",
        help="指定要测试的 Operator 名称（不指定则测试所有）"
    )
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="列出所有可用的 Operator"
    )
    parser.add_argument(
        "--batch", "-b",
        action="store_true",
        help="批量测试 MultiModalParser（解析目录下所有图片）"
    )
    parser.add_argument(
        "--directory", "-d",
        default="test_data",
        help="批量测试的目录路径（默认: test_data/）"
    )
    parser.add_argument(
        "--extensions", "-e",
        nargs="+",
        default=[".png", ".jpg", ".jpeg", ".pdf"],
        help="批量测试的文件扩展名（默认: .png .jpg .jpeg .pdf）"
    )

    args = parser.parse_args()

    # 初始化配置（确保 prompts 等被加载）
    from app.config import settings

    print(f"🚀 BankAgent Engine Operator 测试工具")
    print(f"   测试数据: C01智能审单专家Agent 的真实测试数据")
    print(f"   DeepSeek API: {'配置' if settings.deepseek_api_key else 'Mock 模式'}")
    print(f"   OCR Provider: {settings.ocr_provider}")
    print(f"   测试数据目录: {TEST_DATA_DIR}")

    # 检查测试数据目录
    if not TEST_DATA_DIR.exists():
        print(f"\n⚠️  警告: 测试数据目录不存在: {TEST_DATA_DIR}")
        print(f"   部分测试可能失败")
    else:
        print(f"   ✅ 测试数据目录存在")

    if args.list:
        operators = list_operators_info()
        print(f"\n📋 可用的 Operator 列表:")
        for op in operators:
            print(f"   - {op['name']:30s} v{op['version']:10s} {op['description']}")
        return

    if args.batch:
        # 批量测试 MultiModalParser
        await test_multimodal_parser_batch(
            directory=args.directory,
            extensions=args.extensions
        )
    elif args.operator:
        # 测试单个 Operator
        result = await test_operator(args.operator)
        print(f"\n最终状态: {result['status']}")
    else:
        # 测试所有 Operator
        await test_all_operators()


if __name__ == "__main__":
    asyncio.run(main())
