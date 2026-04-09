from typing import Dict, List, Any, Optional
import logging
import uuid

from src.core.llm_provider import LLMProvider
from src.core.state_manager import ResearchState, create_initial_state
from src.core.workflow import build_workflow
from src.core.cost_tracker import get_tracker

from src.agents.research_agent import ResearchAgent
from src.agents.analyst_agent import AnalystAgent
from src.agents.writer_agent import WriterAgent
from src.agents.fact_checker_agent import FactCheckerAgent
from src.agents.visualizer_agent import VisualizerAgent

logger = logging.getLogger(__name__)


class Orchestrator:
    """
    Coordinates the multi-agent research workflow using LangGraph.

    Flow: Research -> Analyst -> Fact-Checker -> (conditional) -> Visualizer -> Writer -> END

    This is NOT a BaseAgent subclass - it is the coordinator that
    instantiates and manages all 5 specialized agents.
    """

    def __init__(
        self,
        llm_provider: LLMProvider,
        retriever=None,
        web_search_tool=None,
        output_dir: str = "data/reports",
        config: Optional[Dict] = None,
    ):
        """
        Initialize the Orchestrator.

        Args:
            llm_provider: LLMProvider instance for creating LLM instances
            retriever: Optional HybridRetriever for RAG
            web_search_tool: Optional web search tool
            output_dir: Directory for report output
            config: Additional configuration
        """
        self.llm_provider = llm_provider
        self.config = config or {}
        self.output_dir = output_dir

        # Tiered LLM instances:
        #   - quality (Sonnet) for synthesis-heavy agents
        #   - fast (Haiku) for deterministic / structured sub-tasks
        llm_quality = llm_provider.get_llm(tier="quality", max_tokens=4096)
        llm_fast_small = llm_provider.get_llm(tier="fast", max_tokens=1200)
        llm_fast_medium = llm_provider.get_llm(tier="fast", max_tokens=2000)

        # Initialize all agents
        self.research_agent = ResearchAgent(
            llm=llm_quality,
            retriever=retriever,
            web_search_tool=web_search_tool,
        )
        self.analyst_agent = AnalystAgent(
            llm=llm_fast_medium,
            retriever=retriever,
        )
        self.fact_checker_agent = FactCheckerAgent(
            llm=llm_fast_small,
            retriever=retriever,
            web_search_tool=web_search_tool,
        )
        self.visualizer_agent = VisualizerAgent(
            llm=llm_fast_small,
            output_dir=f"{output_dir}/charts",
        )
        self.writer_agent = WriterAgent(
            llm=llm_quality,
            retriever=retriever,
            output_format=self.config.get("output_format", "markdown"),
            output_dir=output_dir,
        )

        # Build LangGraph workflow
        agent_callables = {
            "research": self._run_research,
            "analyst": self._run_analyst,
            "fact_checker": self._run_fact_checker,
            "visualizer": self._run_visualizer,
            "writer": self._run_writer,
        }
        self.workflow = build_workflow(agent_callables)

        logger.info("Orchestrator initialized with all 5 agents")

    def run(self, query: str, config: Optional[Dict] = None, session_id: Optional[str] = None) -> Dict:
        """
        Execute the full research workflow (synchronous).

        Args:
            query: Research query
            config: Optional workflow configuration overrides
            session_id: DB session UUID used as cost-tracking key (auto-generated if omitted)

        Returns:
            Final workflow state with all agent outputs plus ``cost_summary`` key
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"Starting Research Workflow")
        logger.info(f"Query: {query}")
        logger.info(f"{'='*60}\n")

        tracker = get_tracker()
        sid = session_id or str(uuid.uuid4())
        tracker.start_session(sid)

        merged_config = {**self.config, **(config or {}), "session_id": sid}
        initial_state = create_initial_state(query, merged_config)

        try:
            final_state = self.workflow.invoke(initial_state)
            final_state["status"] = "completed"
            logger.info(f"\n{'='*60}")
            logger.info("Research Workflow COMPLETED")
            logger.info(f"{'='*60}\n")
        except Exception as e:
            logger.error(f"Workflow failed: {str(e)}")
            final_state = {**initial_state, "status": "failed", "errors": [str(e)]}
        finally:
            cost_session = tracker.end_session(sid)
            final_state["cost_summary"] = cost_session.to_dict() if cost_session else {}

        return final_state

    async def arun(self, query: str, config: Optional[Dict] = None, session_id: Optional[str] = None) -> Dict:
        """
        Execute the full research workflow (async).

        Args:
            query: Research query
            config: Optional workflow configuration overrides
            session_id: DB session UUID used as cost-tracking key (auto-generated if omitted)

        Returns:
            Final workflow state plus ``cost_summary`` key
        """
        tracker = get_tracker()
        sid = session_id or str(uuid.uuid4())
        tracker.start_session(sid)

        merged_config = {**self.config, **(config or {}), "session_id": sid}
        initial_state = create_initial_state(query, merged_config)

        try:
            final_state = await self.workflow.ainvoke(initial_state)
            final_state["status"] = "completed"
        except Exception as e:
            logger.error(f"Async workflow failed: {str(e)}")
            final_state = {**initial_state, "status": "failed", "errors": [str(e)]}
        finally:
            cost_session = tracker.end_session(sid)
            final_state["cost_summary"] = cost_session.to_dict() if cost_session else {}

        return final_state

    # ========================================================================
    # NODE FUNCTIONS - Each wraps an agent and maps state in/out
    # ========================================================================

    def _run_research(self, state: ResearchState) -> Dict:
        """LangGraph node: Research Agent"""
        logger.info("\n--- Research Agent ---")
        result = self.research_agent.execute(state["query"], context=state.get("config"))
        return {
            "research_results": result,
            "current_agent": "research",
            "agent_outputs": {"research": result},
        }

    def _run_analyst(self, state: ResearchState) -> Dict:
        """
        LangGraph node: Analyst Agent.

        Runs concurrently with ``_run_fact_checker`` — both fan out from
        research and fan in at the visualizer. Do NOT write to ``current_agent``
        here (handled by reducer; kept free of concurrent churn).
        """
        logger.info("\n--- Analyst Agent (parallel) ---")
        context = {"research_results": state.get("research_results")}
        result = self.analyst_agent.execute(state["query"], context=context)
        return {
            "analysis_results": result,
            "agent_outputs": {"analyst": result},
        }

    def _run_fact_checker(self, state: ResearchState) -> Dict:
        """
        LangGraph node: Fact-Checker Agent (runs in parallel with Analyst).
        """
        logger.info("\n--- Fact-Checker Agent (parallel) ---")

        # Extract text to verify from research synthesis
        research = state.get("research_results", {})
        research_result = research.get("result", {})
        if isinstance(research_result, dict):
            text_to_verify = research_result.get("synthesis", "")
            sources = research_result.get("sources", [])
        else:
            text_to_verify = str(research_result)[:2000]
            sources = []

        context = {
            "text_to_verify": text_to_verify,
            "sources": sources,
        }
        result = self.fact_checker_agent.execute("Verify research findings", context=context)
        return {
            "fact_check_results": result,
            "agent_outputs": {"fact_checker": result},
            "retry_count": 1,  # additive reducer; no longer triggers retry loop
        }

    def _run_visualizer(self, state: ResearchState) -> Dict:
        """LangGraph node: Visualizer Agent"""
        logger.info("\n--- Visualizer Agent ---")
        context = {
            "analysis_results": state.get("analysis_results"),
            "research_results": state.get("research_results"),
        }
        result = self.visualizer_agent.execute(
            "Create visualizations for analysis results", context=context
        )
        return {
            "visualizations": [result] if result else [],
            "current_agent": "visualizer",
            "agent_outputs": {"visualizer": result},
        }

    def _run_writer(self, state: ResearchState) -> Dict:
        """LangGraph node: Writer Agent"""
        logger.info("\n--- Writer Agent ---")
        context = {
            "research_results": state.get("research_results"),
            "analysis_results": state.get("analysis_results"),
            "visualizations": state.get("visualizations"),
            "fact_check_results": state.get("fact_check_results"),
        }
        result = self.writer_agent.execute(state["query"], context=context)
        return {
            "report": result,
            "current_agent": "writer",
            "status": "completed",
            "agent_outputs": {"writer": result},
        }

    # ========================================================================
    # UTILITY METHODS
    # ========================================================================

    def get_agent_statuses(self) -> List[Dict]:
        """Get status of all agents"""
        return [
            agent.get_status()
            for agent in [
                self.research_agent,
                self.analyst_agent,
                self.fact_checker_agent,
                self.visualizer_agent,
                self.writer_agent,
            ]
        ]

    def run_single_agent(self, agent_name: str, query: str, context: Dict = None) -> Dict:
        """
        Run a single agent outside the workflow.

        Args:
            agent_name: One of research, analyst, writer, fact_checker, visualizer
            query: Task/query
            context: Optional context

        Returns:
            Agent result
        """
        agent_map = {
            "research": self.research_agent,
            "analyst": self.analyst_agent,
            "writer": self.writer_agent,
            "fact_checker": self.fact_checker_agent,
            "visualizer": self.visualizer_agent,
        }

        agent = agent_map.get(agent_name)
        if not agent:
            raise ValueError(f"Unknown agent: {agent_name}. Available: {list(agent_map.keys())}")

        return agent.execute(query, context=context)
