// ESP32 WROOM-32: red doméstica y punto de acceso de respaldo.
// GPIO17 (TX2) o GPIO1 (TX0) -> RX (pin 0) del Arduino, y GND con GND.
#include <WiFi.h>
#include <WiFiUdp.h>

#if __has_include("secrets.h")
#include "secrets.h"
#else
// Sin configuración local no se abre una red ni se aceptan órdenes.
const char *HOME_SSID = "", *HOME_PASS = "", *AP_PASS = "";
#endif
const char *RED = "BobikCar";
const unsigned int PUERTO = 4210;

WiFiUDP udp;
unsigned long ultimo = 0, ultimaParada = 0;
unsigned long sinRed = 0, ultimoIntento = 0;
bool enCasa = false, respaldo = false, escuchando = false;

void enviar(int izq, int der) {
  char m[16];
  snprintf(m, sizeof(m), "<%d,%d>\n", izq, der);
  Serial.print(m);
  Serial2.print(m);
}

void setup() {
  Serial.begin(9600);
  Serial2.begin(9600, SERIAL_8N1, 16, 17);
  enviar(0, 0);
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setHostname("bobik-car");
  if (*HOME_SSID) WiFi.begin(HOME_SSID, HOME_PASS);
  sinRed = ultimoIntento = millis();
}

void actualizarRed() {
  const unsigned long ahora = millis();
  const bool conectado = WiFi.status() == WL_CONNECTED;
  if (conectado != enCasa) {
    enviar(0, 0);
    udp.stop();
    escuchando = false;
    enCasa = conectado;
    sinRed = ahora;
    if (enCasa && respaldo) {
      WiFi.softAPdisconnect(true);
      respaldo = false;
    }
  }
  if (!enCasa && !respaldo && ahora - sinRed >= 12000 && strlen(AP_PASS) >= 8) {
    enviar(0, 0);
    WiFi.mode(WIFI_AP_STA);
    respaldo = WiFi.softAP(RED, AP_PASS);
    sinRed = ahora;
  }
  if (!enCasa && *HOME_SSID && ahora - ultimoIntento >= 30000 &&
      (!respaldo || WiFi.softAPgetStationNum() == 0)) {
    ultimoIntento = ahora;
    WiFi.reconnect();
  }
  if ((enCasa || respaldo) && !escuchando) escuchando = udp.begin(PUERTO) != 0;
}

void loop() {
  actualizarRed();
  if (escuchando && udp.parsePacket() > 0) {
    char p[24];
    int len = udp.read(p, sizeof(p) - 1);
    if (len > 0) {
      p[len] = 0;
      int izq, der;
      char extra;
      if (sscanf(p, "%4d,%4d%c", &izq, &der, &extra) == 2 &&
          izq >= -255 && izq <= 255 && der >= -255 && der <= 255) {
        enviar(constrain(izq, -255, 255), constrain(der, -255, 255));
        ultimo = millis();
      }
    }
  }
  // Si el móvil deja de enviar, parar
  if (millis() - ultimo > 400 && millis() - ultimaParada > 200) {
    enviar(0, 0);
    ultimaParada = millis();
  }
}
