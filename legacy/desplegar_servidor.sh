#!/bin/bash
# ==============================================================================
# Script de despliegue automático: CatFaceApp en servidor ZimaOS
# Perfil privado de OpenSSH: consulta ../docs/despliegue-privado.md.
set -euo pipefail
umask 077

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

host=${BOBIK_SSH_HOST:-bobik-zima}
if [[ ! $host =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]]; then
    echo 'Alias SSH no válido.' >&2
    exit 1
fi
ssh_cmd=(ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10 "$host")
LOCAL_ANDROID_DIR=android

echo "============================================================"
echo "  Despliegue de CatFaceApp en servidor ZimaOS"
echo "============================================================"
echo ""

# Verificar que el proyecto existe localmente
if [ ! -d "$LOCAL_ANDROID_DIR" ]; then
    echo "ERROR: No se encontró la carpeta '$LOCAL_ANDROID_DIR' en el directorio actual."
    echo "Ejecuta este script desde: /home/admin/Desktop/ARDUINO+ESP32 CAR/CAT_FACE_APP/"
    exit 1
fi

echo "[1/6] Creando paquete del proyecto Android..."
TARBALL=$(mktemp)
trap 'rm -f -- "$TARBALL"' EXIT
tar --exclude=build --exclude=.gradle --exclude=.idea --exclude=.git \
    --exclude=local.properties --exclude='*.local.properties' --exclude='.env*' \
    --exclude='*.jks' --exclude='*.keystore' --exclude='*.key' --exclude='*.pem' \
    --exclude='*.p12' --exclude='*.pfx' --exclude='secrets.*' --exclude='*.dpapi' \
    --exclude='credentials.json' --exclude='*.local.*' -czf "$TARBALL" "$LOCAL_ANDROID_DIR"
echo "   Paquete creado: $TARBALL"

echo ""
echo "[2/6] Conectando al servidor y preparando directorio remoto..."
REMOTE_DIR=$("${ssh_cmd[@]}" 'umask 077; mktemp -d /tmp/CatFaceApp.XXXXXXXXXX')
[[ $REMOTE_DIR =~ ^/tmp/CatFaceApp\.[a-zA-Z0-9]+$ ]] || exit 1
echo "[3/6] Enviando el paquete..."
"${ssh_cmd[@]}" "cd $REMOTE_DIR && tar xzf -" < "$TARBALL"

echo "[4/6] Configurando entorno y compilando el APK..."
"${ssh_cmd[@]}" "
set -e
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
"${ssh_cmd[@]}" "ls -la $REMOTE_DIR/android/app/build/outputs/apk/debug/"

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
echo "  scp $host:$REMOTE_DIR/android/app/build/outputs/apk/debug/app-debug.apk ./"
echo ""
echo "============================================================"
