"""Restore into a NEW data-usb folder, preserving existing project data."""
import argparse
import getpass
import json
from pathlib import Path
from usb_transfer import decode_key, import_bundle, configure_console

def main():
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle')
    parser.add_argument('--data-dir')
    parser.add_argument('--models-dir')
    parser.add_argument('--lite', action='store_true', help='Perfil separado con voces ligeras para Celeron4GB')
    parser.add_argument('--key-file', help='Clave local separada de la copia; nunca un argumento con la clave')
    args = parser.parse_args()
    try:
        manifest = json.loads((Path(args.bundle) / 'manifest.json').read_text(encoding='utf-8'))
        key = None
        if manifest.get('mode', 'encrypted') != 'plaintext':
            text = Path(args.key_file).read_text(encoding='ascii') if args.key_file else getpass.getpass('Clave de recuperación BOBIK (oculta): ')
            key = decode_key(text)
        print(json.dumps(import_bundle(args.bundle, key, args.data_dir, args.models_dir, lite=args.lite)))
    except Exception as exc:
        parser.exit(1, 'No se restauró la copia: ' + str(exc) + '\n')
    print('Restauración preparada. Inicia con scripts/start_usb.py' + (' --lite' if args.lite else '') + '. El modo cifrado pide la clave en cada arranque.')

if __name__ == '__main__':
    main()
