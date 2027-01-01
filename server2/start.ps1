param([switch]$NoBrowser, [switch]$CheckOnly, [switch]$SmokeTest, [switch]$BrowserTest, [switch]$NoUsb, [string]$MobileSerial, [string]$WifiAddress, [switch]$DisableWifi)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$root = $PSScriptRoot
$pythonPath = Join-Path $root '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Falta el entorno de BOBIK 2. Ejecuta primero install.ps1.' }
& $pythonPath -c "import sys,fastapi,uvicorn,httpx; assert sys.version_info >= (3,11)"
if ($LASTEXITCODE) { throw 'Python o dependencias no válidos. Ejecuta install.ps1.' }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'No se encuentra Node.js.' }
& node --version
& npm.cmd --version
if (-not (Test-Path (Join-Path $root 'frontend/dist/index.html'))) { throw 'Falta la interfaz compilada. Ejecuta install.ps1.' }
if (-not (Test-Path (Join-Path $root 'frontend/node_modules/vite/bin/vite.js'))) { throw 'Faltan dependencias frontend. Ejecuta install.ps1.' }
Push-Location $root
try {
    & $pythonPath -c "from backend.main import app; print('Base de datos y configuración válidas'); print('Whisper:',app.state.audio.status()['stt']['available'],'Piper:',app.state.audio.status()['tts']['available'])"
    if ($LASTEXITCODE) { throw 'No se pudo abrir la base de datos o validar la configuración.' }
} finally { Pop-Location }
foreach ($port in @(3000,8000)) {
    $probe = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback,$port)
    try { $probe.Start() } catch { throw "El puerto $port está ocupado. No se cerrará el proceso que lo usa." } finally { $probe.Stop() }
}
if ($WifiAddress -and $DisableWifi) { throw 'Usa WifiAddress o DisableWifi, no ambos.' }
. (Join-Path $root 'scripts/mobile-startup.ps1')
$wifiListen = $null
$wifiConfig = Join-Path $root 'data/mobile-startup.local.json'
if (-not $DisableWifi) {
    try {
        if ($WifiAddress) { $wifiListen = $WifiAddress }
        elseif (Test-Path -LiteralPath $wifiConfig) {
            $saved = Get-Content -LiteralPath $wifiConfig -Raw | ConvertFrom-Json
            if ($saved.enabled -eq $true) { $wifiListen = [string]$saved.address }
        }
        if ($wifiListen) { Test-BobikWifiConfiguration -Root $root -Address $wifiListen }
    } catch {
        if ($WifiAddress) { throw }
        Write-Warning "WiFi automático no disponible: $($_.Exception.Message) USB y acceso local continúan."
        $wifiListen = $null
    }
}
if ($CheckOnly) { Write-Host 'Comprobación completa; puertos 3000 y 8000 disponibles. No se ha cambiado la configuración móvil.'; return }
if ($DisableWifi) { Set-BobikWifiStartup -Root $root -Disable }
elseif ($WifiAddress) { Set-BobikWifiStartup -Root $root -Address $WifiAddress }
$usbMonitor = $null
if (-not $NoUsb) {
    . (Join-Path (Split-Path -Parent $root) 'scripts/mobile-usb.ps1')
    $usbMonitor = New-BobikUsbMonitor -Serial $MobileSerial
}
$backendProcess = $null
$frontendProcess = $null
$mobileProcess = $null
$logDir = Join-Path $root 'data/logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
try {
    $backendProcess = Start-Process -FilePath $pythonPath -ArgumentList '-m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log' -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir 'backend.out.log') -RedirectStandardError (Join-Path $logDir 'backend.err.log')
    $vite = Join-Path $root 'frontend/node_modules/vite/bin/vite.js'
    $frontendProcess = Start-Process -FilePath (Get-Command node).Source -ArgumentList @(('"' + $vite + '"'), 'preview','--host','127.0.0.1','--port','3000','--strictPort','--configLoader','runner') -WorkingDirectory (Join-Path $root 'frontend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir 'frontend.out.log') -RedirectStandardError (Join-Path $logDir 'frontend.err.log')
    $ready = $false
    $lastFailure = 'Sin respuesta'
    for ($attempt=0; $attempt -lt 40; $attempt++) {
        if ($backendProcess.HasExited -or $frontendProcess.HasExited) { throw "Un servicio se cerró. Consulta $logDir" }
        try {
            $health = Invoke-RestMethod 'http://127.0.0.1:8000/api/health' -TimeoutSec 2
            $page = Invoke-WebRequest 'http://127.0.0.1:3000' -UseBasicParsing -TimeoutSec 5
            if ($health.version -eq '2.0.0' -and $page.StatusCode -eq 200) { $ready=$true; break }
        } catch { $lastFailure = $_.Exception.Message; if ($attempt -eq 3) { Write-Host "Esperando servicios: $lastFailure" } }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) { throw "BOBIK no respondió a tiempo: $lastFailure. Consulta $logDir" }
    Write-Host 'BOBIK: http://localhost:3000 · Backend: http://127.0.0.1:8000'
    Write-Host 'No se instalan dependencias ni se descargan modelos al iniciar. Ctrl+C para cerrar ambos servicios.'
    if ($usbMonitor) { Update-BobikUsb $usbMonitor }
    if ($wifiListen) {
        # Preserve existing listeners and processes not created by this launcher.
        $wifiProbe = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Parse($wifiListen),9443)
        try {
            $wifiProbe.Start()
            $wifiProbe.Stop()
            $mobileScript = Join-Path $root 'scripts/run_mobile.py'
            $mobileProcess = Start-Process -FilePath $pythonPath -ArgumentList @(('"' + $mobileScript + '"'),'--address',$wifiListen) -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir 'mobile.out.log') -RedirectStandardError (Join-Path $logDir 'mobile.err.log')
            Write-Host "WiFi HTTPS solicitado: https://${wifiListen}:9443. Consulta data/logs/mobile.*.log."
        } catch { Write-Warning "No se inició WiFi: $($_.Exception.Message) USB y acceso local continúan." }
        finally { $wifiProbe.Stop() }
    }
    if ($BrowserTest) {
        Push-Location (Join-Path $root 'frontend')
        try { & node 'tests/browser.smoke.mjs'; if ($LASTEXITCODE) { throw 'Fallo de prueba Chrome.' } } finally { Pop-Location }
    }
    if ($SmokeTest) { Write-Host 'Prueba de arranque aprobada. Cerrando los procesos creados por esta prueba.'; return }
    if (-not $NoBrowser) { Start-Process 'http://localhost:3000' }
    $mobileExitReported = $false
    while (-not $backendProcess.HasExited -and -not $frontendProcess.HasExited) {
        if ($usbMonitor) { Update-BobikUsb $usbMonitor }
        if ($mobileProcess -and $mobileProcess.HasExited -and -not $mobileExitReported) {
            Write-Warning 'El listener WiFi se cerró. Revisa data/logs/mobile.err.log; USB y acceso local continúan.'
            $mobileExitReported = $true
        }
        Start-Sleep -Seconds 1
    }
    throw 'Se cerró uno de los servicios; revisa data/logs.'
} finally {
    foreach ($owned in @($backendProcess,$frontendProcess,$mobileProcess)) {
        if ($owned -and -not $owned.HasExited) {
            # Virtualenv Python may launch a child interpreter on Windows.
            # Close only the process tree this launcher created, including that child.
            & taskkill.exe /PID $owned.Id /T /F 2>$null | Out-Null
        }
    }
}
