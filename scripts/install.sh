# scripts/install.sh
#!/usr/bin/env bash
# Instalador de dependencias para Linux (WSL o servidor Linux).

set -e

# Si quieres usar un entorno virtual, descomenta las líneas siguientes.
# python -m venv venv_bobik
# source venv_bobik/bin/activate

pip install --upgrade pip
pip install -r src/backend/requirements.txt

echo "Instalación completada. Ejecuta con:" >&2
echo "  uvicorn src.backend.main:app --reload" >&2
