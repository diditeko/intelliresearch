# User Guide

## Overview

IntelliResearch runs a 5-agent AI pipeline that takes a research question and
produces a structured report with analysis, visualizations, and fact-checking.

```
Your question
     │
     ▼
Research Agent  →  Analyst Agent  →  Fact-Checker  →  Visualizer  →  Writer
     │
     ▼
Full Markdown report + charts + source citations
```

Total time per query: **1–3 minutes** depending on complexity.

---

## Running a Research Query

### Option A — CLI

```bash
python main.py "What is Tesla's competitive advantage in the EV market?"
```

With options:

```bash
python main.py "Tesla revenue trends 2020–2024" \
  --format html \
  --output data/reports/
```

| Flag | Default | Options |
|---|---|---|
| `--format` | `markdown` | `markdown` `html` `pdf` `docx` |
| `--output` | `data/reports/` | Any directory path |

The report is saved to the output directory and the path is printed on completion.

---

### Option B — REST API

```bash
curl -X POST http://localhost:8000/api/v1/research \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is Tesla'\''s competitive advantage in the EV market?",
    "output_format": "markdown"
  }'
```

The response is returned synchronously after the full pipeline completes (~1-3 min).
The session is automatically saved to the database.

**Using the interactive docs** (easier for exploration):

1. Open `http://localhost:8000/docs` in your browser
2. Click `POST /research` → **Try it out**
3. Fill in the query and click **Execute**

---

### Option C — Run a Single Agent

For testing or focused tasks, run one agent in isolation:

```bash
curl -X POST http://localhost:8000/api/v1/research/single/research \
  -H "Content-Type: application/json" \
  -d '{"query": "Tesla battery supply chain"}'
```

Available agents: `research` · `analyst` · `writer` · `fact_checker` · `visualizer`

Results are **not** saved to the database when using this endpoint.

---

## Understanding the Output

A completed research session contains results from all 5 agents:

### Research Results
```
synthesis         Full synthesized narrative from all sources
key_findings      5 bullet-point findings
confidence_score  0.0–1.0 (based on source relevance + credibility)
sources           List of sources with URL, title, relevance score
```

### Analysis Results
```
analysis_type     Auto-detected: market_analysis, competitive_analysis, etc.
patterns          Recurring patterns identified in the data
trends            Directional changes over time
insights          5 actionable insights
recommendations   5 strategic recommendations
```

### Fact-Check Results
```
overall_accuracy  0.0–1.0 (average verdict score across all claims)
verdict           "pass" (≥ 0.20) or "fail"
claims            Each claim with: verdict, confidence, explanation
assessment        Narrative summary of fact-check quality
```

Claim verdicts:
| Verdict | Meaning |
|---|---|
| `VERIFIED` | Supported by evidence |
| `PARTIALLY_VERIFIED` | Partially supported |
| `UNVERIFIED` | No evidence found |
| `CONTRADICTED` | Evidence contradicts the claim |

### Visualizations
Charts saved to `data/reports/charts/` as `.html` (Plotly, interactive) or
`.png` (Matplotlib fallback). Each chart includes a generated narrative.

### Report
```
title              Auto-generated title
executive_summary  High-level summary (2–3 paragraphs)
full_report        Complete Markdown document
sections           Individual section objects (title + content)
conclusion         Final conclusions and recommendations
word_count         Approximate word count
```

---

## Retrieving Past Sessions

### List all sessions

```bash
curl "http://localhost:8000/api/v1/research/sessions"

# Filter by status
curl "http://localhost:8000/api/v1/research/sessions?status=completed&page=1&page_size=10"
```

### Get a specific session

```bash
curl "http://localhost:8000/api/v1/research/sessions/{session_id}"
```

### Retry a failed session

```bash
curl -X POST "http://localhost:8000/api/v1/research/sessions/{session_id}/retry"
```

This creates a **new** session with the same query — the original is preserved.

### Delete a session

```bash
curl -X DELETE "http://localhost:8000/api/v1/research/sessions/{session_id}"
# Returns 204 No Content on success
```

---

## Working with Reports

### Get the report for a session

```bash
# Full report object (JSON)
curl "http://localhost:8000/api/v1/reports/{session_id}"

# Raw Markdown text only
curl "http://localhost:8000/api/v1/reports/{session_id}/text"
```

### Export to a different format

```bash
curl -X POST "http://localhost:8000/api/v1/reports/{session_id}/export" \
  -H "Content-Type: application/json" \
  -d '{"format": "pdf", "filename": "tesla_analysis"}'
```

Supported formats: `markdown` · `html` · `pdf` · `docx`

The exported file is saved to `data/reports/` on the server. PDF and DOCX
require `reportlab` and `python-docx` respectively (included in requirements).

### Download the exported file

```bash
curl -O "http://localhost:8000/api/v1/reports/{session_id}/download"
```

---

## Adding Documents to the Knowledge Base

Agents search your local knowledge base (RAG) in addition to the web. Adding
documents improves answer quality for specialized topics.

### Upload via API

```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -F "files=@annual_report_2024.pdf" \
  -F "files=@financials.xlsx"
```

Accepted formats: `.pdf` `.csv` `.tsv` `.xlsx` `.xls` `.txt` `.md`

### Index the new documents

After uploading, rebuild the RAG index:

```bash
make parse-docs   # Convert raw files to Markdown (requires LlamaParse API key)
make build-rag    # Embed and index into Qdrant + BM25
```

Then restart the API so the retriever loads the updated index.

### List and delete documents

```bash
# List all uploaded documents
curl http://localhost:8000/api/v1/documents

# Delete a document
curl -X DELETE http://localhost:8000/api/v1/documents/annual_report_2024.pdf
```

---

## Monitoring Agent Status

```bash
# All 5 agents
curl http://localhost:8000/api/v1/agents

# Specific agent
curl http://localhost:8000/api/v1/agents/research
```

Response includes: `status` (idle/thinking/acting/completed/failed),
`tasks_completed`, `success_rate`.

---

## Query Tips

**Be specific for better results:**
- Vague: `"Tell me about Tesla"`
- Better: `"What are Tesla's main competitive advantages in the EV market as of 2024?"`

**Trigger specific analysis types** by including keywords:
| Keyword | Analysis type |
|---|---|
| `market`, `industry`, `sector` | Market analysis |
| `compare`, `vs`, `competitor` | Competitive analysis |
| `trend`, `growth`, `over time` | Trend analysis |
| `risk`, `threat`, `challenge` | Risk analysis |
| `opportunity`, `potential` | Opportunity analysis |

**Upload relevant documents first** — if you have annual reports, filings, or
research papers related to your query, add them to the knowledge base before running.

**Minimum query length:** 5 characters. Maximum: 2000 characters.

---

## Output Format Guide

| Format | Best for | Notes |
|---|---|---|
| `markdown` | Reading in terminal, feeding to other tools | Default |
| `html` | Sharing via browser, email | Styled with CSS |
| `pdf` | Printing, formal delivery | Requires reportlab |
| `docx` | Editing in Word/Google Docs | Requires python-docx |

---

## Common Issues

**Query returns low confidence score (< 0.5)**
→ The knowledge base may lack relevant documents. Upload related source material
and rebuild the RAG index, or make the query more specific.

**Fact-checker returns `fail` verdict**
→ The research output scored below 20% accuracy across claims. The session ends
early. Try a more specific query or add authoritative documents to the KB.

**Report is short or missing sections**
→ LLM context limits were hit. Try a more focused, narrower query.

**`rag_retriever: degraded` in health check**
→ No documents have been indexed yet. The system still works via web search only.
Run `make parse-docs && make build-rag` after adding files to `data/raw/`.
