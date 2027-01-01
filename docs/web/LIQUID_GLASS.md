# Liquid Glass y temas web

## Referencias consultadas

- [Liquid Glass — Apple Developer](https://developer.apple.com/documentation/technologyoverviews/liquid-glass)
- [Adopting Liquid Glass — Apple Developer](https://developer.apple.com/documentation/technologyoverviews/adopting-liquid-glass)
- [Materials — Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/materials)
- [Glass.clear — SwiftUI](https://developer.apple.com/documentation/swiftui/glass/clear)

Apple presenta el material como una capa funcional de navegación y controles, con profundidad, translucidez y formas redondeadas. Recomienda evitar acumular cristales, conservar una jerarquía clara, comprobar ambos temas y adaptar transparencia, movimiento y contraste a las preferencias de accesibilidad.

## Implementación en BOBIK

Adaptación web con CSS, inspirada también en la imagen aportada: fondo ambiental azul grisáceo con luz cálida, marco translúcido, bordes iluminados, lateral de conversaciones, burbujas con profundidad y campo de mensaje redondeado. No usa los efectos nativos exclusivos de SwiftUI/AppKit ni una captura como fondo.

En **Ajustes → Apariencia**, tanto en la administración como en la web de casa:

- Estilo **Liquid Glass** o **Clásico**.
- Tema **Claro · Blanco** u **Oscuro**, independiente del estilo.
- **Reducir transparencias** para superficies opacas.

Los cambios se guardan automáticamente en `localStorage`, clave `bobik-appearance-v1`, solo en el navegador y origen actuales. Las pestañas del mismo origen reciben los cambios. No se guardan credenciales. Si el almacenamiento falla, el cambio funciona durante la sesión y el aviso explica que no se ha guardado. Primera visita: Liquid Glass claro.

Los controles nativos permiten Tab, Espacio y flechas en los grupos de opciones. Hay foco visible y colores propios de ambos temas. Se respetan `prefers-reduced-motion`, `prefers-reduced-transparency`, `prefers-contrast` y colores forzados. Cuando no existe `backdrop-filter`, las superficies son sólidas.

Archivos: `server2/frontend/src/components/AppearanceSettings.tsx`, `src/appearance.css`; integración en `main.tsx`, `App.tsx` y `WebApp.tsx`. La selección no modifica ajustes de voz, modelos, servidor ni Android.

## Refracción y elasticidad

`LiquidGlassEffects.tsx` y `liquid-glass.css` añaden lentes a la barra de escritura, al dock LAN, a los paneles de ajustes y a los interruptores. Un mapa de desplazamiento sigue el borde redondeado de cada superficie y deforma los píxeles del fondo mediante SVG `feDisplacementMap`; las letras y el cursor quedan fuera del filtro. Los reflejos siguen el puntero. Chromium aplica la refracción del backdrop; otros navegadores conservan el material translúcido cuando no soportan este filtro.

La presión y el foco animan la escala con un resorte amortiguado. Los interruptores mantienen el input nativo, con una pieza de cristal que se estira al pulsar y rebota al cambiar; Espacio y la etiqueta siguen activándolos. Los deslizadores comparten el acabado y se ensanchan durante la interacción. La reducción de movimiento desactiva los resortes; reducir transparencias desactiva la refracción. No se abre el micrófono ni se cambian preferencias de voz al probar estos efectos.

`ResizeObserver` ajusta las lentes al tamaño de cada elemento. Los mapas tienen resolución limitada y las animaciones solo usan frames mientras se mueven. Al salir de una vista se liberan sus filtros; al elegir Clásico se eliminan los efectos, observadores y listeners.

Comprobado en navegador: filtro de refracción presente, interruptores de 56 × 33 px, activación con Espacio, curva con sobrepaso y retorno, temas claro/oscuro, y limpieza completa al pasar a Clásico. Compilación TypeScript/Vite y suite existente de chat, voz y LAN.

## Transparencia y documentación de Apple

La guía Materials distingue `regular` (desenfoque y luminosidad para mantener texto legible) de `clear` (alta translucidez para controles sobre fondos visualmente ricos, como fotos o vídeos). Desaconseja usar Liquid Glass en todo el contenido o acumular capas. Para `clear`, Apple pide proteger la legibilidad; la guía menciona una capa oscura de 35 % sobre fondos brillantes y el ejemplo de SwiftUI usa `.black.opacity(0.3)`. Son ejemplos para ese contexto; no especifican una fórmula CSS universal.

BOBIK conserva una interpretación de `regular` en sus ajustes y controles de texto. Se reducen el tinte de la ventana y el brillo blanco, se elimina el desenfoque global que se acumulaba con el de cada control y se concentra el material en una sola capa visual detrás de las letras. Los campos de ajustes también dejan pasar el ambiente. Las piezas móviles de los interruptores son más translúcidas. Los colores del texto y la elasticidad se conservan.

Los valores CSS son decisiones propias de esta adaptación web, no parámetros publicados por Apple. La preferencia de reducir transparencias, el contraste aumentado, los colores forzados y el navegador sin soporte de backdrop mantienen superficies opacas.

## Burbuja independiente en cada botón

Todos los botones de administración y web LAN tienen su propia cápsula de cristal, reflejo, lente y resorte. Incluye navegación, conversaciones, iconos pequeños, sugerencias, controles de voz y botones de ajustes. La capa que oscurece el fondo al abrir el menú móvil no se convierte en burbuja. Se conservan los colores de las acciones principales y los indicadores de selección.

Cada control reinicia localmente las variables del material para no heredar la deformación de su panel. El puntero desplaza su reflejo y produce un pequeño estiramiento; la presión, la liberación y el foco de teclado tienen respuesta elástica. Los botones deshabilitados conservan su estado. Las lentes de los botones se crean solo cerca de la zona visible y se liberan al salir de ella, mediante `IntersectionObserver`, para limitar el coste de historiales largos.

La elasticidad se intensifica con un resorte menos amortiguado, mayor estiramiento al pasar el puntero y más deformación al pulsar. La liberación añade un impulso para que también se aprecie en clics breves. Los interruptores rebotan durante 950 ms y sus piezas se ensanchan al mantenerlos pulsados. Los deslizadores tienen resorte propio, sin deformar su panel al arrastrarlos. Las tarjetas grandes usan amplitudes menores para conservar la lectura. La reducción de movimiento desactiva estas deformaciones.

## Revisión de animaciones y escritura

La deformación se aplica a la capa visual: las zonas de clic de los botones, las letras, el cursor de texto y las coordenadas nativas de los deslizadores permanecen fijas. El resorte se integra en pasos de hasta 1/120 s para conservar su comportamiento con diferentes frecuencias de pantalla. Cancelar un gesto, ocultar la pestaña o perder el foco de la ventana limpia los estados de presión; enfocar un botón que ya se está pulsando evita un segundo impulso.

`TypingMessage.tsx` muestra progresivamente las respuestas nuevas en administración y LAN. Agrupa caracteres con `Intl.Segmenter` para respetar emoji, acentos y ucraniano; limita el renderizado a 25 actualizaciones por segundo y adapta la velocidad a las ráfagas. Añade cursor e indicador de escritura. Al completar, cancelar o fallar la generación muestra inmediatamente todo el texto recibido. El historial se muestra completo y no reproduce la animación. El texto original sigue siendo la fuente para copiar, guardar y leer en voz alta.

Al escribir en la barra aparece un pulso breve del cristal. Con reducción de movimiento se desactivan pulsos, resortes y escritura progresiva; el texto recibido aparece directamente. En la administración, el desplazamiento sigue el crecimiento de la respuesta mientras se lee el final, y deja de seguirlo al subir a mensajes anteriores.

`tests/animation.test.mjs` utiliza únicamente APIs sintéticas y archivos compilados locales. Comprueba posiciones de clic durante el rebote, independencia del botón vecino, grafemas completos, finalización, cancelación, desplazamiento y reducción de movimiento.
