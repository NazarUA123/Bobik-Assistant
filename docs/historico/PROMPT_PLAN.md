# Prompt / Plan — App Android: Cara de Gato Minimalista

> Archivo histórico. [Proyecto actual](../../README.md).

> **Estado:** Plan de acción pendiente de confirmación antes de crear el proyecto Android (tarda).

## 1. Objetivo
Crear una app Android cuya primera versión sea solo una **cara de gato minimalista** sobre **fondo negro**, que se **mueva** (ojos/pupilas), mostrada en **orientación horizontal (landscape)**, compatible con **Android 5.0 (API 21, Lollipop)** como mínimo.

## 2. Carpeta del proyecto
```
/home/admin/Desktop/ARDUINO+ESP32 CAR/CAT_FACE_APP/
├── index.html                 <- preview HTML/CSS de la animación (ya creado)
├── PROMPT_PLAN.md             <- este archivo
└── android/                   <- se crea solo tras tu confirmación
    ├── app/
    │   ├── src/main/
    │   │   ├── java/com/example/catface/
    │   │   │   ├── MainActivity.kt
    │   │   │   └── CatFaceView.kt   (Custom View con Canvas)
    │   │   ├── res/
    │   │   │   ├── layout/activity_main.xml
    │   │   │   ├── values/strings.xml
    │   │   │   └── values/themes.xml
    │   │   └── AndroidManifest.xml
    │   └── build.gradle.kts
    ├── build.gradle.kts
    ├── settings.gradle.kts
    └── gradle.properties
```

## 3. Requisitos técnicos (Android 5 / API 21)
- `minSdkVersion 21` (Android 5.0 Lollipop)
- `targetSdkVersion` 33 o superior (recomendado)
- Orientación forzada a `landscape` en `AndroidManifest.xml` (`android:screenOrientation="landscape"`)
- Lenguaje: **Kotlin**
- Dibujo: **Custom View** heredando de `View`, sobrescribiendo `onDraw(canvas)` con `Canvas` + `Paint`
- Animación: `ValueAnimator` o `postInvalidateDelayed()` / `Choreographer` para mover las pupilas suavemente
- Diseño minimalista: fondo negro, cara blanca/gris óvalo, dos ojos negros con pupilas doradas que se mueven, orejas triángulo, boca opcional

## 4. Pantallas / Clases
- `MainActivity`: actividad principal, fullscreen, sin barra de acción, bloqueada en landscape.
- `CatFaceView`: vista personalizada que dibuja:
  - Fondo negro
  - Cara (óvalo)
  - Dos ojos (círculos negros)
  - Pupilas (círculos pequeños animados que se mueven)
  - Orejas (triángulos)
  - Boca mínima (opcional)
- Animación del movimiento de las pupilas con interpolación suave (ease-in-out), repetición infinita.

## 5. Pasos de implementación (tras confirmación)
1. Crear carpeta `android/` y archivos del proyecto Gradle.
2. Configurar `AndroidManifest.xml` con `minSdk 21` y `screenOrientation="landscape"`.
3. Crear `MainActivity.kt` (fullscreen, landscape).
4. Crear `CatFaceView.kt` con `onDraw` y animación de pupilas.
5. Probar en emulador Android 5.0+ o dispositivo real.
6. Iterar según feedback.

## 6. Estimación
La parte HTML ya está lista (este archivo). La app Android requiere instalar/configurar Android SDK y Gradle, por lo que **tarda más**. Se procede solo si confirmas.

---
¿Confirmas que prosiga a crear el proyecto Android en `CAT_FACE_APP/android/`?
