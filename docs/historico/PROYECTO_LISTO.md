# Proyecto Android: Cara de Gato (Android 5.0+)

> Prototipo WebView archivado. [Instalación actual](../LAPTOP_QUICKSTART.md). Las rutas originales del código están ahora bajo `legacy/`.

## Ubicación
`/home/admin/Desktop/ARDUINO+ESP32 CAR/CAT_FACE_APP/android/`

## Estado
✅ Proyecto completo y listo para compilar en Android Studio

## Qué incluye

### Ahora (v1.0 - botones de modo)
- **WebView** que carga `file:///android_asset/cara_combinada.html`
- El HTML de Claude tiene botones en la barra inferior para elegir modo:
  - `auto`, `normal`, `mirar`, `escuchar`, `hablar`, `pensar`, `feliz`, `triste`,
    `enfadado`, `sorprendido`, `dormido`, `amor`
- La cara de gato se anima sola (pupilas que se mueven, parpadeo, efectos por modo)
- Fondo negro, orientación horizontal (landscape), pantalla completa
- Compatible con Android 5.0 (API 21)

### Preparado para el futuro (giroscopio)
- `GyroSensorManager.kt`: clase que lee el giroscopio y detecta:
  - Movimiento → modo `despierto`
  - Quieto durante 1.5s → modo `dormido`
- `CatFaceApi` expuesta al JavaScript: permite inyectar `setModo('dormido')` / `setModo('despierto')` desde Android nativo
- Cuando quieras quitar los botones del HTML:
  1. Edita `cara_combinada.html` y oculta/elimina la barra de botones (`#b`)
  2. En `MainActivity.onPageFinished`, el `gyroManager` ya está inicializado y llamará a `onModeChange`
  3. El callback inyecta JavaScript automáticamente: `javascript:setModo('$nuevoModo')`

## Archivos clave
| Archivo | Función |
|---------|---------|
| `AndroidManifest.xml` | minSdk 21, landscape, feature giroscopio |
| `MainActivity.kt` | WebView + JavaScriptInterface + GyroSensorManager |
| `GyroSensorManager.kt` | Lectura de giroscopio, detección dormido/despierto |
| `assets/cara_combinada.html` | HTML de Claude con cara de gato animada y botones de modo |
| `build.gradle.kts` (app) | minSdk 21, targetSdk 34, Kotlin |

## Cómo compilar
1. Abre Android Studio
2. Abre la carpeta `android/` como proyecto
3. Sincroniza Gradle
4. Conecta un dispositivo Android 5.0+ o usa un emulador
5. Ejecuta (Run > Run 'app')

## Notas
- El HTML usa JavaScript ES5 (sin `let`/`const`/`=>`), compatible con WebView de Android 5
- Si el dispositivo no tiene giroscopio, la app asume siempre `despierto`
- El archivo `dibujo.txt` en `assets/` se dejó como referencia del dibujo previo
