# BOBIK Assistant

![BOBIK — Tu compañero. A tu manera.](docs/media/bobik-poster.gif)

[Póster estático de alta resolución](docs/media/bobik-poster.png) · [Mapa de carpetas](docs/STRUCTURE.md)

Asistente del gato para Android y para PC con teclado y voz. Incluye servidor local, web LAN, Whisper/Piper, español y ucraniano, recetas, compra, avisos, Tiempo y conexión opcional de Google Calendar.

**Para continuar desde otro ordenador:** [guía rápida del portátil](docs/LAPTOP_QUICKSTART.md). **Para agentes:** lee [AGENTS.md](AGENTS.md), [estado](docs/PROJECT_STATE.md), [registro](docs/WORKLOG.md) y [próximos pasos](docs/NEXT_STEPS.md).

## Así se ve BOBIK

Capturas de la interfaz actual, a resolución alta, con datos de **demostración** y sin conversaciones ni ajustes privados. [Ver las cuatro capturas en tamaño completo](docs/media/screenshots/README.md).

| Inicio con el gato original | Voces española y ucraniana |
|---|---|
| ![Inicio web de BOBIK — demostración](docs/media/screenshots/01-web-inicio-demo.png) | ![Ajustes de voces y Guardar voz — demostración](docs/media/screenshots/04-voces-bilingues-demo.png) |

[No molestar: gato dormido morado](docs/media/screenshots/03-no-molestar-demo.png) · [Ayuda y teclado](docs/media/screenshots/02-web-ayuda-demo.png) · [Póster editable SVG](docs/media/bobik-poster.svg)

## Descargar la app Android

[Releases y APK](https://github.com/NazarUA123/Bobik-Assistant/releases/latest)

Entrega actual: **2.10.4-bilingual (26)**, APK **debug** para pruebas. En Releases se adjuntan la APK y `SHA256SUMS.txt`. La aplicación de voz necesita un PC servidor encendido y configurado. No se incluyen claves ni la configuración de un teléfono.

Una compilación debug hecha en otro ordenador puede tener otra firma. No desinstales una app con datos para solventarlo sin hacer antes una copia: prepara una firma de distribución estable si necesitas actualizaciones entre máquinas.

## Instalar en Windows

Requisitos: **Python 3.11–3.13**, **Node.js 20.19+, 22.12+ o 24** y conexión a Internet. Git es opcional si descargas el ZIP.

```powershell
git clone https://github.com/NazarUA123/Bobik-Assistant.git
cd Bobik-Assistant
.\install.bat -Full
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Para comprobar requisitos sin instalar: `.\install.bat -Full -Check`. Para elegir Python: `.\install.bat -Full -Python "C:\ruta\python.exe"`. El instalador crea el entorno del proyecto; no instala Python o Node globalmente.

Abre **http://localhost:3000** en el PC servidor. Elige tu proveedor/modelo en Ajustes y guarda tu propia clave si corresponde. Las credenciales Windows usan DPAPI del usuario actual; no viajan con el repositorio.

## Instalar en Linux

```bash
git clone https://github.com/NazarUA123/Bobik-Assistant.git
cd Bobik-Assistant
bash install.sh --full --check
bash install.sh --full
```

El instalador raíz prepara **server2**, el producto actual. Lee [instalación y arranque](docs/INSTALLER_DELIVERY.md) para arrancarlo. Linux no dispone todavía del adaptador seguro equivalente a DPAPI: **guardar claves externas, Google OAuth y pasarela HTTPS no están soportados allí**. Puede usarse Ollama sin clave; no se afirma paridad con Windows ni una instalación Linux completa comprobada. Los scripts bajo `scripts/install.sh` y `scripts/start.sh` pertenecen al servidor antiguo.

## Descargar modelos de voz

Para un **Celeron con Linux Mint y 4 GB**, usa [BOBIK Lite](docs/LITE.md): `bash install.sh --lite`, después `bash scripts/start-lite.sh`. Whisper tiny multilingüe y Piper x_low español/ucraniano, unos120 MB de modelos; web y API en un único proceso local. La precisión es menor y falta probar rendimiento en ese hardware.

Para trasladar tus ajustes, claves y modelos en un USB, consulta [la migración privada](docs/USB_MIGRATION.md). Tus datos personales no forman parte de este repositorio.

Desde `server2`, después de instalar con `-Full` o `--full`:

```powershell
.\.venv\Scripts\python.exe scripts\download_models.py --whisper --piper --piper-spain-female --piper-ukrainian-voices
```

En Linux usa `.venv/bin/python scripts/download_models.py` con los mismos argumentos. Es una descarga explícita y considerable; no se suben modelos a GitHub. La activación por palabra utiliza además la configuración/modelo de wakeword descritos en la [guía de manos libres](docs/MANOS_LIBRES_MOVIL.md).

En Ajustes → Voz local elige **Voz española** y **Voz ucraniana**, pulsa **Guardar voz** y prueba cada idioma. Ucraniano: **Tetiana HIGH**, **Mykyta HIGH**, **Lada MEDIUM** y voz clásica. Las preferencias se crean en tu instalación.

## Teclado y móvil

| Control web | Acción |
|---|---|
| F2 | Escuchar / enviar captura |
| F3 | Escribir |
| F4 | Manos libres |
| F8 | Detener |
| F9 | No molestar / despertar |
| F1 | Ayuda |
| Esc / Alt+Inicio | Inicio |
| Alt+1…7 | Secciones |

En Android, ambos botones de volumen juntos alternan **No molestar**, con micrófono apagado y gato dormido morado. Volumen+ escucha; volumen− detiene; mantener volumen− vuelve al inicio. Si la pantalla está apagada, enciéndela primero.

La administración escucha solo en localhost. El acceso desde otro equipo requiere configurar/emparejar la pasarela LAN y confiar en el certificado propio de ese servidor; no se publican certificados privados ni tokens. La agenda Android mantiene datos locales independientes de la web. [Guía de la IA e idiomas](server2/docs/GUIA_IA_BOBIK.md).

## Estructura y estado real

- `server2/`: servidor y web actuales; `android/`: app móvil; `firmware/`: ESP32.
- `legacy/`: implementaciones anteriores y demos conservadas como referencia.
- `docs/`: instrucciones, historial, pruebas y siguientes tareas.

La guía enseña al modelo cómo usar BOBIK; no cambia sus pesos. Nemotron Ultra y edición autónoma de app/servidor siguen pendientes. Google requiere configuración OAuth y consentimiento propios. La generación de recetas ucranianas con el modelo real todavía puede fallar y se rechaza si el idioma es incorrecto. Consulta [estado y comprobaciones](docs/PROJECT_STATE.md) antes de dar una función por validada.

La publicación contiene las fuentes, instaladores y documentación. Se excluyen conversaciones, bases de datos, claves, registros, modelos, entornos y compilaciones. La APK se entrega por Releases. El README anterior queda conservado como [referencia histórica](docs/historico/README_PRE_PUBLICACION.md).
