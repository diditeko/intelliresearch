"""
Chart Generator Tool - Standalone Plotly/Matplotlib chart creation

Provides chart creation capability as an injectable tool for agents
that don't embed visualization logic directly.

Supports: bar, hbar, line, pie, scatter, area charts.
Output: HTML (Plotly interactive) or PNG (Matplotlib static).

Usage:
    gen = ChartGeneratorTool(output_dir="data/reports/charts")
    result = gen.invoke({
        "title": "Revenue by Quarter",
        "chart_type": "bar",
        "labels": ["Q1", "Q2", "Q3", "Q4"],
        "values": [120, 145, 132, 178],
        "x_label": "Quarter",
        "y_label": "Revenue ($M)",
    })
"""

import logging
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

DEFAULT_COLORS = ["#3498db", "#e74c3c", "#2ecc71", "#f39c12", "#9b59b6",
                  "#1abc9c", "#e67e22", "#34495e", "#e91e63", "#00bcd4"]

SUPPORTED_TYPES = {"bar", "hbar", "line", "pie", "scatter", "area"}


class ChartGeneratorTool:
    """
    Chart generator tool supporting Plotly (interactive) and Matplotlib (static).

    Plotly output: .html file (preferred)
    Matplotlib output: .png file (fallback or explicit)

    Returns result dict with output_path, chart_type, title, success.
    """

    name = "chart_generator"

    def __init__(
        self,
        output_dir: str = "data/reports/charts",
        preferred_library: str = "plotly",
        default_width: int = 900,
        default_height: int = 500,
    ):
        """
        Initialize chart generator.

        Args:
            output_dir: Directory to save chart files
            preferred_library: "plotly" or "matplotlib"
            default_width: Chart width in pixels
            default_height: Chart height in pixels
        """
        self.output_dir = output_dir
        self.preferred_library = preferred_library
        self.default_width = default_width
        self.default_height = default_height
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        logger.info(f"ChartGeneratorTool initialized (library={preferred_library}, dir={output_dir})")

    @property
    def available(self) -> bool:
        try:
            import plotly  # noqa: F401
            return True
        except ImportError:
            pass
        try:
            import matplotlib  # noqa: F401
            return True
        except ImportError:
            pass
        return False

    # ------------------------------------------------------------------ #
    # PUBLIC INTERFACE
    # ------------------------------------------------------------------ #

    def create_chart(
        self,
        title: str,
        chart_type: str,
        labels: List,
        values: List,
        x_label: str = "",
        y_label: str = "",
        colors: Optional[List[str]] = None,
        show_values: bool = True,
        filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create a single chart and save to disk.

        Args:
            title: Chart title
            chart_type: One of bar, hbar, line, pie, scatter, area
            labels: X-axis labels (or pie segment names)
            values: Y-axis values (or pie segment sizes)
            x_label: X-axis label
            y_label: Y-axis label
            colors: List of hex colors (auto-assigned if None)
            show_values: Annotate bars/points with values
            filename: Output filename stem (auto-generated if None)

        Returns:
            Dict with output_path, chart_type, title, success
        """
        if not self.available:
            return self._error(title, "No chart library installed. Run: pip install plotly")

        if chart_type not in SUPPORTED_TYPES:
            return self._error(title, f"Unsupported chart_type '{chart_type}'. Choose from {SUPPORTED_TYPES}")

        if not labels or not values:
            return self._error(title, "labels and values cannot be empty")

        if len(labels) != len(values):
            return self._error(title, f"labels ({len(labels)}) and values ({len(values)}) length mismatch")

        chart_colors = (colors or DEFAULT_COLORS)[: len(labels)]
        stem = filename or self._make_filename(title, chart_type)

        if self.preferred_library == "plotly":
            path = self._plotly_chart(
                title, chart_type, labels, values, x_label, y_label,
                chart_colors, show_values, stem,
            )
            if path:
                return self._ok(path, title, chart_type)
            # fallback
        path = self._matplotlib_chart(
            title, chart_type, labels, values, x_label, y_label,
            chart_colors, show_values, stem,
        )
        if path:
            return self._ok(path, title, chart_type)

        return self._error(title, "Chart creation failed with all available libraries")

    def invoke(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        LangChain-compatible invoke interface.

        Args:
            input_data: Dict with chart parameters (see create_chart)

        Returns:
            Chart result dict
        """
        return self.create_chart(
            title=input_data.get("title", "Chart"),
            chart_type=input_data.get("chart_type", "bar"),
            labels=input_data.get("labels", []),
            values=input_data.get("values", []),
            x_label=input_data.get("x_label", ""),
            y_label=input_data.get("y_label", ""),
            colors=input_data.get("colors"),
            show_values=input_data.get("show_values", True),
            filename=input_data.get("filename"),
        )

    # ------------------------------------------------------------------ #
    # PLOTLY
    # ------------------------------------------------------------------ #

    def _plotly_chart(
        self,
        title: str,
        chart_type: str,
        labels: List,
        values: List,
        x_label: str,
        y_label: str,
        colors: List[str],
        show_values: bool,
        stem: str,
    ) -> Optional[str]:
        try:
            import plotly.graph_objects as go

            fig = go.Figure()
            text_vals = [str(v) for v in values] if show_values else None

            if chart_type == "bar":
                fig.add_trace(go.Bar(
                    x=labels, y=values,
                    marker_color=colors,
                    text=text_vals,
                    textposition="auto",
                ))
            elif chart_type == "hbar":
                fig.add_trace(go.Bar(
                    y=labels, x=values,
                    orientation="h",
                    marker_color=colors,
                    text=text_vals,
                    textposition="auto",
                ))
            elif chart_type == "line":
                fig.add_trace(go.Scatter(
                    x=labels, y=values,
                    mode="lines+markers",
                    line=dict(color=colors[0], width=2),
                    marker=dict(color=colors[0], size=8),
                ))
            elif chart_type == "area":
                fig.add_trace(go.Scatter(
                    x=labels, y=values,
                    mode="lines",
                    fill="tozeroy",
                    line=dict(color=colors[0]),
                ))
            elif chart_type == "pie":
                fig = go.Figure(data=[go.Pie(
                    labels=labels,
                    values=values,
                    marker=dict(colors=colors),
                )])
            elif chart_type == "scatter":
                fig.add_trace(go.Scatter(
                    x=labels, y=values,
                    mode="markers",
                    marker=dict(color=colors[0], size=10),
                ))

            fig.update_layout(
                title=dict(text=title, font=dict(size=16)),
                xaxis_title=x_label,
                yaxis_title=y_label,
                template="plotly_white",
                width=self.default_width,
                height=self.default_height,
            )

            output_path = str(Path(self.output_dir) / f"{stem}.html")
            fig.write_html(output_path)
            logger.info(f"Plotly chart saved: {output_path}")
            return output_path

        except ImportError:
            logger.warning("Plotly not available, falling back to Matplotlib")
            return None
        except Exception as e:
            logger.error(f"Plotly chart failed: {e}")
            return None

    # ------------------------------------------------------------------ #
    # MATPLOTLIB
    # ------------------------------------------------------------------ #

    def _matplotlib_chart(
        self,
        title: str,
        chart_type: str,
        labels: List,
        values: List,
        x_label: str,
        y_label: str,
        colors: List[str],
        show_values: bool,
        stem: str,
    ) -> Optional[str]:
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(
                figsize=(self.default_width / 100, self.default_height / 100)
            )

            if chart_type == "bar":
                bars = ax.bar(labels, values, color=colors)
                if show_values:
                    for bar, val in zip(bars, values):
                        ax.text(
                            bar.get_x() + bar.get_width() / 2,
                            bar.get_height(),
                            str(val),
                            ha="center", va="bottom", fontsize=8,
                        )
            elif chart_type == "hbar":
                ax.barh(labels, values, color=colors)
            elif chart_type in {"line", "area"}:
                ax.plot(labels, values, marker="o", color=colors[0])
                if chart_type == "area":
                    ax.fill_between(range(len(labels)), values, alpha=0.3, color=colors[0])
            elif chart_type == "pie":
                ax.pie(values, labels=labels, colors=colors, autopct="%1.1f%%")
            elif chart_type == "scatter":
                ax.scatter(range(len(labels)), values, color=colors[0], s=80)
                ax.set_xticks(range(len(labels)))
                ax.set_xticklabels(labels)

            ax.set_title(title, fontsize=13, fontweight="bold")
            if chart_type not in {"pie"}:
                ax.set_xlabel(x_label)
                ax.set_ylabel(y_label)

            plt.xticks(rotation=30, ha="right")
            plt.tight_layout()

            output_path = str(Path(self.output_dir) / f"{stem}.png")
            plt.savefig(output_path, dpi=150, bbox_inches="tight")
            plt.close(fig)

            logger.info(f"Matplotlib chart saved: {output_path}")
            return output_path

        except ImportError:
            logger.error("Matplotlib not available. Run: pip install matplotlib")
            return None
        except Exception as e:
            logger.error(f"Matplotlib chart failed: {e}")
            return None

    # ------------------------------------------------------------------ #
    # HELPERS
    # ------------------------------------------------------------------ #

    def _make_filename(self, title: str, chart_type: str) -> str:
        safe_title = "".join(c if c.isalnum() else "_" for c in title)[:40].lower()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{chart_type}_{safe_title}_{ts}"

    def _ok(self, output_path: str, title: str, chart_type: str) -> Dict[str, Any]:
        return {
            "output_path": output_path,
            "title": title,
            "chart_type": chart_type,
            "timestamp": datetime.now().isoformat(),
            "success": True,
        }

    def _error(self, title: str, error: str) -> Dict[str, Any]:
        logger.warning(f"ChartGeneratorTool error [{title}]: {error}")
        return {
            "output_path": None,
            "title": title,
            "chart_type": None,
            "timestamp": datetime.now().isoformat(),
            "success": False,
            "error": error,
        }


def build_chart_generator(
    output_dir: str = "data/reports/charts",
    preferred_library: str = "plotly",
) -> ChartGeneratorTool:
    """Factory function to create a chart generator tool."""
    return ChartGeneratorTool(output_dir=output_dir, preferred_library=preferred_library)
