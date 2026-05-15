# AgentCodeReview — Multi-Agent Collaborative Code Review System

A code review system powered by four specialized AI agents that conduct multi-round cross-debate to produce unified review reports.

## Core Features

- **4 specialized agents**: Style Reviewer, Logic Reviewer, Security Reviewer, and Judge
- **Multi-round cross-debate**: Independent review → cross-examination → convergence
- **GitHub integration**: Select commits from any public repository for review
- **Real-time streaming**: SSE-powered live debate visualization in the frontend
- **Tuning panel**: Track agent coverage, fix rates, and quality improvements across rounds
- **Fallback mode**: Works without LLM API keys using mock data for demos

## Tech Stack

- **Frontend**: Vue 3, TypeScript, Vite, Pinia
- **Backend**: FastAPI, Pydantic, SSE
- **Agent Orchestration**: LangChain, LangGraph
- **LLM**: OpenAI-compatible API (configurable via `.env`)

## Quick Start

### 1. Start Backend

```bash
cd backend
pip install -e .
cp .env.example .env   # edit .env to configure your LLM API key (optional)
uvicorn app.main:app --reload --port 8000
```

Without an API key, the backend operates in **mock mode** with pre-built review data.

### 2. Start Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

## Usage

1. Enter a GitHub repository (e.g., `kweaver-ai/kweaver`)
2. Click "Load Commits" and select a commit diff
3. Click "Start Review"
4. Watch the live debate: independent reviews, judge evaluation, cross-examination
5. View the tuning panel and final review report

## Project Structure

```
agent_design/
├── backend/
│   └── app/
│       ├── main.py              # FastAPI entry point
│       ├── config.py            # Configuration
│       ├── models.py            # Pydantic models
│       ├── orchestrator.py      # LangGraph debate orchestration
│       ├── mock_data.py         # Fallback mock data
│       ├── agents/              # Four review agents
│       │   ├── base.py
│       │   ├── style_reviewer.py
│       │   ├── logic_reviewer.py
│       │   ├── security_reviewer.py
│       │   └── judge.py
│       └── routes/              # API routes (REST + SSE)
├── frontend/
│   └── src/
│       ├── components/          # Vue components
│       ├── stores/              # Pinia state management
│       ├── api/                 # API + SSE client
│       ├── mock/                # Frontend mock data
│       └── types/               # TypeScript types
└── docs/                        # Design documentation
```

## Fallback Mode

The system has two levels of fallback:

- **Backend fallback**: When no LLM API key is configured, the orchestrator uses `mock_data.py` to deliver complete SSE event streams.
- **Frontend fallback**: If the backend is unavailable, the Pinia store switches to local mock mode, completing the full demo flow.

This ensures the system is fully demonstrable without external services or API keys.

## License

MIT
