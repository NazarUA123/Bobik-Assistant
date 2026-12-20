# .opencode/skills/bobik-restart/SKILL.md

# Skill: bobik-restart

## Objetivo

Reiniciar la sesión de BOBIK, eliminando el historial y liberando memoria y VRAM.

## Uso

En el frontend, hacer un `POST` a `http://localhost:8000/chat/reset`.

Respuesta: `{"status": "reset"}`.

## Implementación en el backend

- Añadir endpoint `POST /chat/reset`.
- Eliminar registros de la tabla `chat_history` para la sesión actual.
- Enviar respuesta de confirmación.

## Consideraciones

- Si se está usando GPU, esta operación no libera VRAM automáticamente; el modelo de Ollama mantiene su caché.
- No afecta a la memoria de la base de datos SQLite.
