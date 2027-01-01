param([switch]$Audio, [switch]$Full, [string]$Python, [switch]$Check, [switch]$Help)
$ErrorActionPreference = 'Stop'
if ($Help) {
    Write-Host 'BOBIK Server 2 - Windows (Python 3.11-3.13; Node 20.19+ o >=22.12; npm)'
    Write-Host '.\install.bat [-Audio | -Full] [-Python "C:\ruta\python.exe"] [-Check]'
    Write-Host '-Full incluye audio, wake word y pasarela movil; los modelos se preparan aparte.'
    Write-Host '-Check solo comprueba requisitos: no crea entornos, instala ni abre datos.'
    return
}
if ($env:OS -ne 'Windows_NT') { throw 'En Linux/macOS usa bash install.sh desde la raiz del proyecto.' }
if ($Full) { $Audio = $true }
function Check-Exit([string]$Message) { if ($LASTEXITCODE -ne 0) { throw $Message } }
function Test-Python([string]$Executable) {
    try {
        & $Executable -B -c 'import sys,venv;sys.exit(0 if (3,11)<=sys.version_info[:2]<(3,14) else 1)' 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
}
foreach ($relative in @('requirements-lock.txt', 'frontend/package.json', 'frontend/package-lock.json')) {
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $relative) -PathType Leaf)) { throw "Falta server2/$relative. Descarga el proyecto completo." }
}
if ($Audio -and -not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'requirements-audio-lock.txt') -PathType Leaf)) { throw 'Falta requirements-audio-lock.txt.' }
if ($Full) {
    foreach ($relative in @('requirements-wakeword.txt', 'requirements-mobile.txt')) {
        if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $relative) -PathType Leaf)) { throw "Falta server2/$relative." }
    }
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Instala Node.js 20.19+ o >=22.12 y vuelve a ejecutar install.bat.' }
& node -e "const [a,b]=process.versions.node.split('.').map(Number);process.exit((a===20&&b>=19)||(a>=22&&(a>22||b>=12))?0:1)"
Check-Exit 'Actualiza Node.js: se admite 20.19+ de la rama 20 o >=22.12.'
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'No se encuentra npm.cmd. Reinstala Node.js con npm.' }
& npm.cmd --version
Check-Exit 'npm no funciona. Reinstala Node.js con npm.'
$venvRoot = Join-Path $PSScriptRoot '.venv'
$venv = Join-Path $venvRoot 'Scripts/python.exe'
$chosen = $null
if ($Python) {
    if (-not (Test-Python $Python)) { throw 'El Python indicado no funciona o no es 3.11-3.13. Revisa -Python.' }
    $chosen = (Get-Command $Python -ErrorAction Stop).Source
}
if (Test-Path -LiteralPath $venvRoot) {
    if (-not (Test-Path -LiteralPath $venv -PathType Leaf) -or -not (Test-Python $venv)) { throw 'server2/.venv no es un entorno Windows Python 3.11-3.13 valido. Conserva sus datos y prepara un entorno compatible manualmente.' }
    if ($Python) { Write-Host 'Se reutilizara server2/.venv; -Python solo se usa al crear un entorno nuevo.' }
    & $venv -B -m pip --version
    Check-Exit 'El entorno existente no contiene pip. Repara el entorno antes de continuar.'
} elseif (-not $chosen) {
    $candidates = @()
    if ($env:APPDATA) { $candidates += Join-Path $env:APPDATA 'uv/python/cpython-3.12.11-windows-x86_64-none/python.exe' }
    $candidates += @('python', 'py')
    foreach ($candidate in $candidates) {
        if (Test-Python $candidate) { $chosen = $candidate; break }
    }
    if (-not $chosen) { throw 'No hay Python 3.11-3.13 ejecutable. Instala Python o usa -Python RUTA_COMPLETA.' }
}
if ($Check) {
    Write-Host 'Requisitos de Server 2 comprobados. No se ha instalado ni modificado nada.'
    Write-Host 'La instalacion real necesita Internet, espacio y permisos de escritura locales.'
    return
}
$env:PYTHONUTF8 = '1'
Push-Location -LiteralPath $PSScriptRoot
try {
    if (-not (Test-Path -LiteralPath $venv)) {
        & $chosen -m venv $venvRoot
        Check-Exit 'No se pudo crear el entorno Python aislado.'
    }
    & $venv -m pip install --disable-pip-version-check --no-cache-dir -r (Join-Path $PSScriptRoot 'requirements-lock.txt')
    Check-Exit 'Fallo de instalacion Python. Comprueba conexion y permisos.'
    if ($Full) {
        & $venv -m pip install --disable-pip-version-check --no-cache-dir -r (Join-Path $PSScriptRoot 'requirements-audio-lock.txt') -r (Join-Path $PSScriptRoot 'requirements-wakeword.txt') -r (Join-Path $PSScriptRoot 'requirements-mobile.txt')
        Check-Exit 'No se pudieron instalar las dependencias completas de audio, wake word y movil.'
    } elseif ($Audio) {
        & $venv -m pip install --disable-pip-version-check --no-cache-dir -r (Join-Path $PSScriptRoot 'requirements-audio-lock.txt')
        Check-Exit 'No se pudieron instalar las dependencias de audio.'
    }
    Push-Location -LiteralPath (Join-Path $PSScriptRoot 'frontend')
    try {
        & npm.cmd ci --no-audit --no-fund --cache (Join-Path $PSScriptRoot 'data/npm-cache')
        Check-Exit 'No se pudo instalar el frontend.'
        & npm.cmd run build
        Check-Exit 'No se pudo compilar el frontend.'
    } finally { Pop-Location }
    & $venv -c "from backend.main import app; print('SQLite y configuracion preparados')"
    Check-Exit 'No se pudo inicializar la base de datos.'
} finally { Pop-Location }
Write-Host 'Instalacion completa. Inicia desde la raiz con .\start.ps1'
Write-Host 'Modelos opcionales, desde server2: .\.venv\Scripts\python.exe scripts\download_models.py --whisper --piper'
Write-Host 'No se ha descargado ningun modelo ni activado el microfono.'
if ($Full) { Write-Host 'La activacion BOBIK requiere ademas el modelo personalizado y los dos modelos de caracteristicas. Configura el movil explicitamente; instalar dependencias no empareja dispositivos.' }
