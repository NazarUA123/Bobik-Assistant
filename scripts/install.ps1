# scripts/install.ps1
# Instalador de BOBIK para Windows 10/11
# Ejecuta este script con PowerShell. No requiere privilegios de administrador
# a menos que quieras instalar Python o Node.js.

$ErrorActionPreference = "Stop"
$SCRIPT_DIR = Split-Path -Parent $PSScriptRoot
$PROJECT_ROOT = Resolve-Path $SCRIPT_DIR
$BACKEND_DIR = Join-Path $PROJECT_ROOT "src/backend"
$FRONTEND_DIR = Join-Path $PROJECT_ROOT "src/frontend"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Instalador de BOBIK - Windows 10/11   " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. Verificar Python
Write-Host "[1/6] Verificando Python..." -ForegroundColor Yellow
$pythonExe = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonExe) {
    Write-Host "ERROR: Python no está instalado. Por favor instálalo desde https://python.org" -ForegroundColor Red
    exit 1
}
Write-Host "  Python encontrado: $($pythonExe.Source)" -ForegroundColor Green
$pyVersion = & python --version 2>&1
Write-Host "  Versión: $pyVersion" -ForegroundColor Green

# 2. Verificar Node.js (para el frontend)
Write-Host "[2/6] Verificando Node.js..." -ForegroundColor Yellow
$nodeExe = Get-Command node -ErrorAction SilentlyContinue
if (-not $nodeExe) {
    Write-Host "ADVERTENCIA: Node.js no está instalado. El frontend no se podrá construir." -ForegroundColor Yellow
    Write-Host "  Instálalo desde https://nodejs.org y vuelve a ejecutar este script." -ForegroundColor Yellow
    $nodeAvailable = $false
} else {
    Write-Host "  Node.js encontrado: $($nodeExe.Source)" -ForegroundColor Green
    $nodeVersion = & node --version 2>&1
    Write-Host "  Versión: $nodeVersion" -ForegroundColor Green
    $nodeAvailable = $true
}

# 3. Crear entorno virtual para el backend
Write-Host "[3/6] Creando entorno virtual de Python..." -ForegroundColor Yellow
$venvDir = Join-Path $PROJECT_ROOT ".venv"
if (-not (Test-Path $venvDir)) {
    & python -m venv $venvDir
    Write-Host "  Entorno virtual creado en $venvDir" -ForegroundColor Green
} else {
    Write-Host "  El entorno virtual ya existe." -ForegroundColor Green
}

$activateScript = Join-Path $venvDir "Scripts/Activate.ps1"
if (Test-Path $activateScript) {
    & $activateScript
    Write-Host "  Entorno virtual activado." -ForegroundColor Green
} else {
    Write-Host "ADVERTENCIA: No se pudo encontrar el script de activación." -ForegroundColor Yellow
}

# 4. Instalar dependencias del backend
Write-Host "[4/6] Instalando dependencias del backend..." -ForegroundColor Yellow
& pip install --upgrade pip
& pip install -r (Join-Path $BACKEND_DIR "requirements.txt")
Write-Host "  Dependencias del backend instaladas." -ForegroundColor Green

# 5. Instalar dependencias del frontend (si Node.js está disponible)
if ($nodeAvailable) {
    Write-Host "[5/6] Instalando dependencias del frontend..." -ForegroundColor Yellow
    Push-Location $FRONTEND_DIR
    & npm install
    & npm run build
    Pop-Location
    Write-Host "  Frontend construido correctamente." -ForegroundColor Green
} else {
    Write-Host "[5/6] Saltando construcción del frontend (Node.js no disponible)." -ForegroundColor Yellow
}

# 6. Resumen
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  ¡Instalación completada!              " -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Para ejecutar BOBIK:" -ForegroundColor Yellow
Write-Host "  1. Activa el entorno virtual:" -ForegroundColor White
Write-Host "     . .venv\Scripts\Activate.ps1" -ForegroundColor White
Write-Host "  2. Ejecuta el backend:" -ForegroundColor White
Write-Host "     uvicorn src.backend.main:app --reload" -ForegroundColor White
Write-Host "  3. (Opcional) Ejecuta el frontend en desarrollo:" -ForegroundColor White
Write-Host "     cd src/frontend && npm run dev" -ForegroundColor White
Write-Host ""
Write-Host "Luego abre tu navegador en http://127.0.0.1:5173" -ForegroundColor Green
Write-Host ""
