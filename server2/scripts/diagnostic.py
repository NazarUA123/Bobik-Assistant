import ctypes
import json
from pathlib import Path
import sqlite3
import sys
import urllib.request

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.security import DPAPIStore

try:
    encrypted = DPAPIStore._convert(b'non-secret-diagnostic',True)
    print('DPAPI roundtrip:', DPAPIStore._convert(encrypted,False) == b'non-secret-diagnostic')
except RuntimeError as exc:
    print(str(exc))

repo = Path(__file__).resolve().parents[2]
for path in (repo/'legacy/src/bo_bik.db', repo/'data/database/bobik_voice.db'):
    try:
        db = sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)
        print(path.name, 'integridad:',db.execute('PRAGMA quick_check').fetchone()[0], 'tablas:',[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")])
        db.close()
    except Exception as exc:
        print(path.name, type(exc).__name__)

try:
    result = json.load(urllib.request.urlopen('http://127.0.0.1:11434/api/tags',timeout=3))
    print('Modelos Ollama:', [m['name'] for m in result['models']])
except Exception:
    print('Ollama no responde por HTTP; gpt-oss:20b sin verificar')
