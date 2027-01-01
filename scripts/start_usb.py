"""Start the imported profile with its encrypted vault on Windows or Linux."""
import argparse
import getpass
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from usb_transfer import SERVER, EncryptedStore, PlaintextStore, decode_key, configure_console

def main():
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir')
    parser.add_argument('--lite', action='store_true', help='Arranca data-usb-lite con un solo proceso local')
    parser.add_argument('--key-file', help='Archivo de clave local guardado fuera del USB')
    args = parser.parse_args()
    data_dir = Path(args.data_dir or SERVER / ('data-usb-lite' if args.lite else 'data-usb')).resolve()
    if not (data_dir / 'bobik.db').is_file():
        parser.exit(1, 'Primero restaura la copia con scripts/import_usb.py.\n')
    frontend = SERVER / 'frontend'
    profile = json.loads((data_dir / 'usb-profile.json').read_text(encoding='utf-8')) if (data_dir / 'usb-profile.json').is_file() else {}
    lite = bool(profile.get('lite'))
    if lite:
        os.environ['BOBIK2_PROFILE'] = 'lite'
    else:
        os.environ.pop('BOBIK2_PROFILE', None)
    node = shutil.which('node')
    vite = frontend / 'node_modules' / 'vite' / 'bin' / 'vite.js'
    if (not lite and (not node or not vite.is_file())) or not (frontend / 'dist/index.html').is_file():
        parser.exit(1, 'Instala primero BOBIK con install.bat -Full o bash install.sh --full.\n')
    # Refuse duplicate servers before starting a child process or requesting a key.
    for port in ((8000,) if lite else (8000, 3000)):
        with socket.socket() as sock:
            if sock.connect_ex(('127.0.0.1', port)) == 0:
                parser.exit(1, 'Hay un servicio en el puerto ' + str(port) + '; ciérralo antes de iniciar este perfil.\n')
    try:
        if profile.get('plaintext'):
            vault = PlaintextStore(data_dir / 'credentials.json')
        else:
            text = Path(args.key_file).read_text(encoding='ascii') if args.key_file else getpass.getpass('Clave de recuperación BOBIK (oculta): ')
            vault = EncryptedStore(data_dir / 'portable-vault.bobik', decode_key(text))
    except Exception:
        parser.exit(1, 'No se pudo desbloquear la bóveda; revisa la clave y la copia.\n')
    os.environ['BOBIK2_DATA_DIR'] = str(data_dir)
    os.environ['BOBIK2_LOCAL_WEB'] = '1'
    # This launcher imports the current backend only after selecting its data directory.
    from backend.main import create_app
    import uvicorn
    # The Lite backend serves the built frontend itself, saving a Node process.
    # Other profiles use the normal Vite preview, preserving their usual route layout.
    process = None
    if not lite:
        process = subprocess.Popen([node, str(vite), 'preview', '--host', '127.0.0.1', '--port', '3000', '--strictPort'], cwd=frontend)
    print('BOBIK USB: http://localhost:' + ('8000' if lite else '3000') + ' — Ctrl+C para cerrar.' + (' Perfil privado con claves SIN CIFRAR.' if profile.get('plaintext') else ' Bóveda desbloqueada solo en este proceso.'))
    try:
        uvicorn.run(create_app(data_dir=data_dir, secret_store=vault), host='127.0.0.1', port=8000, access_log=False)
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

if __name__ == '__main__':
    main()
