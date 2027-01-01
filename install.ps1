param([switch]$Audio, [switch]$Full, [string]$Python, [switch]$Check, [switch]$Help)
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'server2/install.ps1') @PSBoundParameters
