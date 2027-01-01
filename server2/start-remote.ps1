param([string]$ListenAddress, [switch]$SaveForStartup, [switch]$ConfigureOnly, [switch]$DisableStartup)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$root=$PSScriptRoot
. (Join-Path $root 'scripts/mobile-startup.ps1')
if ($DisableStartup) {
    if ($SaveForStartup -or $ListenAddress) { throw 'Usa DisableStartup sin dirección ni SaveForStartup.' }
    Set-BobikWifiStartup -Root $root -Disable
    Write-Host 'Inicio WiFi automático desactivado. Los servicios que ya estén en ejecución no se modifican.'
    return
}
if (-not $ListenAddress) { throw 'Indica -ListenAddress con la IPv4 privada del PC.' }
if ($ConfigureOnly -and -not $SaveForStartup) { throw 'ConfigureOnly requiere SaveForStartup.' }
if ($SaveForStartup) {
    Set-BobikWifiStartup -Root $root -Address $ListenAddress
    Write-Host 'Inicio WiFi automático guardado para los siguientes arranques de Server 2.'
    if ($ConfigureOnly) { return }
}
$pythonPath=Join-Path $root '.venv/Scripts/python.exe'
Push-Location $root
try {
    & $pythonPath scripts/run_mobile.py --address $ListenAddress
    if ($LASTEXITCODE) { throw 'No se pudo iniciar el acceso móvil seguro.' }
} finally { Pop-Location }
