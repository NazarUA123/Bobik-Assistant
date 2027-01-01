================================================================================
VERSIÓN 0.1 - Cara de Gato para Android 5.0+
================================================================================
Fecha: 29 de diciembre de 2026
Dispositivo probado: ZTE Blade A452 (Android 5.1, SDK 22)

--------------------------------------------------------------------------------
ESTADO DE ESTA VERSION
--------------------------------------------------------------------------------
La cara de gato ya funciona en el móvil ZTE Blade A452 mediante:
- App instalada: Webview Kiosk v0.26.31 (pantalla completa, sin barras)
- Archivo mostrado: cara_combinada.html (copiado al móvil como cara_gato.html)
- Ruta en móvil: /sdcard/Download/cara_gato.html
- Metodo de apertura: ADB o seleccionando el archivo desde el navegador del móvil

--------------------------------------------------------------------------------
CARACTERISTICAS DE LA CARA DE GATO
--------------------------------------------------------------------------------
- Fondo negro
- Cara blanca minimalista (bola aplastada)
- Orejas integradas en la cabeza (base tocando el borde superior)
- Ojos negros con pupilas de gato (verticales, doradas, con ranura negra)
- Pupilas que se mueven suavemente (animación continua)
- Parpadeo ocasional
- Nariz mínima dorada
- Bigotes: 3 por lado, en las mejillas, mirando hacia afuera (espejo)
- Modo horizontal (landscape) forzado
- Modos animados: normal, mirar, escuchar, hablar, pensar, feliz, triste,
  enfadado, sorprendido, dormido, amor
- Botones de modo en barra inferior (se pueden ocultar para usar giroscopio)

--------------------------------------------------------------------------------
ARCHIVOS INCLUIDOS EN ESTA VERSION
--------------------------------------------------------------------------------
cara_combinada.html  - HTML de Claude con la cara de gato completa y animada
index.html           - Copia de cara_combinada.html
paint.html           - Herramienta de dibujo para crear diseños HTML (guarda .txt)
dibujo-cara-gato.txt - Dibujo guardado como archivo de texto (coordenadas, color, grosor)
android/             - Proyecto Android nativo (minSdk 21, Custom View/WebView)
  app/build.gradle.kts
  app/src/main/AndroidManifest.xml
  app/src/main/java/com/example/catface/MainActivity.kt
  app/src/main/assets/cara_combinada.html
  app/src/main/res/layout/activity_main.xml
  app/src/main/res/values/strings.xml
  app/src/main/res/values/colors.xml
  app/src/main/res/values/themes.xml
COMANDOS_PARA_SERVIDOR.txt - Comandos para desplegar en servidor ZimaOS
desplegar_servidor.sh      - Script automatico de despliegue en servidor ZimaOS
PROYECTO_LISTO.md          - Documentacion del proyecto Android

--------------------------------------------------------------------------------
COMO SE INSTALA EN EL MOVIL
--------------------------------------------------------------------------------
1. Instalar ADB en la Raspberry Pi/PC:
   sudo apt install -y android-tools-adb android-tools-fastboot

2. Activar Depuracion USB en el móvil (ZTE Blade A452)

3. Conectar por USB y verificar:
   adb devices

4. Copiar el HTML al móvil:
   adb push cara_combinada.html /sdcard/Download/cara_gato.html

5. Abrir con Webview Kiosk (ya instalado en el móvil):
   adb shell am start -n uk.nktnet.webviewkiosk/.MainActivity \
     -d "file:///sdcard/Download/cara_gato.html" -t "text/html"

--------------------------------------------------------------------------------
CAMBIOS PENDIENTES PARA VERSION 0.2
--------------------------------------------------------------------------------
- Ocultar botones de modo en el HTML y usar giroscopio para dormir/despertar
- Compilar el proyecto Android nativo (android/) para generar APK propio
- Probar en mas dispositivos Android 5.0+

----------------------------------------------------------------================
