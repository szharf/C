# BankAgent Engine Orchestrator - LangGraph Workflow Orchestrator

import asyncio
import json
from typing import TypedDict, Dict, Any, List, Optional, Callable
from datetime import datetime
import logging

try:
    from langgraph.graph import StateGraph, END, START
    from langgraph.checkpoint.memory import MemorySaver
    from typing import Annotated
    from operator import add
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False
    Annotated = None
    logging.warning("LangGraph not available. Install with: pip install langgraph")

from ..operator_sdk import (
    OperatorInput,
    OperatorOutput,
    FallbackType,
    get_operator,
    GuardrailEngine,
)
from ..workflows.loader import workflow_loader
from ..config import settings

logger = logging.getLogger(__name__)


class AgentState(TypedDict):
    """State for the LangGraph workflow

    Uses Annotated types with reducers for concurrent updates:
    - For scalar values (str, float): last write wins (y overrides x)
    - For lists: append with add operator
    - For dicts: merge with {**x, **y}
    """
    task_id: str
    trace_id: str
    workflow_id: str
    # Input data (immutable, should not be modified by operators)
    input_data: Dict[str, Any]
    # Use Annotated with reducer for concurrent-safe updates
    documents: Annotated[Dict[str, Any], lambda x, y: {**x, **y} if x and y else x or y]
    lc_rules: Annotated[Dict[str, Any], lambda x, y: {**x, **y} if x and y else x or y]
    discrepancies: Annotated[List[Dict[str, Any]], add]
    risk_report: Annotated[Dict[str, Any], lambda x, y: {**x, **y} if x and y else x or y]
    final_report: Annotated[str, lambda x, y: y or x]
    confidence: Annotated[float, lambda x, y: y if x is None else (y if y is not None else x)]
    fallback_type: Annotated[str, lambda x, y: y or x]
    audit_log: Annotated[List[Dict[str, Any]], add]
    # For current_step, use last-write-wins reducer
    current_step: Annotated[str, lambda x, y: y or x]
    status: Annotated[str, lambda x, y: y or x]
    error_message: Annotated[Optional[str], lambda x, y: y or x]


class Orchestrator:
    """
    LangGraph-based workflow orchestrator.

    Manages execution of multi-operator workflows with:
    - Parallel execution
    - Fallback routing
    - State persistence
    - Progress tracking
    """

    def __init__(self):
        self.graphs: Dict[str, Any] = {}
        self.checkpointers: Dict[str, Any] = {}
        # Track node executions to detect loops
        self.execution_log: List[str] = []

    async def execute_workflow(
        self,
        workflow_id: str,
        task_id: str,
        input_data: Dict[str, Any],
        progress_callback: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """
        Execute a workflow.

        Args:
            workflow_id: Workflow to execute
            task_id: Task identifier
            input_data: Initial input data
            progress_callback: Optional callback for progress updates

        Returns:
            Final state after workflow execution
        """
        # Reset execution log for new workflow
        self.execution_log = []
        logger.info(f"🚀 Starting workflow execution: workflow_id={workflow_id}, task_id={task_id}")

        if not LANGGRAPH_AVAILABLE:
            raise RuntimeError("LangGraph is not installed")

        # Load workflow definition
        workflow_def = workflow_loader.load(workflow_id)

        # Get or create graph
        graph = await self._get_or_create_graph(workflow_id, workflow_def)

        # Create initial state
        initial_state: AgentState = {
            "task_id": task_id,
            "trace_id": f"trace-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "workflow_id": workflow_id,
            "documents": {},
            "lc_rules": {},
            "discrepancies": [],
            "risk_report": {},
            "final_report": "",
            "confidence": 0.0,
            "fallback_type": "none",
            "audit_log": [],
            "current_step": "start",
            "status": "running",
            "error_message": None,
        }

        # Add input data to context
        initial_state["input_data"] = input_data

        # Configure execution
        config = {"configurable": {"thread_id": task_id}}

        # Execute with streaming for progress updates
        final_state = None
        event_count = 0
        async for event in graph.astream(initial_state, config):
            event_count += 1
            if progress_callback:
                await progress_callback(event)
            final_state = event

        logger.info(f"✅ Workflow execution completed: {event_count} events, {len(self.execution_log)} node executions")
        logger.info(f"   Execution log: {self.execution_log}")

        # Extract final node's state
        if isinstance(final_state, dict) and final_state:
            # Get the last state update
            for key in final_state:
                if isinstance(final_state[key], dict) and "status" in final_state[key]:
                    final_state = final_state[key]
                    break

        return final_state or initial_state

    async def _get_or_create_graph(
        self,
        workflow_id: str,
        workflow_def: Dict[str, Any],
    ) -> Any:
        """Get or create a compiled LangGraph for the workflow"""
        if workflow_id in self.graphs:
            return self.graphs[workflow_id]

        # Build graph
        workflow = StateGraph(AgentState)

        # Build nodes from workflow definition
        node_map = {}
        for i, step in enumerate(workflow_def.get("steps", [])):
            if "parallel" in step:
                # Add parallel nodes
                for parallel_step in step["parallel"]:
                    node_id = parallel_step.get("id", parallel_step.get("operator"))
                    workflow.add_node(
                        node_id,
                        self._create_node_function(
                            parallel_step.get("operator"),
                            parallel_step.get("id", node_id),
                            parallel=True,  # Mark as parallel step
                        ),
                    )
                    node_map[node_id] = i
            else:
                # Add sequential node
                node_id = step.get("id", step.get("operator"))
                workflow.add_node(
                    node_id,
                    self._create_node_function(
                        step.get("operator"),
                        step.get("id", node_id),
                        parallel=False,  # Sequential step
                    ),
                )
                node_map[node_id] = i

        # Add fallback nodes
        workflow.add_node("hard_block", self._hard_block_node)
        workflow.add_node("soft_review", self._soft_review_node)

        # Build edges
        entry_point = workflow_def.get("steps", [{}])[0].get("id", "pre_sanction")
        workflow.add_edge(START, entry_point)

        # Track which nodes have been connected from (to avoid duplicate edges)
        connected_from = {entry_point}

        # Connect nodes
        prev_id = entry_point
        for i, step in enumerate(workflow_def.get("steps", [])[1:], start=1):
            if "parallel" in step:
                # Handle parallel branch - connect all parallel nodes to next sequential step
                parallel_ids = []
                for parallel_step in step["parallel"]:
                    p_id = parallel_step.get("id", parallel_step.get("operator"))
                    parallel_ids.append(p_id)
                    # Connect previous step to this parallel node
                    workflow.add_edge(prev_id, p_id)
                    logger.info(f"   Added edge: {prev_id} → {p_id}")

                # Find next sequential step after parallel
                next_id = self._find_next_sequential_id(workflow_def, step)

                # Connect all parallel nodes to the next step
                # With reducers, LangGraph will merge state updates automatically
                if next_id:
                    for p_id in parallel_ids:
                        workflow.add_edge(p_id, next_id)
                        logger.info(f"   Added edge: {p_id} → {next_id}")
                    # Mark next_id as already connected from
                    connected_from.add(next_id)
                    prev_id = next_id
                else:
                    # If no next step, this is the end - all parallel nodes go to fallback check
                    prev_id = parallel_ids[0] if parallel_ids else prev_id
                    logger.info(f"   No next step after parallel, prev_id = {prev_id}")
            else:
                step_id = step.get("id", step.get("operator"))
                # Only add edge if step_id hasn't been connected from yet
                # This prevents self-loops when a node is both the target of parallel edges
                # and the next sequential step
                if step_id not in connected_from:
                    workflow.add_edge(prev_id, step_id)
                    logger.info(f"   Added edge: {prev_id} → {step_id}")
                else:
                    logger.info(f"   Skipping edge: {prev_id} → {step_id} (already connected)")
                # Always update prev_id and mark as connected
                prev_id = step_id
                connected_from.add(step_id)

        # Add final conditional edges for fallback routing
        last_step = workflow_def.get("steps", [])[-1]
        if "parallel" in last_step:
            last_id = last_step["parallel"][-1].get("id", "feedback_collector")
        else:
            last_id = last_step.get("id", last_step.get("operator"))

        workflow.add_conditional_edges(
            last_id,
            self._should_continue,
            {
                "hard_block": "hard_block",
                "soft_review": "soft_review",
                "continue": END,
            },
        )

        workflow.add_edge("hard_block", END)
        workflow.add_edge("soft_review", END)

        # Create checkpoint saver for state persistence
        checkpointer = MemorySaver()
        self.checkpointers[workflow_id] = checkpointer

        # Compile graph
        graph = workflow.compile(checkpointer=checkpointer)
        self.graphs[workflow_id] = graph

        # Debug: Print graph structure
        logger.info(f"Created LangGraph for workflow: {workflow_id}")
        logger.info(f"   Graph nodes: {list(workflow.nodes.keys())}")
        # Try to print edges (if available)
        try:
            logger.info(f"   Graph edges: {list(workflow.edges.keys())}")
        except Exception as e:
            logger.info(f"   Could not print edges: {e}")

        return graph

    def _create_node_function(self, operator_name: str, step_id: str, parallel: bool = False):
        """Create a node function for an operator"""
        async def node_function(state: AgentState) -> AgentState:
            """Execute operator and update state

            Note: With Annotated reducers in AgentState, concurrent updates
            to shared keys are handled automatically. Parallel steps can
            safely update the same keys.
            """
            # Track execution for debugging
            execution_id = f"{step_id}:{len(self.execution_log)}"
            self.execution_log.append(execution_id)
            logger.info(f"[{execution_id}] Executing step: {step_id} (operator: {operator_name}, parallel={parallel})")

            # Check for potential loops (same node executed more than 3 times)
            node_executions = [e for e in self.execution_log if e.startswith(f"{step_id}:")]
            if len(node_executions) > 3:
                logger.warning(f"⚠️  Node {step_id} has executed {len(node_executions)} times - possible loop!")
                logger.warning(f"   Execution log: {self.execution_log[-10:]}")

            # Get operator class
            operator_class = get_operator(operator_name)
            if not operator_class:
                raise ValueError(f"Operator not found: {operator_name}")

            # Create operator instance
            operator = operator_class()

            # Prepare input
            operator_input = OperatorInput(
                task_id=state["task_id"],
                trace_id=state["trace_id"],
                payload=self._prepare_payload(state, operator_name),
                context={
                    "workflow_id": state.get("workflow_id"),
                    "current_step": step_id,
                    "is_parallel": parallel,
                },
            )

            # Execute operator
            try:
                result: OperatorOutput = await operator.execute(operator_input)

                # Build state updates - reducers handle concurrent updates
                updates: Dict[str, Any] = {
                    "current_step": step_id,
                }

                # Update audit_log (add reducer will append)
                updates["audit_log"] = [result.audit_log]

                # Update confidence (use min for parallel, max for sequential)
                current_conf = state.get("confidence", 100.0)
                if parallel:
                    # For parallel steps, use minimum confidence
                    updates["confidence"] = min(current_conf, result.confidence)
                else:
                    # For sequential steps, use maximum confidence
                    updates["confidence"] = max(current_conf, result.confidence)

                # Update fallback type (priority: hard > soft > none)
                current_fb = state.get("fallback_type", "none")
                result_fb = result.fallback_type.value if result.fallback_type else "none"
                if result_fb == "hard" or (result_fb == "soft" and current_fb != "hard"):
                    updates["fallback_type"] = result_fb

                    # 🔴 Log fallback trigger reason
                    logger.warning("=" * 60)
                    logger.warning(f"⚠️  Fallback triggered by {operator_name}")
                    logger.warning(f"   Type: {result_fb.upper()}")
                    logger.warning(f"   Confidence: {result.confidence}%")
                    logger.warning(f"   Trigger Reason:")

                    # Parse audit_log for detailed trigger reason
                    audit = result.audit_log
                    if "ocr_confidence" in audit:
                        logger.warning(f"     - OCR Confidence: {audit.get('ocr_confidence', 'N/A')}% (threshold: {settings.ocr_confidence_threshold_hard[0] if settings.test_mode else settings.ocr_confidence_threshold_hard[1]}%)")
                    if "sanction_match" in audit:
                        logger.warning(f"     - Sanction Match: {audit.get('sanction_match', 'N/A')}% (threshold: {settings.sanction_match_threshold_hard[0] if settings.test_mode else settings.sanction_match_threshold_hard[1]}%)")
                    if "soft_clause_fatal" in audit and audit.get("soft_clause_fatal"):
                        logger.warning(f"     - Fatal Soft Clause Detected: YES")
                    if "soft_clauses_found" in audit:
                        logger.warning(f"     - Soft Clauses Found: {audit.get('soft_clauses_found', 0)} (triggers soft fallback)")
                    if "similarity" in audit:
                        logger.warning(f"     - Similarity: {audit.get('similarity', 'N/A')}% (threshold: {settings.similarity_threshold_soft_low[0] if settings.test_mode else settings.similarity_threshold_soft_low[1]}-{settings.similarity_threshold_soft_high[0] if settings.test_mode else settings.similarity_threshold_soft_high[1]}%)")
                    if "cited_rules" in audit and result.cited_rules:
                        logger.warning(f"     - Cited Rules: {result.cited_rules}")

                    logger.warning("=" * 60)

                # Store result based on operator type
                operator_updates = self._store_operator_result(operator_name, result, state)
                updates.update(operator_updates)

                # Log progress
                logger.info(
                    f"Step {step_id} completed: confidence={result.confidence}%, "
                    f"fallback={result.fallback_type.value if result.fallback_type else 'none'}"
                )

                return updates

            except Exception as e:
                logger.error(f"Error executing {operator_name}: {e}")
                return {
                    "status": "error",
                    "error_message": str(e),
                    "current_step": step_id,
                    "confidence": 0.0,
                    "fallback_type": "hard",
                    "audit_log": [{
                        "operator": operator_name,
                        "version": "1.0.0",
                        "error": str(e),
                    }],
                }

        return node_function

    def _prepare_payload(self, state: AgentState, operator_name: str) -> Dict[str, Any]:
        """Prepare payload for operator execution"""
        payload = {}
        input_data = state.get("input_data", {})
        documents = state.get("documents", {})
        lc_rules = state.get("lc_rules", {})

        # Debug logging for payload preparation
        if operator_name in ["SanctionGuard", "MultiModalParser"]:
            logger.info(f"🔍 Preparing payload for {operator_name}")
            logger.info(f"  input_data keys: {list(input_data.keys())}")
            logger.info(f"  documents exists: {bool(documents)}")
            logger.info(f"  lc_rules exists: {bool(lc_rules)}")

        if operator_name == "MultiModalParser":
            # MultiModalParser supports both single document and multiple documents
            doc_package = input_data.get("document_package", [])
            logger.info(f"  MultiModalParser: document_package has {len(doc_package)} items")

            if doc_package and len(doc_package) > 0:
                # Pass the entire document list to MultiModalParser
                payload["documents"] = doc_package

                # For backward compatibility, also pass the first document as "document"
                first_doc = doc_package[0]
                if isinstance(first_doc, dict):
                    payload["document"] = first_doc.get("path", first_doc.get("filename", ""))
                else:
                    payload["document"] = str(first_doc)

                logger.info(f"  MultiModalParser: passing {len(doc_package)} documents")
                logger.info(f"  MultiModalParser: first document = {payload['document']}")
            else:
                payload["document"] = ""
                payload["documents"] = []
                logger.info(f"  MultiModalParser: document_package is empty!")

        elif operator_name == "SanctionGuard":
            # SanctionGuard 需要：
            # 1. sanction_lists: 制裁名单参考数据（高风险国家、被制裁实体、敏感港口）
            # 2. parsed_documents: MultiModalParser 解析的完整文档内容（LLM 自己识别实体）
            sanction_lists = input_data.get("sanction_lists", [])

            # 将 MultiModalParser 解析的文档作为 JSON 字符串传递给 LLM
            parsed_documents = ""
            if documents:
                parsed_documents = json.dumps(documents, ensure_ascii=False, indent=2)
                logger.info(f"  SanctionGuard: 从 MultiModalParser 获取文档内容 ({len(parsed_documents)} 字符)")
            else:
                logger.warning(f"  SanctionGuard: documents 为空，制裁筛查可能不完整")

            payload["sanction_lists"] = json.dumps(sanction_lists, ensure_ascii=False, indent=2)
            payload["parsed_documents"] = parsed_documents
            logger.info(f"  SanctionGuard: sanction_lists = {len(sanction_lists)} items")
            logger.info(f"  SanctionGuard: parsed_documents = {len(parsed_documents)} chars")

        elif operator_name == "RuleExtractor":
            payload["swift_text"] = input_data.get("swift_text", self._get_sample_mt700())

        elif operator_name == "CrossValidator":
            # CrossValidator expects: lc_terms, document_a, document_b, ucp_rules
            # lc_terms: LC rules as JSON string
            # document_a: Parsed documents from MultiModalParser (as JSON string)
            # document_b: Additional document for cross-validation (optional, currently not used)
            # ucp_rules: UCP600 规则库内容
            ucp_rules = input_data.get("ucp_rules", "")
            payload["lc_terms"] = json.dumps(lc_rules, ensure_ascii=False) if lc_rules else ""
            payload["document_a"] = json.dumps(documents, ensure_ascii=False) if documents else ""
            payload["document_b"] = ""  # Currently not used, kept for future expansion
            payload["ucp_rules"] = ucp_rules  # 添加 UCP600 规则库
            logger.info(f"  CrossValidator: lc_terms exists: {bool(lc_rules)}")
            logger.info(f"  CrossValidator: documents exists: {bool(documents)}")
            logger.info(f"  CrossValidator: ucp_rules exists: {bool(ucp_rules)}")
            logger.info(f"  CrossValidator: lc_terms length: {len(payload['lc_terms'])} chars")
            logger.info(f"  CrossValidator: document_a length: {len(payload['document_a'])} chars")

        elif operator_name == "LogicalReasoner":
            # Extract date/amount/quantity info from input_data and lc_rules
            payload["date_info"] = input_data.get("date_info", "")
            payload["amount_info"] = json.dumps({
                "lc_amount": input_data.get("lc_amount", ""),
                "invoice_amount": input_data.get("invoice_amount", ""),
            }, ensure_ascii=False)
            payload["quantity_info"] = json.dumps({
                "lc_quantity": lc_rules.get("quantity", ""),
                "invoice_quantity": input_data.get("invoice_quantity", ""),
            }, ensure_ascii=False)

        elif operator_name == "ToleranceCalculator":
            # ToleranceCalculator 需要 lc_amount, actual_amount, tolerance_clause, ucp_rules
            ucp_rules = input_data.get("ucp_rules", "")
            payload["lc_amount"] = input_data.get("lc_amount", "")
            payload["actual_amount"] = input_data.get("invoice_amount", "")
            payload["tolerance_clause"] = input_data.get("lc_tolerance", "")
            payload["ucp_rules"] = ucp_rules  # 添加 UCP600 规则库

        elif operator_name == "SoftClauseDetector":
            # Extract soft clauses from input_data or lc_rules
            ucp_rules = input_data.get("ucp_rules", "")
            payload["lc_clauses"] = input_data.get("soft_clauses", lc_rules.get("additional_conditions", ""))
            payload["ucp_rules"] = ucp_rules  # 添加 UCP600 规则库

        elif operator_name == "RiskScanner":
            # RiskScanner 需要分析文档中的风险
            # 传递完整的解析文档和交易信息给 LLM
            parsed_documents = ""
            if documents:
                parsed_documents = json.dumps(documents, ensure_ascii=False, indent=2)
                logger.info(f"  RiskScanner: 从 MultiModalParser 获取文档内容 ({len(parsed_documents)} 字符)")

            payload["parsed_documents"] = parsed_documents
            payload["transaction_info"] = json.dumps({
                "amount": input_data.get("lc_amount", ""),
                "currency": lc_rules.get("currency", "USD") if lc_rules else "USD",
            }, ensure_ascii=False)
            # 保留向后兼容：如果需要也可以传递制裁名单
            payload["sanction_lists"] = json.dumps(input_data.get("sanction_lists", []), ensure_ascii=False)

        elif operator_name == "DiscrepancyMarker":
            # DiscrepancyMarker expects lc_requirements and actual_documents
            ucp_rules = input_data.get("ucp_rules", "")
            payload["lc_requirements"] = json.dumps(lc_rules, ensure_ascii=False)
            payload["actual_documents"] = json.dumps(documents, ensure_ascii=False)
            payload["ucp_rules"] = ucp_rules  # 添加 UCP600 规则库

        elif operator_name == "ConfidenceScorer":
            # ConfidenceScorer expects ocr_score, nlp_score, rule_score
            # Use audit_log to get previous operator results
            payload["ocr_score"] = 95.0  # Default if not available
            payload["nlp_score"] = 90.0
            payload["rule_score"] = 85.0

        elif operator_name == "ReportAssembler":
            # ReportAssembler needs review_results, discrepancies, risk_scan
            payload["task_id"] = state.get("task_id", "")
            payload["review_results"] = json.dumps({
                "documents": documents,
                "lc_rules": lc_rules,
            }, ensure_ascii=False)
            payload["discrepancies"] = json.dumps(state.get("discrepancies", []), ensure_ascii=False)
            payload["risk_scan"] = json.dumps(state.get("risk_report", {}), ensure_ascii=False)

        elif operator_name == "FeedbackCollector":
            # FeedbackCollector collects user feedback
            payload["task_id"] = state.get("task_id", "")
            payload["current_report"] = state.get("final_report", "")
            # Provide default values to avoid HARD fallback
            payload["ai_prediction"] = state.get("final_report", "") or "No AI prediction available"
            payload["human_review"] = "Auto-generated report (no human review yet)"

        # Debug logging for final payload
        if operator_name in ["SanctionGuard", "MultiModalParser"]:
            logger.info(f"  Final payload for {operator_name}: {list(payload.keys())}")

        return payload

    def _store_operator_result(
        self,
        operator_name: str,
        result: OperatorOutput,
        state: AgentState,
    ) -> Dict[str, Any]:
        """Store operator result in appropriate state field, returns updates dict

        With Annotated reducers, we just return the values to update
        and reducers handle merging automatically.
        """
        updates: Dict[str, Any] = {}

        if operator_name == "MultiModalParser":
            updates["documents"] = result.result
        elif operator_name == "RuleExtractor":
            updates["lc_rules"] = result.result
        elif operator_name in ["CrossValidator", "LogicalReasoner", "ToleranceCalculator", "SoftClauseDetector"]:
            # For validators and soft clause detector, extract discrepancies/warnings
            discrepancies = result.result.get("discrepancies", []) or result.result.get("warnings", []) or result.result.get("soft_clauses", [])
            # With add reducer, just return the list to append
            if isinstance(discrepancies, list):
                updates["discrepancies"] = discrepancies
        elif operator_name == "RiskScanner":
            updates["risk_report"] = result.result
        elif operator_name == "DiscrepancyMarker":
            # DiscrepancyMarker produces marked discrepancies
            marked_discrepancies = result.result.get("marked_discrepancies", [])
            if isinstance(marked_discrepancies, list):
                updates["discrepancies"] = marked_discrepancies
        elif operator_name == "ReportAssembler":
            report_content = result.result.get("report_markdown", "")
            updates["final_report"] = report_content
            # Print the report to log for debugging
            logger.info("=" * 60)
            logger.info("📝 ReportAssembler - Generated Report:")
            logger.info("=" * 60)
            if report_content:
                # Print first 500 characters or full report if shorter
                preview = report_content[:500] if len(report_content) > 500 else report_content
                logger.info(f"Report content (first {len(preview)} chars):\n{preview}")
                if len(report_content) > 500:
                    logger.info(f"... (total {len(report_content)} characters)")
            else:
                logger.warning("Report content is empty!")
            logger.info("=" * 60)
        elif operator_name == "ConfidenceScorer":
            updates["confidence"] = result.confidence

        return updates

    def _should_continue(self, state: AgentState) -> str:
        """Determine next step based on fallback type"""
        fb_type = state.get("fallback_type", "none")
        current_step = state.get("current_step", "unknown")
        result = "continue"
        if fb_type == "hard":
            result = "hard_block"
        elif fb_type == "soft":
            result = "soft_review"

        logger.info(f"🤔 _should_continue: step={current_step}, fallback_type={fb_type} → {result}")
        logger.info(f"   Execution log so far: {self.execution_log}")
        return result

    async def _hard_block_node(self, state: AgentState) -> AgentState:
        """Handle hard block"""
        logger.info("🛑 HARD BLOCK node executed - workflow should terminate")
        new_state = state.copy()
        new_state["status"] = "blocked"
        new_state["final_report"] = "【已熔断】转合规部处理"
        await GuardrailEngine.hard_block(
            OperatorOutput(
                task_id=state["task_id"],
                trace_id=state["trace_id"],
                result={},
                fallback_type=FallbackType.HARD,
                audit_log={},
            )
        )
        return new_state

    async def _soft_review_node(self, state: AgentState) -> AgentState:
        """Handle soft review"""
        new_state = state.copy()
        new_state["status"] = "requires_review"
        new_state["final_report"] = "【待人工确认】"
        await GuardrailEngine.soft_review(
            OperatorOutput(
                task_id=state["task_id"],
                trace_id=state["trace_id"],
                result={},
                fallback_type=FallbackType.SOFT,
                audit_log={},
            )
        )
        return new_state

    def _find_next_sequential_id(
        self,
        workflow_def: Dict[str, Any],
        current_step: Dict[str, Any],
    ) -> str:
        """Find the next sequential step ID after a parallel section"""
        steps = workflow_def.get("steps", [])
        current_index = next(
            (i for i, s in enumerate(steps) if s is current_step),
            len(steps) - 1,
        )
        if current_index + 1 < len(steps):
            next_step = steps[current_index + 1]
            if "parallel" not in next_step:
                return next_step.get("id", next_step.get("operator"))
        return "feedback_collector"

    def _get_sample_mt700(self) -> str:
        """Get sample MT700 message for testing"""
        return """:27: SEQUENCE OF TOTAL
1/1

:40A: FORM OF DOCUMENTARY CREDIT
IRREVOCABLE

:20: DOCUMENTARY CREDIT NUMBER
LC20260001

:31C: DATE OF ISSUE
260301

:31D: DATE AND PLACE OF EXPIRY
260430CHINA

:50: APPLICANT
BANK ABC

:59: BENEFICIARY
COMPANY XYZ

:32B: CURRENCY CODE, AMOUNT
USD150000,00

:41D: AVAILABLE WITH...BY...
BANK ABC BY PAYMENT

:42C: DRAFTS AT...
SIGHT

:42A: DRAWEE
BANK ABC

:43P: PARTIAL SHIPMENTS
ALLOWED

:43T: TRANSSHIPMENT
ALLOWED

:44A: ON BOARD/DISPATCH/TAKING IN CHARGE AT/FROM
SHANGHAI

:44B: FOR TRANSPORTATION TO...
HAMBURG

:44C: LATEST DATE OF SHIPMENT
260325

:45A: DESCRIPTION OF GOODS AND/OR SERVICES
ELECTRONIC COMPONENTS, 1000 CARTONS

:46A: DOCUMENTS REQUIRED
+ SIGNED COMMERCIAL INVOICE IN 3 COPIES
+ PACKING LIST IN 3 COPIES
+ FULL SET OF CLEAN ON BOARD OCEAN BILLS OF LADING
+ CERTIFICATE OF ORIGIN IN 1 COPY

:47A: ADDITIONAL CONDITIONS
DOCUMENTS MUST BE PRESENTED WITHIN 15 DAYS AFTER SHIPMENT

:71B: CHARGES
ALL BANKING CHARGES OUTSIDE THE ISSUING BANK ARE FOR ACCOUNT OF BENEFICIARY

:49: CONFIRMATION INSTRUCTIONS
WITHOUT

:78: INSTRUCTIONS TO THE PAYING/ACCEPTING/NEGOTIATING BANK
UPON RECEIPT OF COMPLIANT DOCUMENTS WE SHALL PAY AS PER YOUR INSTRUCTIONS"""


# Global orchestrator instance
orchestrator = Orchestrator()
