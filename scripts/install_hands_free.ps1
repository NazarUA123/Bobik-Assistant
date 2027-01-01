param([string]$Serial='TWZ9KJFYYSUWPFSG', [switch]$VerifyOnly)
$ErrorActionPreference='Stop'
if($Serial -notmatch '^[A-Za-z0-9_.-]+$') { throw 'Serial USB no válido.' }
$repo=Split-Path -Parent $PSScriptRoot
$adb=Join-Path $env:LOCALAPPDATA 'Android/SDK/platform-tools/adb.exe'
$apk=Join-Path $repo 'android/app/build/outputs/apk/debug/app-debug.apk'
$metadata=Join-Path (Split-Path -Parent $apk) 'output-metadata.json'
. (Join-Path $PSScriptRoot 'mobile-usb.ps1')
function Wait-VoiceUsbAction {
    param([scriptblock]$Action)
    $deadline=[datetime]::UtcNow.AddSeconds(25)
    do {
        try { return (& $Action) } catch { $lastFailure=$_.Exception.Message }
        Start-Sleep -Milliseconds 750
    } while([datetime]::UtcNow -lt $deadline)
    throw "USB intermitente: $lastFailure. Los datos se conservan; vuelve a ejecutar con -VerifyOnly."
}
if(!(Test-Path -LiteralPath $adb)) { throw 'No se encuentra ADB en el SDK Android de este usuario.' }
if(!(Test-Path -LiteralPath $apk) -or !(Test-Path -LiteralPath $metadata)) { throw 'Compila primero la APK con assembleDebug.' }
$build=Get-Content -LiteralPath $metadata -Raw | ConvertFrom-Json
if($build.applicationId -ne 'com.example.catface' -or $build.elements[0].versionCode -lt 17) { throw 'La APK no corresponde a la revisión manos libres.' }
$expected=(Get-FileHash -Algorithm SHA256 -LiteralPath $apk).Hash
if(!$VerifyOnly) {
    $null=Wait-VoiceUsbAction {
        if((Invoke-BobikAdb $adb @('-s',$Serial,'get-state')).Trim() -ne 'device') { throw 'Conecta y autoriza el ZTE.' }
    }
    & $adb -s $Serial install -r $apk
    if($LASTEXITCODE) { Write-Warning 'La conexión se interrumpió al instalar. Se comprobará el paquete sin repetir ni borrar datos.' }
}
$installed=Wait-VoiceUsbAction {
    $packagePath=Invoke-BobikAdb $adb @('-s',$Serial,'shell','pm','path','com.example.catface')
    $location=($packagePath -split '\r?\n' | ForEach-Object { $_.Trim() } | Where-Object { $_ -match '^package:.*base\.apk$' } | Select-Object -First 1) -replace '^package:',''
    if(!$location) { throw 'No se ha confirmado el APK instalado.' }
    return $location
}
$verification=Join-Path $repo 'android/build/installed-hands-free'
New-Item -ItemType Directory -Force -Path $verification | Out-Null
$copy=Join-Path $verification 'base.apk'
$null=Wait-VoiceUsbAction {
    $null=Invoke-BobikAdb $adb @('-s',$Serial,'pull',$installed,('"'+$copy+'"'))
    if((Get-FileHash -Algorithm SHA256 -LiteralPath $copy).Hash -ne $expected) { throw 'La huella instalada no coincide con la APK local.' }
}
Write-Host "Instalación verificada: $($build.elements[0].versionName) · SHA256 $expected"
$null=Wait-VoiceUsbAction {
    $null=Invoke-BobikAdb $adb @('-s',$Serial,'reverse','tcp:8000','tcp:8000')
    $null=Invoke-BobikAdb $adb @('-s',$Serial,'shell','am','start','-n','com.example.catface/.MainActivity')
}
Write-Host 'Pulsa Vol + para escuchar y Vol - para cancelar. Para activación por voz: Atrás > Activar manos libres; di BOBIK y espera a Escuchando.'
