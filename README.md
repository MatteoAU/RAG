# RAG - Retrieval-Augmented Generation

A self-hosted RAG system that lets you upload documents, build a vector knowledge base, and chat with your data using local LLMs. Everything runs locally — no cloud dependencies.

## Architecture

```
                         +------------------+
                         |    Frontend      |
                         |  React + Vite    |
                         |  localhost:5173   |
                         +--------+---------+
                                  |
                              REST API
                              (Axios)
                                  |
                         +--------+---------+
                         |    Backend       |
                         |  FastAPI + JWT   |
                         |  localhost:8000   |
                         +--------+---------+
                           /      |       \
                          /       |        \
               +---------+  +----+-----+  +----------+
               | Qdrant  |  |  Ollama  |  |  SQLite  |
               | Vectors |  |  LLMs    |  | Sessions |
               | :6333   |  |  :11434  |  | .db file |
               +---------+  +----------+  +----------+
```

### Components

| Component | Role | Technology |
|---|---|---|
| **Frontend** | UI — chat, collections, documents, history | React 19, Vite, React Router |
| **Backend** | API, business logic, RAG pipeline | FastAPI, Uvicorn, Pydantic |
| **Qdrant** | Vector storage and semantic search | Docker container |
| **Ollama** | Local LLM inference (chat + embeddings) | Docker container |
| **SQLite** | Chat session persistence | File-based, built-in Python |

### Models

| Model | Purpose | Context |
|---|---|---|
| `nomic-embed-text` | Document/query embedding | 768 dimensions |
| `llama3.2` | Chat generation & RAG answers | 128k tokens |

## How It Works

### RAG Query Pipeline

```
User Question
     |
     v
[1] Embed question (nomic-embed-text)
     |
     v
[2] Semantic search in Qdrant (top 3 chunks)
     |
     v
[3] Build prompt:
     - System instruction
     - Retrieved document chunks (max 2000 chars)
     - Conversation history (last 30 exchanges)
     - User question
     |
     v
[4] LLM generates answer (llama3.2, streaming)
     |
     v
[5] Parse SOURCE citation from response
     |
     v
[6] Save Q/A to session history (SQLite)
     |
     v
Streaming response to frontend (SSE)
```

### Document Upload Pipeline

```
File (PDF/TXT/MD/DOCX/ZIP)
     |
     v
[1] Parse content (PyPDF2, python-docx, BeautifulSoup)
     |
     v
[2] Split into chunks (500 chars, 100 overlap)
     |
     v
[3] Embed each chunk (nomic-embed-text)
     |
     v
[4] Upsert vectors + metadata into Qdrant
```

## Project Structure

```
RAG/
|-- docker-compose.yml          # Qdrant + Ollama services
|-- setup.bat                   # First-time setup script
|-- start.bat                   # Launch all services
|
|-- backend/
|   |-- controller/
|   |   |-- main.py             # FastAPI app, routes, auth
|   |   |-- schemas.py          # Pydantic response models
|   |-- manager/
|   |   |-- collection_manager.py   # Create/list/delete vector DBs
|   |   |-- document_manager.py     # Upload, chunk, embed documents
|   |   |-- query_manager.py        # RAG pipeline (search + generate)
|   |   |-- session_manager.py      # SQLite-backed chat sessions
|   |   |-- warmup_manager.py       # Model preloading
|   |-- model/
|   |   |-- ollama_client.py    # Ollama API client (singleton)
|   |   |-- qdrant_client.py    # Qdrant client (singleton)
|   |   |-- document_loader.py  # File parsing + chunking
|   |-- utils/
|   |   |-- config/settings.py  # Pydantic settings (.env loading)
|   |   |-- logger/             # App + security loggers
|   |-- data/
|   |   |-- sessions.db         # Chat sessions (auto-created)
|   |-- requirements.txt
|   |-- .env.example
|
|-- frontend/
|   |-- src/
|   |   |-- pages/
|   |   |   |-- LoginPage.jsx       # JWT authentication
|   |   |   |-- CollectionsPage.jsx  # Manage vector databases
|   |   |   |-- DocumentsPage.jsx   # Upload & manage documents
|   |   |   |-- ChatPage.jsx        # Chat with streaming
|   |   |   |-- HistoryPage.jsx     # Browse past sessions
|   |   |-- components/
|   |   |   |-- Sidebar.jsx         # Navigation + system status
|   |   |   |-- Modal.jsx
|   |   |-- context/
|   |   |   |-- AuthContext.jsx     # JWT state + warmup trigger
|   |   |   |-- ToastContext.jsx    # Notifications
|   |   |-- services/
|   |   |   |-- api.js             # Axios client + all API calls
|   |   |-- index.css              # Global styles
|   |-- package.json
|   |-- vite.config.js
|
|-- data/
|   |-- qdrant_storage/         # Qdrant persistent data
```

## Prerequisites

- **Docker Desktop** — [download](https://www.docker.com/products/docker-desktop)
- **Python 3.10+** — [download](https://www.python.org/downloads/)
- **Node.js 18+** — [download](https://nodejs.org/)

## Setup

Run the setup script (first time only):

```bash
setup.bat
```

This will:
1. Verify Docker, Python, and Node.js are installed
2. Start Qdrant and Ollama containers
3. Pull the LLM models (`nomic-embed-text`, `llama3.2`)
4. Create a Python virtual environment and install dependencies
5. Copy `.env.example` to `.env` (edit it with your credentials)
6. Install frontend dependencies (`npm install`)

After setup, edit `backend/.env` with your values:

```env
JWT_SECRET=your-random-secret-key
USER=your-login-email
PASS=your-password
OLLAMA_EMBEDDING_MODEL=nomic-embed-text
OLLAMA_CHAT_MODEL=llama3.2
```

## Run

```bash
start.bat
```

This starts three services in separate terminals:

| Service | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |

## API Endpoints

### Auth
| Method | Endpoint | Description |
|---|---|---|
| POST | `/token/` | Login, returns JWT |

### Collections
| Method | Endpoint | Description |
|---|---|---|
| POST | `/create-vectorDB/` | Create a new vector database |
| GET | `/list-vectorDBs/` | List all collections |
| DELETE | `/delete-vectorDB/{db_hash}` | Delete a collection |

### Documents
| Method | Endpoint | Description |
|---|---|---|
| POST | `/upload-document/` | Upload a single file |
| POST | `/upload-zip/` | Upload a ZIP archive |
| GET | `/list-documents/{db_hash}` | List documents in collection |
| DELETE | `/delete-document/` | Delete a document |
| PUT | `/update-document/` | Replace a document |

### Query
| Method | Endpoint | Description |
|---|---|---|
| POST | `/query/` | Standard RAG query |
| POST | `/query/stream/` | Streaming RAG query (SSE) |

### Sessions
| Method | Endpoint | Description |
|---|---|---|
| POST | `/session/` | Create a new chat session |
| GET | `/sessions/` | List sessions (filter by `db_hash`) |
| GET | `/session/{session_id}` | Get session with full chat history |
| DELETE | `/session/{session_id}` | Delete a session |

### System
| Method | Endpoint | Description |
|---|---|---|
| GET | `/health/` | Health check |
| POST | `/warmup/` | Warm up LLM models |
| GET | `/warmup/status/` | Check warmup status |

## Key Design Decisions

- **Fully local** — no data leaves your machine. Ollama runs LLMs locally, Qdrant stores vectors on disk.
- **SQLite sessions** — chat history persists across server restarts without requiring an external database.
- **Streaming** — responses are streamed token-by-token via SSE for real-time feedback.
- **db_hash** — each collection gets a unique 16-char hex identifier, decoupling internal names from display names.
- **MAX_HISTORY=30** — the last 30 conversation exchanges are sent to the LLM as context. All messages are stored in SQLite.
- **Warmup guard** — models are loaded once into RAM; subsequent warmup calls return a cached result.
- **Chunking** — documents are split into 500-char chunks with 100-char overlap to preserve context at chunk boundaries.

## Tech Stack

**Backend**: Python 3.10+ / FastAPI / Uvicorn / Pydantic / PyJWT / SQLite3

**Frontend**: React 19 / Vite / React Router / Axios / react-markdown

**Infrastructure**: Docker / Qdrant / Ollama

**Models**: llama3.2 (chat) / nomic-embed-text (embeddings)
