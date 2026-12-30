# CatFaceApp - Cara de Gato para Android 5.0+

App Android minimalista que muestra una cara de gato animada en pantalla horizontal (landscape), compatible con Android 5.0 (API 21).

## Características

- Fondo negro, cara blanca minimalista
- Ojos negros con pupilas de gato doradas que se mueven
- Parpadeo automático
- Orejas integradas en la cabeza
- Bigotes en las mejillas
- Modo horizontal (landscape) forzado
- Dibujo original generado con `paint.html` y guardado como `dibujo-cara-gato.txt`
- Compatible con Android 5.0 Lollipop en adelante

## Estructura del proyecto

```
CAT_FACE_APP/
├── android/                    # Proyecto Android (Kotlin + Gradle)
│   ├── app/
│   │   ├── src/main/
│   │   │   ├── assets/
│   │   │   │   ├── cara_combinada.html
│   │   │   │   └── dibujo.txt
│   │   │   ├── java/com/example/catface/
│   │   │   │   ├── MainActivity.kt
│   │   │   │   └── GyroSensorManager.kt
│   │   │   ├── res/
│   │   │   └── AndroidManifest.xml
│   │   └── build.gradle.kts
│   ├── gradlew                 # Wrapper de Gradle (Linux/Mac)
│   ├── gradlew.bat             # Wrapper de Gradle (Windows)
│   └── gradle/
├── cara_combinada.html         # HTML de la cara de gato (animado)
├── paint.html                  # Herramienta para dibujar y guardar .txt
├── dibujo-cara-gato.txt        # Dibujo guardado como texto (coordenadas)
├── .github/workflows/
│   └── build-android.yml       # GitHub Actions para compilar APK
├── .gitignore
└── README.md
```

## Cómo compilar el APK

### Opción 1: GitHub Actions (automático, gratis)

1. Crea un repositorio en [GitHub](https://github.com) (público o privado)
2. Sube este código al repositorio:
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git branch -M main
   git remote add origin https://github.com/TU_USUARIO/TU_REPO.git
   git push -u origin main
   ```
3. GitHub Actions compilará automáticamente el APK en cada push a `main`
4. Descarga el APK desde la pestaña **Actions** → selecciona el workflow → descarga el artifact `cat-face-app-debug-apk`

### Opción 2: Local con Android Studio

1. Abre Android Studio
2. Abre la carpeta `android/` como proyecto existente
3. Sincroniza Gradle
4. Haz `Build > Build Bundle(s) / APK(s) > Build APK(s)`
5. El APK se genera en `android/app/build/outputs/apk/debug/app-debug.apk`

### Opción 3: Línea de comandos

```bash
cd android
./gradlew assembleDebug
```

El APK se generará en `app/build/outputs/apk/debug/app-debug.apk`.

## Cómo instalar en el móvil

1. Conecta el móvil Android por USB
2. Activa **Depuración USB** en el móvil
3. Ejecuta:
   ```bash
   adb install android/app/build/outputs/apk/debug/app-debug.apk
   ```

## Versiones

- **v0.1**: Cara de gato básica con botones de modo en HTML
- **v0.2**: Solo cara, mirando con descansos, sin barra de botones

## Requisitos del servidor de compilación

- Java 17 (OpenJDK Temurin)
- Android SDK con Platform 21 (Android 5.0) y Build Tools 37.0.0
- Gradle 8.2+
