@echo off
REM ═══════════════════════════════════════════════════════
REM  VyapaarVoice POS — Frontend Launcher
REM  Run this from the project root or double-click it.
REM  Start the backend first before running this.
REM ═══════════════════════════════════════════════════════

echo.
echo  ╔══════════════════════════════════════╗
echo  ║   VyapaarVoice POS — Frontend        ║
echo  ║   React + Vite (dev server)          ║
echo  ╚══════════════════════════════════════╝
echo.

cd /d "%~dp0frontend"

echo  Starting Vite dev server on http://localhost:5173
echo  Press Ctrl+C to stop.
echo.

node node_modules\vite\bin\vite.js

pause
