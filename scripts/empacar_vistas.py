"""Actualiza las dos fotos de ejemplo y crea la versión portátil del visor de BOBIK."""
import base64
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
assets = root / 'android/app/src/main/assets'
html = assets / 'cara_combinada.html'
start, end = b'/*FOTOS_INICIO*/', b'/*FOTOS_FIN*/'
before, tail = html.read_bytes().split(start)
_, after = tail.split(end)
photos = {name: base64.b64encode((assets/name).read_bytes()).decode('ascii')
          for name in ('paisaje.jpg', 'comida.jpg')}
payload = before + start + json.dumps(photos).encode('ascii') + end + after
if html.read_bytes() != payload:
    html.write_bytes(payload)
(root.parent/'BOBIK-Vistas.html').write_bytes(payload)
(root.parent/'BOBIK-Demo.html').write_bytes(before + start + b'{}' + end + after)
