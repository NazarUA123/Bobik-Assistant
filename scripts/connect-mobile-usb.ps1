param([string]$Serial, [switch]$Watch)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'mobile-usb.ps1')
$monitor = New-BobikUsbMonitor -Serial $Serial
do {
    Update-BobikUsb $monitor
    if ($Watch) { Start-Sleep -Seconds 1 }
} while ($Watch)
if ($monitor.Status -notlike 'USB preparado*') { throw $monitor.Status }
Write-Host 'En BOBIK Android desmarca Servidor antiguo y WiFi, guarda y abre Conversar con Server 2.'
Write-Host 'El PC sigue escuchando solo en localhost:8000. Usa -Watch para reconectar hasta Ctrl+C.'
