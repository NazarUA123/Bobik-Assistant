#!/usr/bin/env bash
# scripts/start.sh
# Script de inicio rápido para BOBIK en Linux
# Ejecuta: ./scripts/start.sh

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../legacy" && pwd)"
VENV_DIR="$PROJECT_ROOT/.venv"

echo "=========================================="
echo "  Iniciando BOBIK - Linux"
echo "=========================================="
echo ""

# Activar entorno virtual si existe
if [ -f "$VENV_DIR/bin/activate" ]; then
    echo "Activando entorno virtual..."
    source "$VENV_DIR/bin/activate"
fi

# Verificar que el backend está disponible
if [ ! -f "$PROJECT_ROOT/src/backend/main.py" ]; then
    echo "ERROR: No se encontró src/backend/main.py"
    exit 1
fi

echo "Iniciando servidor backend en http://127.0.0.1:8001..."
echo "Presiona Ctrl+C para detener."
echo ""

# Ejecutar uvicorn
cd "$PROJECT_ROOT"
uvicorn src.backend.main:app --reload --host 127.0.0.1 --port 8001
