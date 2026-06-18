#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
C01 智能审单专家 Agent 工作流端到端测试脚本

直接调用 UniversalOrchestrator 执行完整的 C01 审单工作流

使用方法:
    python test_c01_workflow.py                        # 使用默认 test_data 目录（图片文件）
    python test_c01_workflow.py --use-md-files        # 使用 .md 文本文件（跳过 OCR）
    python test_c01_workflow.py -d ./my_tests        # 指定测试数据目录
    python test_c01_workflow.py --help              # 查看帮助

注意:
    --use-md-files 选项用于测试阶段，减少 OCR API 调用次数
    需要预先为每个图片文件准备同名的 .md 文本文件（包含已解析的文本内容）
"""

import asyncio
import sys
import logging
import argparse
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
from time import perf_counter

# Set UTF-8 encoding for Windows
if sys.platform == "win32":
    import io
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 设置日志级别
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

logger = logging.getLogger(__name__)


# ============================================================
# 测试数据配置
# ============================================================

def read_test_file(file_path: Path, description: str = "") -> str:
    """
    从测试数据文件读取内容

    Args:
        file_path: 文件路径
        description: 文件描述（用于日志）

    Returns:
        文件内容，如果文件不存在返回空字符串
    """
    if file_path.exists():
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            print(f"   ✅ 读取 {description or file_path.name}: {len(content)} 字符")
            return content
        except Exception as e:
            print(f"   ⚠️  读取 {file_path.name} 失败: {e}")
            return ""
    else:
        print(f"   ⚠️  文件不存在: {file_path.name}")
        return ""


def get_test_data(test_data_dir: Optional[Path] = None, use_md_files: bool = False) -> Dict[str, Any]:
    """
    准备 C01 工作流的测试输入数据

    从测试数据目录读取以下文件：
    - MT700信用证报文示例.txt
    - 高风险国家_地区.md
    - 个人_实体名单.md
    - 敏感港口列表.md
    - 软条款知识图谱.md
    - UCP600 与 ISBP745 规则库（摘要）.md

    Args:
        test_data_dir: 测试数据目录路径，默认为 test_data
        use_md_files: 是否使用 .md 文件（True=使用已解析的文本文件，False=使用图片文件触发OCR）

    Returns:
        测试输入数据字典
    """
    # 使用默认目录（如果未指定）
    if test_data_dir is None:
        test_data_dir = Path("test_data")
    else:
        test_data_dir = Path(test_data_dir)

    # 从文件读取 MT700 报文（信用证）
    mt700_file = test_data_dir / "MT700信用证报文示例.txt"
    mt700_swift_text = read_test_file(mt700_file, "MT700 报文")
    if not mt700_swift_text:
        # 如果文件不存在，使用硬编码的默认值
        print(f"   💡 使用默认 MT700 报文")
        mt700_swift_text = """{1:F01BANKCNBJAXXX0000000000}{2:I700BKUS33XXXXN}{4:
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

    # 从文件读取实体名单（用于制裁检查）
    entities = []
    entity_files = {
        "高风险国家_地区.md": "country",
        "个人_实体名单.md": "entity",
        "敏感港口列表.md": "port"
    }

    print(f"   读取实体名单文件:")
    for filename, entity_type in entity_files.items():
        file_path = test_data_dir / filename
        content = read_test_file(file_path, entity_type)
        if content:
            # 解析实体（假设每行一个实体，格式：名称,国家代码,类型）
            for line in content.strip().split('\n'):
                line = line.strip()
                if line and not line.startswith('#'):  # 跳过空行和注释
                    # 尝试解析 CSV 格式：名称,国家,类型
                    parts = line.split(',')
                    if len(parts) >= 2:
                        entities.append({
                            "name": parts[0].strip(),
                            "country": parts[1].strip() if len(parts) > 1 else "",
                            "type": entity_type
                        })
                    else:
                        # 如果不是 CSV 格式，整行作为名称
                        entities.append({
                            "name": line,
                            "country": "",
                            "type": entity_type
                        })

    # 如果没有从文件读取到实体，使用默认值
    if not entities:
        print(f"   💡 使用默认实体名单")
        entities = [
            {"name": "ABC TRADING CO., LTD.", "country": "CN", "type": "beneficiary"},
            {"name": "XYZ IMPORTS INC.", "country": "US", "type": "applicant"},
            {"name": "SHANGHAI", "country": "CN", "type": "port"},
            {"name": "NEW YORK", "country": "US", "type": "port"},
        ]

    # 从文件读取软条款
    soft_clauses_file = test_data_dir / "软条款知识图谱.md"
    soft_clauses = read_test_file(soft_clauses_file, "软条款")
    if not soft_clauses:
        # 如果文件不存在，使用硬编码的默认值
        print(f"   💡 使用默认软条款")
        soft_clauses = """
    INSPECTION CERTIFICATE ISSUED BY MR. SMITH (SIGNATURE MUST BE VERIFIED BY ISSUING BANK) IS REQUIRED.
    BENEFICIARY'S CERTIFICATE STATING THAT ONE SET OF NON-NEGOTIABLE DOCUMENTS HAS BEEN SENT TO APPLICANT WITHIN 5 DAYS AFTER SHIPMENT.
    """

    # 从文件读取 UCP600 与 ISBP745 规则库（可选，用于未来扩展）
    rules_file = test_data_dir / "UCP600 与 ISBP745 规则库（摘要）.md"
    ucp_rules = read_test_file(rules_file, "UCP600 规则库")

    # 分离制裁名单和业务实体
    # sanction_lists: 制裁名单参考数据（从文件读取的高风险国家、实体、港口）
    # business_entities: 待筛查的业务数据（从 MultiModalParser 解析的文档中自动提取）
    sanction_lists = entities  # 从文件读取的制裁名单
    # 注意：business_entities 现在由 SanctionGuard 从 MultiModalParser 解析的文档中自动提取
    # 不再需要在测试输入中手动提供

    # 构建测试输入
    test_input = {
        "document_package": [],  # 将根据 test_data_dir 目录自动填充
        "swift_text": mt700_swift_text,
        "sanction_lists": sanction_lists,  # 制裁名单（参考数据）
        # business_entities 已移除，将由 MultiModalParser 自动提取
        "soft_clauses": soft_clauses,
        "ucp_rules": ucp_rules,  # 新增：UCP600 规则库
        "lc_tolerance": "5%",  # UCP600 第30条宽容度
        "invoice_amount": "USD 26,500.00",
        "invoice_quantity": "500 PCS",
        "lc_amount": "USD 26,500.00",
    }

    # 自动填充 document_package（如果 test_data_dir 目录有文件）
    if test_data_dir.exists():
        print(f"   扫描目录: {test_data_dir.absolute()}")
        found_files = []

        if use_md_files:
            # 使用 .md 文件（已解析的文本内容，不触发 OCR）
            # 只添加与图片文件同名的 .md 文件
            print(f"   模式: 使用 .md 文本文件（跳过 OCR）")
            print(f"   策略: 仅添加与图片文件同名的 .md 文件")

            # 首先扫描获取所有图片文件（不区分大小写）
            image_stems = set()
            image_extensions = [".png", ".jpg", ".jpeg", ".pdf", ".PNG", ".JPG", ".JPEG", ".PDF"]
            for ext in image_extensions:
                for file_path in test_data_dir.glob(f"*{ext}"):
                    image_stems.add(file_path.stem)  # 获取文件名不含扩展名

            if image_stems:
                print(f"   找到图片文件: {len(image_stems)} 个（用于匹配）")
                for stem in list(image_stems)[:5]:
                    print(f"      - {stem}.*")
                if len(image_stems) > 5:
                    print(f"      ... 还有 {len(image_stems) - 5} 个")

            # 查找与图片同名的 .md 文件
            # 使用 set 追踪已添加的文件 stem，避免重复（Windows 大小写不敏感）
            added_stems = set()
            md_extensions = [".md", ".txt"]  # 小写即可，Windows glob 会匹配所有大小写变体
            for ext in md_extensions:
                for file_path in test_data_dir.glob(f"*{ext}"):
                    # 只添加与图片文件同名的 .md 文件
                    # 并且避免重复添加（Windows 大小写不敏感）
                    if file_path.stem in image_stems and file_path.stem not in added_stems:
                        test_input["document_package"].append({
                            "filename": file_path.name,
                            "path": str(file_path)
                        })
                        found_files.append(file_path.name)
                        added_stems.add(file_path.stem)  # 记录已添加的文件 stem

            if found_files:
                print(f"   找到匹配的文本文件: {len(found_files)} 个")
                print(f"   📝 注意: 使用 .md 文件将跳过 OCR，直接使用预解析文本")
            else:
                print(f"   ⚠️  未找到与图片文件同名的 .md 文件")
                if image_stems:
                    print(f"   💡 提示: 需要为以下文件创建同名 .md 文件:")
                    for stem in list(image_stems)[:5]:
                        print(f"      - {stem}.md")
        else:
            # 使用图片文件（将触发 OCR）
            print(f"   模式: 使用图片文件（将触发 OCR）")
            for ext in [".png", ".jpg", ".jpeg", ".pdf"]:
                for file_path in test_data_dir.glob(f"*{ext}"):
                    test_input["document_package"].append({
                        "filename": file_path.name,
                        "path": str(file_path)
                    })
                    found_files.append(file_path.name)

            # 也尝试大写扩展名（Windows 文件系统）
            for ext in [".PNG", ".JPG", ".JPEG", ".PDF"]:
                for file_path in test_data_dir.glob(f"*{ext}"):
                    # 避免重复添加
                    if not any(
                        doc["filename"] == file_path.name
                        for doc in test_input["document_package"]
                    ):
                        test_input["document_package"].append({
                            "filename": file_path.name,
                            "path": str(file_path)
                        })
                        found_files.append(file_path.name)

            if found_files:
                print(f"   找到图片文件: {len(found_files)} 个")
                print(f"   🖼️  注意: 使用图片文件将调用 OCR API")

        if found_files:
            for name in found_files[:5]:  # 最多显示5个
                print(f"      - {name}")
            if len(found_files) > 5:
                print(f"      ... 还有 {len(found_files) - 5} 个")
    else:
        print(f"   ⚠️  目录不存在: {test_data_dir.absolute()}")

    return test_input


# ============================================================
# 进度回调函数
# ============================================================

class ProgressTracker:
    """工作流执行进度跟踪器"""

    def __init__(self):
        self.step_count = 0
        self.total_steps = 12  # C01 工作流有 12 个算子
        self.processed_nodes = set()  # 跟踪已处理的节点
        self.step_start_times = {}  # 记录每个步骤的开始时间

    async def on_progress(self, event: Dict[str, Any]) -> None:
        """
        处理工作流执行进度事件

        Args:
            event: LangGraph 事件对象
        """
        # LangGraph 的 astream 会产生多种事件类型
        # 我们只关心节点完成事件，即 event 中包含 __end__ 或 __start__ 以外的节点ID
        if isinstance(event, dict):
            # 过滤掉 __start__, __end__ 等特殊节点
            for node_id, state in event.items():
                if node_id.startswith("__"):
                    continue

                # 记录步骤开始时间
                if node_id not in self.step_start_times:
                    self.step_start_times[node_id] = perf_counter()

                # 只在首次遇到该节点时计数（每个节点应该只执行一次）
                if node_id not in self.processed_nodes:
                    self.processed_nodes.add(node_id)
                    self.step_count += 1

                    # 计算步骤耗时
                    elapsed_time = perf_counter() - self.step_start_times.get(node_id, 0)

                    # 获取步骤信息
                    if isinstance(state, dict):
                        step_name = state.get("current_step", node_id)
                        status = state.get("status", "completed")
                        confidence = state.get("confidence", 0)
                        fallback_type = state.get("fallback_type", "none")

                        print(f"\n{'='*60}")
                        print(f"📊 步骤 {self.step_count}/{self.total_steps}: {step_name} ({node_id})")
                        print(f"{'='*60}")
                        print(f"   状态: {status}")
                        print(f"   置信度: {confidence:.1f}%")
                        print(f"   Fallback: {fallback_type}")
                        print(f"   耗时: {elapsed_time:.2f}秒")
                        print(f"   开始时间: {datetime.now().strftime('%H:%M:%S')}")

                        # 显示 Fallback 触发原因
                        if fallback_type != "none":
                            self._show_fallback_reason(state, step_name)

                        # 显示审计日志
                        if "audit_log" in state and state["audit_log"]:
                            self._show_audit_log(state["audit_log"], step_name)

                        # 显示错误信息
                        if "error_message" in state and state["error_message"]:
                            print(f"   ❌ 错误: {state['error_message']}")

    def _show_fallback_reason(self, state: Dict[str, Any], step_name: str) -> None:
        """显示 Fallback 触发原因"""
        print(f"   ⚠️  Fallback 触发原因:")

        # 从审计日志中获取详细原因
        audit_log = state.get("audit_log", [])
        fallback_reasons = []

        for log_entry in audit_log:
            if isinstance(log_entry, dict):
                # 检查各种 fallback 触发条件
                if log_entry.get("ocr_confidence") is not None:
                    ocr_conf = log_entry.get("ocr_confidence", 100)
                    if ocr_conf < 60:
                        fallback_reasons.append(f"- OCR 置信度过低 ({ocr_conf:.1f}% < 60%)")

                if log_entry.get("sanction_match") is not None:
                    sanction_match = log_entry.get("sanction_match", 0)
                    if sanction_match >= 95:
                        fallback_reasons.append(f"- 制裁名单匹配 ({sanction_match:.1f}% >= 95%)")

                if log_entry.get("similarity") is not None:
                    similarity = log_entry.get("similarity", 100)
                    if 85 <= similarity < 99:
                        fallback_reasons.append(f"- 文本相似度中等 ({similarity:.1f}%，需人工确认)")

                if log_entry.get("soft_clauses_found", 0) > 0:
                    fallback_reasons.append(f"- 发现软条款 ({log_entry.get('soft_clauses_found', 0)} 条)")

        # 从 state 中直接检查
        fallback_trigger = state.get("fallback_trigger")
        if fallback_trigger:
            if isinstance(fallback_trigger, dict):
                for reason, value in fallback_trigger.items():
                    fallback_reasons.append(f"- {reason}: {value}")
            else:
                fallback_reasons.append(f"- {fallback_trigger}")

        if fallback_reasons:
            for reason in fallback_reasons[:3]:  # 最多显示3条
                print(f"      {reason}")
            if len(fallback_reasons) > 3:
                print(f"      ... 还有 {len(fallback_reasons) - 3} 条原因")
        else:
            print(f"      - 未知原因（请查看详细日志）")

    def _show_audit_log(self, audit_log: list, step_name: str) -> None:
        """显示审计日志信息"""
        for log_entry in audit_log:
            if isinstance(log_entry, dict):
                op = log_entry.get("operator", step_name)
                print(f"   算子: {op}")

                # 显示 OCR 详情
                if "ocr_confidence" in log_entry:
                    print(f"   OCR 置信度: {log_entry['ocr_confidence']:.1f}%")
                if "ocr_provider" in log_entry:
                    print(f"   OCR 提供者: {log_entry['ocr_provider']}")

                # 显示相似度（CrossValidator）
                if "similarity" in log_entry:
                    print(f"   相似度: {log_entry['similarity']:.1f}%")

    def reset(self):
        """重置计数器"""
        self.step_count = 0
        self.processed_nodes = set()
        self.step_start_times = {}


# ============================================================
# 结果展示函数
# ============================================================

def display_results(final_state: Dict[str, Any]) -> None:
    """
    展示工作流执行结果

    Args:
        final_state: 工作流最终状态
    """
    print("\n" + "=" * 60)
    print("📊 工作流执行完成")
    print("=" * 60)

    # 基本信息
    print(f"\n📋 基本信息:")
    print(f"   任务 ID: {final_state.get('task_id', 'N/A')}")
    print(f"   追踪 ID: {final_state.get('trace_id', 'N/A')}")
    print(f"   工作流 ID: {final_state.get('workflow_id', 'N/A')}")
    print(f"   最终状态: {final_state.get('status', 'unknown')}")

    # 置信度
    confidence = final_state.get('confidence', 0)
    print(f"\n📈 置信度:")
    if confidence >= 95:
        print(f"   {confidence:.1f}% 🟢 (自动通过)")
    elif confidence >= 60:
        print(f"   {confidence:.1f}% 🟡 (需人工确认)")
    else:
        print(f"   {confidence:.1f}% 🔴 (需要复审)")

    # Fallback 类型
    fallback = final_state.get('fallback_type', 'none')
    print(f"\n⚠️  Fallback: {fallback}")

    # 解析的文档
    documents = final_state.get('documents', {})
    if documents:
        print(f"\n📄 文档解析:")
        doc_type = documents.get('document_type')
        if not doc_type or doc_type == 'N/A':
            # 尝试从 extracted_text 推断
            if 'extracted_text' in documents:
                doc_type = "多文档集合"
        print(f"   文档类型: {doc_type or '未知'}")

        # 显示处理的文档数量
        if 'documents_processed' in documents:
            print(f"   处理文档数: {documents['documents_processed']}")

        # 显示实体
        entities = documents.get('entities', {})
        if entities:
            entity_count = len(entities) if isinstance(entities, dict) else len(entities) if isinstance(entities, list) else 0
            print(f"   识别实体数: {entity_count}")
            # 显示前几个实体
            if isinstance(entities, dict):
                for i, (key, value) in enumerate(list(entities.items())[:3]):
                    if isinstance(value, str) and len(value) > 30:
                        value = value[:30] + "..."
                    print(f"      - {key}: {value}")

    # 提取的规则
    lc_rules = final_state.get('lc_rules', {})
    if lc_rules:
        print(f"\n📋 信用证规则:")
        # 尝试获取 LC 编号
        lc_number = lc_rules.get('lc_number') or lc_rules.get('lc_no') or lc_rules.get('documentary_credit_number')
        if not lc_number and 'rules' in lc_rules and lc_rules['rules']:
            # 从规则中查找
            for rule in lc_rules['rules'][:5]:
                if 'LC编号' in str(rule) or 'LC NO' in str(rule).upper():
                    lc_number = "见规则详情"
                    break

        print(f"   LC 编号: {lc_number or '未提取'}")

        # 尝试获取开证行
        issuing_bank = lc_rules.get('issuing_bank') or lc_rules.get('applicant_bank')
        print(f"   开证行: {issuing_bank or '未提取'}")

        # 规则数量
        if 'rules' in lc_rules and lc_rules['rules']:
            rule_count = len(lc_rules['rules'])
            print(f"   规则数量: {rule_count}")
        else:
            # lc_rules 本身可能就是规则字典
            rule_count = len([k for k in lc_rules.keys() if k not in ['lc_number', 'issuing_bank', 'lc_no']])
            print(f"   规则数量: {rule_count if rule_count > 0 else '未提取'}")

    # 不符点
    discrepancies = final_state.get('discrepancies', [])
    print(f"\n⚠️  不符点:")
    if discrepancies and len(discrepancies) > 0:
        # 过滤掉无效的不符点
        valid_discrepancies = []
        for d in discrepancies:
            if isinstance(d, dict):
                desc = d.get('description') or d.get('issue') or d.get('discrepancy')
                if desc and desc != 'N/A' and desc != '无':
                    valid_discrepancies.append(d)

        if valid_discrepancies:
            for i, discrepancy in enumerate(valid_discrepancies[:5], 1):
                desc = discrepancy.get('description') or discrepancy.get('issue') or discrepancy.get('discrepancy', 'N/A')
                # 截断过长的描述
                if isinstance(desc, str) and len(desc) > 80:
                    desc = desc[:80] + "..."
                print(f"   {i}. {desc}")
            if len(valid_discrepancies) > 5:
                print(f"   ... 还有 {len(valid_discrepancies) - 5} 个不符点")
        else:
            print(f"   无不符点 ✅")
    else:
        print(f"   无不符点 ✅")

    # 风险报告
    risk_report = final_state.get('risk_report', {})
    if risk_report:
        print(f"\n🛡️  风险评估:")
        risk_level = risk_report.get('risk_level') or risk_report.get('level')
        print(f"   风险等级: {risk_level or '未评估'}")

        # 显示实体命中情况
        scanned_entities = risk_report.get('scanned_entities', [])
        if scanned_entities:
            print(f"   扫描实体数: {len(scanned_entities)}")

        # 显示命中列表
        hits = risk_report.get('hits', []) or risk_report.get('sanction_hits', [])
        if hits:
            print(f"   制裁命中数: {len(hits)}")
            for hit in hits[:3]:
                if isinstance(hit, dict):
                    name = hit.get('name') or hit.get('entity', 'N/A')
                    match_rate = hit.get('match_rate', hit.get('confidence', 'N/A'))
                    print(f"      - {name} (匹配度: {match_rate})")
            if len(hits) > 3:
                print(f"      ... 还有 {len(hits) - 3} 个命中")
        else:
            print(f"   制裁命中: 无 ✅")

    # 最终报告 - 从多个来源获取
    final_report = final_state.get('final_report', '')
    report_found = False

    # 如果 final_report 是占位符，从 audit_log 中获取原始报告
    if not final_report or final_report in ['【待人工确认】', '【已熔断】转合规部处理'] or len(final_report) < 20:
        # 从审计日志中查找 report_assembler 的结果
        audit_log = final_state.get('audit_log', [])
        for log_entry in reversed(audit_log):  # 从后往前找，获取最新的
            if isinstance(log_entry, dict) and log_entry.get('operator') == 'ReportAssembler':
                if 'report_markdown' in log_entry:
                    final_report = log_entry['report_markdown']
                    report_found = True
                    break
                elif 'result' in log_entry:
                    result = log_entry['result']
                    if isinstance(result, dict) and 'report_markdown' in result:
                        final_report = result['report_markdown']
                        report_found = True
                        break

    if final_report and len(final_report) > 20:
        # 检查是否仍然是占位符
        if final_report in ['【待人工确认】', '【已熔断】转合规部处理']:
            status_msg = f"\n⚠️  报告状态: {final_report}"
            if report_found:
                status_msg += "（原始报告已在审计日志中）"
            print(status_msg)
        else:
            print(f"\n{'='*60}")
            print(f"📝 最终报告 (完整内容):")
            print(f"{'='*60}")
            # 如果报告超过 1000 字符，分段显示
            if len(final_report) > 1000:
                # 分段显示，每段 800 字符
                for i in range(0, len(final_report), 800):
                    chunk = final_report[i:i+800]
                    print(chunk)
                    if i + 800 < len(final_report):
                        print(f"\n... (续 {i+800}-{min(i+1600, len(final_report))} 字符) ...\n")
            else:
                # 完整显示
                print(final_report)
            print(f"\n{'='*60}")
            print(f"   报告长度: {len(final_report)} 字符")
            print(f"{'='*60}")
    else:
        print(f"\n⚠️  最终报告内容为空或未生成")
        if final_report:
            print(f"   原始内容: {final_report}")
        # 显示可用状态信息用于调试
        print(f"   可用状态键: {list(final_state.keys())}")

    # 完整性检查
    print(f"\n✅ 数据完整性检查:")
    checks = [
        ("documents", "文档解析结果"),
        ("lc_rules", "信用证规则"),
        ("discrepancies", "不符点列表"),
        ("risk_report", "风险评估"),
        ("final_report", "最终报告"),
    ]

    for key, name in checks:
        if key in final_state and final_state[key]:
            print(f"   ✅ {name}")
        else:
            print(f"   ⚠️  {name} (缺失)")


# ============================================================
# 主测试函数
# ============================================================

async def test_c01_workflow(test_data_dir: Optional[str] = None, use_md_files: bool = False):
    """
    测试 C01 智能审单专家 Agent 工作流

    执行流程：
    1. 加载工作流定义
    2. 准备测试数据
    3. 执行工作流
    4. 展示结果

    Args:
        test_data_dir: 测试数据目录路径
    """

    print("=" * 60)
    print("🚀 C01 智能审单专家 Agent 工作流测试")
    print("=" * 60)

    # 首先导入算子以触发注册（必须在导入 orchestrator 之前）
    # 这确保所有算子都已注册到 OPERATOR_REGISTRY
    try:
        # 显式导入各个算子模块以触发 @register_operator 装饰器
        from app.operator_sdk.operators import (
            sanction_guard,
            multimodal_parser,
            rule_extractor,
            cross_validator,
            logical_reasoner,
            risk_scanner,
            confidence_scorer,
            report_assembler,
            soft_clause_detector,
            discrepancy_marker,
            tolerance_calculator,
            feedback_collector,
        )
        print("✅ 算子模块导入成功")
    except ImportError as e:
        print(f"⚠️  警告: 算子模块导入失败: {e}")
        print("   某些算子可能不可用")

    # 导入 Orchestrator
    try:
        from app.services.orchestrator import orchestrator
    except ImportError as e:
        print(f"❌ 无法导入 orchestrator: {e}")
        print("   请确保在 backend 目录下运行此脚本")
        return

    # 准备测试数据
    print("\n📦 准备测试数据...")
    if test_data_dir:
        print(f"   测试数据目录: {test_data_dir}")
    test_input = get_test_data(test_data_dir, use_md_files)

    doc_count = len(test_input.get("document_package", []))
    print(f"   文档数量: {doc_count}")
    print(f"   实体数量: {len(test_input.get('entities', []))}")
    print(f"   SWIFT 文本长度: {len(test_input.get('swift_text', ''))} 字符")

    if doc_count == 0:
        print("\n⚠️  警告: 未找到测试文档")
        print("   请将测试图片放到 test_data/ 目录")
        print("   或运行: python create_test_image.py")

    # 创建进度跟踪器
    progress_tracker = ProgressTracker()

    print("\n" + "=" * 60)
    print("⚙️  开始执行工作流...")
    print("=" * 60)

    try:
        # 执行工作流
        final_state = await orchestrator.execute_workflow(
            workflow_id="c01_lc_review",
            task_id="test_c01_" + str(__import__('uuid').uuid4().hex[:8]),
            input_data=test_input,
            progress_callback=progress_tracker.on_progress
        )

        # 展示结果
        display_results(final_state)

        print("\n" + "=" * 60)
        print("✅ 测试完成！")
        print("=" * 60)

        return final_state

    except FileNotFoundError as e:
        print(f"\n❌ 错误: {e}")
        print("   请确保工作流文件存在: app/workflows/c01_lc_review.yaml")

    except Exception as e:
        print(f"\n❌ 工作流执行失败: {e}")
        import traceback
        traceback.print_exc()


# ============================================================
# 主程序入口
# ============================================================

def main():
    """主程序入口 - 解析命令行参数并执行测试"""

    # 解析命令行参数
    parser = argparse.ArgumentParser(
        description="C01 智能审单专家 Agent 工作流测试脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 使用默认 test_data 目录（图片文件，触发 OCR）
  python test_c01_workflow.py

  # 使用 .md 文本文件（跳过 OCR）
  python test_c01_workflow.py --use-md-files

  # 指定测试数据目录
  python test_c01_workflow.py -d ./my_test_data

  # 组合使用：指定目录 + 使用 .md 文件
  python test_c01_workflow.py -d ./test_data/C01 --use-md-files

  # 使用绝对路径
  python test_c01_workflow.py -d "C:/Users/test/data"

  # 查看帮助
  python test_c01_workflow.py --help

注意:
  --use-md-files 选项仅添加与图片文件同名的 .md/.txt 文件
  示例目录结构:
    test_data/C01/
    ├── 商业发票.png    ← 图片文件
    ├── 商业发票.md      ← 同名的 .md 文件（会被添加）
    ├── 保险单.png       ← 图片文件
    ├── 保险单.md         ← 同名的 .md 文件（会被添加）
    └── 说明.txt          ← 不同名（会被忽略）
        """
    )

    parser.add_argument(
        "-d", "--data-dir",
        dest="test_data_dir",
        type=str,
        default="test_data",
        help="测试数据目录路径（默认: test_data）"
    )

    parser.add_argument(
        "--log-level",
        dest="log_level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="日志级别（默认: INFO）"
    )

    parser.add_argument(
        "--use-md-files",
        dest="use_md_files",
        action="store_true",
        help="使用 .md 文本文件代替图片文件（仅添加与图片同名的 .md 文件，跳过 OCR）"
    )

    args = parser.parse_args()

    # 设置日志级别
    numeric_level = getattr(logging, args.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    print("\n🔧 检查运行环境...")

    # 检查是否在 backend 目录
    current_dir = Path.cwd()
    if "app" not in [d.name for d in current_dir.iterdir()]:
        print("❌ 请在 backend 目录下运行此脚本")
        print("   cd backend")
        print("   python test_c01_workflow.py")
        sys.exit(1)

    # 检查工作流文件
    workflow_file = Path("app/workflows/c01_lc_review.yaml")
    if not workflow_file.exists():
        print(f"❌ 工作流文件不存在: {workflow_file}")
        sys.exit(1)

    print(f"✅ 工作流文件: {workflow_file}")

    # 检查测试数据目录
    test_data_dir = Path(args.test_data_dir)
    if not test_data_dir.exists():
        print(f"⚠️  测试数据目录不存在: {test_data_dir}")
        print("   将创建该目录...")
        test_data_dir.mkdir(exist_ok=True)
        print("   请将测试图片放入该目录")
        print("\n💡 提示: 可以运行 'python create_test_image.py' 创建测试图片")

    # 检查配置
    try:
        from app.config import settings
        print(f"✅ 配置文件加载成功")
        print(f"   OCR Provider: {settings.ocr_provider}")
        print(f"   DeepSeek API: {'已配置' if settings.deepseek_api_key else 'Mock 模式'}")
    except Exception as e:
        print(f"⚠️  配置加载警告: {e}")

    print("\n" + "=" * 60)
    print("开始测试...")
    print("=" * 60 + "\n")

    # 运行测试
    asyncio.run(test_c01_workflow(args.test_data_dir, args.use_md_files))


if __name__ == "__main__":
    main()
