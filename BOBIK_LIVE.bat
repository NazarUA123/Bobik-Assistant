@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not defined BOBIK_VOICE_DIR set "BOBIK_VOICE_DIR=%USERPROFILE%\Desktop\BOBIK_VOICE\server"
set "PY=%BOBIK_VOICE_DIR%\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Falta el servidor BOBIK_VOICE. Revisa BOBIK_VOICE_DIR.
  pause
  exit /b 1
)
echo Panel local: http://127.0.0.1:8766/
"%PY%" -X utf8 voz\live.py
pause
