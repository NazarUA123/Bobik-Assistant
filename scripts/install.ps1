# scripts/install.ps1
# Instalador de BOBIK para Windows 10/11
# Ejecuta este script con PowerShell. No requiere privilegios de administrador
# a menos que quieras instalar Python o Node.js.

$ErrorActionPreference = "Stop"
$SCRIPT_DIR = Split-Path -Parent $PSScriptRoot
$PROJECT_ROOT = Resolve-Path (Join-Path $SCRIPT_DIR 'legacy')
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
    if ($LASTEXITCODE) { throw 'No se pudo crear el entorno virtual.' }
    Write-Host "  Entorno virtual creado en $venvDir" -ForegroundColor Green
} else {
    Write-Host "  El entorno virtual ya existe." -ForegroundColor Green
}

$python = Join-Path $venvDir 'Scripts/python.exe'
if (-not (Test-Path $python)) { throw 'El entorno virtual no contiene Python.' }

# 4. Instalar dependencias del backend
Write-Host "[4/6] Instalando dependencias del backend..." -ForegroundColor Yellow
& $python -m pip install --upgrade pip
if ($LASTEXITCODE) { throw 'Fallo al actualizar pip.' }
& $python -m pip install -r (Join-Path $BACKEND_DIR "requirements.txt")
if ($LASTEXITCODE) { throw 'Fallo al instalar las dependencias del backend.' }
Write-Host "  Dependencias del backend instaladas." -ForegroundColor Green

# 5. Instalar dependencias del frontend (si Node.js está disponible)
if ($nodeAvailable) {
    Write-Host "[5/6] Instalando dependencias del frontend..." -ForegroundColor Yellow
    Push-Location $FRONTEND_DIR
    try {
        & npm.cmd ci
        if ($LASTEXITCODE) { throw 'Fallo de npm ci.' }
        & npm.cmd run build
        if ($LASTEXITCODE) { throw 'Fallo al construir la interfaz.' }
    } finally { Pop-Location }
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
Write-Host '  Backend: .\scripts\start.ps1 (127.0.0.1:8001)'
if ($nodeAvailable) {
    Write-Host '  En otra consola desde la raíz: npm.cmd --prefix legacy/src/frontend run dev'
    Write-Host '  Panel web: http://127.0.0.1:3000' -ForegroundColor Green
}
Write-Host ""
