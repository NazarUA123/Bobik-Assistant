"""Pruebas de integracion completas para BOBIK."""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient
from src.backend.main import app

client = TestClient(app)

passed = 0
failed = 0

def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"[OK] {name}")
    else:
        failed += 1
        print(f"[FAIL] {name} {detail}")

print("=== PRUEBAS DE INTEGRACION BOBIK ===")
print()

# 1. Health
r = client.get("/health")
check("/health status 200", r.status_code == 200)
data = r.json()
check("/health status ok", data.get("status") == "ok")
check("/health database_ok", data.get("database_ok") == True)

# 2. Setup
r = client.get("/setup")
check("/setup status 200", r.status_code == 200)
data = r.json()
check("/setup python_version", "python_version" in data)
check("/setup providers list", "providers" in data and isinstance(data["providers"], list))
check("/setup providers >= 1", len(data.get("providers", [])) >= 1)
check("/setup voice_config", "voice_config" in data)

# 3. Proveedores
r = client.get("/providers")
check("GET /providers 200", r.status_code == 200)
providers = r.json()
check("GET /providers >= 1", len(providers) >= 1)

# 4. Probar proveedor (Ollama puede no estar disponible)
r = client.post("/providers/test", json={
    "name": "test-ollama",
    "provider_type": "ollama",
    "endpoint": "http://localhost:11434",
    "model": "gpt-oss-20b",
})
check("POST /providers/test responds", r.status_code in (200, 400, 500))

# 5. Herramientas
r = client.get("/tools")
check("GET /tools 200", r.status_code == 200)
tools = r.json()
check("GET /tools has tools key", "tools" in tools)
num_tools = len(tools.get("tools", []))
check("GET /tools >= 6", num_tools >= 6, f"found {num_tools}")

# 6. Ejecutar system.info
r = client.post("/tools/system.info/execute", json={})
check("POST /tools/system.info 200", r.status_code == 200)
result = r.json()
check("system.info success", result.get("success") == True)
check("system.info has platform", "platform" in result)

# 7. Ejecutar system.disk_usage
r = client.post("/tools/system.disk_usage/execute", json={"path": "."})
check("POST /tools/system.disk_usage 200", r.status_code == 200)
result = r.json()
check("disk_usage success", result.get("success") == True)
check("disk_usage has free_gb", "free_gb" in result)

# 8. Ejecutar system.ping
r = client.post("/tools/system.ping/execute", json={"host": "localhost", "count": 1})
check("POST /tools/system.ping 200", r.status_code == 200)
result = r.json()
check("ping success", result.get("success") == True)

# 9. Chat history
r = client.get("/chat/history?session_id=test_session")
check("GET /chat/history 200", r.status_code == 200)

# 10. Memoria
r = client.post("/memory/test_key", json={"value": "test_value"})
check("POST /memory 200", r.status_code == 200)
r = client.get("/memory/test_key")
check("GET /memory 200", r.status_code == 200)
check("memory value correct", r.json().get("value") == "test_value")
r = client.delete("/memory/test_key")
check("DELETE /memory 200", r.status_code == 200)

# 11. Wake word config
r = client.get("/voice/wake-word")
check("GET /voice/wake-word 200", r.status_code == 200)
r = client.post("/voice/wake-word", json={"enabled": False, "sensitivity": 0.5})
check("POST /voice/wake-word 200", r.status_code == 200)

# 12. Sistema info
r = client.get("/system/info")
check("GET /system/info 200", r.status_code == 200)
data = r.json()
check("system/info has platform", "platform" in data)
check("system/info has ram_gb", "ram_gb" in data)

# 13. Diagnostico
r = client.get("/system/diagnostic")
check("GET /system/diagnostic 200", r.status_code == 200)
data = r.json()
check("diagnostic has system", "system" in data)
check("diagnostic has health", "health" in data)
check("diagnostic has providers", "providers" in data)

# 14. Home Assistant (sin configurar, debe devolver 400)
r = client.get("/home-assistant/test")
check("GET /home-assistant/test 400", r.status_code == 400)

# 15. Chat reset
r = client.post("/chat/reset", json={"session_id": "test_session"})
check("POST /chat/reset 200", r.status_code == 200)

print()
print(f"=== RESULTADOS: {passed} pasaron, {failed} fallaron ===")
if failed == 0:
    print("TODAS LAS PRUEBAS DE INTEGRACION PASARON")
    sys.exit(0)
else:
    print("ALGUNAS PRUEBAS FALLARON")
    sys.exit(1)
