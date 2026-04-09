"""
LangGraph workflow — parallel multi-agent research pipeline.

Flow:
    START
      └── research
           ├── analyst       ┐
           └── fact_checker  ┴──► visualizer ──► writer ──► END

``analyst`` and ``fact_checker`` both consume ``research_results`` and run
concurrently — LangGraph automatically fans in before entering ``visualizer``.

The original retry loop (fact_check → research) was removed: retries roughly
doubled latency for minimal accuracy gain. Low-confidence fact-check results
are now surfaced as report warnings instead.
"""

from __future__ import annotations

import logging
from typing import Callable, Dict

from langgraph.graph import END, START, StateGraph

from src.core.state_manager import ResearchState

logger = logging.getLogger(__name__)


def build_workflow(agent_callables: Dict[str, Callable]) -> StateGraph:
    """
    Build and compile the parallel multi-agent workflow.

    Args:
        agent_callables: Dict mapping agent name to node function.
            Each node takes ResearchState and returns a partial state dict.

    Returns:
        Compiled LangGraph workflow ready for ``.invoke()`` / ``.ainvoke()``.
    """
    workflow = StateGraph(ResearchState)

    # Nodes
    workflow.add_node("research", agent_callables["research"])
    workflow.add_node("analyst", agent_callables["analyst"])
    workflow.add_node("fact_checker", agent_callables["fact_checker"])
    workflow.add_node("visualizer", agent_callables["visualizer"])
    workflow.add_node("writer", agent_callables["writer"])

    # Edges
    workflow.add_edge(START, "research")

    # Fan-out: research → [analyst, fact_checker] run in parallel
    workflow.add_edge("research", "analyst")
    workflow.add_edge("research", "fact_checker")

    # Fan-in: visualizer waits for BOTH analyst and fact_checker
    workflow.add_edge("analyst", "visualizer")
    workflow.add_edge("fact_checker", "visualizer")

    workflow.add_edge("visualizer", "writer")
    workflow.add_edge("writer", END)

    logger.info(
        "Workflow compiled (parallel: analyst ∥ fact_checker, no retry loop)"
    )
    return workflow.compile()
