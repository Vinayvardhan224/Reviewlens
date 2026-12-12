@echo off
title ReviewLens v2 (React + FastAPI + Multi-Corpus NLP)
echo ============================================================
echo   ReviewLens v2 - Multi-Corpus NLP & Editorial Workbench
echo ============================================================
echo.

cd /d "%~dp0"

if not exist "frontend\dist\index.html" (
    echo [1/2] Building production React frontend...
    pushd frontend
    call npm.cmd run build
    popd
)

echo [2/2] Starting ReviewLens v2 server on port 8000...
echo   Laptop URL : http://localhost:8000
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /C:"IPv4"') do (
    echo   Phone/LAN  : http://%%a:8000
)
echo.
start "" http://localhost:8000
python -m uvicorn api:app --host 0.0.0.0 --port 8000
pause
