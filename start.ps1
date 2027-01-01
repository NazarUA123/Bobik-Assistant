param([switch]$NoBrowser, [switch]$CheckOnly, [switch]$SmokeTest, [switch]$NoUsb, [string]$MobileSerial, [string]$WifiAddress, [switch]$DisableWifi)
& (Join-Path $PSScriptRoot 'server2/start.ps1') @PSBoundParameters

