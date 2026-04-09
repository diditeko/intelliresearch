# IntelliResearch AI Platform

> **"AI-Powered Research Assistant with Multi-Agent Collaboration & Intelligent Knowledge Management"**

---

## 🚀 Project Overview
The **IntelliResearch AI Platform** is an advanced AI system designed to automate research, analysis, and report generation. By utilizing **multi-agent collaboration** and **RAG-powered knowledge management**, the platform reduces research time from hours to minutes while improving analysis quality through multiple perspectives.

### Key Objectives
* **Advanced AI Engineering**: Implements multi-agent orchestration via LangGraph and sophisticated RAG pipelines including embeddings and vector search.
* **Real-World Problem Solving**: Reduces research time significantly and builds institutional knowledge.
* **Quality & Accuracy**: Targeting 90%+ accuracy with a dedicated fact-checking agent.

---

## 🛠 Technical Specifications

| Component | Technology |
| :--- | :--- |
| **Backend** | Python 3.12+, FastAPI, LangGraph |
| **LLM Provider** | Claude |
| **Vector DB** | Qdrant |
| **Relational DB** | PostgreSQL with SQLAlchemy |
| **Frontend** | React 18+, TypeScript, Vite, Tailwind CSS + shadcn/ui |
| **Infrastructure** | Docker, Railway/Render, GitHub Actions (CI/CD) |

---

## 🤖 Multi-Agent System
The platform features **5 specialized agents** with clear roles collaborating in real-time:

1.  **Research Agent**: Conducts web search and deep data collection using the Tavily API.
2.  **Analyst Agent**: Performs data analysis and extracts insights using pandas and numpy.
3.  **Writer Agent**: Generates professional reports in multiple formats (PDF, DOCX, HTML, Markdown).
4.  **Fact-Checker Agent**: Provides verification and validation to ensure research integrity.
5.  **Visualizer Agent**: Creates embedded data visualizations using Plotly and Matplotlib.

---

## 📂 Project Structure
```
intelliresearch-ai/
│
├── README.md                           # Project overview & setup
├── LICENSE
├── .gitignore
├── .env.example
│
├── docker-compose.yml                  # Full stack deployment
├── Dockerfile
├── Makefile                            # Common commands
├── requirements.txt                    # Python dependencies
├── pyproject.toml                      # Project metadata
│
├── docs/                               # Documentation
│   ├── architecture.md                 # System architecture
│   ├── agents.md                       # Agent specifications
│   ├── rag_system.md                   # RAG implementation guide
│   ├── api_reference.md                # API documentation
│   ├── deployment.md                   # Deployment guide
│   └── user_guide.md                   # User manual
│
├── config/                             # Configuration files
│   ├── __init__.py
│   ├── settings.py                     # App settings (env-based)
│   ├── logging_config.py               # Logging configuration
│   ├── agents_config.yaml              # Agent definitions
│   ├── rag_config.yaml                 # RAG settings
│   └── prompts/                        # Agent prompts
│       ├── orchestrator.txt
│       ├── research_agent.txt
│       ├── analyst_agent.txt
│       ├── writer_agent.txt
│       ├── fact_checker_agent.txt
│       └── visualizer_agent.txt
│
├── src/                                # Main source code
│   ├── __init__.py
│   │
│   ├── agents/                         # Multi-agent system
│   │   ├── __init__.py
│   │   ├── base_agent.py               # Abstract base class
│   │   ├── orchestrator.py             # Main orchestrator
│   │   ├── research_agent.py           # Web search & data collection
│   │   ├── analyst_agent.py            # Data analysis & insights
│   │   ├── writer_agent.py             # Report generation
│   │   ├── fact_checker_agent.py       # Verification & validation
│   │   └── visualizer_agent.py         # Data visualization
│   │
│   ├── core/                           # Core functionality
│   │   ├── __init__.py
│   │   ├── llm_provider.py             # LLM abstraction layer
│   │   ├── embeddings.py               # Embedding generation
│   │   ├── state_manager.py            # Agent state management
│   │   ├── workflow.py                 # LangGraph workflows
│   │   ├── memory.py                   # Conversation memory
│   │   └── cost_tracker.py             # API cost monitoring
│   │
│   ├── rag/
│   │   ├── db_qdrant                          # RAG System
│   │   ├── __init__.py
│   │   ├── chunking.py             
│   │   ├── embedding.py      
│   │   ├── parsing.py                
│   │   ├── rerangker.py                 
│   │   └── retrieval2.py                  
│   │
│   ├── tools/                          # Agent tools
│   │   ├── __init__.py
│   │   ├── web_search.py               # Tavily/SerpAPI integration
│   │   ├── web_scraper.py              # Beautiful Soup scraping
│   │   ├── pdf_processor.py            # PDF extraction
│   │   ├── csv_processor.py            # CSV/Excel handling
│   │   ├── calculator.py               # Math operations
│   │   ├── chart_generator.py          # Plotly/Matplotlib charts
│   │   └── api_client.py               # External API calls
│   │
│   ├── utils/                          # Utilities
│   │   ├── __init__.py
│   │   ├── logger.py                   # Logging utilities
│   │   ├── validators.py               # Input validation
│   │   ├── parsers.py                  # Output parsing
│   │   ├── file_handler.py             # File operations
│   │   ├── text_processor.py           # Text cleaning & processing
│   │   └── date_utils.py               # Date/time utilities
│   │
│   ├── database/                       # Database layer
│   │   ├── __init__.py
│   │   ├── models.py                   # SQLAlchemy models
│   │   ├── schemas.py                  # Pydantic schemas
│   │   ├── crud.py                     # CRUD operations
│   │   └── session.py                  # DB session management
│   │
│   └── services/                       # Business logic
│       ├── __init__.py
│       ├── research_service.py         # Research orchestration
│       ├── report_service.py           # Report generation
│       └── export_service.py           # Export to PDF/DOCX
│
├── api/                                # FastAPI backend
│   ├── __init__.py
│   ├── main.py                         # FastAPI app
│   ├── dependencies.py                 # Dependency injection
│   ├── middleware.py                   # Custom middleware
│   │
│   ├── routes/                         # API routes
│   │   ├── __init__.py
│   │   ├── research.py                 # Research endpoints
│   │   ├── reports.py                  # Report management
│   │   ├── documents.py                # Document upload
│   │   ├── agents.py                   # Agent management
│   │   └── health.py                   # Health checks
│   │
│   ├── schemas/                        # Request/Response schemas
│   │   ├── __init__.py
│   │   ├── research.py
│   │   ├── report.py
│   │   └── common.py
│   │
│   └── websocket/                      # WebSocket for streaming
│       ├── __init__.py
│       └── connection_manager.py
│
├── frontend/                           # React frontend
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   │
│   ├── public/
│   │   └── assets/
│   │
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       │
│       ├── components/                 # React components
│       │   ├── layout/
│       │   │   ├── Header.tsx
│       │   │   ├── Sidebar.tsx
│       │   │   └── Footer.tsx
│       │   │
│       │   ├── research/
│       │   │   ├── ResearchForm.tsx
│       │   │   ├── AgentProgress.tsx
│       │   │   └── ResultsViewer.tsx
│       │   │
│       │   ├── reports/
│       │   │   ├── ReportList.tsx
│       │   │   ├── ReportViewer.tsx
│       │   │   └── ExportButton.tsx
│       │   │
│       │   ├── visualizations/
│       │   │   ├── ChartView.tsx
│       │   │   └── DataTable.tsx
│       │   │
│       │   └── common/
│       │       ├── Button.tsx
│       │       ├── Input.tsx
│       │       └── Loading.tsx
│       │
│       ├── pages/                      # Page components
│       │   ├── Dashboard.tsx
│       │   ├── Research.tsx
│       │   ├── Reports.tsx
│       │   └── Settings.tsx
│       │
│       ├── hooks/                      # Custom hooks
│       │   ├── useResearch.ts
│       │   └── useWebSocket.ts
│       │
│       ├── services/                   # API services
│       │   ├── api.ts
│       │   └── websocket.ts
│       │
│       ├── store/                      # State management
│       │   ├── store.ts
│       │   └── slices/
│       │
│       ├── types/                      # TypeScript types
│       │   └── index.ts
│       │
│       └── utils/                      # Utilities
│           └── helpers.ts
│
├── tests/                              # Test suite
│   ├── __init__.py
│   ├── conftest.py                     # Pytest configuration
│   │
│   ├── unit/                           # Unit tests
│   │   ├── test_agents/
│   │   │   ├── test_research_agent.py
│   │   │   ├── test_analyst_agent.py
│   │   │   └── test_orchestrator.py
│   │   │
│   │   ├── test_rag/
│   │   │   ├── test_vector_store.py
│   │   │   └── test_retriever.py
│   │   │
│   │   └── test_tools/
│   │       └── test_web_search.py
│   │
│   ├── integration/                    # Integration tests
│   │   ├── test_workflow.py
│   │   └── test_api.py
│   │
│   └── e2e/                           # End-to-end tests
│       └── test_research_flow.py
│
├── scripts/                            # Utility scripts
│   ├── setup.sh                        # Initial setup
│   ├── install_ollama.sh               # Ollama installation
│   ├── seed_database.py                # Seed initial data
│   ├── benchmark.py                    # Performance benchmarks
│   └── migrate_vector_db.py            # Vector DB migration
│
├── data/                               # Data directory
│   ├── raw/                            # Raw input data
│   ├── processed/                      # Processed data
│   ├── documents/                      # User uploaded documents
│   ├── reports/                        # Generated reports
│   ├── vector_db/                      # Vector database (local)
│   └── cache/                          # Cached responses
│
├── notebooks/                          # Jupyter notebooks
│   ├── 01_agent_testing.ipynb
│   ├── 02_rag_experiments.ipynb
│   └── 03_cost_analysis.ipynb
│
├── monitoring/                         # Monitoring & observability
│   ├── prometheus.yml
│   ├── grafana/
│   │   └── dashboards/
│   └── alerts/
│
└── deployment/                         # Deployment configs
    ├── docker/
    │   ├── backend.Dockerfile
    │   └── frontend.Dockerfile
    ├── kubernetes/
    │   ├── deployment.yaml
    │   └── service.yaml
    └── railway.json                    # Railway config
```

---

## 📈 Success Metrics
* **Efficiency**: Generates comprehensive 10+ page reports in less than 3 minutes.
* **Cost Effective**: Achieves a 70%+ cost reduction versus manual research, costing approximately $0.50 per report.
* **Reusable Knowledge**: RAG system allows for 50% faster research on repeated topics.

---


## 🎯 PROJECT SPECIFICATIONS

### Core Features

#### 1. Multi-Agent Research System
- **5 Specialized Agents** with clear roles
- **Intelligent Orchestration** via LangGraph
- **Real-time Collaboration** between agents
- **State Management** for complex workflows

#### 2. RAG-Powered Knowledge Base
- **Vector Database** for semantic search
- **Document Processing** (PDF, DOCX, CSV, TXT)
- **Intelligent Retrieval** with reranking
- **Knowledge Accumulation** over time
- **RAG for simple and Agentic RAG for complex question**

#### 3. Advanced Research Tools
- **Web Search** integration (Tavily API)
- **Web Scraping** for deep content extraction
- **Data Analysis** with pandas/numpy
- **Visualization** with Plotly/Matplotlib

#### 4. Professional Report Generation
- **Multi-format Output** (PDF, DOCX, HTML, Markdown)
- **Automatic Citations** with source links
- **Data Visualizations** embedded in reports
- **Customizable Templates**

#### 5. Interactive Dashboard
- **Real-time Progress** tracking
- **Agent Activity** visualization
- **Cost Monitoring** dashboard
- **Report Management** interface