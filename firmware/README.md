# Firmware del coche BOBIK

Configuración general actual: [Inicio desde otro equipo](../docs/LAPTOP_QUICKSTART.md). El [inicio rápido Nightly](../docs/historico/INICIO_RAPIDO_WINDOWS.md) se conserva como histórico.

## Del mando a las ruedas

- **Android (`Gamepad` → `CarLink`)**: cada stick controla un lado, con zona muerta del 15 % y límite de ±200. Sin intervención de la IA. Envía `izq,der` por UDP al puerto 4210 cada 50 ms aproximadamente.
- **[ESP32 WROOM-32](esp32_puente/esp32_puente.ino)**: admite valores de −255 a 255 y reenvía `<izq,der>` por serie a 9600 baudios. Usar **una sola** salida: GPIO17 (TX2) o GPIO1 (TX0) → RX0 del Uno, con GND común.
- **[Arduino Uno + L298N](arduino_coche/arduino_coche.ino)**: izquierda ENA/IN1/IN2 = 5/7/8; derecha ENB/IN3/IN4 = 6/9/11, en espejo. Orden cero = parada; cualquier otra magnitud se escala a PWM 80–255.

## Antes de usar

1. **Simular desde `bobik-compilar`** con MSVC x64 y Windows SDK para el firmware, y Java con Kotlin 1.9.22 en caché para el mando:

   ```powershell
   powershell -NoProfile -File .\scripts\test_firmware_local.ps1
   powershell -NoProfile -File .\scripts\test_carlink.ps1
   ```

   No envían paquetes ni requieren placas. Comprueban la lógica, no el cableado, la radio ni el frenado físico.
2. **Revisar el cableado sin alimentación** y dejar las ruedas elevadas para la primera prueba. Desconectar RX0 antes de programar el Uno.
3. **Verificar el destino** en una red de confianza: UDP no autentica al emisor. La ESP32 prioriza la Wi‑Fi doméstica. Tras 12 s sin ella, intenta abrir `BobikCar` si la clave del AP tiene al menos 8 caracteres. Al recuperar la red doméstica, cierra el AP. Usar `esp32_puente/secrets.example.h` como plantilla para `secrets.h` local. CarLink elige `192.168.4.1` por la subred Wi‑Fi `192.168.4.x`, no por el nombre del AP; evitar esa subred en casa.
4. **Comprobar la parada**: al iniciar CarLink, cambiar de destino o ejecutar `halt()`, ambos sticks deben volver juntos a neutro para rearmar. La ESP32 ordena parar al arrancar y en las transiciones de red. La ESP32 y el Uno paran por separado tras más de 400 ms sin órdenes válidas por UDP y serie, respectivamente. Estos temporizadores no detectan un mando inmóvil si CarLink sigue repitiendo la última orden.
