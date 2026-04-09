"""
Web Search Tool - Tavily API integration

Provides web search capability for the Research Agent.
Compatible with LangChain tool interface (.invoke({"query": ...})).

Usage:
    tool = build_web_search_tool()
    results = tool.invoke({"query": "Tesla revenue 2024"})
"""

import os
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class TavilySearchTool:
    """
    Web search tool using Tavily API.

    Returns results in the format expected by ResearchAgent._search_web():
    List[Dict] with keys: content, title, url, date, score
    """

    name = "tavily_search"

    def __init__(
        self,
        api_key: Optional[str] = None,
        max_results: int = 5,
        search_depth: str = "basic",
        include_answer: bool = True,
        include_raw_content: bool = False,
    ):
        """
        Initialize Tavily search tool.

        Args:
            api_key: Tavily API key (or set TAVILY_API_KEY env var)
            max_results: Max results per search
            search_depth: "basic" (fast) or "advanced" (thorough)
            include_answer: Include AI-generated answer summary
            include_raw_content: Include full page content
        """
        self.api_key = api_key or os.getenv("TAVILY_API_KEY")
        self.max_results = max_results
        self.search_depth = search_depth
        self.include_answer = include_answer
        self.include_raw_content = include_raw_content

        if not self.api_key:
            logger.warning(
                "No Tavily API key found. Set TAVILY_API_KEY in .env. "
                "Web search will be unavailable."
            )

        logger.info(f"TavilySearchTool initialized (depth={search_depth}, max={max_results})")

    @property
    def available(self) -> bool:
        """Check if tool is configured and usable"""
        return self.api_key is not None

    def invoke(self, input_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Execute a web search.

        Args:
            input_data: Dict with "query" key

        Returns:
            List of search result dicts
        """
        query = input_data.get("query", "")
        if not query:
            logger.warning("Empty search query")
            return []

        if not self.available:
            logger.warning("Tavily API key not configured, skipping web search")
            return []

        try:
            from tavily import TavilyClient

            client = TavilyClient(api_key=self.api_key)

            logger.info(f"Searching web: '{query[:80]}...'")

            response = client.search(
                query=query,
                max_results=self.max_results,
                search_depth=self.search_depth,
                include_answer=self.include_answer,
                include_raw_content=self.include_raw_content,
            )

            results = self._parse_response(response)
            logger.info(f"  Found {len(results)} web results")

            return results

        except ImportError:
            logger.error("tavily-python not installed. Run: pip install tavily-python")
            return []
        except Exception as e:
            logger.error(f"Web search failed: {str(e)}")
            return []

    def _parse_response(self, response: Dict) -> List[Dict[str, Any]]:
        """Parse Tavily API response into standardized format"""
        results = []

        # Parse individual results
        for item in response.get("results", []):
            results.append({
                "content": item.get("content", ""),
                "title": item.get("title", "Unknown"),
                "url": item.get("url", ""),
                "date": item.get("published_date", datetime.now().isoformat()),
                "score": item.get("score", 0.0),
                "raw_content": item.get("raw_content", None),
            })

        # If Tavily provided an AI answer, prepend it as a top result
        answer = response.get("answer")
        if answer:
            results.insert(0, {
                "content": answer,
                "title": "Tavily AI Summary",
                "url": "",
                "date": datetime.now().isoformat(),
                "score": 1.0,
            })

        return results


class FallbackSearchTool:
    """
    Fallback search tool when no API key is available.
    Returns empty results with a warning.
    """

    name = "fallback_search"

    def __init__(self):
        logger.info("FallbackSearchTool initialized (no web search API configured)")

    @property
    def available(self) -> bool:
        return False

    def invoke(self, input_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        logger.warning("No web search tool available. Configure TAVILY_API_KEY in .env")
        return []


def build_web_search_tool(
    api_key: Optional[str] = None,
    max_results: int = 5,
    search_depth: str = "basic",
) -> TavilySearchTool:
    """
    Factory function to create a web search tool.

    Returns TavilySearchTool if API key is available,
    otherwise returns FallbackSearchTool.

    Args:
        api_key: Optional Tavily API key override
        max_results: Max results per query
        search_depth: "basic" or "advanced"

    Returns:
        Search tool instance
    """
    key = api_key or os.getenv("TAVILY_API_KEY")

    if key:
        return TavilySearchTool(
            api_key=key,
            max_results=max_results,
            search_depth=search_depth,
        )
    else:
        logger.warning("No TAVILY_API_KEY found. Web search disabled.")
        return FallbackSearchTool()
