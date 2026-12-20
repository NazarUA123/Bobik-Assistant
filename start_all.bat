@echo off
chcp 65001 >nul
title BOBIK - Asistente IA

echo ========================================
echo   Iniciando BOBIK - Asistente IA
echo ========================================
echo.

REM Directorio del proyecto
set "PROJECT_DIR=%~dp0"
cd /d "%PROJECT_DIR%"

REM 1. Verificar e iniciar Ollama si no está corriendo
echo [1/4] Verificando Ollama...
curl -s http://127.0.0.1:11434/api/tags >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo   Ollama ya está ejecutándose.
) else (
    echo   Iniciando Ollama...
    start /b "" "C:\Users\ROMAN\AppData\Local\Programs\Ollama\ollama.exe" serve
    timeout /t 5 >nul
    echo   Ollama iniciado.
)
echo.

REM 2. Crear/activar entorno virtual Python si no existe
echo [2/4] Verificando entorno virtual Python...
if not exist ".venv\Scripts\activate.bat" (
    echo   Creando entorno virtual...
    python -m venv .venv
    echo   Entorno virtual creado.
)
call ".venv\Scripts\activate.bat"
echo.

REM 3. Instalar dependencias del backend
echo [3/4] Instalando dependencias del backend...
pip install -r "src\backend\requirements.txt" >nul 2>&1
echo   Dependencias listas.
echo.

REM 4. Iniciar backend y frontend
echo [4/4] Iniciando BOBIK...
echo.

REM Verificar si el puerto 8001 está libre
netstat -ano | findstr ":8001" >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo   Iniciando backend en http://127.0.0.1:8001...
    start /b "" ".venv\Scripts\python.exe" -m uvicorn src.backend.main:app --host 127.0.0.1 --port 8001
) else (
    echo   Backend ya está ejecutándose en el puerto 8001.
)

timeout /t 3 >nul

echo   Iniciando frontend en http://localhost:3000...
cd /d "%PROJECT_DIR%\src\frontend"
start /b "" cmd /c "npm run dev"

echo.
echo ========================================
echo   BOBIK se está iniciando...
echo   Backend:  http://127.0.0.1:8001
echo   Frontend: http://localhost:3000
echo ========================================
echo.
echo   Abre tu navegador en http://localhost:3000
echo   Espera a que cargue el modelo de IA (puede tardar unos minutos la primera vez)
echo.
pause
