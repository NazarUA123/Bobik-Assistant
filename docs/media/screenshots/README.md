# Capturas actuales de BOBIK

Capturadas el 1 de enero de 2027 desde el código actual de `server2/frontend`, con Chrome y Playwright. Son **demostraciones de la interfaz real con respuestas de API simuladas y limpias**. El rótulo «DEMOSTRACIÓN» aparece en las imágenes. No acreditan una conexión real, voces instaladas en otro equipo ni pruebas físicas.

| Captura | Contenido | Resolución PNG |
| --- | --- | --- |
| [01-web-inicio-demo.png](01-web-inicio-demo.png) | Web de casa, inicio con el gato original, accesos y controles de voz. | 3840 × 2160 |
| [02-web-ayuda-demo.png](02-web-ayuda-demo.png) | Ayuda de teclado y voz de la web actual. | 3840 × 2160 |
| [03-no-molestar-demo.png](03-no-molestar-demo.png) | No molestar con el gato morado dormido. | 3840 × 2160 |
| [04-voces-bilingues-demo.png](04-voces-bilingues-demo.png) | Panel de voces español/ucraniano, Tetiana seleccionada como ejemplo y cuatro opciones ucranianas en la lista. | 1608 × 1428 |

Se utilizó una sesión nueva de navegador, sin conversaciones, recetas, compra, agenda, credenciales ni datos personales. Todas las solicitudes `/api/` se interceptaron antes de llegar al servidor. No se inició el backend, no se guardaron preferencias, no se abrió el micrófono y no se generó ni reprodujo audio. El panel de voces está recortado para excluir proveedores y emparejamiento.

Reproducción: con el frontend accesible en `http://localhost:3000`, ejecutar desde `server2/frontend`:

```text
node tests/publication-screenshots.mjs
```

El script usa un viewport de 1920 × 1080 con escala 2; para el panel de voces amplía la altura y recorta la sección. [capture-report.json](capture-report.json) registra fecha, origen y comprobaciones. La captura pasó sin errores JavaScript y sin peticiones de modificación.
