# docs/PORTABILITY/WINDOWS_PORTING.md

## Portado a Windows 10 (actualizado)

1. **Instalar dependencias** (en entorno virtual):
   ```powershell
   python -m venv venv_bobik
   .\venv_bobik\Scripts\Activate.ps1
   pip install -r src\backend\requirements.txt
   ```
2. **Descargar modelos de voz**:
   - Vosk español: `vosk-model-es-0.22.zip` → `models/vosk-model-es-0.22`.
   - Wake‑word: modelo pickle compatible con openWakeWord.
3. **Configurar `.env`** con rutas y GPU (GPU_SELECTION=1). 
4. **Ejecutar backend**:
   ```powershell
   uvicorn src.backend.main:app --reload
   ```
5. **Probar con `curl`** como se muestra en la documentación.

---

### Notas de compatibilidad

- Los módulos de voz usan bibliotecas de Windows (`pywin32`, `piper.exe`).
- Asegúrate de que `piper.exe` esté en el PATH o en la raíz del proyecto.
- Si el modelo de wake‑word no funciona, verifica que el archivo .pickle
  sea válido y que `openWakeWord` esté instalado.
