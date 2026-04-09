from typing import Dict, Callable
import logging

from langgraph.graph import StateGraph, START, END
from src.core.state_manager import ResearchState

logger = logging.getLogger(__name__)

MAX_RETRIES = 2
ACCURACY_THRESHOLD = 0.2


def route_after_fact_check(state: ResearchState) -> str:
    """
    Conditional routing after fact-checking.

    Returns:
        "pass" - accuracy acceptable, continue to visualizer
        "retry" - accuracy low, retry research (max 2 retries)
        "fail" - max retries exceeded, end workflow
    """
    fact_check = state.get("fact_check_results", {})
    result = fact_check.get("result", fact_check)

    if isinstance(result, dict):
        accuracy = result.get("overall_accuracy", 0.0)
    else:
        accuracy = 1.0  # If no fact check data, assume pass

    retry_count = state.get("retry_count", 0)

    if accuracy >= ACCURACY_THRESHOLD:
        logger.info(f"Fact-check passed (accuracy={accuracy:.2f})")
        return "pass"

    if retry_count < MAX_RETRIES:
        logger.warning(f"Fact-check failed (accuracy={accuracy:.2f}), retry {retry_count + 1}/{MAX_RETRIES}")
        return "retry"

    logger.error(f"Fact-check failed after {MAX_RETRIES} retries, ending workflow")
    return "fail"


def build_workflow(agent_callables: Dict[str, Callable]) -> StateGraph:
    """
    Build the LangGraph workflow.

    The workflow follows this flow:
        START -> research -> analyst -> fact_checker
            -> (pass) -> visualizer -> writer -> END
            -> (retry) -> research (loop, max 2 retries)
            -> (fail) -> END

    Args:
        agent_callables: Dict mapping agent names to callable node functions.
            Each callable takes ResearchState and returns a partial state update dict.

    Returns:
        Compiled LangGraph workflow
    """
    workflow = StateGraph(ResearchState)

    # Add nodes
    workflow.add_node("research", agent_callables["research"])
    workflow.add_node("analyst", agent_callables["analyst"])
    workflow.add_node("fact_checker", agent_callables["fact_checker"])
    workflow.add_node("visualizer", agent_callables["visualizer"])
    workflow.add_node("writer", agent_callables["writer"])

    # Define edges
    workflow.add_edge(START, "research")
    workflow.add_edge("research", "analyst")
    workflow.add_edge("analyst", "fact_checker")

    # Conditional edge after fact-checking
    workflow.add_conditional_edges(
        "fact_checker",
        route_after_fact_check,
        {
            "pass": "visualizer",
            "retry": "research",
            "fail": END,
        },
    )

    workflow.add_edge("visualizer", "writer")
    workflow.add_edge("writer", END)

    return workflow.compile()
