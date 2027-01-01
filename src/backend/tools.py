# src/backend/tools.py
"""Sistema de herramientas y permisos para BOBIK.

Permite ejecutar herramientas del sistema de forma segura, con un sistema
de permisos configurable. Cada herramienta tiene un nombre, una descripción,
una función ejecutable y un nivel de permiso requerido.

Niveles de permiso:
- 'none': disponible sin restricciones
- 'user': requiere confirmación del usuario
- 'admin': requiere privilegios de administrador
- 'restricted': deshabilitada por defecto, requiere habilitación explícita
"""

from __future__ import annotations

import subprocess
import os
import platform
import shutil
from typing import Callable, Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
import json


class PermissionLevel(str, Enum):
    NONE = "none"
    USER = "user"
    ADMIN = "admin"
    RESTRICTED = "restricted"


@dataclass
class ToolPermission:
    level: PermissionLevel = PermissionLevel.NONE
    allowed: bool = True  # Si el usuario ha permitido explícitamente esta herramienta
    require_confirmation: bool = False


@dataclass
class ToolDefinition:
    name: str
    description: str
    handler: Callable[[Dict[str, Any]], Any]
    permission: ToolPermission = field(default_factory=ToolPermission)
    category: str = "system"
    examples: Optional[List[str]] = None


class ToolRegistry:
    """Registro de herramientas disponibles."""

    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}
        self._permissions: Dict[str, ToolPermission] = {}

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool
        self._permissions[tool.name] = tool.permission

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

    def list_tools(self) -> List[ToolDefinition]:
        return list(self._tools.values())

    def list_enabled(self) -> List[ToolDefinition]:
        return [t for t in self._tools.values() if self._permissions[t.name].allowed]

    def set_permission(self, name: str, permission: ToolPermission) -> None:
        if name in self._permissions:
            self._permissions[name] = permission

    def is_allowed(self, name: str) -> bool:
        perm = self._permissions.get(name)
        if perm is None:
            return False
        return perm.allowed

    def requires_confirmation(self, name: str) -> bool:
        perm = self._permissions.get(name)
        if perm is None:
            return False
        return perm.require_confirmation


# Instancia global del registro
tool_registry = ToolRegistry()


# ---------------------------------------------------------------------------
# Herramientas del sistema
# ---------------------------------------------------------------------------

def _run_command(cmd: List[str], timeout: int = 30) -> Dict[str, Any]:
    """Ejecuta un comando del sistema de forma segura."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "success": result.returncode == 0,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "returncode": -1,
            "stdout": "",
            "stderr": f"Comando excedió el tiempo de espera ({timeout}s)",
        }
    except Exception as e:
        return {
            "success": False,
            "returncode": -1,
            "stdout": "",
            "stderr": str(e),
        }


def tool_system_info(params: Dict[str, Any]) -> Dict[str, Any]:
    """Devuelve información básica del sistema."""
    return {
        "platform": platform.system(),
        "platform_release": platform.release(),
        "platform_version": platform.version(),
        "architecture": platform.machine(),
        "processor": platform.processor(),
        "hostname": platform.node(),
        "python_version": platform.python_version(),
    }


def tool_list_processes(params: Dict[str, Any]) -> Dict[str, Any]:
    """Lista los procesos en ejecución."""
    sys_platform = platform.system()
    if sys_platform == "Windows":
        result = _run_command(["tasklist", "/fo", "csv", "/nh"])
    else:
        result = _run_command(["ps", "aux"])
    return result


def tool_kill_process(params: Dict[str, Any]) -> Dict[str, Any]:
    """Finaliza un proceso por ID o nombre."""
    pid = params.get("pid")
    name = params.get("name")
    sys_platform = platform.system()

    if pid:
        if sys_platform == "Windows":
            result = _run_command(["taskkill", "/PID", str(pid), "/F"])
        else:
            result = _run_command(["kill", "-9", str(pid)])
    elif name:
        if sys_platform == "Windows":
            result = _run_command(["taskkill", "/IM", name, "/F"])
        else:
            result = _run_command(["pkill", "-9", name])
    else:
        return {"success": False, "error": "Se requiere pid o name"}

    return result


def tool_disk_usage(params: Dict[str, Any]) -> Dict[str, Any]:
    """Devuelve el uso de disco."""
    import shutil
    path = params.get("path", os.getcwd())
    try:
        total, used, free = shutil.disk_usage(path)
        return {
            "success": True,
            "path": path,
            "total_bytes": total,
            "used_bytes": used,
            "free_bytes": free,
            "total_gb": round(total / (1024 ** 3), 2),
            "used_gb": round(used / (1024 ** 3), 2),
            "free_gb": round(free / (1024 ** 3), 2),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def tool_network_info(params: Dict[str, Any]) -> Dict[str, Any]:
    """Devuelve información de red básica."""
    sys_platform = platform.system()
    if sys_platform == "Windows":
        result = _run_command(["ipconfig", "/all"])
    else:
        result = _run_command(["ifconfig"] or ["ip", "addr"])
    return result


def tool_ping(params: Dict[str, Any]) -> Dict[str, Any]:
    """Hace ping a un host."""
    host = params.get("host", "localhost")
    count = params.get("count", 4)
    sys_platform = platform.system()
    if sys_platform == "Windows":
        cmd = ["ping", "-n", str(count), host]
    else:
        cmd = ["ping", "-c", str(count), host]
    return _run_command(cmd)


# Registrar herramientas por defecto
tool_registry.register(ToolDefinition(
    name="system.info",
    description="Información básica del sistema (SO, arquitectura, hostname, etc.)",
    handler=tool_system_info,
    permission=ToolPermission(level=PermissionLevel.NONE, allowed=True),
    category="system",
    examples=["system.info()"],
))

tool_registry.register(ToolDefinition(
    name="system.processes",
    description="Lista los procesos en ejecución",
    handler=tool_list_processes,
    permission=ToolPermission(level=PermissionLevel.USER, allowed=True, require_confirmation=True),
    category="system",
    examples=["system.processes()"],
))

tool_registry.register(ToolDefinition(
    name="system.kill_process",
    description="Finaliza un proceso por ID o nombre",
    handler=tool_kill_process,
    permission=ToolPermission(level=PermissionLevel.ADMIN, allowed=False, require_confirmation=True),
    category="system",
    examples=["system.kill_process(pid=1234)", "system.kill_process(name='notepad.exe')"],
))

tool_registry.register(ToolDefinition(
    name="system.disk_usage",
    description="Muestra el uso de disco de una ruta",
    handler=tool_disk_usage,
    permission=ToolPermission(level=PermissionLevel.NONE, allowed=True),
    category="system",
    examples=["system.disk_usage(path='C:\\')"],
))

tool_registry.register(ToolDefinition(
    name="system.network_info",
    description="Muestra información de red (IP, interfaces, etc.)",
    handler=tool_network_info,
    permission=ToolPermission(level=PermissionLevel.USER, allowed=True),
    category="system",
    examples=["system.network_info()"],
))

tool_registry.register(ToolDefinition(
    name="system.ping",
    description="Hace ping a un host de red",
    handler=tool_ping,
    permission=ToolPermission(level=PermissionLevel.NONE, allowed=True),
    category="system",
    examples=["system.ping(host='google.com')"],
))


def get_tool_schema() -> List[Dict[str, Any]]:
    """Devuelve el esquema de todas las herramientas registradas para el LLM."""
    schemas = []
    for tool in tool_registry.list_tools():
        perm = tool_registry._permissions.get(tool.name, ToolPermission())
        schemas.append({
            "name": tool.name,
            "description": tool.description,
            "category": tool.category,
            "permission_level": perm.level.value,
            "allowed": perm.allowed,
            "requires_confirmation": perm.require_confirmation,
            "examples": tool.examples or [],
        })
    return schemas


def execute_tool(name: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """Ejecuta una herramienta por nombre con los parámetros dados."""
    tool = tool_registry.get(name)
    if tool is None:
        return {"success": False, "error": f"Herramienta '{name}' no encontrada"}

    if not tool_registry.is_allowed(name):
        return {"success": False, "error": f"Herramienta '{name}' no está habilitada"}

    if tool_registry.requires_confirmation(name) and not params.get("_confirmed", False):
        return {
            "success": False,
            "error": f"Herramienta '{name}' requiere confirmación explícita",
            "requires_confirmation": True,
        }

    try:
        result = tool.handler(params)
        if isinstance(result, dict):
            result["tool"] = name
            result["success"] = result.get("success", True)
        return result
    except Exception as e:
        return {"success": False, "tool": name, "error": str(e)}
