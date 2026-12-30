#!/bin/bash
# ==============================================================================
# Script de despliegue automático: CatFaceApp en servidor ZimaOS
# Servidor: 192.168.0.240 | Usuario: Xata | Contraseña: simkiv
# ==============================================================================

set -e

SERVER="192.168.0.240"
USER="Xata"
PASS="simkiv"
REMOTE_DIR="/tmp/CatFaceApp"  # Usamos /tmp porque /DATA es de root y no se puede escribir sin sudo
LOCAL_ANDROID_DIR="android"
TARBALL="/tmp/catface_android.tar.gz"

echo "============================================================"
echo "  Despliegue de CatFaceApp en servidor ZimaOS"
echo "============================================================"
echo ""

# Verificar que sshpass está instalado
if ! command -v sshpass &> /dev/null; then
    echo "ERROR: sshpass no está instalado. Instálalo con:"
    echo "  sudo apt install sshpass   (Ubuntu/Debian)"
    echo "  sudo dnf install sshpass   (RHEL/Fedora)"
    exit 1
fi

# Verificar que el proyecto existe localmente
if [ ! -d "$LOCAL_ANDROID_DIR" ]; then
    echo "ERROR: No se encontró la carpeta '$LOCAL_ANDROID_DIR' en el directorio actual."
    echo "Ejecuta este script desde: /home/admin/Desktop/ARDUINO+ESP32 CAR/CAT_FACE_APP/"
    exit 1
fi

echo "[1/6] Creando paquete del proyecto Android..."
rm -f "$TARBALL"
tar czf "$TARBALL" "$LOCAL_ANDROID_DIR"
echo "   Paquete creado: $TARBALL"

echo ""
echo "[2/6] Conectando al servidor y preparando directorio remoto..."
SSH_CMD="sshpass -p '$PASS' ssh -o StrictHostKeyChecking=no -o ConnectTimeout=10 $USER@$SERVER"

# Crear directorio remoto en /tmp (Xata tiene permisos de escritura ahí)
$SSH_CMD "rm -rf $REMOTE_DIR && mkdir -p $REMOTE_DIR"
echo "   Directorio remoto creado: $REMOTE_DIR"

echo ""
echo "[3/6] Subiendo el proyecto al servidor..."
# Subir el tarball y descomprimirlo en el servidor
cat "$TARBALL" | $SSH_CMD "cd $REMOTE_DIR && tar xzf -"
echo "   Proyecto subido y descomprimido."

echo ""
echo "[4/6] Configurando entorno y compilando el APK..."
$SSH_CMD "
cd $REMOTE_DIR/android

# Configurar variables de entorno para esta sesión
export JAVA_HOME=/DATA/java/jdk-17.0.13+11
export ANDROID_HOME=/DATA/android-sdk
export PATH=\$JAVA_HOME/bin:\$ANDROID_HOME/platform-tools:\$ANDROID_HOME/build-tools/37.0.0:\$PATH

# Verificar herramientas
echo '   Java:' && java -version 2>&1 | head -1
echo '   SDK Platforms:' && ls \$ANDROID_HOME/platforms/
echo '   Build Tools:' && ls \$ANDROID_HOME/build-tools/

# Dar permisos al wrapper de Gradle
chmod +x gradlew

# Compilar APK en modo debug
./gradlew assembleDebug
"

echo ""
echo "[5/6] Verificando que el APK se generó..."
$SSH_CMD "ls -la $REMOTE_DIR/android/app/build/outputs/apk/debug/"

echo ""
echo "[6/6] Listo para instalar en el móvil"
echo ""
echo "============================================================"
echo "  DESPLIEGUE COMPLETADO"
echo "============================================================"
echo ""
echo "El APK se encuentra en el servidor en:"
echo "  $REMOTE_DIR/android/app/build/outputs/apk/debug/app-debug.apk"
echo ""
echo "Para instalar en el móvil físico (conectado por USB):"
echo "  adb devices"
echo "  adb install $REMOTE_DIR/android/app/build/outputs/apk/debug/app-debug.apk"
echo ""
echo "Para descargar el APK a tu PC local:"
echo "  scp $USER@$SERVER:$REMOTE_DIR/android/app/build/outputs/apk/debug/app-debug.apk ./"
echo ""
echo "============================================================"
