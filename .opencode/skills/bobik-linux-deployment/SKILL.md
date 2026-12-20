# .opencode/skills/bobik-linux-deployment/SKILL.md

# Skill: bobik-linux-deployment

> Esta skill describe los pasos necesarios para desplegar BOBIK
> en un servidor Linux (Ubuntu 24.04, Debian 12 o similar), manteniendo
> la portabilidad con la versión de Windows.

## 1. Requisitos previos

- Python 3.10+.
- Pip y virtualenv.
- Ollama instalado y funcionando.
- (Opcional) GPU NVIDIA con drivers CUDA.

## 2. Instalación paso a paso

```bash
# 1. Clonar el repositorio
git clone <url_del_repo> ~/bo_bik
cd ~/bo_bik

# 2. Crear entorno virtual
python3 -m venv venv_bobik
source venv_bobik/bin/activate

# 3. Instalar dependencias
pip install --upgrade pip
pip install -r src/backend/requirements.txt

# 4. Copiar configuración de ejemplo
cp src/backend/.env.example .env
# Editar .env según sea necesario

# 5. (Opcional) Instalar modelos de voz
#   - Vosk español:
#     wget https://alphacephei.com/vosk/models/vosk-model-es-0.22.zip
#     unzip vosk-model-es-0.22.zip -d models/
#   - Wake‑word:
#     Descargar modelo compatible con openWakeWord

# 6. Iniciar backend
uvicorn src.backend.main:app --host 0.0.0.0 --port 8000
```

## 3. Prueba rápida

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"messages":[{"role":"user","content":"Hola"}]}'
```

Deberías recibir un flujo de texto generado por Ollama.

## 4. Configuración de GPU NVIDIA (si aplica)

1. Instala drivers NVIDIA y CUDA.
2. Verifica que `ollama` reconozca la GPU:
   ```bash
   ollama list
   ```
   Deberías ver la GPU listada.
3. En `.env`, cambia `GPU_SELECTION=2`.

## 5. Despliegue como servicio (systemd)

Crea un unit file `/etc/systemd/system/bo_bik.service`:

```
[Unit]
Description=BOBIK backend service
After=network.target

[Service]
User=YOUR_USER
WorkingDirectory=/home/YOUR_USER/bo_bik
EnvironmentFile=/home/YOUR_USER/bo_bik/.env
ExecStart=/home/YOUR_USER/bo_bik/venv_bobik/bin/uvicorn src.backend.main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable bo_bik
sudo systemctl start bo_bik
```

## 6. Seguridad y acceso remoto

- Configura HTTPS con Nginx/Traefik.
- Limita el acceso a la API a la IP de tu red interna o a un
  VPN.
- Usa tokens JWT para autenticar llamadas externas (no implementado
  aún).)

---

### Notas de compatibilidad

- El backend es multiplataforma; no usa APIs específicas de Windows.
- Los módulos de voz se pueden omitir en el servidor Linux si no se
  dispone de hardware de audio.
- La lógica de negocio permanece igual en ambos entornos.

---

### Próximos pasos

- Añadir soporte de memoria persistente (SQLite).
- Implementar módulos de herramientas y control de dispositivos.
- Realizar pruebas de carga y latencia.
