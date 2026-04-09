# API Reference

**Base URL:** `http://localhost:8000/api/v1`
**Interactive docs:** `http://localhost:8000/docs` (Swagger UI)
**Schema:** `http://localhost:8000/openapi.json`

---

## Authentication

The API currently uses no authentication layer — API keys for external services
(Claude, Tavily, LlamaParse) are configured server-side via environment variables.

For production deployments, add an API key middleware or reverse-proxy auth
(e.g. nginx, Cloudflare Access) in front of the service.

---

## Common Response Codes

| Code | Meaning |
|---|---|
| `200` | Success |
| `201` | Created (new resource) |
| `204` | No content (delete success) |
| `400` | Bad request (validation error) |
| `404` | Resource not found |
| `500` | Server error |

All error responses follow this shape:
```json
{
  "error": "bad_request",
  "detail": "Query too short (minimum 5 characters). Got: 3"
}
```

---

## Health

### `GET /health/ping`
Minimal liveness probe. Returns 200 if the process is alive.

**Response:**
```json
{
  "status": "ok",
  "timestamp": "2024-01-15T10:30:00"
}
```

---

### `GET /health`
Full system health — checks database, orchestrator, and RAG retriever.

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "agents_count": 5,
  "timestamp": "2024-01-15T10:30:00",
  "components": [
    {"name": "database",      "status": "healthy",  "detail": "Connection OK"},
    {"name": "orchestrator",  "status": "healthy",  "detail": "5 agents initialized"},
    {"name": "rag_retriever", "status": "healthy",  "detail": "HybridRetriever loaded"}
  ]
}
```

**Component statuses:** `healthy` | `degraded` | `unhealthy` | `unknown`

---

## Research

### `POST /research`
Run the full 5-agent research workflow. Results are persisted to the database.

**Request body:**
```json
{
  "query": "What is Tesla's competitive advantage in the EV market?",
  "output_format": "markdown",
  "config": {}
}
```

| Field | Type | Required | Default | Description |
|---|---|---|---|---|
| `query` | string | ✅ | — | Research question (5–2000 chars) |
| `output_format` | string | ❌ | `"markdown"` | `markdown` \| `html` \| `pdf` \| `docx` |
| `config` | object | ❌ | `{}` | Workflow config overrides |

**Response `201`:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "query": "What is Tesla's competitive advantage...",
  "status": "completed",
  "output_format": "markdown",
  "created_at": "2024-01-15T10:30:00+00:00",
  "completed_at": "2024-01-15T10:32:47+00:00",
  "retry_count": 1,
  "research_result": {
    "synthesis": "Tesla's competitive advantages include...",
    "key_findings": ["Finding 1", "Finding 2"],
    "confidence_score": 0.82,
    "sources": [...]
  },
  "analysis_result": {
    "analysis_type": "competitive_analysis",
    "patterns": [...],
    "trends": [...],
    "insights": [...],
    "recommendations": [...]
  },
  "fact_check_result": {
    "overall_accuracy": 0.76,
    "verdict": "pass",
    "claims": [...],
    "assessment": "The research findings are largely accurate..."
  },
  "visualizations": [...],
  "report": {
    "title": "Tesla Competitive Advantage Analysis",
    "full_report": "# Tesla...",
    "word_count": 2847,
    "executive_summary": "...",
    "conclusion": "..."
  }
}
```

> ⚠️ **Note:** This is a long-running operation (1–3 minutes). Consider using
> the WebSocket endpoint for real-time progress updates.

---

### `GET /research/sessions`
List research sessions with optional filters.

**Query parameters:**

| Param | Type | Default | Description |
|---|---|---|---|
| `status` | string | — | Filter: `running` \| `completed` \| `failed` |
| `page` | int | `1` | Page number |
| `page_size` | int | `20` | Items per page (max 100) |

**Response `200`:**
```json
{
  "total": 42,
  "page": 1,
  "page_size": 20,
  "items": [
    {
      "id": "550e8400-...",
      "query": "Tesla competitive advantage...",
      "status": "completed",
      "output_format": "markdown",
      "created_at": "2024-01-15T10:30:00+00:00",
      "completed_at": "2024-01-15T10:32:47+00:00"
    }
  ]
}
```

---

### `GET /research/sessions/{session_id}`
Get full session detail including all nested agent results.

**Path parameter:** `session_id` — UUID of the session

**Response `200`:** Same structure as POST /research response.
**Response `404`:** Session not found.

---

### `DELETE /research/sessions/{session_id}`
Permanently delete a session and all its agent results (cascade).

**Response `204`:** Deleted.
**Response `404`:** Session not found.

---

### `POST /research/sessions/{session_id}/retry`
Re-run a failed or completed session with the same query and config.
Creates a **new** session — does not modify the original.

**Response `201`:** New session (same structure as POST /research).
**Response `400`:** Session is still running, or session not found.

---

### `POST /research/single/{agent_name}`
Run a single agent in isolation (no workflow, no DB persistence).

**Path parameter:** `agent_name` — one of `research`, `analyst`, `writer`, `fact_checker`, `visualizer`

**Request body:**
```json
{
  "query": "Analyze Tesla's revenue growth",
  "context": {}
}
```

**Response `200`:**
```json
{
  "status": "completed",
  "agent": "research",
  "result": { ... }
}
```

---

## Reports

### `GET /reports`
List all stored reports.

**Query parameters:**

| Param | Type | Default | Description |
|---|---|---|---|
| `output_format` | string | — | Filter by format |
| `page` | int | `1` | Page number |
| `page_size` | int | `20` | Items per page |

**Response `200`:**
```json
{
  "total": 15,
  "page": 1,
  "page_size": 20,
  "items": [
    {
      "id": "...",
      "session_id": "...",
      "title": "Tesla Competitive Advantage Analysis",
      "output_format": "markdown",
      "word_count": 2847,
      "sections_count": 6,
      "preview": "This report examines Tesla's key competitive advantages...",
      "created_at": "2024-01-15T10:32:47+00:00",
      "file_path": null
    }
  ]
}
```

---

### `GET /reports/{session_id}`
Fetch the full report for a session.

**Response `200`:** Full report object including `full_report` text, sections, outline.
**Response `404`:** No report found (session may still be running).

---

### `GET /reports/{session_id}/text`
Return the raw report text as `text/plain`.
Useful for feeding directly into a Markdown renderer.

**Response `200`:** `Content-Type: text/plain` — Markdown text.

---

### `POST /reports/{session_id}/export`
Convert and export the report to a file on the server.

**Request body:**
```json
{
  "format": "pdf",
  "filename": "tesla_report_jan2024"
}
```

| Field | Type | Default | Description |
|---|---|---|---|
| `format` | string | `"markdown"` | `markdown` \| `html` \| `pdf` \| `docx` |
| `filename` | string | auto | Base filename without extension |

**Response `200`:**
```json
{
  "status": "exported",
  "session_id": "550e8400-...",
  "format": "pdf",
  "file_path": "/app/data/reports/tesla_report_jan2024_abc12345_20240115.pdf",
  "download_url": "/api/v1/reports/550e8400-.../download"
}
```

---

### `GET /reports/{session_id}/download`
Stream the exported file to the client.
Requires the report to have been previously exported via `POST /export`.

**Response `200`:** File download (`application/octet-stream`).
**Response `404`:** File not found or not yet exported.

---

## Documents

### `POST /documents/upload`
Upload one or more documents for RAG ingestion.

**Request:** `multipart/form-data`

```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -F "files=@annual_report.pdf" \
  -F "files=@financials.xlsx"
```

**Accepted formats:** `.pdf` `.csv` `.tsv` `.xlsx` `.xls` `.txt` `.md`

**Response `201`:**
```json
{
  "uploaded": 2,
  "total": 2,
  "results": [
    {
      "filename": "annual_report.pdf",
      "path": "/app/data/documents/annual_report.pdf",
      "size_bytes": 2048576,
      "checksum_sha256": "a1b2c3...",
      "status": "uploaded"
    }
  ],
  "note": "Re-run the RAG parsing pipeline to index new documents: python src/Rag/parsing.py"
}
```

> After uploading, run the RAG pipeline to index the new documents:
> ```bash
> make parse-docs && make build-rag
> ```

---

### `GET /documents`
List all uploaded documents in `data/documents/`.

**Response `200`:**
```json
{
  "total": 5,
  "documents": [
    {
      "filename": "tesla_annual_2024.pdf",
      "path": "/app/data/documents/tesla_annual_2024.pdf",
      "extension": ".pdf",
      "size_bytes": 5242880,
      "size_kb": 5120.0
    }
  ]
}
```

---

### `DELETE /documents/{filename}`
Delete an uploaded document.

**Response `204`:** Deleted.
**Response `404`:** File not found.
**Response `400`:** Invalid filename (path traversal attempt rejected).

---

## Agents

### `GET /agents`
Get the current status of all 5 agents.

**Response `200`:**
```json
[
  {
    "name": "Research Agent",
    "role": "research",
    "status": "idle",
    "current_task": null,
    "tasks_completed": 3,
    "success_rate": "100.0%"
  },
  ...
]
```

---

### `GET /agents/{agent_name}`
Get status of a specific agent.

**Path parameter:** `agent_name` — `research` | `analyst` | `writer` | `fact_checker` | `visualizer`

**Response `200`:** Single agent status object (same structure as above).
**Response `400`:** Unknown agent name.

---

## WebSocket — Real-time Progress

Connect to track workflow progress in real time.

```
ws://localhost:8000/ws/research/{session_id}
```

> **Note:** The WebSocket route is not yet wired to a dedicated endpoint.
> The `ConnectionManager` singleton (`api/websocket/connection_manager.py`)
> is ready to be connected to progress callbacks in the agents.

**Message types received:**

```json
// Agent started/completed
{
  "type": "agent_progress",
  "session_id": "550e8400-...",
  "agent": "research",
  "status": "completed",
  "message": "Research agent completed (12 sources found)",
  "data": {}
}

// Workflow completed
{
  "type": "workflow_completed",
  "session_id": "550e8400-...",
  "report_preview": "This report examines Tesla's..."
}

// Workflow failed
{
  "type": "workflow_error",
  "session_id": "550e8400-...",
  "error": "LLM rate limit exceeded"
}
```

---

## Response Headers

Every response includes:

| Header | Example | Description |
|---|---|---|
| `X-Process-Time` | `2.3841` | Request processing time in seconds |
| `Content-Type` | `application/json` | Response format |
