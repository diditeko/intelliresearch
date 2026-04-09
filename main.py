"""
IntelliResearch AI Platform - CLI Entry Point

Usage:
    python main.py "What is Tesla's business model and competitive advantage?"
    python main.py --format pdf "Compare NVIDIA and Tesla's AI strategies"
    python main.py --agent research "Find information about BCA bank"

Requires:
    - .env file with API keys (claude_apikey, model_embedding, etc.)
    - Processed documents in data/processed/ (run src/Rag/parsing.py first)
"""

import argparse
import sys
import os
import logging
import json
from pathlib import Path
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from src.core.llm_provider import LLMProvider
from src.Rag.retriever2 import HybridRetriever
from src.Rag.chunking import chunking_document
from src.agents.orchestrator import Orchestrator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def build_retriever(llm):
    """Build the HybridRetriever from processed documents"""
    data_path = "data/processed/*"
    try:
        docs = chunking_document(data_path)
        retriever = HybridRetriever(llm=llm, documents=docs)
        return retriever
    except Exception as e:
        logger.warning(f"Failed to build retriever: {e}. Running without RAG.")
        return None


def print_result(result: dict, output_format: str, output_dir: str):
    """Print and save workflow result"""
    status = result.get("status", "unknown")
    print(f"\n{'='*60}")
    print(f"Status: {status}")
    print(f"{'='*60}\n")

    # Print report if available
    report = result.get("report", {})
    if isinstance(report, dict):
        report_data = report.get("result", report)
        if isinstance(report_data, dict):
            full_report = report_data.get("full_report", "")
            if full_report:
                print(full_report)

                # Save to file
                Path(output_dir).mkdir(parents=True, exist_ok=True)
                ext = "md" if output_format == "markdown" else output_format
                filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
                filepath = Path(output_dir) / filename
                filepath.write_text(full_report, encoding="utf-8")
                print(f"\nReport saved to: {filepath}")
                return

    # Fallback: print raw result
    print(json.dumps(result, indent=2, default=str)[:5000])

    # Print errors
    errors = result.get("errors", [])
    if errors:
        print(f"\nErrors:")
        for err in errors:
            print(f"  - {err}")

    # Print fact-check summary
    fact_check = result.get("fact_check_results", {})
    if isinstance(fact_check, dict):
        fc_result = fact_check.get("result", fact_check)
        if isinstance(fc_result, dict):
            accuracy = fc_result.get("overall_accuracy", None)
            if accuracy is not None:
                print(f"\nFact-Check Accuracy: {accuracy:.1%}")


def run_single_agent(orchestrator: Orchestrator, agent_name: str, query: str):
    """Run a single agent and print results"""
    print(f"\nRunning {agent_name} agent...")
    result = orchestrator.run_single_agent(agent_name, query)

    print(f"\nStatus: {'Success' if result.get('success') else 'Failed'}")
    print(f"Agent: {result.get('agent', agent_name)}")

    # Print result content
    agent_result = result.get("result", {})
    if isinstance(agent_result, dict):
        print(json.dumps(agent_result, indent=2, default=str)[:3000])
    else:
        print(str(agent_result)[:3000])


def main():
    parser = argparse.ArgumentParser(
        description="IntelliResearch AI Platform - Multi-Agent Research System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py "What is Tesla's business model?"
  python main.py --format html "Compare NVIDIA and GOTO financial performance"
  python main.py --agent research "BCA bank revenue trends"
  python main.py --no-rag "General AI market analysis 2024"
        """,
    )
    parser.add_argument("query", help="Research query or question")
    parser.add_argument("--format", "-f", default="markdown",
                        choices=["markdown", "html", "pdf", "docx"],
                        help="Output format (default: markdown)")
    parser.add_argument("--output", "-o", default="data/reports",
                        help="Output directory (default: data/reports)")
    parser.add_argument("--agent", "-a", default=None,
                        choices=["research", "analyst", "writer", "fact_checker", "visualizer"],
                        help="Run a single agent instead of the full workflow")
    parser.add_argument("--no-rag", action="store_true",
                        help="Run without RAG (no knowledge base)")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="Enable debug logging")

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Initialize LLM
    provider = LLMProvider()
    llm = provider.get_llm()

    # Initialize retriever
    retriever = None
    if not args.no_rag:
        retriever = build_retriever(llm)

    # Initialize orchestrator
    orchestrator = Orchestrator(
        llm_provider=provider,
        retriever=retriever,
        output_dir=args.output,
        config={"output_format": args.format},
    )

    if args.agent:
        run_single_agent(orchestrator, args.agent, args.query)
    else:
        result = orchestrator.run(args.query, config={"output_format": args.format})
        print_result(result, args.format, args.output)


if __name__ == "__main__":
    main()
