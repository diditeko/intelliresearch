# Agent Specifications

## Overview

The platform uses **5 specialized agents** coordinated by a LangGraph `StateGraph`.
All agents inherit from `BaseAgent` (`src/agents/base_agent.py`) and follow the
**ReAct (Reason + Act)** pattern on every execution.

---

## BaseAgent — Execution Pattern

Every agent's `execute()` call follows this sequence:

```
1. Validate input         (_validate_input)
2. Observe                (_observe) — RAG retrieval + context gathering
3. Think                  (_think)   — LLM-based strategy planning
4. Act                    (_process_task) — agent-specific core logic
5. Return structured dict
```

**Shared state per agent:**
```python
AgentState:
  status:       AgentStatus  # IDLE | THINKING | ACTING | COMPLETED | FAILED
  current_task: str
  observations: List[str]
  thoughts:     List[str]
  actions:      List[Dict]
  memory:       Dict
```

---

## LangGraph Workflow

```
START
  │
  ▼
┌─────────────────────┐
│   Research Agent    │
└──────────┬──────────┘
           │  research_results
           ▼
┌─────────────────────┐
│   Analyst Agent     │
└──────────┬──────────┘
           │  analysis_results
           ▼
┌─────────────────────┐
│ Fact-Checker Agent  │
└──────────┬──────────┘
           │
    ┌──────▼──────┐
    │   accuracy  │
    │  threshold  │
    └──┬───┬───┬──┘
  pass │   │   │ fail
       │   │   │ (max retries)
  retry│   │   └──────────► END
       │   │
       │   └─► Research Agent (retry, max 2x)
       │
       ▼
┌─────────────────────┐
│  Visualizer Agent   │
└──────────┬──────────┘
           │  visualizations
           ▼
┌─────────────────────┐
│    Writer Agent     │
└──────────┬──────────┘
           │  report
           ▼
          END
```

**Accuracy threshold**: `0.20` (20%) — low by design to allow most results through;
increase `ACCURACY_THRESHOLD` in `src/core/workflow.py` for stricter fact-checking.

**Max retries**: `2` — controlled by `MAX_RETRIES` in `src/core/workflow.py`.

---

## Shared State — ResearchState

All agents read from and write to a `TypedDict` that flows through LangGraph:

```python
class ResearchState(TypedDict):
    query:               str
    config:              Dict[str, Any]
    research_results:    Optional[Dict]
    analysis_results:    Optional[Dict]
    fact_check_results:  Optional[Dict]
    visualizations:      Optional[List[Dict]]
    report:              Optional[Dict]
    current_agent:       str
    agent_outputs:       Dict[str, Any]   # accumulated
    errors:              List[str]         # accumulated
    status:              str               # running | completed | failed
    retry_count:         int
```

---

## Agent 1 — Research Agent

**File:** `src/agents/research_agent.py`
**Role:** `AgentRole.RESEARCH`

### Responsibility
Gathers information from two sources simultaneously and synthesizes findings.

### Inputs
| Field | Source |
|---|---|
| `query` | ResearchState |
| `config.store_in_rag` | Optional — whether to store results back in KB |

### Process
1. **KB Search** — `retriever.retrieve_documents_only(query)` → ranked documents
2. **Web Search** — `web_search_tool.invoke({"query": query})` → Tavily results
3. **Validate** — score relevance + credibility for each source
4. **Synthesize** — LLM prompt combining all sources into a coherent narrative
5. **Extract findings** — LLM extracts top 5 key findings as bullet points
6. **Score confidence** — avg(relevance × 0.4 + credibility × 0.4 + source_count × 0.2)

### Output (`ResearchResult.to_dict()`)
```json
{
  "query": "...",
  "synthesis": "Full synthesized text...",
  "key_finding": ["Finding 1", "Finding 2", ...],
  "confidence_score": 0.78,
  "sources": [
    {"content": "...", "title": "...", "url": "...", "source_type": "web|knowledge_base",
     "relevance_score": 0.9, "credibility_score": 0.8}
  ],
  "timestamp": "2024-01-15T10:30:00"
}
```

### Prompts
- `config/prompt/research_agent/synthesis.txt`
- `config/prompt/research_agent/key_finding.txt`

### Tools
- `TavilySearchTool` (web search)
- `HybridRetriever` (RAG)

---

## Agent 2 — Analyst Agent

**File:** `src/agents/analyst_agent.py`
**Role:** `AgentRole.ANALYST`

### Responsibility
Performs deep analysis on research results — patterns, trends, insights, recommendations.

### Inputs
| Field | Source |
|---|---|
| `research_results` | ResearchState (from Research Agent) |
| `query` | ResearchState |

### Analysis Types (auto-detected from query keywords)
| Type | Keywords |
|---|---|
| `market_analysis` | market, industry, sector |
| `competitive_analysis` | compare, versus, vs, competitor |
| `trend_analysis` | trend, pattern, over time, growth |
| `risk_analysis` | risk, threat, challenge |
| `opportunity_analysis` | opportunity, potential, chance |
| `sentiment_analysis` | sentiment, opinion, perception |
| `comparative_analysis` | multiple subjects detected |

### Process
1. **Parse input** — extract structured data from context or task description
2. **Detect type** — keyword-based analysis type detection
3. **KB context** — retrieve historical/benchmark data from RAG
4. **Patterns** — LLM identifies recurring data patterns
5. **Trends** — LLM identifies directional changes over time
6. **Insights** — LLM generates 5 actionable insights
7. **Recommendations** — LLM generates 5 strategic recommendations
8. **Confidence** — based on data richness + patterns found + context available

### Output (`AnalysisResult.to_dict()`)
```json
{
  "analysis_type": "competitive_analysis",
  "patterns": ["Pattern 1", ...],
  "trends": ["Trend 1", ...],
  "insights": ["Insight 1", ...],
  "recommendations": ["Recommendation 1", ...],
  "confidence_score": 0.85,
  "timestamp": "..."
}
```

### Prompts
- `config/prompt/analyst_agent/input_data.txt`
- `config/prompt/analyst_agent/pattern.txt`
- `config/prompt/analyst_agent/trend.txt`
- `config/prompt/analyst_agent/insight.txt`
- `config/prompt/analyst_agent/recommendation.txt`

---

## Agent 3 — Fact-Checker Agent

**File:** `src/agents/fact_checker_agent.py`
**Role:** `AgentRole.FACT_CHECKER`

### Responsibility
Extracts verifiable claims from the research synthesis and validates each one.

### Inputs
| Field | Source |
|---|---|
| `text_to_verify` | `research_results.result.synthesis` |
| `sources` | `research_results.result.sources` |

### Claim Verdicts
| Verdict | Meaning | Score weight |
|---|---|---|
| `VERIFIED` | Supported by evidence | 1.0 |
| `PARTIALLY_VERIFIED` | Partially supported | 0.6 |
| `UNVERIFIED` | No evidence found | 0.2 |
| `CONTRADICTED` | Evidence contradicts claim | 0.0 |

### Process
1. **Extract claims** — LLM identifies up to 15 verifiable factual claims
2. **Verify each claim** — gather KB evidence + original source evidence → LLM verdict
3. **Parse response** — structured `VERDICT: / CONFIDENCE: / EXPLANATION:` format
4. **Calculate accuracy** — `avg(verdict_score × confidence)` across all claims
5. **Generate assessment** — narrative summary of overall fact-check result

### Output (`FactCheckResult.to_dict()`)
```json
{
  "overall_accuracy": 0.72,
  "claims": [
    {"claim": "...", "verdict": "VERIFIED", "confidence": 0.9, "explanation": "..."}
  ],
  "flagged_issues": ["CONTRADICTED: claim text - explanation"],
  "assessment": "Overall the research is largely accurate...",
  "metadata": {
    "total_claims": 8,
    "verified_count": 5,
    "contradicted_count": 1
  }
}
```

### Routing After Fact-Check
- `accuracy >= 0.20` → **pass** → continue to Visualizer
- `accuracy < 0.20` and `retry_count < 2` → **retry** → Research Agent
- `retry_count >= 2` → **fail** → END

### Prompts
- `config/prompt/fact_checker_agent/extract_claims.txt`
- `config/prompt/fact_checker_agent/verify_claim.txt`
- `config/prompt/fact_checker_agent/assessment.txt`

---

## Agent 4 — Visualizer Agent

**File:** `src/agents/visualizer_agent.py`
**Role:** `AgentRole.VISUALIZER`

### Responsibility
Extracts chartable datasets from analysis/research output and creates visualizations.

### Inputs
| Field | Source |
|---|---|
| `analysis_results` | ResearchState |
| `research_results` | ResearchState |

### Supported Chart Types
`bar` · `hbar` (horizontal bar) · `line` · `pie` · `scatter` · `area`

### Process
1. **Prepare content** — extract patterns, trends, insights as text block
2. **Extract datasets** — LLM returns JSON `{datasets: [{title, labels, values, unit, data_type}]}`
3. **Determine chart type** — LLM selects best chart type per dataset
4. **Create chart** — Plotly (→ `.html`) primary, Matplotlib (→ `.png`) fallback
5. **Generate narrative** — LLM writes a 2-3 sentence description per chart

Charts are saved to `data/reports/charts/`.

### Output (`VisualizationResult.to_dict()`)
```json
{
  "charts": [
    {"title": "Revenue by Quarter", "chart_type": "bar",
     "path": "data/reports/charts/bar_revenue_20240115.html", "data": {...}}
  ],
  "narratives": ["The bar chart shows revenue growing 15% QoQ..."],
  "output_paths": ["data/reports/charts/bar_revenue_20240115.html"],
  "metadata": {"datasets_found": 3, "charts_created": 3, "library": "plotly"}
}
```

### Prompts
- `config/prompt/visualizer_agent/extract_data.txt`
- `config/prompt/visualizer_agent/chart_spec.txt`
- `config/prompt/visualizer_agent/narrative.txt`

---

## Agent 5 — Writer Agent

**File:** `src/agents/writer_agent.py`
**Role:** `AgentRole.WRITER`

### Responsibility
Assembles all previous agent outputs into a structured professional report.

### Inputs
| Field | Source |
|---|---|
| `research_results` | ResearchState |
| `analysis_results` | ResearchState |
| `fact_check_results` | ResearchState |
| `visualizations` | ResearchState |

### Report Structure
1. Title + generation timestamp
2. Executive Summary
3. Content sections (from LLM-generated outline, up to 8 sections)
4. Conclusion & Recommendations

### Supported Output Formats
| Format | Library | Notes |
|---|---|---|
| `markdown` | built-in | Default |
| `html` | `markdown` library | Styled HTML with CSS |
| `pdf` | `reportlab` | Requires `pip install reportlab` |
| `docx` | `python-docx` | Requires `pip install python-docx` |

### Process
1. Extract research + analysis summaries from context
2. Generate outline (up to 8 sections) via LLM
3. Write each section with citations and data
4. Generate executive summary (from full report body)
5. Generate conclusion with recommendations
6. Assemble final report
7. Convert format if needed (md → html/pdf/docx)

### Output (`WriterResult.to_dict()`)
```json
{
  "title": "Tesla Business Strategy Analysis",
  "outline": ["Introduction: ...", "Market Position: ..."],
  "sections": [{"title": "Introduction", "content": "..."}],
  "executive_summary": "...",
  "conclusion": "...",
  "full_report": "# Tesla Business Strategy Analysis\n\n## Executive Summary\n...",
  "output_format": "markdown",
  "metadata": {"num_sections": 6, "word_count": 2847, "research_sources": 8}
}
```

### Prompts
- `config/prompt/writer_agent/outline.txt`
- `config/prompt/writer_agent/section.txt`
- `config/prompt/writer_agent/executive_summary.txt`
- `config/prompt/writer_agent/conclusion.txt`

---

## Orchestrator

**File:** `src/agents/orchestrator.py`

The Orchestrator is **not** a BaseAgent subclass. It is the coordinator that:
1. Instantiates all 5 agents with shared LLM and retriever instances
2. Builds the LangGraph `StateGraph` with node functions
3. Exposes `run(query)` (sync) and `arun(query)` (async)
4. Exposes `run_single_agent(agent_name, query)` for isolated testing

```python
orchestrator = Orchestrator(
    llm_provider=LLMProvider(),
    retriever=HybridRetriever(...),
    output_dir="data/reports",
    config={"output_format": "markdown"},
)
result = orchestrator.run("What is Tesla's competitive moat?")
```
