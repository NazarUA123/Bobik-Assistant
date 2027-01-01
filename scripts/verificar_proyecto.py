"""Comprueba la antigua entrega Nightly local; no valida el producto Server 2 actual."""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / 'legacy'
DESK = ROOT.parent
APK = DESK / 'APK'


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return path.read_text(encoding='utf-8-sig')


def delivery():
    gradle = read(ROOT / 'android/app/build.gradle.kts')
    version = re.search(r'versionName\s*=\s*"([\d.]+)-nightly"', gradle)[1]
    port = re.search(r'"bobik.port"\).orElse\("(\d+)"', gradle)[1]
    server = read(LEGACY / 'voz/nightly.py')
    check(re.search(rf'^PORT = {port}$', server, re.M), 'Puerto distinto en voz y Android')
    filename = f'BOBIK-{version}-NIGHTLY-debug.apk'
    entries = {}
    for line in read(APK/'SHA256SUMS.txt').splitlines():
        digest, name = line.split('  ', 1)
        check(name not in entries and Path(name).name == name, f'Entrada APK inválida: {name}')
        entries[name] = digest
    check(set(entries) == {p.name for p in APK.glob('*.apk')}, 'El inventario de APK no coincide con la carpeta')
    check(filename in entries, f'Falta {filename}')
    for name, digest in entries.items():
        with (APK/name).open('rb') as f:
            check(hashlib.file_digest(f,'sha256').hexdigest() == digest, f'SHA-256 distinto en {name}')
    print(f'OK · Android {version}, puerto {port}, {len(entries)} APK comprobados')

    assets = ROOT/'android/app/src/main/assets'
    source = read(assets/'cara_combinada.html')
    before, payload = source.split('/*FOTOS_INICIO*/')
    photos, after = payload.split('/*FOTOS_FIN*/')
    data = json.loads(photos)
    for name in ['paisaje.jpg','comida.jpg']:
        check(base64.b64decode(data[name],validate=True) == (assets/name).read_bytes(), f'Foto desactualizada: {name}')
    check(read(DESK/'BOBIK-Vistas.html') == source, 'Regenera BOBIK-Vistas.html')
    check(read(DESK/'BOBIK-Demo.html') == before+'/*FOTOS_INICIO*/{}/*FOTOS_FIN*/'+after, 'Regenera BOBIK-Demo.html')

    docs = [ROOT/'README.md', ROOT/'docs/historico/INICIO_RAPIDO_WINDOWS.md', ROOT/'docs/historico/NIGHTLY_REPORT.md',
            ROOT/'docs/nightly/README.md', ROOT/'firmware/README.md', DESK/'00-INICIO.html']
    count = 0
    for doc in docs:
        text = read(doc)
        if doc in (docs[1],docs[2],docs[-1]):
            check(filename in text and f'127.0.0.1:{port}/' in text, f'Versión o enlace antiguo en {doc.name}')
        for target in re.findall(r'(?:\]\(|(?:href|src)=")([^)"]+)',text):
            url = urlsplit(target)
            if url.scheme or not url.path:
                continue
            path = (doc.parent/unquote(url.path)).resolve()
            check(path.is_relative_to(DESK) and path.exists(),f'Enlace roto en {doc.name}: {target}')
            count += 1
    print(f'OK · Dos HTML portátiles, fotos y {count} enlaces locales')


def tests():
    voice = Path(os.environ.get('BOBIK_VOICE_DIR',DESK.parent/'BOBIK_VOICE/server'))
    commands = [
        ('Voz', LEGACY, [voice/'.venv/Scripts/python.exe','-X','utf8','-B','-m','unittest','discover','-s','voz','-p','test_*.py']),
        ('Backend', LEGACY, [LEGACY/'.venv/Scripts/python.exe','-I','-B','-m','pytest','--disable-plugin-autoload',
                           '--confcutdir=src/backend/tests','-p','no:cacheprovider','-q','src/backend/tests']),
        ('React',LEGACY/'src/frontend',['node','--test','tests/api.test.js','tests/chat.test.js']),
        ('Mando',ROOT,['powershell','-NoProfile','-File','scripts/test_carlink.ps1']),
        ('Firmware',ROOT,['powershell','-NoProfile','-File','scripts/test_firmware_local.ps1']),
    ]
    failures = []
    for name, cwd, command in commands:
        print(f'\n{name}',flush=True)
        try:
            subprocess.run(command,cwd=cwd,check=True,timeout=150)
        except (OSError,subprocess.SubprocessError) as error:
            failures.append(name)
            print(error)
    check(not failures,'Revisar: '+', '.join(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pruebas',action='store_true',help='Ejecutar también las suites locales de Windows')
    args = parser.parse_args()
    try:
        delivery()
        if args.pruebas:
            tests()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f'Error de verificación: {error}') from error
