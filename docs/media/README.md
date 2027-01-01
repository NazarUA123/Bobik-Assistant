# Material visual de BOBIK

## Póster

- `bobik-poster.svg`: original vectorial editable, lienzo 2560 × 1440 (16:9).
- `bobik-poster.png`: exportación de 2560 × 1440, para mostrar en GitHub y compartir.
- Lema: «Tu compañero. A tu manera.»

El gato reproduce en SVG la geometría del personaje propio usado por `server2/frontend/src/WebApp.tsx` mediante `server2/frontend/public/bobik-original.html`: orejas triangulares, cara elíptica azul sobre fondo negro, ojos blancos con pupilas negras y dos brillos, nariz ovalada, boca y tres bigotes por lado. Se añade únicamente un acabado de iluminación al azul original. No se emplean personajes externos, fotografías, logotipos de terceros, fuentes remotas ni imágenes generadas por servicios externos. Los iconos son trazos originales del póster. La composición es una pieza promocional, no una captura de pantalla del producto.

Para regenerar el PNG con las herramientas ya presentes en el proyecto:

```powershell
node scripts/render_poster.mjs
```

El render usa Google Chrome instalado en Windows y Segoe UI; puede indicarse otra ruta mediante `BOBIK_BROWSER_PATH`. El SVG declara Arial como alternativa. El PNG conserva el aspecto exportado sin depender de las fuentes del lector.
