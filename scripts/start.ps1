# scripts/start.ps1
# Script de inicio rápido para BOBIK en Windows
# Ejecuta: .\scripts\start.ps1

$ErrorActionPreference = "Stop"
$PROJECT_ROOT = Resolve-Path "."
$VENV_DIR = Join-Path $PROJECT_ROOT ".venv"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Iniciando BOBIK - Windows             " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# Activar entorno virtual si existe
if (Test-Path (Join-Path $VENV_DIR "Scripts/Activate.ps1")) {
    Write-Host "Activando entorno virtual..." -ForegroundColor Yellow
    & (Join-Path $VENV_DIR "Scripts/Activate.ps1")
}

# Verificar que el backend está disponible
if (-not (Test-Path (Join-Path $PROJECT_ROOT "src/backend/main.py"))) {
    Write-Host "ERROR: No se encontró src/backend/main.py" -ForegroundColor Red
    exit 1
}

Write-Host "Iniciando servidor backend en http://127.0.0.1:8000..." -ForegroundColor Yellow
Write-Host "Presiona Ctrl+C para detener." -ForegroundColor Yellow
Write-Host ""

# Ejecutar uvicorn
& uvicorn src.backend.main:app --reload --host 127.0.0.1 --port 8000
