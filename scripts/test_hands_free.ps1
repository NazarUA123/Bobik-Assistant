$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$jdk = if ($env:JAVA_HOME) { $env:JAVA_HOME } else { 'C:\Program Files\Java\jdk-17\jdk-17.0.21.1+2' }
$output = Join-Path $repo 'android/build/hands-free-tests'
New-Item -ItemType Directory -Force -Path $output | Out-Null
$sources = Join-Path $repo 'android/app/src/main/java/com/example/catface'
& (Join-Path $jdk 'bin/javac.exe') -encoding UTF-8 -d $output (Join-Path $sources 'HandsFreePcm.java') (Join-Path $sources 'PcmSpeechEndpoint.java') (Join-Path $PSScriptRoot 'HandsFreeAudioTest.java')
if ($LASTEXITCODE) { throw 'No se pudieron compilar las pruebas de audio.' }
& (Join-Path $jdk 'bin/java.exe') -cp $output com.example.catface.HandsFreeAudioTest
if ($LASTEXITCODE) { throw 'Fallaron las pruebas de audio manos libres.' }
& (Join-Path $jdk 'bin/javac.exe') -encoding UTF-8 -d $output (Join-Path $sources 'PlaybackEchoFilter.java') (Join-Path $PSScriptRoot 'PlaybackEchoFilterTest.java')
if ($LASTEXITCODE) { throw 'No se pudieron compilar las pruebas del filtro de eco.' }
& (Join-Path $jdk 'bin/java.exe') -cp $output com.example.catface.PlaybackEchoFilterTest
if ($LASTEXITCODE) { throw 'Fallaron las pruebas del filtro de eco.' }
