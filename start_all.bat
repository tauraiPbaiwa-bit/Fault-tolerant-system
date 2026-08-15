@echo off
REM Launches primary server, backup server, and router each in their own
REM window. Run this from the project root with venv already activated,
REM or it will activate venv itself if present.

if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
)

start "Primary Server (5001)" cmd /k python app\primary_server.py
timeout /t 2 /nobreak >nul
start "Backup Server (5002)" cmd /k python app\backup_server.py
timeout /t 2 /nobreak >nul
start "Router + Dashboard (5000)" cmd /k python app\router.py

echo.
echo All three processes launched in separate windows.
echo Dashboard: http://127.0.0.1:5000
echo.
