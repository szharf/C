#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simple script to check the LangGraph structure without running the workflow
"""

import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

logger = logging.getLogger(__name__)

# Import operators to trigger registration
from app.operator_sdk.operators import (
    sanction_guard, multimodal_parser, rule_extractor,
    cross_validator, logical_reasoner, risk_scanner,
    confidence_scorer, report_assembler, soft_clause_detector,
    discrepancy_marker, tolerance_calculator, feedback_collector,
)

# Import orchestrator
from app.services.orchestrator import Orchestrator
from app.workflows.loader import workflow_loader

# Load workflow definition
workflow_def = workflow_loader.load("c01_lc_review")

print("=" * 60)
print("Workflow Definition:")
print("=" * 60)
print(f"Workflow ID: {workflow_def['workflow_id']}")
print(f"Name: {workflow_def['name']}")
print(f"Steps: {len(workflow_def['steps'])}")

print("\n" + "=" * 60)
print("Workflow Steps:")
print("=" * 60)
for i, step in enumerate(workflow_def['steps']):
    if "parallel" in step:
        print(f"{i}. [PARALLEL]")
        for p_step in step['parallel']:
            print(f"   - {p_step.get('id', p_step.get('operator'))} ({p_step.get('operator')})")
    else:
        print(f"{i}. {step.get('id', step.get('operator'))} ({step.get('operator')})")

print("\n" + "=" * 60)
print("Creating Graph to Check Edges:")
print("=" * 60)

# Create orchestrator (this will create the graph)
orchestrator = Orchestrator()

# Get or create graph (this will trigger edge creation)
try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.checkpoint.memory import MemorySaver
    from typing import Annotated
    from operator import add

    from app.services.orchestrator import AgentState
    from app.operator_sdk import get_operator

    # Build graph
    workflow = StateGraph(AgentState)

    # Build nodes from workflow definition
    node_map = {}
    for i, step in enumerate(workflow_def.get("steps", [])):
        if "parallel" in step:
            for parallel_step in step["parallel"]:
                node_id = parallel_step.get("id", parallel_step.get("operator"))
                workflow.add_node(node_id, lambda state: {"current_step": node_id})
                node_map[node_id] = i
                print(f"Added node: {node_id}")
        else:
            node_id = step.get("id", step.get("operator"))
            workflow.add_node(node_id, lambda state: {"current_step": node_id})
            node_map[node_id] = i
            print(f"Added node: {node_id}")

    # Add fallback nodes
    workflow.add_node("hard_block", lambda state: {"status": "blocked"})
    workflow.add_node("soft_review", lambda state: {"status": "review"})

    # Build edges
    entry_point = workflow_def.get("steps", [{}])[0].get("id", "pre_sanction")
    print(f"\nEntry point: {entry_point}")
    workflow.add_edge(START, entry_point)

    # Connect nodes
    prev_id = entry_point
    for i, step in enumerate(workflow_def.get("steps", [])[1:], start=1):
        if "parallel" in step:
            # Handle parallel branch
            parallel_ids = []
            for parallel_step in step["parallel"]:
                p_id = parallel_step.get("id", parallel_step.get("operator"))
                parallel_ids.append(p_id)
                # Connect previous step to this parallel node
                workflow.add_edge(prev_id, p_id)
                print(f"Added edge: {prev_id} → {p_id}")

            # Find next sequential step after parallel
            steps = workflow_def.get("steps", [])
            current_index = next(
                (j for j, s in enumerate(steps) if s is step),
                len(steps) - 1,
            )
            next_id = None
            if current_index + 1 < len(steps):
                next_step = steps[current_index + 1]
                if "parallel" not in next_step:
                    next_id = next_step.get("id", next_step.get("operator"))
            else:
                next_id = "feedback_collector"

            # Connect all parallel nodes to the next step
            if next_id:
                for p_id in parallel_ids:
                    workflow.add_edge(p_id, next_id)
                    print(f"Added edge: {p_id} → {next_id}")
                prev_id = next_id
            else:
                prev_id = parallel_ids[0] if parallel_ids else prev_id
        else:
            step_id = step.get("id", step.get("operator"))
            workflow.add_edge(prev_id, step_id)
            print(f"Added edge: {prev_id} → {step_id}")
            prev_id = step_id

    # Add final conditional edges for fallback routing
    last_step = workflow_def.get("steps", [])[-1]
    if "parallel" in last_step:
        last_id = last_step["parallel"][-1].get("id", "feedback_collector")
    else:
        last_id = last_step.get("id", last_step.get("operator"))

    print(f"\nLast step: {last_id}")
    print(f"Adding conditional edges from {last_id}")

    workflow.add_conditional_edges(
        last_id,
        lambda state: "continue",
        {
            "hard_block": "hard_block",
            "soft_review": "soft_review",
            "continue": END,
        },
    )

    workflow.add_edge("hard_block", END)
    workflow.add_edge("soft_review", END)

    # Compile graph
    graph = workflow.compile()

    print("\n" + "=" * 60)
    print("Graph Structure:")
    print("=" * 60)
    print(f"Nodes: {list(workflow.nodes.keys())}")

    # Print edges (if available)
    try:
        print(f"Edges: {list(workflow.edges.keys())}")
    except Exception as e:
        print(f"Could not print edges: {e}")

    print("\n" + "=" * 60)
    print("Expected Execution Order:")
    print("=" * 60)
    print("START → pre_sanction → parser → rule_extractor")
    print("     → [cross_validator, logical_reasoner, tolerance_calculator, soft_clause] (parallel)")
    print("     → risk_scanner → discrepancy_marker → confidence_scorer")
    print("     → report_assembler → feedback_collector → END")

except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
