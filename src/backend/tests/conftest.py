# src/backend/tests/conftest.py
"""Configuración de pytest para los tests de BOBIK.

Asegura que el directorio raíz del proyecto esté en sys.path para que
los imports de `src.backend.*` funcionen correctamente.
"""

import sys
from pathlib import Path

# tests/ -> backend/ -> src/ -> BOBIK/
ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
