"""Explicit official model download only. No startup imports this script."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parents[1]


def download(repo, prefix, names, dest, metadata_dir=None):
    from huggingface_hub import HfApi, set_client_factory
    import httpx
    sys.path.insert(0, str(ROOT))
    from backend.tls import verified_context
    set_client_factory(lambda: httpx.Client(verify=verified_context(), timeout=120, follow_redirects=True))
    api = HfApi(token=False)
    info = api.model_info(repo, files_metadata=True)
    revision = info.sha
    dest.mkdir(parents=True, exist_ok=True)
    metadata_dir = metadata_dir or dest
    metadata_dir.mkdir(parents=True, exist_ok=True)
    metadata = {'repository': repo, 'revision': revision, 'files': []}
    for item in info.siblings:
        relative = item.rfilename
        if prefix and not relative.startswith(prefix):
            continue
        name = relative.split('/')[-1]
        if name not in names:
            continue
        target = (metadata_dir if name == 'MODEL_CARD' else dest) / name
        if target.exists():
            expected = item.lfs.sha256 if item.lfs else None
            if expected and hashlib.sha256(target.read_bytes()).hexdigest() != expected:
                raise RuntimeError('El modelo existente no coincide; no se sobrescribe: ' + name)
            print('Ya existe:', name)
        else:
            # Explicit HTTPS GET avoids Hub client's HEAD/307 incompatibility
            # in this installed version. Pin the metadata revision and verify
            # the repository's file hash before making it an installed model.
            with httpx.Client(verify=verified_context(), timeout=120, follow_redirects=True) as client:
                response = client.get(f'https://huggingface.co/{repo}/resolve/{revision}/{relative}')
                response.raise_for_status()
                raw = response.content
            if item.lfs and hashlib.sha256(raw).hexdigest() != item.lfs.sha256:
                raise RuntimeError('Integridad de descarga incorrecta')
            if not item.lfs and item.blob_id and hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() != item.blob_id:
                raise RuntimeError('Integridad de archivo de configuración incorrecta')
            target.write_bytes(raw)
            print('Descargado:', name)
        metadata['files'].append({'name': name, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    if {f['name'] for f in metadata['files']} != names:
        raise RuntimeError('El repositorio no contiene todos los archivos solicitados')
    (metadata_dir / 'SOURCE.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description='Descarga explícita Whisper base multilingüe y/o Piper español/ucraniano de repositorios oficiales.')
    parser.add_argument('--lite', action='store_true',
                        help='Perfil aislado: Whisper tiny multilingüe + español México ald x_low + ucraniano Lada x_low.')
    parser.add_argument('--whisper', action='store_true')
    parser.add_argument('--piper', action='store_true')
    parser.add_argument('--piper-spain-female', action='store_true',
                        help='Descarga oficial es_ES-sharvard-medium (España; mujer F, speaker_id=1).')
    parser.add_argument('--piper-spain-carlfm', action='store_true',
                        help='Descarga oficial es_ES-carlfm-medium (España; un hablante).')
    parser.add_argument('--piper-female-high', action='store_true',
                        help='Descarga explícita de Daniela HIGH, español de Argentina (114 MB).')
    parser.add_argument('--piper-ukrainian', action='store_true',
                        help='Descarga oficial uk_UA-ukrainian_tts-medium (ucraniano; Lada, Mykyta y Tetiana, 77 MB).')
    parser.add_argument('--piper-ukrainian-voices', action='store_true',
                        help='Descarga oficial Tetiana HIGH, Mykyta HIGH y Lada MEDIUM para elegir voces ucranianas (292 MB).')
    args = parser.parse_args()
    os.environ.setdefault('HF_HOME', str(ROOT / ('data-lite' if args.lite else 'data') / 'huggingface'))
    if args.lite:
        if any((args.whisper, args.piper, args.piper_female_high, args.piper_spain_female,
                args.piper_spain_carlfm, args.piper_ukrainian, args.piper_ukrainian_voices)):
            parser.error('--lite usa su propio conjunto de modelos; no lo mezcles con otros selectores.')
        model_root = ROOT / 'models-lite'
        download('Systran/faster-whisper-tiny', '',
                 {'model.bin', 'config.json', 'tokenizer.json', 'vocabulary.txt', 'README.md'}, model_root / 'whisper')
        for language, locale, speaker in (('es', 'es_MX', 'ald'), ('uk', 'uk_UA', 'lada')):
            voice = f'{locale}-{speaker}-x_low'
            download('rhasspy/piper-voices', f'{language}/{locale}/{speaker}/x_low/',
                     {voice + '.onnx', voice + '.onnx.json', 'MODEL_CARD'}, model_root / 'piper',
                     model_root / 'piper' / 'metadata' / voice)
        print('Modelos Lite preparados por separado; preferencias existentes intactas.')
        return
    if not any((args.whisper, args.piper, args.piper_female_high,
                args.piper_spain_female, args.piper_spain_carlfm, args.piper_ukrainian, args.piper_ukrainian_voices)):
        parser.error('Elige --whisper, --piper, --piper-spain-female, --piper-spain-carlfm, --piper-female-high y/o --piper-ukrainian')
    if args.whisper:
        download('Systran/faster-whisper-base', '',
                 {'model.bin', 'config.json', 'tokenizer.json', 'vocabulary.json', 'vocabulary.txt', 'preprocessor_config.json', 'README.md'}, ROOT / 'models' / 'whisper')
    if args.piper:
        download('rhasspy/piper-voices', 'es/es_ES/davefx/medium/',
                 {'es_ES-davefx-medium.onnx', 'es_ES-davefx-medium.onnx.json', 'MODEL_CARD'}, ROOT / 'models' / 'piper')
    if args.piper_female_high:
        voice = 'es_AR-daniela-high'
        download('rhasspy/piper-voices', 'es/es_AR/daniela/high/',
                 {voice + '.onnx', voice + '.onnx.json', 'MODEL_CARD'}, ROOT / 'models' / 'piper',
                 ROOT / 'models' / 'piper' / 'metadata' / voice)
    if args.piper_ukrainian:
        voice = 'uk_UA-ukrainian_tts-medium'
        download('rhasspy/piper-voices', 'uk/uk_UA/ukrainian_tts/medium/',
                 {voice + '.onnx', voice + '.onnx.json', 'MODEL_CARD'}, ROOT / 'models' / 'piper',
                 ROOT / 'models' / 'piper' / 'metadata' / voice)
    if args.piper_ukrainian_voices:
        for speaker, quality in (('tetiana', 'high'), ('mykyta', 'high'), ('lada', 'medium')):
            voice = f'uk_UA-{speaker}-{quality}'
            download('rhasspy/piper-voices', f'uk/uk_UA/{speaker}/{quality}/',
                     {voice + '.onnx', voice + '.onnx.json', 'MODEL_CARD'}, ROOT / 'models' / 'piper',
                     ROOT / 'models' / 'piper' / 'metadata' / voice)
    for selected, speaker in ((args.piper_spain_female, 'sharvard'),
                              (args.piper_spain_carlfm, 'carlfm')):
        if selected:
            voice = f'es_ES-{speaker}-medium'
            download('rhasspy/piper-voices', f'es/es_ES/{speaker}/medium/',
                     {voice + '.onnx', voice + '.onnx.json', 'MODEL_CARD'}, ROOT / 'models' / 'piper',
                     ROOT / 'models' / 'piper' / 'metadata' / voice)
    print('Modelos preparados. No se ha cambiado ninguna configuración ni iniciado escucha.')

if __name__ == '__main__':
    main()
