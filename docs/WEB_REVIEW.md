# Revisión web BOBIK

Ámbito: `server2/frontend`. Se conservaron los cambios previos del proyecto y la configuración real del usuario.

## Correcciones

- La carga del historial de una conversación bloquea envío y reintento hasta que termina. Un contador descarta respuestas de selecciones antiguas, incluidos sus errores.
- Un bloqueo inmediato impide dobles envíos y navegación durante generación y recuperación final del historial. El estado ocupado se libera después de recuperar mensajes y lista de conversaciones.
- Las actualizaciones de la lista de conversaciones descartan resultados antiguos que lleguen fuera de orden.
- Los controles de voz esperan la carga del estado local. La grabación también requiere STT disponible.
- La reproducción comparte un controlador que cancela solicitudes pendientes y pausa audio anterior. Cada URL temporal se libera al terminar, sustituir, cancelar, desmontar o fallar la reproducción. Desactivar voz cancela TTS pendiente antes de guardar preferencias.
- NVIDIA NIM muestra acceso a https://build.nvidia.com y la URL https://integrate.api.nvidia.com/v1. Se explica que el catálogo es público y no valida credenciales ni consume inferencia. El descubrimiento conserva estado pendiente. Solo el evento de respuesta completada actualiza la conexión del proveedor utilizado como válida.
- El selector de voces instaladas muestra el identificador, la variante regional y la calidad indicada por el nombre del modelo; ordena HIGH primero y conserva la selección actual hasta guardar. No atribuye género a los modelos. Si no hay voces instaladas, el selector lo indica y queda deshabilitado; introducir un ID manual no descarga modelos.

## Verificación

Ejecutado desde `server2/frontend`:

```powershell
npm run build
npm test
```

Resultado: compilación TypeScript/Vite correcta; 9 pruebas correctas (incluidas 5 regresiones de navegador). Chromium real sin interfaz comprueba controles antes de recibir estado, bloqueo al cargar historial, bloqueo al recuperar historial después de SSE, cancelación de TTS pendiente, liberación de URL si play() falla, estado pendiente de NVIDIA tras consultar modelos y selección explícita de voz con calidad, variante regional, guardado y estado sin voces instaladas.

Las pruebas sirven únicamente `dist` en un puerto local efímero y sustituyen todas las rutas `/api/` con datos sintéticos. Bloquean peticiones externas. No leen claves, no llaman a los servidores reales de los puertos 3000/8000, no guardan preferencias del usuario y no generan archivos audiovisuales. El objeto Audio se sustituye durante las pruebas. Se necesita Chrome instalado; `BOBIK_TEST_CHROME` permite indicar otra ruta. Reconstruir con `npm run build` antes de ejecutar pruebas de navegador, pues verifican `dist`.

## Límites

La prueba usa respuestas simuladas: no acredita credenciales NVIDIA reales, cuotas, calidad de modelos, hardware de micrófono ni disponibilidad de Whisper/Piper. No se realizó inferencia de pago. La publicación final del estado e historial requiere también la corrección de persistencia antes de eventos terminales en backend.
