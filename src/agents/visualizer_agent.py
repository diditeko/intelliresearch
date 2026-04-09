from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
import logging
from datetime import datetime
from pathlib import Path
import json

from src.agents.base_agent import BaseAgent, AgentRole
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from config.prompt_loader import load_prompt

logger = logging.getLogger(__name__)


@dataclass
class VisualizationResult:
    """Structured visualization result"""
    charts: List[Dict[str, Any]]
    narratives: List[str]
    output_paths: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: Optional[datetime] = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

    def to_dict(self) -> Dict:
        return {
            "charts": self.charts,
            "narratives": self.narratives,
            "output_paths": self.output_paths,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
        }


class VisualizerAgent(BaseAgent):
    """
    Visualizer Agent - Specialized in data visualization

    This agent:
    1. Extracts chartable data from research/analysis results
    2. Determines the best chart type for each dataset
    3. Creates charts using Plotly (interactive) or Matplotlib (static)
    4. Generates narrative descriptions for each chart
    """

    CHART_TYPES = ["bar", "line", "pie", "scatter", "hbar"]

    def __init__(
        self,
        name: str = "Visualizer Agent",
        llm=None,
        retriever=None,
        output_dir: str = "data/reports/charts",
        preferred_library: str = "plotly",
        config: Optional[Dict] = None,
    ):
        super().__init__(
            name=name,
            role=AgentRole.VISUALIZER,
            llm=llm,
            retriever=retriever,
            tools=[],
            config=config,
        )

        self.output_dir = output_dir
        self.preferred_library = preferred_library
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        self.viz_history: List[VisualizationResult] = []

        logger.info(f"{self.name} initialized (library={preferred_library})")

    def _process_task(self, task: str, context: Dict = None) -> Dict:
        """
        Core visualization logic

        Args:
            task: Visualization instruction
            context: Dict with analysis_results, research_results

        Returns:
            Visualization results
        """
        logger.info(f"{self.name} - Starting visualization")
        context = context or {}

        # Step 1: Extract chartable data
        content = self._prepare_content(context)
        datasets = self._extract_chart_data(content)
        logger.info(f"  Extracted {len(datasets)} datasets")

        if not datasets:
            logger.warning("  No chartable data found")
            return VisualizationResult(
                charts=[], narratives=["No chartable data found in the provided content."],
                output_paths=[], metadata={"datasets_found": 0},
            ).to_dict()

        # Step 2-4: For each dataset, create chart + narrative
        charts = []
        narratives = []
        output_paths = []

        for i, dataset in enumerate(datasets, 1):
            logger.info(f"  Processing dataset {i}/{len(datasets)}: {dataset.get('title', 'Untitled')}")

            # Determine chart type
            chart_spec = self._determine_chart_type(dataset)

            # Create chart
            chart_path = self._create_chart(dataset, chart_spec, i)
            if chart_path:
                output_paths.append(chart_path)

            # Generate narrative
            narrative = self._generate_narrative(dataset, chart_spec)
            narratives.append(narrative)

            charts.append({
                "title": dataset.get("title", f"Chart {i}"),
                "chart_type": chart_spec.get("chart_type", "bar"),
                "data": dataset,
                "spec": chart_spec,
                "path": chart_path,
            })

        result = VisualizationResult(
            charts=charts,
            narratives=narratives,
            output_paths=output_paths,
            metadata={
                "datasets_found": len(datasets),
                "charts_created": len(output_paths),
                "library": self.preferred_library,
            },
        )

        self.viz_history.append(result)
        logger.info(f"{self.name} - Created {len(charts)} visualizations")

        return result.to_dict()

    def _validate_input(self, task: str) -> bool:
        if not task or not task.strip():
            logger.warning("Empty visualization task")
            return False
        return True

    def get_capabilities(self) -> List[str]:
        return [
            "Extract chartable data from analysis results",
            "Create bar, line, pie, scatter, and horizontal bar charts",
            "Generate interactive Plotly charts (HTML)",
            "Generate static Matplotlib charts (PNG)",
            "Write narrative descriptions for each visualization",
            "Automatically choose best chart type for data",
        ]

    # ========================================================================
    # VISUALIZER-SPECIFIC METHODS
    # ========================================================================

    def _prepare_content(self, context: Dict) -> str:
        """Prepare content string from context for data extraction"""
        parts = []

        analysis = context.get("analysis_results", {})
        result = analysis.get("result", analysis)
        if isinstance(result, dict):
            for key in ["patterns", "trends", "insights", "recommendations"]:
                items = result.get(key, [])
                if items:
                    parts.append(f"{key.title()}: " + "; ".join(str(i) for i in items))

        research = context.get("research_results", {})
        r_result = research.get("result", research)
        if isinstance(r_result, dict):
            synthesis = r_result.get("synthesis", "")
            if synthesis:
                parts.append(f"Research: {synthesis[:1000]}")

        return "\n\n".join(parts) if parts else "No data available"

    def _extract_chart_data(self, content: str) -> List[Dict]:
        """Extract chartable data using LLM"""
        prompt_text = load_prompt("visualizer_agent", "extract_data")
        prompt = ChatPromptTemplate.from_template(prompt_text)

        chain = prompt | self.llm | StrOutputParser()
        response = chain.invoke({"content": content[:3000]})

        try:
            # Extract JSON from response
            json_str = response
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0]

            data = json.loads(json_str.strip())
            datasets = data.get("datasets", [])

            # Validate datasets
            valid = []
            for ds in datasets:
                if ds.get("labels") and ds.get("values") and len(ds["labels"]) == len(ds["values"]):
                    valid.append(ds)

            return valid[:5]  # Max 5 charts

        except (json.JSONDecodeError, IndexError, KeyError) as e:
            logger.warning(f"Failed to parse chart data: {e}")
            return []

    def _determine_chart_type(self, dataset: Dict) -> Dict:
        """Determine best chart type using LLM"""
        prompt_text = load_prompt("visualizer_agent", "chart_spec")
        prompt = ChatPromptTemplate.from_template(prompt_text)

        chain = prompt | self.llm | StrOutputParser()
        response = chain.invoke({
            "title": dataset.get("title", ""),
            "labels": str(dataset.get("labels", [])),
            "values": str(dataset.get("values", [])),
            "data_type": dataset.get("data_type", "comparison"),
            "unit": dataset.get("unit", ""),
        })

        try:
            json_str = response
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0]

            spec = json.loads(json_str.strip())
            return spec

        except (json.JSONDecodeError, IndexError):
            logger.warning("Failed to parse chart spec, using defaults")
            return {
                "chart_type": "bar",
                "title": dataset.get("title", "Chart"),
                "x_label": "Category",
                "y_label": "Value",
                "colors": ["#3498db", "#e74c3c", "#2ecc71", "#f39c12", "#9b59b6"],
                "show_values": True,
                "sort_descending": False,
            }

    def _create_chart(self, dataset: Dict, spec: Dict, index: int) -> Optional[str]:
        """Create chart using Plotly or Matplotlib"""
        chart_type = spec.get("chart_type", "bar")
        labels = dataset.get("labels", [])
        values = dataset.get("values", [])
        title = spec.get("title", dataset.get("title", f"Chart {index}"))
        colors = spec.get("colors", ["#3498db", "#e74c3c", "#2ecc71", "#f39c12", "#9b59b6"])

        if self.preferred_library == "plotly":
            return self._create_plotly_chart(chart_type, labels, values, title, spec, colors, index)
        else:
            return self._create_matplotlib_chart(chart_type, labels, values, title, spec, colors, index)

    def _create_plotly_chart(
        self, chart_type: str, labels: List, values: List,
        title: str, spec: Dict, colors: List[str], index: int,
    ) -> Optional[str]:
        """Create interactive Plotly chart"""
        try:
            import plotly.graph_objects as go

            fig = go.Figure()

            if chart_type == "bar":
                fig.add_trace(go.Bar(
                    x=labels, y=values,
                    marker_color=colors[:len(labels)],
                    text=values if spec.get("show_values") else None,
                    textposition="auto",
                ))
            elif chart_type == "hbar":
                fig.add_trace(go.Bar(
                    y=labels, x=values,
                    orientation="h",
                    marker_color=colors[:len(labels)],
                    text=values if spec.get("show_values") else None,
                    textposition="auto",
                ))
            elif chart_type == "line":
                fig.add_trace(go.Scatter(
                    x=labels, y=values,
                    mode="lines+markers",
                    marker=dict(color=colors[0]),
                    line=dict(color=colors[0]),
                ))
            elif chart_type == "pie":
                fig = go.Figure(data=[go.Pie(
                    labels=labels, values=values,
                    marker=dict(colors=colors[:len(labels)]),
                )])
            elif chart_type == "scatter":
                fig.add_trace(go.Scatter(
                    x=labels, y=values,
                    mode="markers",
                    marker=dict(color=colors[0], size=10),
                ))

            fig.update_layout(
                title=title,
                xaxis_title=spec.get("x_label", ""),
                yaxis_title=spec.get("y_label", ""),
                template="plotly_white",
            )

            output_path = str(Path(self.output_dir) / f"chart_{index}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
            fig.write_html(output_path)
            logger.info(f"Plotly chart saved: {output_path}")
            return output_path

        except ImportError:
            logger.warning("Plotly not available, falling back to Matplotlib")
            return self._create_matplotlib_chart(chart_type, labels, values, title, spec, colors, index)
        except Exception as e:
            logger.error(f"Plotly chart creation failed: {e}")
            return None

    def _create_matplotlib_chart(
        self, chart_type: str, labels: List, values: List,
        title: str, spec: Dict, colors: List[str], index: int,
    ) -> Optional[str]:
        """Create static Matplotlib chart"""
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(10, 6))

            if chart_type == "bar":
                bars = ax.bar(labels, values, color=colors[:len(labels)])
                if spec.get("show_values"):
                    for bar, val in zip(bars, values):
                        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                                str(val), ha="center", va="bottom", fontsize=9)
            elif chart_type == "hbar":
                bars = ax.barh(labels, values, color=colors[:len(labels)])
            elif chart_type == "line":
                ax.plot(labels, values, marker="o", color=colors[0])
            elif chart_type == "pie":
                ax.pie(values, labels=labels, colors=colors[:len(labels)], autopct="%1.1f%%")
            elif chart_type == "scatter":
                ax.scatter(labels, values, color=colors[0], s=100)

            ax.set_title(title, fontsize=14, fontweight="bold")
            if chart_type != "pie":
                ax.set_xlabel(spec.get("x_label", ""))
                ax.set_ylabel(spec.get("y_label", ""))

            plt.xticks(rotation=45, ha="right")
            plt.tight_layout()

            output_path = str(Path(self.output_dir) / f"chart_{index}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            plt.savefig(output_path, dpi=150, bbox_inches="tight")
            plt.close(fig)

            logger.info(f"Matplotlib chart saved: {output_path}")
            return output_path

        except ImportError:
            logger.error("Neither Plotly nor Matplotlib available")
            return None
        except Exception as e:
            logger.error(f"Matplotlib chart creation failed: {e}")
            return None

    def _generate_narrative(self, dataset: Dict, spec: Dict) -> str:
        """Generate narrative description for a chart"""
        prompt_text = load_prompt("visualizer_agent", "narrative")
        prompt = ChatPromptTemplate.from_template(prompt_text)

        chain = prompt | self.llm | StrOutputParser()
        return chain.invoke({
            "title": dataset.get("title", ""),
            "chart_type": spec.get("chart_type", "bar"),
            "labels": str(dataset.get("labels", [])),
            "values": str(dataset.get("values", [])),
            "unit": dataset.get("unit", ""),
        })
