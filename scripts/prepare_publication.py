"""Export present project files without local data; never modifies the source tree.

Run: python scripts/prepare_publication.py OUTPUT_DIRECTORY
The output must not already exist and must be outside this checkout.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BLOCKED_DIRS = {'.git', '.venv', 'venv', 'env', 'node_modules', 'build', 'dist',
                '.gradle', '__pycache__', '.pytest_cache', '.ruff_cache', '.mypy_cache',
                '.opencode', '.vscode', '.idea', 'data', 'models', 'secrets', '.ssh',
                'data-lite', 'models-lite', '.venv-lite', 'data-usb', 'models-usb',
                '.venv-usb', 'data-usb-lite'}
BLOCKED_SUFFIXES = {'.apk', '.aab', '.db', '.sqlite', '.sqlite3', '.dpapi', '.log',
                    '.key', '.pem', '.pfx', '.p12', '.jks', '.keystore', '.pyc', '.pyd',
                    '.wav', '.mp3', '.ogg', '.flac', '.mp4'}
STRONG_SECRETS = re.compile(
    rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|'
    rb'gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|'
    rb'nvapi-[A-Za-z0-9_-]{30,}|AIza[0-9A-Za-z_-]{35}|'
    rb'sk-proj-[A-Za-z0-9_-]{30,}|AKIA[0-9A-Z]{16}')


def export(destination):
    destination = Path(destination).resolve()
    if destination == ROOT or ROOT in destination.parents:
        raise SystemExit('Output must be outside the source checkout')
    if destination.exists():
        raise SystemExit('Output already exists; choose a new directory')
    # rg respects per-directory .gitignore and also omits files deleted locally.
    listed = subprocess.run(['rg', '--files', '--hidden', '-g', '!.git'], cwd=ROOT,
                            check=True, capture_output=True, text=True).stdout.splitlines()
    approved = []
    excluded = []
    for filename in sorted(listed):
        relative = Path(filename)
        source = ROOT / relative
        parts = set(relative.parts)
        if (parts & BLOCKED_DIRS or source.suffix.lower() in BLOCKED_SUFFIXES
                or source.name in {'local.properties', 'secrets.h', 'credentials.json'}
                or source.name.startswith('.env') and source.name != '.env.example'
                or source.name.startswith('COMANDOS_PARA_SERVIDOR')
                or 'nightly' in parts and source.suffix.lower() in {'.png', '.jpg', '.gif', '.webp'}):
            excluded.append(relative.as_posix())
            continue
        if source.is_symlink() or not source.resolve().is_relative_to(ROOT):
            raise SystemExit('Refusing symlink/outside source: ' + relative.as_posix())
        raw = source.read_bytes()
        if STRONG_SECRETS.search(raw):
            raise SystemExit('Possible credential in ' + relative.as_posix())
        if len(raw) >= 50_000_000:
            raise SystemExit('Unexpected large source file: ' + relative.as_posix())
        approved.append((relative, source, raw))
    destination.mkdir(parents=True)
    manifest = []
    for relative, source, raw in approved:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        manifest.append({'path': relative.as_posix(), 'bytes': len(raw),
                         'sha256': hashlib.sha256(raw).hexdigest()})
    # Manifest is outside the publishable tree to keep it independent of commits.
    report = {'files': len(manifest), 'bytes': sum(x['bytes'] for x in manifest),
              'excluded_visible_files': excluded, 'manifest': manifest}
    destination.with_suffix('.manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'files': report['files'], 'bytes': report['bytes'],
                      'destination': str(destination)}))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    export(sys.argv[1])
