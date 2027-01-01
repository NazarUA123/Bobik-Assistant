# Implementaciones anteriores de BOBIK

Esta carpeta conserva el código y los prototipos anteriores. El producto actual está en [server2](../server2/README.md) y [android](../android/); para instalarlo utiliza [la guía del portátil](../docs/LAPTOP_QUICKSTART.md) y los instaladores de la raíz.

## Mapa

| Ruta | Contenido conservado |
|---|---|
| [src/backend](src/backend/) | Backend anterior FastAPI, puerto 8001, almacenamiento y pruebas propias. |
| [src/frontend](src/frontend/) | Interfaz React/Vite de ese backend; su puerto 3000 puede coincidir con Server 2. |
| [voz](voz/) | Live, Nightly y utilidades de voz anteriores; dependen de Windows y de una instalación externa de BOBIK_VOICE. |
| [versiones](versiones/) | Copias v0.1 y v0.2 con estructura de su época. |
| [cara_combinada.html](cara_combinada.html), [index.html](index.html), [paint.html](paint.html) | Demos y prototipos HTML originales. El asset vigente del gato está en `android/app/src/main/assets/`. |
| [dibujo-cara-gato.txt](dibujo-cara-gato.txt) | Dibujo original de referencia. |
| [start_all.bat](start_all.bat), [voz_pc.bat](voz_pc.bat) | Arranque del antiguo backend `src`, con entorno `legacy/.venv/`. |
| [BOBIK_LIVE.bat](BOBIK_LIVE.bat), [BOBIK_SERVER.bat](BOBIK_SERVER.bat) | Arranque de Live y Nightly antiguos con `BOBIK_VOICE_DIR`. |
| [desplegar_servidor.sh](desplegar_servidor.sh) | Despliegue SSH histórico de Android, con configuración externa; [detalle](../docs/despliegue-privado.md). |

## Rutas y ejecución histórica

Antes de la reorganización, este contenido estaba en la raíz del repositorio. Los documentos antiguos que mencionan `src/`, `voz/`, `versiones/` o los BAT se refieren ahora a esta carpeta. Las instrucciones y resultados de aquellas versiones se conservan en [docs/historico](../docs/historico/), [docs/web](../docs/web/) y [docs/nightly](../docs/nightly/).

Los instaladores históricos siguen en `scripts/` para conservar sus puntos de entrada. Desde la raíz, `scripts/install.ps1` o `bash scripts/install.sh` preparan exclusivamente `legacy/src/`, usando `legacy/.venv/`. `scripts/start.ps1` y `bash scripts/start.sh` arrancan ese backend desde `legacy/`; el frontend anterior se invoca desde la raíz con `npm --prefix legacy/src/frontend run dev`. Esos instaladores descargan dependencias: no los necesitas para usar Server 2. No ejecutes las dos interfaces en el mismo puerto.

Los BAT se ejecutan con su carpeta como directorio de trabajo y conservan sus relaciones con `src/` y `voz/`. Los módulos de voz resuelven el asset compartido de Android desde la raíz actual. `BOBIK_VOICE_DIR` debe señalar la instalación externa que corresponda. Las copias dentro de `versiones/` no se han adaptado ni certificado para ejecución; revisa sus rutas y requisitos antes de utilizarlas.

`scripts/verificar_proyecto.py` comprueba una entrega Nightly antigua, con APK y HTML que solo existían en aquel entorno local. No es una comprobación de la entrega 2.10.4 ni se debe usar como criterio de aprobación de Server 2.

La reorganización conserva archivos y adapta rutas; no acredita instalación ni arranque de estos servicios históricos. Se comprobaron sintaxis y referencias, sin lanzar servicios, instalar dependencias, abrir micrófonos ni ejecutar despliegues. Los datos, modelos, entornos y configuraciones locales siguen excluidos de la publicación.
