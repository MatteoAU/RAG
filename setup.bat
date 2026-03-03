@echo off
chcp 65001 >nul 2>&1
title RAG - Setup

echo ============================================
echo          RAG - Setup Environment
echo ============================================
echo.

:: ── Prerequisites check ──────────────────────
echo [1/6] Checking prerequisites...

where docker >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Docker not found. Install Docker Desktop: https://www.docker.com/products/docker-desktop
    pause
    exit /b 1
)

where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found. Install Python 3.10+: https://www.python.org/downloads/
    pause
    exit /b 1
)

where node >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Node.js not found. Install Node.js 18+: https://nodejs.org/
    pause
    exit /b 1
)

echo        Docker .... OK
echo        Python .... OK
echo        Node.js ... OK
echo.

:: ── Docker services ──────────────────────────
echo [2/6] Starting Docker services (Qdrant + Ollama)...
docker compose up -d
if %errorlevel% neq 0 (
    echo [ERROR] Docker Compose failed. Make sure Docker Desktop is running.
    pause
    exit /b 1
)
echo        Qdrant ..... running on port 6333
echo        Ollama ..... running on port 11434
echo.

:: ── Pull Ollama models ───────────────────────
echo [3/6] Pulling Ollama models (this may take a while on first run)...
echo        Pulling nomic-embed-text (embedding model)...
docker exec ollama ollama pull nomic-embed-text
echo        Pulling llama3.2 (chat model)...
docker exec ollama ollama pull llama3.2
echo        Models ready.
echo.

:: ── Backend setup ────────────────────────────
echo [4/6] Setting up backend...

if not exist "backend\.env" (
    copy "backend\.env.example" "backend\.env" >nul
    echo        .env created from .env.example
    echo        [!] IMPORTANT: Edit backend\.env with your credentials before starting!
) else (
    echo        .env already exists, skipping.
)

if not exist "backend\.venv" (
    echo        Creating Python virtual environment...
    python -m venv backend\.venv
)

echo        Installing Python dependencies...
call backend\.venv\Scripts\activate.bat
pip install -r backend\requirements.txt --quiet
call deactivate
echo        Backend ready.
echo.

:: ── Frontend setup ───────────────────────────
echo [5/6] Setting up frontend...
cd frontend
call npm install --silent
cd ..
echo        Frontend ready.
echo.

:: ── Data directories ─────────────────────────
echo [6/6] Creating data directories...
if not exist "data" mkdir data
if not exist "backend\data" mkdir backend\data
echo        Data directories ready.
echo.

:: ── Done ─────────────────────────────────────
echo ============================================
echo          Setup completed!
echo ============================================
echo.
echo  Next steps:
echo    1. Edit backend\.env with your credentials
echo    2. Run start.bat to launch the application
echo.
pause
