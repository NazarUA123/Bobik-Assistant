# src/backend/config.py
"""Configuración central de BOBIK.

Se cargan las variables de entorno desde el archivo .env (o variables
de entorno reales). Se proporcionan valores por defecto razonables.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Cargamos .env si existe
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BASE_DIR / ".env")

# Variables de entorno
BIND_ADDRESS = os.getenv("BIND_ADDRESS", "127.0.0.1")
BIND_PORT = int(os.getenv("BIND_PORT", "8001"))

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gpt-oss:20b")

GPU_SELECTION = int(os.getenv("GPU_SELECTION", "1"))

# Validaciones rápidas
if GPU_SELECTION not in (0, 1, 2):
    raise ValueError("GPU_SELECTION debe ser 0 (CPU), 1 (AMD) o 2 (NVIDIA)")

# Exportamos la configuración como un diccionario para facilitar el acceso
CONFIG = {
    "bind_address": BIND_ADDRESS,
    "bind_port": BIND_PORT,
    "ollama_url": OLLAMA_URL,
    "ollama_model": OLLAMA_MODEL,
    "gpu_selection": GPU_SELECTION,
}

# Función de ayuda para depurar configuración

def debug_config() -> None:
    from loguru import logger

    logger.info("Configuración de BOBIK:")
    for k, v in CONFIG.items():
        logger.info(f"  {k} = {v}")

# Si se ejecuta directamente, mostramos la configuración
if __name__ == "__main__":
    debug_config()
