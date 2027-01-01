#!/usr/bin/env bash
# scripts/install.sh
# Instalador de BOBIK para Linux (WSL, Ubuntu, Debian, etc.)
# Ejecuta con: bash scripts/install.sh

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../legacy" && pwd)"
BACKEND_DIR="$PROJECT_ROOT/src/backend"
FRONTEND_DIR="$PROJECT_ROOT/src/frontend"
VENV_DIR="$PROJECT_ROOT/.venv"

echo "=========================================="
echo "  Instalador de BOBIK - Linux"
echo "=========================================="
echo ""

# 1. Verificar Python
echo "[1/6] Verificando Python..."
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python3 no está instalado. Instálalo con: sudo apt install python3 python3-pip python3-venv"
    exit 1
fi
PYTHON_VER=$(python3 --version 2>&1)
echo "  Python encontrado: $PYTHON_VER"

# 2. Verificar Node.js
echo "[2/6] Verificando Node.js..."
NODE_AVAILABLE=false
if command -v node &> /dev/null; then
    NODE_VER=$(node --version 2>&1)
    echo "  Node.js encontrado: $NODE_VER"
    NODE_AVAILABLE=true
else
    echo "ADVERTENCIA: Node.js no está instalado. El frontend no se podrá construir."
    echo "  Instálalo con: sudo apt install nodejs npm"
fi

# 3. Crear entorno virtual
echo "[3/6] Creando entorno virtual de Python..."
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
    echo "  Entorno virtual creado en $VENV_DIR"
else
    echo "  El entorno virtual ya existe."
fi
# shellcheck source=/dev/null
source "$VENV_DIR/bin/activate"
echo "  Entorno virtual activado."

# 4. Instalar dependencias del backend
echo "[4/6] Instalando dependencias del backend..."
pip install --upgrade pip
pip install -r "$BACKEND_DIR/requirements.txt"
echo "  Dependencias del backend instaladas."

# 5. Instalar dependencias del frontend (si Node.js está disponible)
echo "[5/6] Configurando frontend..."
if $NODE_AVAILABLE; then
    pushd "$FRONTEND_DIR" > /dev/null
    npm ci
    npm run build
    popd > /dev/null
    echo "  Frontend construido correctamente."
else
    echo "  Saltando construcción del frontend (Node.js no disponible)."
fi

# 6. Resumen
echo ""
echo "=========================================="
echo "  ¡Instalación completada!"
echo "=========================================="
echo ""
echo "Para ejecutar BOBIK:"
echo "  1. Activa el entorno virtual:"
echo "     source legacy/.venv/bin/activate"
echo "  2. Ejecuta el backend:"
echo "     ./scripts/start.sh  # 127.0.0.1:8001"
echo "  3. (Opcional) Ejecuta el frontend en desarrollo:"
echo "     cd legacy/src/frontend && npm run dev"
echo ""
echo "Luego abre tu navegador en http://127.0.0.1:3000"
echo ""
