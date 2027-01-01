"""Descarga explícita de dos modelos oficiales; nunca audio ni datasets."""
import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / 'models' / 'wakeword'
RELEASE = 'https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/'


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    records = []
    for name in ('melspectrogram.onnx', 'embedding_model.onnx'):
        path = DEST / name
        if not path.exists():
            with urllib.request.urlopen(RELEASE + name, timeout=120) as response:
                raw = response.read()
            temporary = path.with_suffix('.download')
            temporary.write_bytes(raw)
            temporary.replace(path)
        records.append({'file': name, 'url': RELEASE + name,
                        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'bytes': path.stat().st_size})
        print(name, records[-1]['sha256'], flush=True)
    source = {'repository': 'dscripka/openWakeWord', 'release': 'v0.5.1',
              'note': 'Hashes registrados tras descarga HTTPS; comprobar contra una copia de confianza antes de redistribuir.',
              'files': records}
    (DEST / 'FEATURE_SOURCE.json').write_text(json.dumps(source, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
