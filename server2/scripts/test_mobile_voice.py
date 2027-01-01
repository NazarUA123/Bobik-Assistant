"""Exercise phone-sized WAV -> wake -> STT -> optional configured chat -> Piper.

Uses a user-supplied local wake recording and generated spoken test text. Never
opens a microphone, plays sound, pairs a device or changes settings. This is a
server integration check, not a physical Android or independent wake benchmark.
"""
import argparse
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import time
import wave

import httpx
import numpy as np
from scipy.signal import resample_poly


def read_pcm(raw):
    with wave.open(io.BytesIO(raw), 'rb') as audio:
        if audio.getsampwidth() != 2:
            raise ValueError('Expected PCM16 WAV')
        samples = np.frombuffer(audio.readframes(audio.getnframes()), dtype='<i2').reshape(-1, audio.getnchannels()).mean(axis=1)
        rate = audio.getframerate()
    if rate != 16000:
        import math
        divisor = math.gcd(rate, 16000)
        samples = resample_poly(samples, 16000 // divisor, rate // divisor)
    return np.clip(samples, -32768, 32767).astype('<i2')


def wav(samples):
    out = io.BytesIO()
    with wave.open(out, 'wb') as audio:
        audio.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        audio.writeframes(samples.astype('<i2', copy=False).tobytes())
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default='http://127.0.0.1:8000')
    parser.add_argument('--wake-sample', type=Path, required=True)
    parser.add_argument('--chat', action='store_true', help='Make one real request to the configured provider')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    # This check is local only; remote phones authenticate through the TLS gateway.
    if args.base not in ('http://127.0.0.1:8000', 'http://localhost:8000'):
        parser.error('Use the local backend URL')
    result = {'created_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'server HTTP integration with recorded wake and synthetic spoken command; no physical phone'}
    with httpx.Client(base_url=args.base, timeout=120, trust_env=False) as client:
        client.get('/api/session').raise_for_status()
        state = client.get('/api/voice/wakeword/phone')
        state.raise_for_status()
        result['phone_wake'] = state.json()
        command_audio = client.post('/api/audio/tts', json={'text': 'Confirma con una frase corta que la voz está lista.'})
        command_audio.raise_for_status()
        word = read_pcm(args.wake_sample.read_bytes())
        command = read_pcm(command_audio.content)
        stream = np.concatenate((np.zeros(48000, dtype='<i2'), word, np.zeros(9600, dtype='<i2'), command, np.zeros(32000, dtype='<i2')))
        trigger_end = None
        start = time.perf_counter()
        for end in range(51200, len(stream) + 1, 10240):
            response = client.post('/api/voice/wakeword/detect', content=wav(stream[end - 51200:end]), headers={'Content-Type': 'audio/wav'})
            response.raise_for_status()
            detection = response.json()
            if detection['detected']:
                trigger_end = end
                result['wake_detection'] = detection
                result['trigger_at_seconds'] = end / 16000
                break
        if trigger_end is None:
            raise RuntimeError('The supplied recording did not trigger BOBIK')
        result['wake_http_elapsed_seconds'] = round(time.perf_counter() - start, 3)
        wake_end = result['wake_detection'].get('wake_end_ms')
        if not isinstance(wake_end, (int, float)) or not 0 <= wake_end <= 3200:
            raise RuntimeError('Update Server 2: the detector must return the command audio boundary')
        command_start = trigger_end - 51200 + round(wake_end * 16)
        capture = stream[command_start:min(len(stream), command_start + 240000)]
        start = time.perf_counter()
        response = client.post('/api/audio/stt', content=wav(capture), headers={'Content-Type': 'audio/wav'})
        response.raise_for_status()
        heard = response.json()['text']
        result['stt_seconds'] = round(time.perf_counter() - start, 3)
        result['transcription'] = heard
        match = re.search(r'^[\s,.!?:;¿¡-]*b[oó]b(?:ik|ic|i|by|y)\b[\s,.!?:;¿¡-]*', heard, re.I)
        text = (heard[match.end():] if match else heard).strip()
        if not text:
            raise RuntimeError('Whisper did not recognize a command after BOBIK')
        result['confirmed_command'] = text
        if args.chat:
            start = time.perf_counter()
            answer = ''
            done = False
            with client.stream('POST', '/api/chat', json={'message': text}) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line.startswith('data: '):
                        continue
                    event = json.loads(line[6:])
                    if event.get('type') == 'delta':
                        answer += event.get('text', '')
                    if event.get('type') == 'done':
                        done = True
                    if event.get('type') in ('error', 'cancelled'):
                        raise RuntimeError('Configured chat did not finish')
            if not done or not answer.strip():
                raise RuntimeError('Configured chat returned no completed answer')
            result['chat_seconds'] = round(time.perf_counter() - start, 3)
            result['answer'] = answer
            start = time.perf_counter()
            audio = client.post('/api/audio/tts', json={'text': answer[:5000]})
            audio.raise_for_status()
            result['tts_seconds'] = round(time.perf_counter() - start, 3)
            with wave.open(io.BytesIO(audio.content), 'rb') as output:
                result['reply_audio_seconds'] = output.getnframes() / output.getframerate()
            if args.output:
                args.output.mkdir(parents=True, exist_ok=True)
                (args.output / 'mobile_voice_reply.wav').write_bytes(audio.content)
        result['passed'] = True
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / 'mobile_voice_http.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
