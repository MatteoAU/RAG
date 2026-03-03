@echo off
chcp 65001 >nul 2>&1
title RAG - Launcher

echo ============================================
echo          RAG - Starting Application
echo ============================================
echo.

:: ── Preflight checks ─────────────────────────
if not exist "backend\.env" (
    echo [ERROR] backend\.env not found. Run setup.bat first.
    pause
    exit /b 1
)

if not exist "backend\.venv" (
    echo [ERROR] Python venv not found. Run setup.bat first.
    pause
    exit /b 1
)

if not exist "frontend\node_modules" (
    echo [ERROR] node_modules not found. Run setup.bat first.
    pause
    exit /b 1
)

:: ── Docker services ──────────────────────────
echo [1/3] Starting Docker services...
docker compose up -d
if %errorlevel% neq 0 (
    echo [ERROR] Docker Compose failed. Make sure Docker Desktop is running.
    pause
    exit /b 1
)
echo        Qdrant ..... localhost:6333
echo        Ollama ..... localhost:11434
echo.

:: ── Backend ──────────────────────────────────
echo [2/3] Starting backend...
start "RAG Backend" cmd /k "cd /d %~dp0backend && call .venv\Scripts\activate.bat && uvicorn controller.main:app --host 0.0.0.0 --port 8000 --reload"
echo        Backend .... localhost:8000
echo.

:: ── Frontend ─────────────────────────────────
echo [3/3] Starting frontend...
start "RAG Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"
echo        Frontend ... localhost:5173
echo.

:: ── Done ─────────────────────────────────────
echo ============================================
echo          All services started!
echo ============================================
echo.
echo  Backend  :  http://localhost:8000
echo  API Docs :  http://localhost:8000/docs
echo  Frontend :  http://localhost:5173
echo.
echo  Close this window or press any key to exit.
echo  The backend and frontend will keep running
echo  in their own terminals.
echo.
pause
