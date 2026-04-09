from typing import TypedDict, List, Dict, Any, Optional, Annotated
import logging

logger = logging.getLogger(__name__)


def merge_dicts(left: Dict[str, Any], right: Dict[str, Any]) -> Dict[str, Any]:
    """Merge two dicts, right overrides left"""
    merged = left.copy()
    merged.update(right)
    return merged


def append_list(left: List[str], right: List[str]) -> List[str]:
    """Append items to a list (for error accumulation)"""
    return left + right


class ResearchState(TypedDict):
    """
    LangGraph state flowing through the multi-agent workflow.

    Each agent node reads from this state and returns a partial
    update dict that gets merged back.
    """
    # Input
    query: str
    config: Dict[str, Any]

    # Agent outputs
    research_results: Optional[Dict[str, Any]]
    analysis_results: Optional[Dict[str, Any]]
    fact_check_results: Optional[Dict[str, Any]]
    visualizations: Optional[List[Dict[str, Any]]]
    report: Optional[Dict[str, Any]]

    # Workflow tracking
    current_agent: str
    agent_outputs: Annotated[Dict[str, Any], merge_dicts]
    errors: Annotated[List[str], append_list]
    status: str  # "running", "completed", "failed"
    retry_count: int


def create_initial_state(query: str, config: Optional[Dict] = None) -> ResearchState:
    """
    Create the initial state for a new research workflow.

    Args:
        query: Research query
        config: Optional workflow configuration

    Returns:
        Initial ResearchState
    """
    return {
        "query": query,
        "config": config or {},
        "research_results": None,
        "analysis_results": None,
        "fact_check_results": None,
        "visualizations": None,
        "report": None,
        "current_agent": "",
        "agent_outputs": {},
        "errors": [],
        "status": "running",
        "retry_count": 0,
    }
