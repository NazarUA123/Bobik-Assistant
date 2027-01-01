// Elegoo Smart Robot Car V3.0 (Arduino Uno + L298N)
// Recibe "<izq,der>" (-255..255) por el puerto serie desde la ESP32.
// OJO: desconecta el cable de RX (pin 0) para subir este programa.
#include <stdio.h>

const byte ENA = 5, IN1 = 7, IN2 = 8;    // lado izquierdo
const byte ENB = 6, IN3 = 9, IN4 = 11;   // lado derecho

// Cambia estos si algo va al revés
const bool INVERTIR_IZQ = false;
const bool INVERTIR_DER = false;
const bool CAMBIAR_LADOS = false;

const int PWM_MIN = 80;                  // por debajo los motores no arrancan
const unsigned long TIEMPO_SEGURIDAD = 400;

char buf[16];
byte n = 0;
bool dentro = false;
unsigned long ultimo = 0;

void motor(byte en, byte a, byte b, int v) {
  v = constrain(v, -255, 255);
  digitalWrite(a, v > 0);
  digitalWrite(b, v < 0);
  analogWrite(en, v == 0 ? 0 : map(abs(v), 1, 255, PWM_MIN, 255));
}

void mover(int izq, int der) {
  if (CAMBIAR_LADOS) { int t = izq; izq = der; der = t; }
  if (INVERTIR_IZQ) izq = -izq;
  if (INVERTIR_DER) der = -der;
  motor(ENA, IN1, IN2, izq);
  motor(ENB, IN4, IN3, der);             // el motor derecho va montado en espejo
}

void setup() {
  Serial.begin(9600);
  const byte pines[] = {ENA, IN1, IN2, ENB, IN3, IN4};
  for (byte p : pines) pinMode(p, OUTPUT);
  mover(0, 0);
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '<') { dentro = true; n = 0; }
    else if (dentro && c == '>') {
      dentro = false;
      buf[n] = 0;
      int izq, der;
      if (sscanf(buf, "%d,%d", &izq, &der) == 2) {
        mover(izq, der);
        ultimo = millis();
      }
    } else if (dentro) {
      if (n < sizeof(buf) - 1) buf[n++] = c;
      else dentro = false;
    }
  }
  if (millis() - ultimo > TIEMPO_SEGURIDAD) mover(0, 0);  // sin señal: parar
}
