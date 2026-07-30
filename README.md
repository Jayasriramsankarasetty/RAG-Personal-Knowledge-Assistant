# RAG Knowledge Assistant

A full-stack Retrieval-Augmented Generation (RAG) application for uploading documents, processing them into searchable chunks, and asking questions over your own content.

## What this project does

This project combines:
- a React frontend for document upload and chat
- a FastAPI backend for authentication, document APIs, and query handling
- PostgreSQL and Redis for metadata and background jobs
- Celery workers for document ingestion and embedding
- FAISS-based vector retrieval with optional LLM-generated answers

## Project structure

```text
rag-knowledge-assistant/
├── app.py                      # Simple standalone RAG example
├── backend/                   # Main FastAPI application
│   ├── app/
│   │   ├── api/routes/        # Auth, documents, query, health endpoints
│   │   ├── core/              # Config, security, dependencies, middleware
│   │   ├── models/            # SQLAlchemy models
│   │   ├── schemas/           # Pydantic schemas
│   │   ├── services/          # Ingestion, retrieval, LLM, storage
│   │   └── main.py            # FastAPI app entry point
│   ├── tests/                 # Backend tests
│   └── requirements.txt       # Backend dependencies
├── frontend/                  # React + Vite UI
│   ├── src/                   # Pages, services, store, styles
│   └── package.json           # Frontend dependencies
├── infra/                     # Dockerfiles and deployment assets
├── data/                      # Sample data and uploaded content
├── docker-compose.yml         # Local infrastructure setup
├── requirements.txt           # Root Python dependencies
└── README.md                  # This file
```

## Prerequisites

- Python 3.10+
- Node.js 18+
- Docker Desktop (recommended for PostgreSQL/Redis)
- A Groq/OpenAI API key for LLM responses

## Environment setup

Create a .env file in the project root using the example in [.env.example](.env.example).

Example:

```env
APP_ENV=development
SECRET_KEY=change-this
DATABASE_URL=postgresql+asyncpg://raguser:ragpassword@localhost:5432/ragdb
DATABASE_URL_SYNC=postgresql://raguser:ragpassword@localhost:5432/ragdb
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1
LLM_PROVIDER=groq
GROQ_API_KEY=your-key-here
FAISS_INDEX_PATH=./data/faiss_index
```

## Running the full app

### 1) Start infrastructure

```powershell
docker compose up postgres redis -d
```

### 2) Install backend dependencies

```powershell
cd backend
pip install -r requirements.txt
```

### 3) Start the Celery worker

```powershell
cd backend
celery -A app.services.ingestion.tasks worker -Q ingestion --pool=solo --loglevel=info
```

### 4) Start the FastAPI backend

```powershell
cd backend
uvicorn app.main:app --port 8888
```

### 5) Start the frontend

```powershell
cd frontend
npm install
npm run dev
```

Then open:
- frontend: http://localhost:5173
- backend API: http://localhost:8888

## Running with Docker Compose

You can also run the full stack from the repo root:

```powershell
docker compose up --build
```

This starts:
- PostgreSQL
- Redis
- backend API
- Celery worker
- frontend container

## Notes

- The standalone [app.py](app.py) is a simple example of the core RAG flow and is not the main application entry point.
- The main application is the backend/frontend stack under [backend](backend) and [frontend](frontend).
- Documents are stored under [data](data) and the FAISS index path is configured in the environment.

## License

MIT License
