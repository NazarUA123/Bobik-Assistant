# Prueba JVM sin red. Requiere Java y los JAR de Kotlin 1.9.22 ya en cache.
$ErrorActionPreference = 'Stop'
$homeCache = if ($env:GRADLE_USER_HOME) { $env:GRADLE_USER_HOME } else { "$HOME\.gradle" }
$cache = Join-Path $homeCache 'caches\modules-2\files-2.1'
function CachedJar($artifact, $version, $group = 'org.jetbrains.kotlin') {
    $file = Get-Item "$cache\$group\$artifact\$version\*\$artifact-$version.jar" |
        Select-Object -First 1
    if (!$file) { throw "Falta en cache: $artifact-$version.jar" }
    $file.FullName
}

$version = '1.9.22'
$stdlib = CachedJar 'kotlin-stdlib' $version
$compiler = @(
    $stdlib
    CachedJar 'kotlin-compiler-embeddable' $version
    CachedJar 'kotlin-script-runtime' $version
    CachedJar 'kotlin-reflect' '1.6.10'
    CachedJar 'trove4j' '1.0.20200330' 'org.jetbrains.intellij.deps'
    CachedJar 'annotations' '13.0' 'org.jetbrains'
) -join ';'

$src = Join-Path $PSScriptRoot '..\android\app\src\main\java\com\example\catface'
$jar = Join-Path $PSScriptRoot "CarLinkTest-$([guid]::NewGuid()).jar"
try {
    & java -cp $compiler org.jetbrains.kotlin.cli.jvm.K2JVMCompiler `
        -no-stdlib -no-reflect -classpath $stdlib -d $jar `
        "$src\CarLink.kt" "$src\Gamepad.kt" "$PSScriptRoot\CarLinkTest.kt" `
        "$PSScriptRoot\CarLinkTestUtil.kt" "$PSScriptRoot\CarLinkTestView.kt"
    if ($LASTEXITCODE) { throw 'Fallo al compilar CarLinkTest' }
    & java -cp "$jar;$stdlib" com.example.catface.CarLinkTestKt
    if ($LASTEXITCODE) { throw 'Fallo en CarLinkTest' }
} finally {
    if (Test-Path -LiteralPath $jar) { Remove-Item -LiteralPath $jar }
}
