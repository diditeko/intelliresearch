## concept

┌─────────────────────────────────────────────────────┐
│              FRONTEND (React)                       │
│                                                     │
│  Chat Interface                                     │
│  ├─ Message List                                   │
│  ├─ Agent Activity Cards (real-time)               │
│  ├─ Rich Results Display                           │
│  └─ Input Box                                      │
│                                                     │
└──────────────────┬──────────────────────────────────┘
                   │ WebSocket
                   ↓
┌─────────────────────────────────────────────────────┐
│           BACKEND (FastAPI)                         │
│                                                     │
│  WebSocket Handler                                  │
│  ├─ Receives user messages                         │
│  ├─ Sends responses & updates                      │
│  └─ Streams agent progress                         │
│                                                     │
└──────────────────┬──────────────────────────────────┘
                   │
                   ↓
┌─────────────────────────────────────────────────────┐
│        ORCHESTRATOR (Brain) 🧠                      │
│                                                     │
│  Intent Classifier                                  │
│  ├─ greeting → simple_response()                   │
│  ├─ simple_question → quick_rag()                  │
│  └─ research_request → multi_agent_pipeline()      │
│                                                     │
└──────────────────┬──────────────────────────────────┘
                   │
       ┌───────────┴──────────┐
       ↓                      ↓
┌─────────────┐      ┌──────────────────────────────┐
│ Simple Path │      │  Multi-Agent Pipeline        │
│             │      │  (LangGraph Workflow)        │
│ LLM + RAG   │      │                              │
│ Quick reply │      │  ┌────────────────────────┐  │
│             │      │  │  Research Agent 🔍     │  │
│             │      │  │  (RAG + Web Search)    │  │
│             │      │  └──────────┬─────────────┘  │
│             │      │             ↓                 │
│             │      │  ┌────────────────────────┐  │
│             │      │  │  Analyst Agent 📊      │  │
│             │      │  │  (Patterns + Insights) │  │
│             │      │  └──────────┬─────────────┘  │
│             │      │             ↓                 │
│             │      │  ┌────────────────────────┐  │
│             │      │  │  Writer Agent ✍️       │  │
│             │      │  │  (Report Generation)   │  │
│             │      │  └──────────┬─────────────┘  │
│             │      │             ↓                 │
│             │      │  ┌────────────────────────┐  │
│             │      │  │  Fact Checker ✓        │  │
│             │      │  │  (Verification)        │  │
│             │      │  └──────────┬─────────────┘  │
│             │      │             ↓                 │
│             │      │  ┌────────────────────────┐  │
│             │      │  │  Visualizer 📈         │  │
│             │      │  │  (Charts & Graphs)     │  │
│             │      │  └────────────────────────┘  │
│             │      │                              │
└─────────────┘      └──────────────────────────────┘
       │                          │
       └──────────┬───────────────┘
                  ↓
┌─────────────────────────────────────────────────────┐
│              RAG SYSTEM                             │
│                                                     │
│  Hybrid Retriever                                   │
│  ├─ Vector Search                                   │
│  ├─ BM25 (Keyword)                                 │
│  └─ FlashRank (Reranking)                          │
│                                                     │
│  Knowledge Base                                     │
│  ├─ Document Processing Pipeline                   │
│  ├─ Embedding Generation                           │
│  └─ Continuous Learning                            │
│                                                     │
└─────────────────────────────────────────────────────┘

## Hybrid Knowledge Sources

**The Power of BOTH Internal + External:**

```
┌─────────────────────────────────────────────┐
│  USER QUESTION                              │
└──────────────────┬──────────────────────────┘
                   │
      ┌────────────┼────────────┐
      ↓                         ↓
┌──────────────┐         ┌──────────────┐
│   RAG        │         │  WEB SEARCH  │
│  (Internal)  │         │  (External)  │
│              │         │              │
│ - Curated    │         │ - Real-time  │
│ - Verified   │         │ - Broad      │
│ - Fast       │         │ - Current    │
│ - Cheap      │         │ - Fresh      │
└──────────────┘         └──────────────┘
      │                         │
      └────────────┬────────────┘
                   ↓
      ┌────────────────────────┐
      │  INTELLIGENT MERGE     │
      │                        │
      │  System decides:       │
      │  - Prioritize RAG if   │
      │    info is current     │
      │  - Prioritize Web if   │
      │    RAG is outdated     │
      │  - Combine both for    │
      │    comprehensive view  │
      └────────────────────────┘
                   ↓
            BEST ANSWER

```

**Scenarios:**

**1. Question INSIDE Documents:**
```
Query: "What was Indonesian GDP in 2023?"
RAG: ✅ Has World Bank report → Fast answer
Web: ✅ Confirms data → Validation
Result: High confidence, fast response
```

**2. Question OUTSIDE Documents:**
```
Query: "What happened in Indonesian politics yesterday?"
RAG: ⚠️ No recent political news
Web: ✅ Fresh news from today → Primary source
Result: Up-to-date answer (system not limited!)
```

**3. HYBRID (Best Case):**
```
Query: "How does 2024 fintech regulation compare to 2020?"
RAG: ✅ Historical 2020 regulations
Web: ✅ Current 2024 updates
Result: Comprehensive comparison across time!
```

---

## 🎨 User Interface Design

### UI Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                    FRONTEND STACK                        │
│  React 18 + TypeScript + Tailwind CSS + shadcn/ui      │
└──────────────────────┬──────────────────────────────────┘
                       │
        ┌──────────────┼──────────────┐
        ↓              ↓              ↓
┌─────────────┐ ┌─────────────┐ ┌─────────────┐
│   Main      │ │  Processing │ │   Result    │
│   View      │ │    View     │ │    View     │
└─────────────┘ └─────────────┘ └─────────────┘
        │              │              │
        └──────────────┼──────────────┘
                       ↓
┌─────────────────────────────────────────────────────────┐
│              BACKEND API (FastAPI)                      │
│  REST Endpoints + WebSocket for real-time updates      │
└─────────────────────────────────────────────────────────┘
```