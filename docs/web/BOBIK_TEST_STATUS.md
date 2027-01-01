# BOBIK web · Registro histórico de pruebas

Resultados de la revisión histórica: [informe funcional Nightly](../historico/NIGHTLY_REPORT.md). Las rutas `src/` de este documento pertenecen ahora a `legacy/`; estos resultados no validan el producto actual.

| Prueba | Estado | Notas |
|--------|--------|-------|
| `test_health` | ✅ PASS | `/health` responde OK |
| `test_reset` | ✅ PASS | `/chat/reset` funciona |
| `test_setup` | ✅ PASS | `/setup` responde correctamente |
| `test_provider` | ✅ PASS | `OllamaProvider` funciona |
| `test_stt` | ✅ PASS | STT con Vosk (fallback si no hay modelo) |
| `test_tts` | ✅ PASS | TTS con Piper (fallback si no hay binario) |
| Chat con proveedor | ⏳ Pendiente | Requiere Ollama o NVIDIA NIM corriendo |
| Chat con NVIDIA NIM | ⏳ Pendiente | Requiere API key válida |
| Pruebas end-to-end (navegador) | ⏳ Pendiente | Pendiente |
