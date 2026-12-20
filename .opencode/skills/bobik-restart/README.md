# .opencode/skills/bobik-restart/README.md

Esta skill permite reiniciar el chat (resetear la sesión y liberar VRAM) desde el cliente.

En el frontend, basta con enviar una petición POST a `/chat/reset`.

El backend elimina la historia de la sesión actual y devuelve un mensaje de confirmación.
