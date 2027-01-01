# Prueba local de los dos sketches con MSVC x64 y Windows SDK. Sin Arduino CLI ni placas.
# powershell -NoProfile -File .\scripts\test_firmware_local.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$esp = Get-Content -Raw -Encoding UTF8 (Join-Path $root 'firmware/esp32_puente/esp32_puente.ino')
$uno = Get-Content -Raw -Encoding UTF8 (Join-Path $root 'firmware/arduino_coche/arduino_coche.ino')

# Solo se sustituyen cabeceras y configuracion. No pasar al compilador rutas de firmware
# ni directivas de inclusion, ni siquiera la comprobacion de la cabecera privada.
$esp = $esp -creplace '(?m)^#include <WiFi(?:Udp)?\.h>\r?$', ''
$esp = $esp -creplace '(?ms)^#if __has_include\("secrets\.h"\).*?^#endif\r?$',
    'const char *HOME_SSID = "sim", *HOME_PASS = "", *AP_PASS = "00000000";'
$uno = $uno -creplace '(?m)^#include <stdio\.h>\r?$', ''
if (($esp + "`n" + $uno) -match '(?m)^\s*#') { throw 'Directiva inesperada en los sketches' }

$source = @'
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <string>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FALLO linea %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static_assert(sizeof(unsigned long) == 4, "Se requiere reloj de 32 bits");
unsigned long reloj = 0;
unsigned long millis() { return reloj; }
int constrain(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }
struct Serie {
    std::string datos;
    void begin(int baud, int = 0, int = 0, int = 0) { CHECK(baud == 9600); }
    void print(const char *s) { datos += s; }
    bool available() { return !datos.empty(); }
    char read() { char c = datos.front(); datos.erase(0, 1); return c; }
};
namespace esp {
Serie Serial, Serial2;
enum { SERIAL_8N1, WIFI_STA, WIFI_AP_STA, WL_CONNECTED };
struct {
    bool casa = false, ap = false;
    void persistent(bool) {}
    void mode(int) {}
    void setHostname(const char*) {}
    void begin(const char*, const char*) {}
    int status() { return casa ? WL_CONNECTED : -1; }
    void softAPdisconnect(bool) { ap = false; }
    bool softAP(const char*, const char*) { return ap = true; }
    int softAPgetStationNum() { return 0; }
    void reconnect() {}
} WiFi;
struct WiFiUDP {
    bool abierto = false;
    std::string dato;
    int begin(int puerto) { CHECK(puerto == 4210); abierto = true; return 1; }
    void stop() { abierto = false; dato.clear(); }
    int parsePacket() { CHECK(abierto); return int(dato.size()); }
    int read(char *p, size_t n) { int len = int(dato.copy(p, n)); dato.clear(); return len; }
};
// ESP_SKETCH
}
namespace uno {
Serie Serial;
using byte = unsigned char;
const int OUTPUT = 1;
bool salida[256];
int pin[256];
void pinMode(byte p, int modo) { CHECK(modo == OUTPUT); salida[p] = true; pin[p] = -1; }
void digitalWrite(byte p, int v) { CHECK(salida[p]); pin[p] = v; }
void analogWrite(byte p, int v) { CHECK(salida[p] && v >= 0 && v <= 255); pin[p] = v; }
long map(long x, long a, long b, long c, long d) { return (x-a)*(d-c)/(b-a)+c; }
// UNO_SKETCH
}

// PWM con signo: comprobar a la vez las dos direcciones y las dos habilitaciones.
void ruedas(int izq, int der) {
    using uno::pin;
    for (int p : {5, 6, 7, 8, 9, 11}) CHECK(uno::salida[p]);
    CHECK(pin[5] == abs(izq) && pin[7] == (izq > 0) && pin[8] == (izq < 0));
    CHECK(pin[6] == abs(der) && pin[11] == (der > 0) && pin[9] == (der < 0));
}
void arduino(const std::string& trama, int izq, int der) {
    uno::Serial.datos = trama;
    uno::loop();
    ruedas(izq, der);
}
std::string puente(unsigned long ms, const char* dato, const char* esperado) {
    reloj = ms;
    esp::udp.dato = dato;
    esp::loop();
    std::string trama = esp::Serial.datos;
    if (trama != esperado || trama != esp::Serial2.datos)
        fprintf(stderr, "Diferencia de salida serie a %lu ms, entrada simulada '%s'\n", ms, dato);
    CHECK(trama == esperado && trama == esp::Serial2.datos);
    esp::Serial.datos.clear();
    esp::Serial2.datos.clear();
    return trama;
}
int main() {
    const char* alto = "<0,0>\n";
    esp::setup();
    CHECK(esp::Serial.datos == alto && esp::Serial2.datos == alto);
    esp::Serial.datos.clear(); esp::Serial2.datos.clear();
    uno::setup();
    ruedas(0, 0);
    puente(1, "255,255", "");
    CHECK(!esp::udp.abierto);
    esp::WiFi.casa = true;
    puente(10, "", alto);
    CHECK(esp::udp.abierto);
    puts("OK arranque en parada, enlace serie y apertura solo con red simulada");

    arduino(puente(20, "255,-255", "<255,-255>\n"), 255, -255);
    arduino(puente(30, "0,0", alto), 0, 0);
    arduino(puente(100, "-255,255", "<-255,255>\n"), -255, 255);
    for (const char* dato : {"-256,0", "256,0", "0,-256", "0,256", "1,2x", "1,", "x"}) {
        puente(reloj + 30, dato, "");
    }
    puente(500, "", "");
    arduino("<x><1,><1,1................>", -255, 255);
    puente(501, "", alto); // No entregar la parada: verificar el reloj propio del Uno.
    arduino("", 0, 0);
    puente(701, "", "");
    puente(702, "", alto);
    puts("OK extremos, neutro, rechazo UDP y paradas independientes a 400/401 ms, repeticion a 201 ms");

    arduino("<256,-256>", 255, -255); // El Uno satura, el puente rechaza.
    arduino("<1,", 255, -255);
    arduino("-1>", 80, -80);
    arduino("<0,0>", 0, 0);
    puts("OK saturacion, trama partida, PWM minimo y parada explicita");

    arduino(puente(800, "255,255", "<255,255>\n"), 255, 255);
    esp::WiFi.casa = false;
    arduino(puente(810, "", alto), 0, 0);
    CHECK(!esp::udp.abierto);
    puente(12809, "", alto); // Parada periodica por silencio.
    CHECK(!esp::WiFi.ap && !esp::udp.abierto);
    puente(12810, "", alto);
    CHECK(esp::WiFi.ap && esp::udp.abierto);
    arduino(puente(12820, "-1,1", "<-1,1>\n"), -80, 80);
    esp::WiFi.casa = true;
    arduino(puente(12830, "", alto), 0, 0);
    CHECK(!esp::WiFi.ap && esp::udp.abierto);
    puts("OK parada al perder red, AP a 12 s y parada al volver a casa");

    const unsigned long t = 0xffffff00UL;
    arduino(puente(t, "1,1", "<1,1>\n"), 80, 80);
    puente(t + 400, "", "");
    arduino("", 80, 80);
    puente(t + 401, "", alto);
    arduino("", 0, 0);
    puts("OK ambas paradas tras desbordamiento de millis()");
}
'@
$source = $source.Replace('// ESP_SKETCH', $esp).Replace('// UNO_SKETCH', $uno)

# Usar directamente compilador, cabeceras y bibliotecas locales, sin inicializar el IDE.
$vc = Get-Item "${env:ProgramFiles}\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*\bin\Hostx64\x64\cl.exe" |
    Sort-Object FullName -Descending | Select-Object -First 1
$sdk = Get-Item "${env:ProgramFiles(x86)}\Windows Kits\10\Include\*\ucrt\stdio.h" |
    Sort-Object FullName -Descending | Select-Object -First 1
if (!$vc -or !$sdk) { throw 'Se necesitan MSVC x64 y Windows SDK locales' }
$msvc = $vc.Directory.Parent.Parent.Parent.FullName
$include = $sdk.Directory.Parent
$lib = Join-Path $include.Parent.Parent.FullName "Lib\$($include.Name)"
$tmp = New-Item -ItemType Directory -Path (Join-Path $env:TEMP "opencode\firmware-$([guid]::NewGuid())")
try {
    $cpp = Join-Path $tmp.FullName 'sim.cpp'
    $exe = Join-Path $tmp.FullName 'sim.exe'
    $obj = Join-Path $tmp.FullName 'sim.obj'
    Set-Content -LiteralPath $cpp -Value $source -Encoding UTF8
    & $vc.FullName /nologo /utf-8 /EHsc /MT /D_CRT_SECURE_NO_WARNINGS /X `
        "/I$msvc\include" "/I$($include.FullName)\ucrt" "/Fo$obj" "/Fe$exe" $cpp `
        /link "/LIBPATH:$msvc\lib\x64" "/LIBPATH:$lib\ucrt\x64" "/LIBPATH:$lib\um\x64"
    if ($LASTEXITCODE) { throw 'Error de compilacion del simulador' }
    & $exe
    if ($LASTEXITCODE) { throw 'Regresion de firmware' }
} finally {
    Remove-Item -Recurse -Force -LiteralPath $tmp.FullName
}
