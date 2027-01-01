# Shared by the one-shot USB command and the Server 2 launcher. Dot-source only.
function Invoke-BobikAdb {
    param([string]$Path, [string[]]$Arguments)
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = $Path
    # Arguments originate from fixed commands or an ADB serial validated below.
    $info.Arguments = $Arguments -join ' '
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $client = New-Object System.Diagnostics.Process
    $client.StartInfo = $info
    try {
        $null = $client.Start()
        $output = $client.StandardOutput.ReadToEndAsync()
        $errors = $client.StandardError.ReadToEndAsync()
        if (-not $client.WaitForExit(4000)) {
            $client.Kill() # Only this short-lived client; never kill the ADB server.
            throw 'ADB no respondió en cuatro segundos.'
        }
        if ($client.ExitCode -ne 0) { throw 'ADB no pudo completar la conexión USB.' }
        return $output.GetAwaiter().GetResult()
    } finally { $client.Dispose() }
}

function New-BobikUsbMonitor {
    param([string]$Serial)
    if ($Serial -and $Serial -notmatch '^[A-Za-z0-9_.-]+$') { throw 'Serial USB no válido.' }
    $adb = Join-Path $env:LOCALAPPDATA 'Android/Sdk/platform-tools/adb.exe'
    if (-not (Test-Path -LiteralPath $adb)) {
        $command = Get-Command adb.exe -ErrorAction SilentlyContinue
        if ($command) { $adb = $command.Source } else { $adb = $null }
    }
    return @{ Adb=$adb; Serial=$Serial; Status=''; NextCheck=[datetime]::MinValue }
}

function Update-BobikUsb {
    param([hashtable]$Monitor)
    if ([datetime]::UtcNow -lt $Monitor.NextCheck) { return }
    $Monitor.NextCheck = [datetime]::UtcNow.AddSeconds(5)
    try {
        if (-not $Monitor.Adb) { throw 'USB automático desactivado: no se encuentra ADB del SDK Android.' }
        if (-not $Monitor.Serial) {
            # -d selects a physical USB transport and rejects multiple USB devices.
            $serial = (Invoke-BobikAdb $Monitor.Adb @('-d','get-serialno')).Trim()
            if ($serial -notmatch '^[A-Za-z0-9_.-]+$' -or $serial -eq 'unknown') {
                throw 'Esperando un único móvil USB autorizado.'
            }
            $Monitor.Serial = $serial # Pin this phone for the lifetime of the launcher.
        }
        $serial = $Monitor.Serial
        # Some Windows/older Android transports report get-devpath as "unknown".
        # Compare with the USB-only selector instead; never fall back to a network device.
        $usbSerial = (Invoke-BobikAdb $Monitor.Adb @('-d','get-serialno')).Trim()
        if ($usbSerial -ne $serial) { throw 'Esperando un único móvil USB seleccionado.' }
        $state = (Invoke-BobikAdb $Monitor.Adb @('-s',$serial,'get-state')).Trim()
        if ($state -ne 'device') { throw 'Móvil USB desconectado o pendiente de autorización.' }
        $mappings = Invoke-BobikAdb $Monitor.Adb @('-s',$serial,'reverse','--list')
        $portMapping = @($mappings -split '\r?\n' | Where-Object { $_ -match '^\S+\s+tcp:8000\s+' })
        if ($portMapping.Count -gt 0) {
            if (@($portMapping | Where-Object { $_ -notmatch '\s+tcp:8000\s+tcp:8000\s*$' }).Count -gt 0) {
                throw 'USB: tcp:8000 ya pertenece a otra redirección; se conserva.'
            }
        } else {
            $null = Invoke-BobikAdb $Monitor.Adb @('-s',$serial,'reverse','--no-rebind','tcp:8000','tcp:8000')
        }
        $status = 'USB preparado; BOBIK Android puede usar http://127.0.0.1:8000. Reconexión automática activa.'
    } catch { $status = $_.Exception.Message }
    if ($Monitor.Status -ne $status) { Write-Host $status; $Monitor.Status = $status }
}
