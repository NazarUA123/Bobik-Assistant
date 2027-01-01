"""Servicio LAN de voz. No publica el panel de administración."""
import asyncio
import secrets
from ipaddress import IPv4Address

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .main import get_active_provider
from .voice.stt import transcribe_pcm

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
pair_code = str(secrets.randbelow(90_000_000) + 10_000_000)


def answer(messages):
    provider = get_active_provider()
    if provider is None:
        raise ValueError('Configura un proveedor en el PC')
    chunks = []
    for chunk in provider.chat(messages, max_tokens=512):
        if chunk.startswith('Error:'):
            # Un fallo tras recibir texto parcial tampoco es un turno válido.
            chunks = [chunk]
            break
        chunks.append(chunk)
    result = ''.join(chunks).strip()
    if result.startswith('Error:'):
        if '404' in result:
            raise ValueError('El modelo de IA configurado no está disponible (404). Selecciona otro en el PC.')
        if '403' in result or '401' in result:
            raise ValueError('El proveedor de IA denegó el acceso. Revisa la autorización en el PC.')
    if not result or result.startswith('Error:'):
        raise ValueError('El proveedor no pudo responder')
    return result


@app.websocket('/ws/voice')
async def voice(socket: WebSocket):
    await socket.accept()
    history = []
    try:
        token = await asyncio.wait_for(socket.receive_text(), 8)
        if not secrets.compare_digest(token.encode(), pair_code.encode()):
            await socket.close(code=1008)
            return
        await socket.send_json({'type': 'connected'})
        while True:
            pcm = await socket.receive_bytes()
            try:
                text = await asyncio.to_thread(transcribe_pcm, pcm)
                if not text:
                    raise ValueError('No se detectó voz. Inténtalo de nuevo.')
                await socket.send_json({'type': 'transcription', 'text': text})
                user = {'role': 'user', 'content': text}
                prompt = {'role': 'system', 'content': 'Eres Bobik. Responde brevemente en español para lectura en voz alta.'}
                result = await asyncio.to_thread(answer, [prompt, *history, user])
                history = [*history, user, {'role': 'assistant', 'content': result}][-12:]
                await socket.send_json({'type': 'ai_response', 'text': result})
            except (ValueError, RuntimeError) as exc:
                await socket.send_json({'type': 'error', 'text': str(exc)})
            except Exception:
                await socket.send_json({'type': 'error', 'text': 'Error procesando la voz'})
    except WebSocketDisconnect:
        return
    except (KeyError, asyncio.TimeoutError):
        await socket.close(code=1003)


if __name__ == '__main__':
    import uvicorn
    import sys
    host = IPv4Address(sys.argv[1] if len(sys.argv) > 1 else input('IPv4 local del PC en la red del móvil: ').strip())
    if not host.is_private or host.is_unspecified or host.is_multicast:
        raise SystemExit('Selecciona una dirección local de una red privada de confianza')
    print(f'En Android pulsa PC. IP: {host}  Código: {pair_code}', flush=True)
    uvicorn.run(app, host=str(host), port=8766, ws_max_size=960000)
