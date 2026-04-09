# System Architecture

## Overview

IntelliResearch is a multi-agent AI research platform that combines **LangGraph orchestration**, **Hybrid RAG retrieval**, and a **FastAPI REST backend** to automate research, analysis, and report generation.

```
┌─────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                          │
│         CLI (main.py)  │  REST API  │  WebSocket             │
└────────────┬───────────┴─────┬──────┴──────────┬────────────┘
             │                 │                 │
             ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────────┐
│                      SERVICE LAYER                           │
│   ResearchService  │  ReportService  │  ExportService        │
└────────────────────────────┬────────────────────────────────┘
                             │
             ┌───────────────▼───────────────┐
             │        ORCHESTRATOR            │
             │    (LangGraph StateGraph)      │
             └───┬───────────────────────┬───┘
                 │                       │
    ┌────────────▼──────────────────┐    │
    │     MULTI-AGENT PIPELINE      │    │
    │  Research → Analyst →         │    │
    │  Fact-Checker → Visualizer →  │    │
    │  Writer                       │    │
    └────────────┬──────────────────┘    │
                 │                       │
    ┌────────────▼──────────────────┐    │
    │       RAG SYSTEM              │    │
    │  Parse → Chunk → Embed →      │    │
    │  Retrieve → Rerank            │    │
    └────────────┬──────────────────┘    │
                 │                       │
    ┌────────────▼──────────────────┐    │
    │       DATA STORES             │    │
    │  Qdrant (vectors)             │    │
    │  PostgreSQL / SQLite (state)  ◄────┘
    └───────────────────────────────┘
```

---

## Component Breakdown

### 1. Entry Points

| Entry Point | File | Purpose |
|---|---|---|
| CLI | `main.py` | `python main.py "query"` — runs full pipeline |
| REST API | `api/main.py` | `uvicorn api.main:app` — HTTP endpoints |
| Direct | `src/services/research_service.py` | Programmatic use from Python |

---

### 2. Service Layer (`src/services/`)

Thin orchestration layer that sits between entry points and core logic.

| Service | Responsibility |
|---|---|
| `ResearchService` | Validates input → creates DB session → runs workflow → persists results |
| `ReportService` | Fetches/paginates reports and session details from the database |
| `ExportService` | Converts stored Markdown reports to HTML, PDF, or DOCX files |

---

### 3. Multi-Agent System (`src/agents/`)

Five specialized agents wired together in a **LangGraph StateGraph**.

```
START
  │
  ▼
Research Agent         ← Web search (Tavily) + RAG retrieval
  │
  ▼
Analyst Agent          ← Pattern/trend analysis on research output
  │
  ▼
Fact-Checker Agent     ← Claim extraction + verification against KB + web
  │
  ├──[accuracy ≥ 0.20]──▶  Visualizer Agent  ──▶  Writer Agent  ──▶  END
  │
  ├──[accuracy < 0.20, retries < 2]──▶  Research Agent (retry loop)
  │
  └──[max retries exceeded]──▶  END
```

All agents inherit from `BaseAgent` which implements the **ReAct pattern**:
`Observe → Think → Act` on every execution.

---

### 4. RAG System (`src/Rag/`)

```
data/raw/          ──[LlamaParse]──▶  data/processed/*.md
                                            │
                              [RecursiveCharacterTextSplitter]
                                            │
                                     Document chunks
                                         /       \
                          [FastEmbed]  /           \  [BM25Retriever]
                         Qdrant DB                  BM25 index
                              \                   /
                         [EnsembleRetriever (0.4 / 0.6)]
                                        │
                               [FlashrankRerank]
                                        │
                               Top-K ranked docs
```

---

### 5. Tools (`src/tools/`)

| Tool | Class | Used By |
|---|---|---|
| Web Search | `TavilySearchTool` | Research Agent, Fact-Checker Agent |
| Web Scraper | `WebScraperTool` | Research Agent (deep content) |
| PDF Processor | `PDFProcessorTool` | Document upload pipeline |
| CSV Processor | `CSVProcessorTool` | Data analysis workflows |
| Calculator | `CalculatorTool` | Analyst Agent (numeric ops) |
| Chart Generator | `ChartGeneratorTool` | Visualizer Agent |
| API Client | `APIClientTool` | External data sources |

All tools expose a unified `.invoke(input_data: Dict)` interface.

---

### 6. Database Layer (`src/db/`)

```
ResearchSession  (1)
  ├── ResearchResult    (1:1)
  ├── AnalysisResult    (1:1)
  ├── FactCheckResult   (1:1)
  ├── Visualization     (1:N)
  └── Report            (1:1)
```

- **Dev**: SQLite (`data/intelliresearch.db`) — zero setup
- **Prod**: PostgreSQL via `DATABASE_URL` env var
- **ORM**: SQLAlchemy 2.0 async (`AsyncSession`)
- **Schemas**: Pydantic v2 (`*Create` / `*Read` / `*Update`)

---

### 7. API Layer (`api/`)

```
api/
├── main.py                  # FastAPI app + lifespan + CORS
├── dependencies.py          # DI: get_db, get_research_service, ...
├── middleware.py            # RequestTimingMiddleware, error handler
├── schemas.py               # HTTP request/response schemas
├── routes/
│   ├── health.py            # GET /health, GET /health/ping
│   ├── research.py          # POST /research, GET /sessions
│   ├── reports.py           # GET /reports, POST /export
│   ├── documents.py         # POST /documents/upload
│   └── agents.py            # GET /agents
└── websocket/
    └── connection_manager.py  # Real-time progress broadcasting
```

---

## Data Flow — Full Research Run

```
1. POST /api/v1/research  {"query": "Tesla strategy"}
        │
2. ResearchService.run_research()
        │
3. INSERT research_sessions (status=running)
        │
4. Orchestrator.arun()  ←── LangGraph workflow starts
        │
   [Research Agent]
   ├── RAG: retrieve_documents_only(query)
   ├── Web: tavily_search(query)
   └── Synthesize → ResearchResult
        │
   [Analyst Agent]
   ├── Identify patterns/trends
   └── Generate insights/recommendations
        │
   [Fact-Checker Agent]
   ├── Extract claims
   ├── Verify against KB + sources
   └── Calculate accuracy score
        │
   [Conditional routing]
        │
   [Visualizer Agent]
   ├── Extract chartable data
   ├── Create Plotly HTML charts
   └── Generate narratives
        │
   [Writer Agent]
   ├── Generate outline
   ├── Write sections
   └── Assemble full Markdown report
        │
5. persist_workflow_result()
   ├── INSERT research_results
   ├── INSERT analysis_results
   ├── INSERT fact_check_results
   ├── INSERT visualizations (N rows)
   ├── INSERT reports
   └── UPDATE research_sessions (status=completed)
        │
6. Return ResearchSessionRead (full nested JSON)
```

---

## Technology Stack

| Layer | Technology | Version |
|---|---|---|
| Language | Python | 3.12+ |
| LLM | Claude (Anthropic) | claude-sonnet-4-5+ |
| Orchestration | LangGraph | ≥0.2 |
| LLM Framework | LangChain | ≥0.3 |
| Vector DB | Qdrant (local embedded) | ≥1.7 |
| Embeddings | BAAI/bge-small-en-v1.5 (FastEmbed) | — |
| Reranker | ms-marco-MultiBERT-L-12 (FlashRank) | — |
| API Framework | FastAPI + Uvicorn | ≥0.115 |
| ORM | SQLAlchemy 2.0 async | ≥2.0 |
| DB (dev) | SQLite + aiosqlite | — |
| DB (prod) | PostgreSQL 16 + asyncpg | — |
| Validation | Pydantic v2 | ≥2.0 |
| Containerization | Docker + Docker Compose | — |
