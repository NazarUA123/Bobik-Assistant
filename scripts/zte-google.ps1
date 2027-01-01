# Sin parametros solo consulta el estado del ZTE. -Restaurar vuelve a exponer los paquetes.
[CmdletBinding()]
param([switch]$Restaurar)
$ErrorActionPreference = 'Stop'
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
$serial = 'TWZ9KJFYYSUWPFSG'
$paquetes = @(
    'com.google.android.webview', 'com.google.android.gsf', 'com.google.android.gsf.login',
    'com.google.android.gms', 'com.android.vending', 'com.google.android.configupdater',
    'com.google.android.setupwizard', 'com.google.android.partnersetup',
    'com.google.android.onetimeinitializer', 'com.google.android.androidforwork',
    'com.google.android.backuptransport', 'com.google.android.syncadapters.contacts',
    'com.google.android.syncadapters.calendar', 'com.google.android.tts',
    'com.google.android.talk', 'com.android.chrome'
)
if ((& $adb -s $serial get-state) -ne 'device') { throw 'ZTE desconectado o sin autorizar.' }
if ((& $adb -s $serial shell getprop ro.product.model | Out-String).Trim() -notmatch 'ZTE[ _]Blade[ _]A452') {
    throw 'El modelo no coincide con el ZTE Blade A452.'
}
if ($Restaurar) {
    foreach ($nombre in $paquetes) {
        $resultado = & $adb -s $serial shell pm unhide --user 0 $nombre
        if ($resultado -notmatch 'new hidden state: false') { throw "No se pudo restaurar $nombre" }
    }
}
$lista = & $adb -s $serial shell pm list packages --user 0 | ForEach-Object { $_.Trim() -replace '^package:', '' }
if ($lista -notcontains 'com.example.catface') { throw 'No se pudo comprobar BOBIK.' }
$estado = (& $adb -s $serial shell dumpsys package packages | Out-String)
foreach ($nombre in $paquetes) {
    $patron = '(?s)Package \[' + [regex]::Escape($nombre) + '\].*?User 0: +([^\r\n]+)'
    if ($lista -contains $nombre) { $valor = 'Disponible' }
    elseif ($estado -match $patron -and $Matches[1].Contains('hidden=true')) { $valor = 'Oculto' }
    else { $valor = 'Revisar' }
    [PSCustomObject]@{ Paquete = $nombre; Estado = $valor }
}
