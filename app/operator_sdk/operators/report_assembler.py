# BankAgent Engine Operator SDK - ReportAssembler Operator

import json
from typing import Dict, Any, List
from datetime import datetime
from pathlib import Path
import logging
import os

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import ReportAssemblerInput, ReportAssemblerResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class ReportAssembler(BaseOperator):
    """
    ReportAssembler - Report generation operator.

    Generates:
    - Markdown formatted reports
    - HTML formatted reports
    - Discrepancy highlights
    - Fix suggestions
    """
    name = "ReportAssembler"
    version = "1.0.0"
    description = "Generate review reports in Markdown/HTML"

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="ReportAssembler")
        # Ensure reports directory exists
        self.reports_dir = Path("reports")
        self.reports_dir.mkdir(exist_ok=True)

    def _export_report_to_file(self, task_id: str, report_content: str, result: Dict[str, Any]) -> None:
        """
        Export report to markdown file.

        Args:
            task_id: Task identifier
            report_content: Markdown formatted report content
            result: Full result dict with additional info
        """
        try:
            # Create filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{task_id}_{timestamp}.md"
            file_path = self.reports_dir / filename

            # Build full markdown content with metadata
            full_content = f"""# C01 智能审单报告

**任务ID**: {task_id}
**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**报告类型**: C01 信用证审单报告

---

{report_content}

---

*本报告由 BankAgent Engine 智能审单专家智能体 自动生成*
*请以正式单证审核为准*

---

## 元数据

```json
{json.dumps({
    "task_id": task_id,
    "generated_at": datetime.now().isoformat(),
    "confidence": result.get("confidence", 98.0),
    "discrepancies_count": result.get("discrepancies_count", 0),
    "risk_level": result.get("risk_level", "N/A"),
    "cited_rules": result.get("cited_rules", [])
}, ensure_ascii=False, indent=2)}
```
"""

            # Write to file
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(full_content)

            logger.info("=" * 60)
            logger.info(f"📄 Report exported to: {file_path}")
            logger.info(f"   File size: {len(full_content)} characters")
            logger.info("=" * 60)

        except Exception as e:
            logger.error(f"Failed to export report to file: {e}")
            # Don't raise - report export failure should not break the workflow

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute report assembly"""
        try:
            # Get input data
            task_id = input_data.payload.get("task_id", input_data.task_id)
            review_results = input_data.payload.get("review_results", {})
            discrepancies = input_data.payload.get("discrepancies", [])
            risk_scan = input_data.payload.get("risk_scan", {})

            # Prepare data for LLM
            review_results_text = json.dumps(review_results, ensure_ascii=False)
            discrepancies_text = json.dumps(discrepancies, ensure_ascii=False)
            risk_scan_text = json.dumps(risk_scan, ensure_ascii=False)

            # Call LLM
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={
                    "task_id": task_id,
                    "review_results": review_results_text,
                    "discrepancies": discrepancies_text,
                    "risk_scan": risk_scan_text,
                },
                response_format={"type": "json_object"},
                operator_name=self.name,
            )

            # Parse result
            try:
                # Check if response is already a dict (from DeepSeekClient) or needs parsing
                if isinstance(response, dict):
                    result = response
                elif isinstance(response, str):
                    result = json.loads(response)
                else:
                    result = {"error": f"Unexpected response type: {type(response)}"}

                # 📝 Export report to markdown file
                report_markdown = result.get("report_markdown", "")
                if report_markdown:
                    self._export_report_to_file(task_id, report_markdown, result)

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=98.0,
                    fallback_type=FallbackType.NONE,
                    cited_rules=["BAE-Report-Generation"],
                    audit_log={
                        "operator": self.name,
                        "version": self.version,
                        "discrepancies_included": len(discrepancies),
                        "report_exported": bool(report_markdown),
                        "report_file": f"reports/{task_id}.md" if report_markdown else None,
                        "report_markdown": report_markdown,  # 保存报告内容到审计日志
                    },
                )

            except json.JSONDecodeError as e:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": f"Failed to parse LLM response: {e}"},
                    confidence=0.0,
                    fallback_type=FallbackType.SOFT,
                )

        except Exception as e:
            logger.error(f"ReportAssembler execution error: {e}")
            raise
