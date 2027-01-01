@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Ejecuta start_all.bat primero.
  pause
  exit /b 1
)
ipconfig | findstr /I IPv4
".venv\Scripts\python.exe" -X utf8 -m src.backend.voice_server
pause
