@echo off
REM ═══════════════════════════════════════════════════════
REM  VyapaarVoice POS — Backend Launcher
REM  Run this from the project root or double-click it.
REM ═══════════════════════════════════════════════════════

echo.
echo  ╔══════════════════════════════════════╗
echo  ║   VyapaarVoice POS — Backend         ║
echo  ║   FastAPI + SQLite                   ║
echo  ╚══════════════════════════════════════╝
echo.

cd /d "%~dp0backend"

echo  Starting FastAPI server on http://127.0.0.1:8000
echo  Swagger docs: http://127.0.0.1:8000/docs
echo  Press Ctrl+C to stop.
echo.

.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

pause
