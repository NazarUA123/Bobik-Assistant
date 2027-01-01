# BOBIK · Gato, voz y coche

> Copia histórica previa a la publicación actual. Los estados de APK y pruebas son los de su fecha. Las rutas originales de código se han trasladado a `legacy/`; consulta [su mapa](../../legacy/README.md) y [la instalación vigente](../LAPTOP_QUICKSTART.md).

**Server 2: [panel](http://localhost:3000/) · [manos libres móvil](../MANOS_LIBRES_MOVIL.md) · [conexión móvil](../MOBILE_CONNECTION.md).**

Para el flujo actual móvil → BOBIK → STT/chat/TTS del PC, inicia `start.ps1`. La APK **2.6.0-handsfree (17)** está compilada en `android/app/build/outputs/apk/debug/app-debug.apk`; su instalación y prueba física están pendientes porque el ZTE no aparece por ADB. Después de instalar, Atrás → Activar manos libres; di BOBIK y espera a Escuchando. Funciona con la app en primer plano. La conducción funciona por separado y requiere un mando.

El sistema Nightly anterior usa `BOBIK_SERVER.bat` y el [panel 8769](http://127.0.0.1:8769/). Sus [instrucciones históricas](INICIO_RAPIDO_WINDOWS.md), [informe](NIGHTLY_REPORT.md) y [capturas](../nightly/README.md) se conservan.

## Dónde trabajar

| Carpeta | Contenido y punto de entrada |
|---|---|
| [server2](../../server2/README.md) | Backend 8000, web 3000, Whisper/Piper locales, proveedor configurado y pasarela móvil HTTPS 9443. Es el servicio del modo manos libres actual. |
| [android](../../android/app/src/main/java/com/example/catface/) | Aplicación Kotlin. `MainActivity` coordina HOME, voz, cámara y mando. `CatFaceView` dibuja el gato; `FaceOverlay` presenta los subtítulos. `DemoActivity` y `ShowcaseActivity` contienen las muestras. |
| [voz](../../legacy/voz/) | `nightly.py` y `nightly.html`: servicio y panel del ZTE. `sapi_timing.py`: lectura local. `subtitulos.py`: reconocimiento parcial y sincronización. `gemini.py`: IA opcional. |
| [firmware](../../firmware/README.md) | ESP32 y Arduino. Revisión de pines, parada, red y simulaciones. |
| [scripts](../../scripts/) | Comprobación local, empaquetado de las demos, simulaciones, medición y restauración del ZTE. |
| [src](../../legacy/src/) | Aplicación web separada, con FastAPI, React/Vite y proveedores de IA. |
| [docs/nightly](../nightly/README.md) | Comparación visual, capturas del ZTE, GIF y mediciones. |
| [docs/web](../web/BOBIK_CONTINUITY.md) | Continuidad, decisiones, tareas y problemas de la aplicación web. |
| [docs/historico](./) y [versiones](../../legacy/versiones/) | Plan inicial, prototipo WebView, guía 1.1 y versiones antiguas. |
| [docs/PORTABILITY](../PORTABILITY/README.md) | Despliegue de la aplicación web. Consulta también [despliegue privado](../despliegue-privado.md). |

**Entrega local:** en la carpeta superior están `00-INICIO.html`, `APK/`, `BOBIK-Demo.html` y `BOBIK-Vistas.html`. `bobik-android/` es una copia anterior; la copia de trabajo es `bobik-compilar/`. Edita la cara web en [el recurso de Android](../../android/app/src/main/assets/cara_combinada.html) y regenera los dos HTML con `python scripts/empacar_vistas.py`. Los HTML sueltos de la raíz de este repositorio son los prototipos originales.

**Verificación sin red:** `python scripts/verificar_proyecto.py` comprueba rutas, puertos, versión, HTML y archivos entregados. Añade `--pruebas` para ejecutar voz, backend, frontend, mando y firmware con las dependencias locales. Para compilar Android, consulta la [guía](INICIO_RAPIDO_WINDOWS.md#6-compilar-y-diagnosticar).

**Compatibilidad:** `BOBIK_LIVE.bat` corresponde a Live 8766 y `voz_pc.bat` al sistema 8765. Los servidores anteriores 8767 y 8768 pueden coexistir. Evita guardar configuraciones en la instancia antigua de Nightly. Las claves, `local.properties`, `secrets.h`, bases de datos y entornos virtuales son locales.

## Aplicación web independiente

### Ejecución en Windows

```powershell
# Desde bobik-compilar, solo al preparar una instalación nueva
.\scripts\install.ps1
# Backend 8001
.\scripts\start.ps1
# En una segunda consola desde bobik-compilar, frontend 3000
npm.cmd --prefix legacy/src/frontend run dev
```

Abre `http://127.0.0.1:3000`. `start_all.bat` agrupa el arranque web y puede instalar dependencias e iniciar Ollama. Para la voz del ZTE basta `BOBIK_SERVER.bat`.

### Endpoints principales del backend web

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/api/health` | GET | Estado del servicio |
| `/api/setup` | GET | Estado de configuración |
| `/api/setup/save` | POST | Guardar configuración |
| `/api/providers` | GET/POST | Listar/agregar proveedores de IA |
| `/api/chat` | POST | Conversación por streaming (SSE) |
| `/api/chat/reset` | POST | Reiniciar conversación |
| `/api/chat/history` | GET | Historial de una sesión |
| `/api/memory/{key}` | GET/POST/DELETE | Memoria persistente clave-valor |
| `/api/system/diagnostic` | GET | Diagnóstico del sistema |
| `/api/tools` | GET | Herramientas del sistema |
| `/api/tools/{name}/execute` | POST | Ejecutar herramienta |
| `/api/nim/models` | POST | Listar modelos de NVIDIA NIM |
| `/api/nim/test` | POST | Probar inferencia de NVIDIA NIM |

### Requisitos del panel web

- Python 3.11+
- Node.js 18+
- Ollama o una clave de API de NVIDIA NIM (opcional)

---

[Decisiones](../web/BOBIK_DECISIONS.md) · [Tareas](../web/BOBIK_TASKS.md) · [Problemas conocidos](../web/BOBIK_KNOWN_ISSUES.md) · [Pruebas históricas](../web/BOBIK_TEST_STATUS.md)
