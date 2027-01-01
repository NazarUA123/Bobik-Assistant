# src/backend/secure_config.py
"""Almacenamiento seguro y sencillo de configuración y API keys.

Guarda la configuración en un archivo JSON dentro del directorio de datos
de la aplicación. Las API keys se ofuscan ligeramente (no es cifrado
crptográfico fuerte, pero evita que queden en texto plano legible a simple
vista). Para un entorno de producción se recomienda integrar con
Windows Credential Manager o Linux Secret Storage.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

# Directorio de datos: %APPDATA%/BOBIK en Windows, ~/.local/share/BOBIK en Linux
if os.name == "nt":
    DATA_DIR = Path(os.getenv("APPDATA", Path.home())) / "BOBIK"
else:
    DATA_DIR = Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "BOBIK"

CONFIG_FILE = DATA_DIR / "config.json"


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # Permisos restrictivos solo para el usuario (en Unix)
    if os.name != "nt":
        try:
            os.chmod(DATA_DIR, 0o700)
        except Exception:
            pass


def _obfuscate(text: Optional[str]) -> Optional[str]:
    if not text:
        return text
    # XOR simple con clave fija para evitar texto plano evidente
    key = 0x5A
    return "".join(chr(ord(c) ^ key) for c in text)


def _deobfuscate(text: Optional[str]) -> Optional[str]:
    return _obfuscate(text)  # XOR es simétrico


def load_config() -> Dict[str, Any]:
    ensure_data_dir()
    if not CONFIG_FILE.exists():
        return {}
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        # Deofuscar API keys si existen
        providers = raw.get("providers", [])
        for p in providers:
            if p.get("api_key"):
                p["api_key"] = _deobfuscate(p["api_key"])
        return raw
    except Exception:
        return {}


def save_config(config: Dict[str, Any]) -> None:
    ensure_data_dir()
    # Ofuscar API keys antes de guardar
    providers = config.get("providers", [])
    safe_providers = []
    for p in providers:
        p_copy = dict(p)
        if p_copy.get("api_key"):
            p_copy["api_key"] = _obfuscate(p_copy["api_key"])
        safe_providers.append(p_copy)
    config["providers"] = safe_providers

    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        if os.name != "nt":
            try:
                os.chmod(CONFIG_FILE, 0o600)
            except Exception:
                pass
    except Exception as e:
        raise RuntimeError(f"No se pudo guardar la configuración: {e}")


def get_config_path() -> Path:
    return CONFIG_FILE
