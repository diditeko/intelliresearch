"""
src/tools — Agent tool registry

Exposes all tool classes and factory functions for use by agents.
"""

from src.tools.web_search import TavilySearchTool, FallbackSearchTool, build_web_search_tool
from src.tools.web_scraper import WebScraperTool
from src.tools.pdf_processor import PDFProcessorTool, build_pdf_processor
from src.tools.csv_processor import CSVProcessorTool, build_csv_processor
from src.tools.calculator import CalculatorTool, build_calculator
from src.tools.chart_generator import ChartGeneratorTool, build_chart_generator
from src.tools.api_client import APIClientTool, build_api_client, build_public_api_client

__all__ = [
    # Web
    "TavilySearchTool",
    "FallbackSearchTool",
    "build_web_search_tool",
    "WebScraperTool",
    # Documents
    "PDFProcessorTool",
    "build_pdf_processor",
    "CSVProcessorTool",
    "build_csv_processor",
    # Analysis
    "CalculatorTool",
    "build_calculator",
    # Visualization
    "ChartGeneratorTool",
    "build_chart_generator",
    # API
    "APIClientTool",
    "build_api_client",
    "build_public_api_client",
]
