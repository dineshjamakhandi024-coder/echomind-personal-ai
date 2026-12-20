@echo off
title EchoMind AI - 100%% Offline Backend & Frontend
cd /d "%~dp0"

echo ==================================================
echo   EchoMind AI - 100%% Offline Local Launcher
echo   Backend + Frontend: http://127.0.0.1:8000
echo ==================================================
echo.

REM Free port 8000 if an older EchoMind instance is still running
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }"

REM Ensure local Ollama server is running in background
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/tags' -UseBasicParsing -TimeoutSec 2 | Out-Null } catch { if (Get-Command ollama -ErrorAction SilentlyContinue) { Start-Process -FilePath 'ollama' -ArgumentList 'serve' -WindowStyle Hidden } }"

echo Starting FastAPI server... Browser will open automatically once ready!
start "" /b powershell -NoProfile -Command "for ($i=0; $i -lt 100; $i++) { try { $c = New-Object System.Net.Sockets.TcpClient('127.0.0.1', 8000); $c.Close(); Start-Process 'http://127.0.0.1:8000/chat.html'; break } catch { Start-Sleep -Milliseconds 300 } }"

python -m uvicorn server:app --host 127.0.0.1 --port 8000
if errorlevel 1 (
    echo.
    echo [Error] Server exited or failed to start.
    pause
)
