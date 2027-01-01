@echo off
setlocal
cd /d "%~dp0"
if not defined BOBIK_VOICE_DIR set "BOBIK_VOICE_DIR=%USERPROFILE%\Desktop\BOBIK_VOICE\server"
set "PY=%BOBIK_VOICE_DIR%\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo No se encuentra Python en BOBIK_VOICE_DIR. Consulta ..\docs\historico\INICIO_RAPIDO_WINDOWS.md
  pause
  exit /b 1
)
"%PY%" -X utf8 -u voz\nightly.py
if errorlevel 1 pause
