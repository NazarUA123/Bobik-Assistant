"""Create a private migration folder; never put its output in GitHub."""
import argparse
import json
from usb_transfer import export_bundle, configure_console

def main():
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', help='Nueva carpeta privada fuera del repositorio')
    parser.add_argument('--recovery-file', help='Archivo nuevo de clave FUERA del USB, para el modo cifrado predeterminado')
    parser.add_argument('--plaintext', action='store_true', help='Copia privada SIN cifrar, incluyendo claves API legibles (opción explícita)')
    parser.add_argument('--data-dir')
    parser.add_argument('--models-dir')
    args = parser.parse_args()
    try:
        result = export_bundle(args.destination, args.recovery_file, args.data_dir, args.models_dir, plaintext=args.plaintext)
    except Exception as exc:
        parser.exit(1, 'No se creó una copia completa: ' + str(exc) + '\n')
    print(json.dumps(result))
    print('Copia privada SIN CIFRAR preparada: contiene claves API y datos legibles. No la publiques.' if args.plaintext else 'Copia privada preparada. Conserva la clave de recuperación por separado; nunca la publiques.')

if __name__ == '__main__':
    main()
