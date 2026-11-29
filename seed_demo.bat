@echo off
REM ═══════════════════════════════════════════════════════
REM  VyapaarVoice POS — Demo Data Seeder
REM  Run once before the demo to populate sample data.
REM  Safe to run multiple times — existing data is kept.
REM ═══════════════════════════════════════════════════════

echo.
echo  ╔══════════════════════════════════════╗
echo  ║   VyapaarVoice POS — Demo Seeder     ║
echo  ╚══════════════════════════════════════╝
echo.

cd /d "%~dp0backend"

echo  Seeding demo products and transactions...
echo.
.venv\Scripts\python.exe seed_demo_data.py

pause
