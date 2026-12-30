@echo off
cd /d "%~dp0"

powershell -NoProfile -Command "try { Invoke-WebRequest 'http://127.0.0.1:8000/health' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"

if errorlevel 1 (
    start "JARVIS Backend" /min "%~dp0.venv\Scripts\python.exe" -m uvicorn jarvis:app --host 127.0.0.1 --port 8000
    timeout /t 4 /nobreak >nul
)

start "" /wait "%~dp0.venv\Scripts\pythonw.exe" "%~dp0desktop\main.py"

exit