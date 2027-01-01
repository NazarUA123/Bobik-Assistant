"""Explicit local Piper WAV benchmark. Never downloads or opens a microphone."""
import argparse
import io
import json
import statistics
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.audio import Audio


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--voice', default='es_AR-daniela-high')
    parser.add_argument('--text', default='Hola, soy Bobik. Estoy lista para ayudarte. ¿Qué necesitas?')
    parser.add_argument('--output', type=Path, default=ROOT / 'data' / 'voice-tests')
    args = parser.parse_args()
    settings = {'voice': args.voice, 'tts_enabled': True, 'speed': 1.0, 'volume': 1.0,
                'wake_engine': 'whisper'}
    audio = Audio(ROOT / 'models', lambda: settings)
    args.output.mkdir(parents=True, exist_ok=True)
    samples = []
    for index in range(4):
        start = time.perf_counter()
        raw = audio.synthesize(args.text)
        elapsed = time.perf_counter() - start
        with wave.open(io.BytesIO(raw), 'rb') as wav:
            duration = wav.getnframes() / wav.getframerate()
            rate = wav.getframerate()
            assert wav.getnchannels() == 1 and wav.getsampwidth() == 2
            assert wav.getnframes() > 0
        samples.append({'seconds': round(elapsed, 4), 'audio_seconds': round(duration, 4),
                        'rtf': round(elapsed / duration, 4)})
        if index == 1:
            (args.output / (args.voice + '.wav')).write_bytes(raw)
    result = {'voice': args.voice, 'device': 'CPU', 'text': args.text, 'speed': 1.0,
              'model_bytes': (ROOT / 'models' / 'piper' / (args.voice + '.onnx')).stat().st_size,
              'sample_rate': rate, 'cold': samples[0], 'warm_runs': samples[1:],
              'warm_median_seconds': round(statistics.median(s['seconds'] for s in samples[1:]), 4),
              'wav': str((args.output / (args.voice + '.wav')).resolve())}
    (args.output / (args.voice + '.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
