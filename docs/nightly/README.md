# BOBIK · Informe visual de la versión 2.5

[Guía de uso histórica](../historico/INICIO_RAPIDO_WINDOWS.md) · [Informe funcional histórico](../historico/NIGHTLY_REPORT.md) · [Abrir las vistas del servidor antiguo](http://127.0.0.1:8769/cara?vistas=1) · [Ver la secuencia sin animación](anim-voice-review.jpg)

![Secuencia de muestra de la demo web: escucha, lectura y mensajes](bobik-voz.gif)

## Del reposo a la conversación

Se analizó la secuencia entre 12,3 y 13,1 s del [corto de Costa Creates](https://www.youtube.com/shorts/HSPuU272384) y las previsualizaciones públicas del [vídeo largo](https://www.youtube.com/watch?v=ss5zNRgYN3Q). El parpadeo precede al desplazamiento lateral y el texto ocupa el espacio libre. Los tiempos de BOBIK se adaptaron al ZTE. El gato conserva su silueta, bigotes, pupilas, sueño y las 11 expresiones de la base `385ee00`.

| Estado | Cambio visible | Evidencia |
|---|---|---|
| Reposo | Fondo tinta, hora y fecha, conexión y batería en los bordes. | [Inicio actual](zte25-demo.png) · [versión anterior](zte-nativo.png) · [sueño](visual-dormido.png) |
| Escucha | Orejas arriba, ondas sensibles a la intensidad y transcripción que crece por fragmentos. | [Ejemplo simulado del ZTE](zte25-vista-1.png) |
| Respuesta | El gato se aparta, inclina la cabeza, asiente y alterna mirada atenta y risueña. La palabra activa mantiene su tamaño y cambia de color. | [Expresión risueña de la demo](zte25-vista-2.png) · [lectura anterior](zte-texto-hablando.png) |
| Voz real de Windows | El texto sigue el audio de Helena, incluidos los silencios. | [Inicio](zte25-read-1.png) · [mitad](zte25-read-2.png) · [final](zte25-read-4.png) · [reproductor del PC](panel-subtitulos.png) |
| Vistas | Aparecen las filas y los mensajes por turnos; la ruta se dibuja, las barras crecen y la foto se acerca suavemente. | [Mosaico web](vistas-25.jpg) · [vertical](vistas-25-vertical.jpg) · [ajustes con ratón](zte25-menu.png) |

El GIF corresponde a una demostración silenciosa con datos ficticios. Las pantallas de escucha y respuesta simulan una conversación. En la aplicación principal, los gestos siguen la intensidad de la voz y las pausas, sin inferir emociones por el significado de la frase. El texto de entrada es provisional: el reconocimiento puede corregirlo. Las capturas físicas de las 15 vistas y la lectura son de 2.5.0. La revisión 2.5.1 mantiene el diseño y corrige la continuidad del temporizador y la liberación de la cámara.

![Las 15 vistas recorridas en el ZTE, 1280 por 720](zte25-vistas.jpg)

## Rendimiento en el ZTE

Muestras de unos tres segundos con `scripts/zte-rendimiento.ps1`. La CPU es porcentaje de un núcleo, y PSS reparte la memoria compartida. Estas medidas cortas dependen de la cámara, la pantalla y el historial de navegación; no estiman la autonomía.

| Versión y estado | CPU | Memoria PSS |
|---|---:|---:|
| 2.2.2 despierto | 81–84 % | ≈66 MiB |
| 2.3.0 despierto | 27–37 % | ≈53 MiB |
| 2.5.0 demo | 59 % | 53–56 MiB |
| 2.5.0 principal tras las 15 vistas | 27 % | 81–82 MiB |
| 2.5.1 principal tras inactividad | 19 % | 73–74 MiB |

El consumo de memoria tras recorrer la demo es mayor que en la pantalla de inicio de 2.3.0. Queda por medir la evolución durante varias horas. Se respetan las preferencias de movimiento reducido para las nuevas transiciones. El Canvas de la demo web deja de pedir fotogramas cuando desaparece el gato y los paneles nativos terminan la entrada en unos 600 ms.
