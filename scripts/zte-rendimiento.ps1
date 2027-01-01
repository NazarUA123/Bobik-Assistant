#requires -Version 5.1
# Una ventana de CPU del proceso principal, entre dos consultas de PSS y actividad.
# Requiere ADB local ya activo y el ZTE autorizado. No inicia ni reinicia ADB.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$serial = 'TWZ9KJFYYSUWPFSG'
$paquete = 'com.example.catface'
$nombre = [regex]::Escape($paquete)

function Leer-Zte([string]$consulta) {
    # Protocolo local de ADB: seleccionar solo este transporte y leer shell v1 (5.1).
    # A diferencia de adb.exe, no arranca un servidor si falta o cambia de version.
    $cliente = [Net.Sockets.TcpClient]::new()
    try {
        $conexion = $cliente.ConnectAsync('127.0.0.1', 5037)
        if (-not $conexion.Wait(2000)) { throw 'ADB local no responde.' }
        $canal = $cliente.GetStream()
        $canal.ReadTimeout = $canal.WriteTimeout = 6000
        $lector = [IO.BinaryReader]::new($canal)
        foreach ($orden in "host:transport:$serial", "shell:$consulta") {
            $bytes = [Text.Encoding]::ASCII.GetBytes(('{0:X4}' -f $orden.Length) + $orden)
            $canal.Write($bytes, 0, $bytes.Length)
            if ([Text.Encoding]::ASCII.GetString($lector.ReadBytes(4)) -ne 'OKAY') {
                throw 'ADB no acepta la consulta. Comprueba la conexion y autorizacion del ZTE.'
            }
        }
        $texto = [IO.StreamReader]::new($canal)
        return $texto.ReadToEnd()
    } finally { $cliente.Dispose() }
}

function Leer-Estado {
    $lista = Leer-Zte "ps $paquete"
    $identificador = $null
    if ($lista -match "(?m)^\S+\s+(\d+)\s+[^\r\n]*\s$nombre\s*$") { $identificador = $Matches[1] }
    $pss = $null
    $memoria = Leer-Zte "dumpsys meminfo $paquete"
    if ($memoria -match "(?s)MEMINFO in pid (\d+) \[$nombre\](.*?)(?=MEMINFO in pid|\z)") {
        $bloque = $Matches[2]
        if (-not $identificador) { $identificador = $Matches[1] }
        if ($identificador -eq $Matches[1] -and $bloque -match '(?m)^\s*TOTAL\s+(\d+)\s') {
            $pss = [long]$Matches[1]
        }
    }
    $actividad = 'N/D (sin dato de actividad reanudada)'
    $estado = Leer-Zte "dumpsys activity activities $paquete | grep ResumedActivity"
    if ($estado -match "\s$nombre/([\w.]+)") { $actividad = "Reanudada: $($Matches[1])" }
    elseif ($estado -match 'ResumedActivity:\s+ActivityRecord\{') { $actividad = 'Otra actividad reanudada' }
    [pscustomobject]@{ Proceso = $identificador; Pss = $pss; Actividad = $actividad }
}

function Leer-Cpu([int]$proceso) {
    # Este ZTE apaga nucleos: el acumulado de /proc/stat puede retroceder.
    # uptime se expresa en segundos y stat en ticks de USER_HZ (100 en Android ARM).
    $datos = Leer-Zte "cat /proc/uptime /proc/$proceso/stat"
    if ($datos -notmatch '^(\d+)\.(\d{2})\s') {
        Write-Warning 'No se pudo medir el tiempo del dispositivo.'
        return
    }
    [long]$total = [long]$Matches[1] * 100 + [long]$Matches[2]
    # comm puede contener espacios y parentesis. Tras el cierre, estado = campo 3.
    if ($datos -notmatch "(?m)^$proceso \(.*\) ([^\r\n]+)") {
        Write-Warning "Sin registro legible en /proc/$proceso/stat."
        return
    }
    $stat = $Matches[1].Trim() -split '\s+'
    if ($stat.Count -lt 20 -or $stat[11] -notmatch '^\d+$' -or
        $stat[12] -notmatch '^\d+$' -or $stat[19] -notmatch '^\d+$') {
        Write-Warning "Faltan campos validos en /proc/$proceso/stat."
        return
    }
    [pscustomobject]@{ Total = $total; Uso = [long]$stat[11] + [long]$stat[12]; Inicio = $stat[19] }
}

function Mostrar-Estado($etiqueta, $estado) {
    $idTexto = if ($estado.Proceso) { $estado.Proceso } else { 'N/D (no detectado)' }
    $pssTexto = if ($null -ne $estado.Pss) { "$($estado.Pss) KiB" } else { 'N/D (sin TOTAL de meminfo)' }
    "${etiqueta}: PID $idTexto | PSS $pssTexto | $($estado.Actividad)"
}

try {
    "ZTE $serial | $paquete | proceso principal"
    $antes = Leer-Estado
    Mostrar-Estado 'Antes' $antes
    $a = if ($antes.Proceso) { Leer-Cpu $antes.Proceso }
    $reloj = [Diagnostics.Stopwatch]::StartNew()
    Start-Sleep -Seconds 3
    $b = if ($a) { Leer-Cpu $antes.Proceso }
    $reloj.Stop()
    $despues = Leer-Estado
    Mostrar-Estado 'Despues' $despues
    if (-not $antes.Proceso -or $antes.Proceso -ne $despues.Proceso -or
        ($a -and $b -and $a.Inicio -ne $b.Inicio)) {
        'CPU y cambio de PSS: N/D (proceso ausente o distinto).'
        return
    }
    if ($null -ne $antes.Pss -and $null -ne $despues.Pss) {
        'Cambio de PSS: {0:+0;-0;0} KiB' -f ($despues.Pss - $antes.Pss)
    }
    if (-not $a -or -not $b -or $b.Total -le $a.Total -or $b.Uso -lt $a.Uso) {
        'CPU: N/D (uptime o stat del proceso inaccesible, incompleto o inconsistente).'
    } else {
        $porcentaje = 100.0 * ($b.Uso - $a.Uso) / ($b.Total - $a.Total)
        'CPU media: {0:F2}% de un nucleo en ~{1:F2} s (100 ticks/s)' -f $porcentaje, $reloj.Elapsed.TotalSeconds
    }
} catch {
    Write-Warning "Medicion incompleta. Se requiere ADB local activo y ZTE autorizado. $($_.Exception.Message)"
}
