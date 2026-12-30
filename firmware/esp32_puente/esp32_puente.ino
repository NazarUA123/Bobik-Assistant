// ESP32 WROOM-32: crea una red WiFi y pasa las órdenes del móvil al Arduino.
// GPIO17 (TX2) o GPIO1 (TX0) -> RX (pin 0) del Arduino, y GND con GND.
#include <WiFi.h>
#include <WiFiUdp.h>

const char *RED = "BobikCar";
const char *CLAVE = "bobik1234";       // puedes cambiarla (mínimo 8 caracteres)
const unsigned int PUERTO = 4210;

WiFiUDP udp;
unsigned long ultimo = 0, ultimaParada = 0;

void enviar(int izq, int der) {
  char m[16];
  snprintf(m, sizeof(m), "<%d,%d>\n", izq, der);
  Serial.print(m);
  Serial2.print(m);
}

void setup() {
  Serial.begin(9600);
  Serial2.begin(9600, SERIAL_8N1, 16, 17);
  WiFi.softAP(RED, CLAVE);
  udp.begin(PUERTO);
}

void loop() {
  if (udp.parsePacket() > 0) {
    char p[24];
    int len = udp.read(p, sizeof(p) - 1);
    if (len > 0) {
      p[len] = 0;
      int izq, der;
      if (sscanf(p, "%d,%d", &izq, &der) == 2) {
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
