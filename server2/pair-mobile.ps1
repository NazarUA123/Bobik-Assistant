param([Parameter(Mandatory=$true)][string]$ListenAddress, [string]$DeviceName='Mi Android')
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$pythonPath=Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
& $pythonPath (Join-Path $PSScriptRoot 'scripts/mobile_access.py') --address $ListenAddress --name $DeviceName --gui
if ($LASTEXITCODE) { throw 'No se pudo preparar el emparejamiento del móvil.' }
