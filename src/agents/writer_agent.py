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
class WriterResult:
    """Structured report generation result"""
    title: str
    outline: List[str]
    sections: List[Dict[str, str]]
    executive_summary: str
    conclusion: str
    full_report: str
    output_format: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: Optional[datetime] = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

    def to_dict(self) -> Dict:
        return {
            "title": self.title,
            "outline": self.outline,
            "sections": self.sections,
            "executive_summary": self.executive_summary,
            "conclusion": self.conclusion,
            "full_report": self.full_report,
            "output_format": self.output_format,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
        }


class WriterAgent(BaseAgent):
    """
    Writer Agent - Specialized in professional report generation

    This agent:
    1. Receives research results and analysis from other agents
    2. Generates a structured outline
    3. Writes each section with proper citations
    4. Creates executive summary and conclusion
    5. Assembles and formats the final report
    """

    SUPPORTED_FORMATS = ["markdown", "html", "pdf", "docx"]

    def __init__(
        self,
        name: str = "Writer Agent",
        llm=None,
        retriever=None,
        output_format: str = "markdown",
        output_dir: str = "data/reports",
        config: Optional[Dict] = None,
    ):
        super().__init__(
            name=name,
            role=AgentRole.WRITER,
            llm=llm,
            retriever=retriever,
            tools=[],
            config=config,
        )

        self.output_format = output_format
        self.output_dir = output_dir
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        self.report_history: List[WriterResult] = []

        logger.info(f"{self.name} initialized (format={output_format})")

    def _process_task(self, task: str, context: Dict = None) -> Dict:
        """
        Core report writing logic

        Args:
            task: Report topic/query
            context: Dict with research_results, analysis_results, etc.

        Returns:
            Report results
        """
        logger.info(f"{self.name} - Starting report generation for '{task}'")
        context = context or {}

        # Step 1: Prepare summaries from context
        research_summary = self._extract_research_summary(context)
        analysis_summary = self._extract_analysis_summary(context)

        # Step 2: Generate outline
        outline = self._generate_outline(task, research_summary, analysis_summary)
        logger.info(f"  Generated outline with {len(outline)} sections")

        # Step 3: Write each section
        sections = []
        for section_item in outline:
            title, description = self._parse_outline_item(section_item)
            section_content = self._write_section(
                task, title, description, research_summary, analysis_summary
            )
            sections.append({"title": title, "content": section_content})
            logger.info(f"  Wrote section: {title}")

        # Step 4: Assemble report body
        report_body = self._assemble_report_body(sections)

        # Step 5: Generate executive summary
        key_findings = self._extract_key_findings(context)
        executive_summary = self._generate_executive_summary(task, report_body, key_findings)
        logger.info("  Generated executive summary")

        # Step 6: Generate conclusion
        insights = analysis_summary
        recommendations = context.get("analysis_results", {}).get("result", {}).get("recommendations", [])
        conclusion = self._generate_conclusion(task, insights, recommendations)
        logger.info("  Generated conclusion")

        # Step 7: Assemble full report
        full_report = self._assemble_full_report(task, executive_summary, sections, conclusion)

        # Step 8: Convert format if needed
        if self.output_format != "markdown":
            full_report = self._convert_format(full_report, self.output_format)

        result = WriterResult(
            title=task,
            outline=outline,
            sections=sections,
            executive_summary=executive_summary,
            conclusion=conclusion,
            full_report=full_report,
            output_format=self.output_format,
            metadata={
                "num_sections": len(sections),
                "word_count": len(full_report.split()),
                "research_sources": len(context.get("research_results", {}).get("result", {}).get("sources", [])),
            },
        )

        self.report_history.append(result)
        logger.info(f"{self.name} - Report completed ({len(full_report)} chars)")

        return result.to_dict()

    def _validate_input(self, task: str) -> bool:
        if not task or not task.strip():
            logger.warning("Empty writing task")
            return False
        if len(task.strip()) < 5:
            logger.warning("Writing task too short")
            return False
        return True

    def get_capabilities(self) -> List[str]:
        capabilities = [
            "Generate structured research reports",
            "Create executive summaries",
            "Write detailed analytical sections",
            "Format reports in multiple formats (Markdown, HTML, PDF, DOCX)",
            "Include citations and source references",
            "Generate conclusions and recommendations",
        ]
        if self.retriever:
            capabilities.append("Pull additional context from knowledge base")
        return capabilities

    # ========================================================================
    # WRITER-SPECIFIC METHODS
    # ========================================================================

    def _extract_research_summary(self, context: Dict) -> str:
        """Extract a text summary from research results"""
        research = context.get("research_results", {})
        result = research.get("result", research)

        if isinstance(result, dict):
            synthesis = result.get("synthesis", "")
            findings = result.get("key_finding", result.get("key_findings", []))
            if isinstance(findings, list):
                findings_text = "\n".join(f"- {f}" for f in findings)
            else:
                findings_text = str(findings)
            return f"{synthesis}\n\nKey Findings:\n{findings_text}"

        return str(result)[:2000]

    def _extract_analysis_summary(self, context: Dict) -> str:
        """Extract a text summary from analysis results"""
        analysis = context.get("analysis_results", {})
        result = analysis.get("result", analysis)

        if isinstance(result, dict):
            parts = []
            for key in ["patterns", "trends", "insights", "recommendations"]:
                items = result.get(key, [])
                if items:
                    parts.append(f"{key.title()}:\n" + "\n".join(f"- {i}" for i in items))
            return "\n\n".join(parts)

        return str(result)[:2000]

    def _extract_key_findings(self, context: Dict) -> str:
        """Extract key findings from all context"""
        findings = []
        research = context.get("research_results", {}).get("result", {})
        if isinstance(research, dict):
            findings.extend(research.get("key_finding", research.get("key_findings", [])))

        analysis = context.get("analysis_results", {}).get("result", {})
        if isinstance(analysis, dict):
            findings.extend(analysis.get("insights", []))

        return "\n".join(f"- {f}" for f in findings) if findings else "No key findings available"

    def _generate_outline(self, query: str, research_summary: str, analysis_summary: str) -> List[str]:
        """Generate report outline using LLM"""
        prompt_text = load_prompt("writer_agent", "outline")
        prompt = ChatPromptTemplate.from_template(prompt_text)

        chain = prompt | self.llm | StrOutputParser()
        outline_text = chain.invoke({
            "query": query,
            "research_summary": research_summary[:2000],
            "analysis_summary": analysis_summary[:2000],
        })

        outline = [
            line.strip()
            for line in outline_text.split("\n")
            if line.strip() and len(line.strip()) > 5
        ]

        return outline[:8]

    def _parse_outline_item(self, item: str) -> tuple:
        """Parse an outline item into title and description"""
        if ":" in item:
            parts = item.split(":", 1)
            return parts[0].strip(), parts[1].strip()
        return item.strip(), ""

    def _write_section(
        self,
        query: str,
        section_title: str,
        section_description: str,
        research_summary: str,
        analysis_summary: str,
    ) -> str:
        """Write a single report section"""
        prompt_text = load_prompt("writer_agent", "section")
        prompt = ChatPromptTemplate.from_template(prompt_text)

        chain = prompt | self.llm | StrOutputParser()
        content = chain.invoke({
            "query": query,
            "section_title": section_title,
            "section_description": section_description,
            "section_data": f"{research_summary[:1000]}\n\n{analysis_summary[:1000]}",
        })

        return content

    def _generate_executive_summary(self, query: str, report_body: str, key_findings: str) -> str:
        """Generate executive summary"""
        prompt_text = load_prompt("writer_agent", "executive_summary")
        prompt = ChatPromptTemplate.from_template(prompt_text)

        chain = prompt | self.llm | StrOutputParser()
        return chain.invoke({
            "query": query,
            "report_body": report_body[:3000],
            "key_findings": key_findings,
        })

    def _generate_conclusion(self, query: str, insights: str, recommendations: List[str]) -> str:
        """Generate conclusion section"""
        prompt_text = load_prompt("writer_agent", "conclusion")
        prompt = ChatPromptTemplate.from_template(prompt_text)

        recs_text = "\n".join(f"- {r}" for r in recommendations) if recommendations else "No specific recommendations"

        chain = prompt | self.llm | StrOutputParser()
        return chain.invoke({
            "query": query,
            "insights": insights[:2000],
            "recommendations": recs_text,
        })

    def _assemble_report_body(self, sections: List[Dict[str, str]]) -> str:
        """Assemble sections into report body"""
        parts = []
        for section in sections:
            parts.append(f"## {section['title']}\n\n{section['content']}")
        return "\n\n---\n\n".join(parts)

    def _assemble_full_report(
        self,
        title: str,
        executive_summary: str,
        sections: List[Dict[str, str]],
        conclusion: str,
    ) -> str:
        """Assemble the full report in Markdown format"""
        report_parts = [
            f"# {title}",
            f"*Generated on {datetime.now().strftime('%Y-%m-%d %H:%M')}*",
            "",
            "## Executive Summary",
            "",
            executive_summary,
            "",
            "---",
            "",
        ]

        for section in sections:
            report_parts.extend([
                f"## {section['title']}",
                "",
                section["content"],
                "",
                "---",
                "",
            ])

        report_parts.extend([
            "## Conclusion & Recommendations",
            "",
            conclusion,
            "",
            "---",
            "",
            "*Report generated by IntelliResearch AI Platform*",
        ])

        return "\n".join(report_parts)

    def _convert_format(self, markdown_content: str, target_format: str) -> str:
        """Convert markdown to target format"""
        if target_format == "html":
            return self._to_html(markdown_content)
        elif target_format == "pdf":
            return self._to_pdf(markdown_content)
        elif target_format == "docx":
            return self._to_docx(markdown_content)
        return markdown_content

    def _to_html(self, markdown_content: str) -> str:
        """Convert markdown to HTML"""
        try:
            import markdown as md
            html_body = md.markdown(markdown_content, extensions=["tables", "fenced_code"])
            return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>Research Report</title>
<style>
body {{ font-family: Georgia, serif; max-width: 800px; margin: 0 auto; padding: 2em; line-height: 1.6; }}
h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 0.3em; }}
h2 {{ color: #34495e; }}
hr {{ border: none; border-top: 1px solid #eee; margin: 2em 0; }}
</style>
</head><body>{html_body}</body></html>"""
        except ImportError:
            logger.warning("markdown library not available, returning raw markdown")
            return markdown_content

    def _to_pdf(self, markdown_content: str) -> str:
        """Save as PDF and return file path"""
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.platypus import SimpleDocTemplate, Paragraph
            from reportlab.lib.styles import getSampleStyleSheet

            output_path = Path(self.output_dir) / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            doc = SimpleDocTemplate(str(output_path), pagesize=letter)
            styles = getSampleStyleSheet()

            story = []
            for line in markdown_content.split("\n"):
                line = line.strip()
                if not line:
                    continue
                if line.startswith("# "):
                    story.append(Paragraph(line[2:], styles["Title"]))
                elif line.startswith("## "):
                    story.append(Paragraph(line[3:], styles["Heading2"]))
                elif line.startswith("---"):
                    continue
                else:
                    story.append(Paragraph(line, styles["Normal"]))

            doc.build(story)
            logger.info(f"PDF saved to {output_path}")
            return str(output_path)

        except ImportError:
            logger.warning("reportlab not available, returning markdown")
            return markdown_content

    def _to_docx(self, markdown_content: str) -> str:
        """Save as DOCX and return file path"""
        try:
            from docx import Document

            output_path = Path(self.output_dir) / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
            doc = Document()

            for line in markdown_content.split("\n"):
                line = line.strip()
                if not line:
                    continue
                if line.startswith("# "):
                    doc.add_heading(line[2:], level=1)
                elif line.startswith("## "):
                    doc.add_heading(line[3:], level=2)
                elif line.startswith("---"):
                    doc.add_page_break()
                elif line.startswith("- "):
                    doc.add_paragraph(line[2:], style="List Bullet")
                else:
                    doc.add_paragraph(line)

            doc.save(str(output_path))
            logger.info(f"DOCX saved to {output_path}")
            return str(output_path)

        except ImportError:
            logger.warning("python-docx not available, returning markdown")
            return markdown_content

    def export_report(self, content: str, fmt: str, filename: str = None) -> str:
        """Export report to file"""
        if filename is None:
            filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        output_path = Path(self.output_dir) / f"{filename}.{fmt if fmt != 'markdown' else 'md'}"

        if fmt == "markdown":
            output_path.write_text(content, encoding="utf-8")
        elif fmt == "html":
            html = self._to_html(content)
            output_path.write_text(html, encoding="utf-8")
        else:
            return self._convert_format(content, fmt)

        logger.info(f"Report exported to {output_path}")
        return str(output_path)
