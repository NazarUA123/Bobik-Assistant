# scripts/start.ps1
# Script de inicio rápido para BOBIK en Windows
# Ejecuta: .\scripts\start.ps1

$ErrorActionPreference = "Stop"
$PROJECT_ROOT = Join-Path (Split-Path -Parent $PSScriptRoot) 'legacy'
$VENV_DIR = Join-Path $PROJECT_ROOT ".venv"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Iniciando BOBIK - Windows             " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

$python = Join-Path $VENV_DIR 'Scripts/python.exe'
if (-not (Test-Path $python)) { throw 'Falta legacy/.venv. Ejecuta scripts/install.ps1 para preparar el proyecto histórico.' }

# Verificar que el backend está disponible
if (-not (Test-Path (Join-Path $PROJECT_ROOT "src/backend/main.py"))) {
    Write-Host "ERROR: No se encontró src/backend/main.py" -ForegroundColor Red
    exit 1
}

Write-Host "Iniciando servidor backend en http://127.0.0.1:8001..." -ForegroundColor Yellow
Write-Host "Presiona Ctrl+C para detener." -ForegroundColor Yellow
Write-Host ""

# Ejecutar uvicorn
Push-Location $PROJECT_ROOT
try {
    & $python -m uvicorn src.backend.main:app --reload --host 127.0.0.1 --port 8001
    if ($LASTEXITCODE) { throw 'No se pudo iniciar el backend web.' }
} finally { Pop-Location }
