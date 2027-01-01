# Material visual de BOBIK

## Póster

- `bobik-poster.svg`: original vectorial editable, lienzo 2560 × 1440 (16:9).
- `bobik-poster.png`: exportación de 2560 × 1440, para mostrar en GitHub y compartir.
- `bobik-poster.gif`: versión animada compatible con el README de GitHub, 1280 × 720, 48 fotogramas a 10 fps, bucle de 4,8 segundos y aproximadamente 3,49 MiB.
- `bobik-poster-frames.png`: hoja de tres momentos decodificados del GIF para revisar reposo, parpadeo y respiración.
- Lema: «Tu compañero. A tu manera.»

El gato reproduce en SVG la geometría del personaje propio usado por `server2/frontend/src/WebApp.tsx` mediante `server2/frontend/public/bobik-original.html`: orejas triangulares, cara elíptica azul sobre fondo negro, ojos blancos con pupilas negras y dos brillos, nariz ovalada, boca y tres bigotes por lado. Se añade únicamente un acabado de iluminación al azul original. No se emplean personajes externos, fotografías, logotipos de terceros, fuentes remotas ni imágenes generadas por servicios externos. Los iconos son trazos originales del póster. La composición es una pieza promocional, no una captura de pantalla del producto.

Para regenerar el PNG con las herramientas ya presentes en el proyecto:

```powershell
node scripts/render_poster.mjs
```

El render usa Google Chrome instalado en Windows y Segoe UI; puede indicarse otra ruta mediante `BOBIK_BROWSER_PATH`. El SVG declara Arial como alternativa. El PNG conserva el aspecto exportado sin depender de las fuentes del lector.

Para regenerar únicamente la animación y su hoja de revisión:

```powershell
node scripts/render_poster.mjs --gif
```

La animación mantiene fijo todo el texto. Solo el gato respira y parpadea, con una variación tenue del halo azul. El primer fotograma funciona como póster estático. El exportador usa una paleta común de 256 colores, tramado suave para los degradados, recorte de las regiones que cambian y codificación GIF sin instalar dependencias. Después comprueba la decodificación de los 48 fotogramas con Chrome. No modifica el PNG ni el SVG originales; no contiene audio.
