# docs/PORTABILITY/LINUX_DEPLOYMENT_PLAN.md

## Plan de despliegue en Linux (final)

1. **Clonar repositorio**
   ```bash
   git clone https://github.com/usuario/bo_bik.git
   cd bo_bik
   ```
2. **Crear entorno virtual**
   ```bash
   python3 -m venv venv_bobik
   source venv_bobik/bin/activate
   ```
3. **Instalar dependencias**
   ```bash
   pip install -r src/backend/requirements.txt
   ```
4. **Configurar Ollama** (instalar y ejecutar `ollama serve`).
5. **Copiar `.env.example` a `.env`** y editar rutas, GPU, etc.
6. **Instalar modelos de voz (opcional)**
   ```bash
   wget https://alphacephei.com/vosk/models/vosk-model-es-0.22.zip
   unzip vosk-model-es-0.22.zip -d models/
   ```
7. **Iniciar backend**
   ```bash
   uvicorn src.backend.main:app --host 0.0.0.0 --port 8000
   ```
8. **Desplegar como systemd** (ver skill `bobik-linux-deployment`).
9. **Configurar Nginx** con HTTPS y reverse proxy.

---

### Pruebas de verificación

```bash
curl -X POST http://localhost:8000/chat -H 'Content-Type: application/json' -d '{"messages":[{"role":"user","content":"Hola"}]}'
```

Deberías recibir streaming de texto generado por Ollama.

---

**Nota:** Los módulos de voz requieren que los paquetes `piper`, `webrtcvad` y `vosk` estén instalados; estos pueden variar según la distribución.
