# RAG System Implementation Guide

## Overview

The RAG (Retrieval-Augmented Generation) system provides agents with access to
a local knowledge base of processed documents. It uses a **Hybrid Retrieval**
strategy that combines semantic vector search with keyword BM25 search,
then reranks the merged results with a cross-encoder.

```
data/raw/           →  [LlamaParse]     →  data/processed/*.md
                                                    │
                                      [RecursiveCharacterTextSplitter]
                                          chunk_size=2048, overlap=128
                                                    │
                                              Document chunks
                                              /            \
                               [FastEmbeddings]            [BM25Retriever]
                            BAAI/bge-small-en-v1.5          rank-bm25
                                     │                          │
                                  Qdrant DB              In-memory index
                            (local ./src/Rag/db_qdrant)
                                     │                          │
                              [EnsembleRetriever]
                               weight: 0.4 / 0.6
                                          │
                              [FlashrankRerank]
                            ms-marco-MultiBERT-L-12
                                       top_n=5
                                          │
                                  Top-K ranked docs
```

---

## Pipeline Stages

### Stage 1 — Document Parsing (`src/Rag/parsing.py`)

Uses **LlamaParse** (cloud API) to convert raw PDF/DOCX files into clean Markdown.

```
Input:  data/raw/*.pdf, *.docx, etc.
Output: data/processed/*.md
```

```python
# Run parsing manually
python src/Rag/parsing.py

# Or via Makefile
make parse-docs
```

**Configuration** (`config/rag_config.yaml`):
```yaml
parsing:
  api_key_env: "llmaparse"
  result_type: "markdown"
  max_timeout: 1000
  language: "en"
  max_concurrent: 3        # parallel workers
```

**System prompt** is pre-configured for financial/business documents:
chunks are kept self-contained, tables are preserved, and page numbers/headers are removed.

---

### Stage 2 — Chunking (`src/Rag/chunking.py`)

Splits processed Markdown files into overlapping chunks using LangChain's
`RecursiveCharacterTextSplitter`.

```python
from src.Rag.chunking import chunking_document
chunks = chunking_document("data/processed/*")
# Returns List[Document] with metadata {"source": file_path}
```

**Configuration:**
```yaml
chunking:
  chunk_size: 2048      # characters per chunk
  chunk_overlap: 128    # overlap between consecutive chunks
```

---

### Stage 3 — Embedding + Vector DB (`src/Rag/embedding.py`)

Embeds chunks using `FastEmbedEmbeddings` and stores them in a **local Qdrant** database.

```python
# Build or load the Qdrant index
from src.Rag.embedding import get_or_create_qdrant
qdrant = get_or_create_qdrant()
# Auto-detects: loads existing DB if present, builds new one if not
```

**Configuration:**
```yaml
embedding:
  model: "BAAI/bge-small-en-v1.5"

vector_db:
  path: "./src/Rag/db_qdrant"
  collection_name: "vector_collect"
```

**Rebuild the index** (after adding new documents):
```bash
make build-rag
# or
python src/Rag/embedding.py
```

---

### Stage 4 — Hybrid Retrieval (`src/Rag/retriever2.py`)

Combines vector and keyword search for better recall.

```python
from src.Rag.retriever2 import HybridRetriever
from src.Rag.chunking import chunking_document

docs = chunking_document("data/processed/*")
retriever = HybridRetriever(llm=llm, documents=docs)

# Retrieve documents only (used by agents in _observe())
relevant_docs = retriever.retrieve_documents_only("Tesla revenue growth")

# Full RAG pipeline (retrieve + generate answer)
result = retriever.retrieve_with_answer("What is Tesla's main revenue source?")
# Returns: {"answer": "...", "sources": [...], "query": "..."}
```

**Configuration:**
```yaml
retriever:
  vector_k: 10         # results from Qdrant
  bm25_k: 10           # results from BM25
  final_k: 5           # results after reranking
  vector_weight: 0.4   # weight in ensemble merge
  bm25_weight: 0.6     # weight in ensemble merge
```

**Why 0.4/0.6 weights?** BM25 is slightly favored because financial/business queries
contain specific entity names (companies, products, years) where exact keyword
matching outperforms semantic similarity.

---

### Stage 5 — Reranking (`src/Rag/rerangker.py`)

After the ensemble retriever merges ~20 results (10 vector + 10 BM25), a
**cross-encoder reranker** scores each document against the query and returns
the top `N` most relevant.

```python
from src.Rag.rerangker import build_reranker
retriever = build_reranker(base_retriever=ensemble_retriever)
```

**Model:** `ms-marco-MultiBERT-L-12` (FlashRank)
- A fast, lightweight cross-encoder (~12MB)
- Significantly better ranking quality than bi-encoder alone

**Configuration:**
```yaml
reranker:
  model: "ms-marco-MultiBERT-L-12"
  top_n: 5
```

---

## Adding New Documents

### Step 1 — Add raw files
```bash
cp your-document.pdf data/raw/
```

### Step 2 — Parse to Markdown
```bash
make parse-docs
# Output appears in data/processed/your-document.md
```

### Step 3 — Rebuild the vector index
```bash
make build-rag
# Rebuilds src/Rag/db_qdrant/ from all data/processed/*.md
```

### Step 4 — Restart the application
The `HybridRetriever` loads documents at startup. Restart the API or re-run main.py.

```bash
# API
make down && make run-docker

# CLI
python main.py "your query"
```

### Upload via API (shortcut)
The API provides a document upload endpoint. After uploading, manually run
the parsing and embedding steps above.

```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -F "files=@your-document.pdf"
```

---

## Agentic RAG vs Simple RAG

The system supports two retrieval modes:

| Mode | When used | Method |
|---|---|---|
| **Simple RAG** | Agent `_observe()` step — context gathering | `retrieve_documents_only(query)` |
| **Agentic RAG** | Direct question answering (RAG chain) | `retrieve_with_answer(query)` |

Simple RAG is used by all 5 agents for their observation step.
Agentic RAG is available for standalone Q&A queries.

---

## BM25 Cache

To speed up startup, BM25 document indexes are cached to disk:

```
src/Rag/bm25_docs.pkl
```

If you add new documents, delete this file before restarting to force a rebuild:
```bash
rm src/Rag/bm25_docs.pkl
```

---

## Performance Notes

| Component | Speed | Quality |
|---|---|---|
| LlamaParse parsing | ~5-30s/doc (cloud API) | Excellent (handles tables, layouts) |
| FastEmbed embedding | Fast (local, CPU) | Good for semantic search |
| BM25 retrieval | Very fast (in-memory) | Good for keyword/entity matching |
| FlashRank reranking | Fast (~12ms on CPU) | Significant quality boost |
| Full retrieval pipeline | ~200–500ms/query | — |

---

## Troubleshooting

**`No BM25 cache found, building from chunks`**
→ Normal on first run. Delete `src/Rag/bm25_docs.pkl` to force rebuild.

**`Failed to load existing DB: ...`**
→ Qdrant DB may be corrupt. Delete `src/Rag/db_qdrant/` and run `make build-rag`.

**`No retriever available, skipping KB search`**
→ `data/processed/` is empty. Run `make parse-docs` first.

**`LlamaParse API error`**
→ Check `llmaparse` key in `.env`. Free tier has rate limits.
