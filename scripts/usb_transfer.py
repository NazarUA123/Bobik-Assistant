"""Private, authenticated USB migration. No plaintext provider keys on disk."""
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import secrets
import shutil
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / 'server2'
sys.path.insert(0, str(SERVER))
MAGIC = b'BOBIK-USB-1\n'
AAD = b'BOBIK private USB migration v1'
ALLOWED_SECRETS = {'gemini', 'openai', 'groq', 'nvidia', 'google_calendar_client', 'google_calendar_tokens'}
SESSION_TABLES = ('sessions', 'devices', 'mobile_access', 'web_pairing', 'web_sessions')


def configure_console():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')


def aesgcm(key):
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        raise RuntimeError('Instala cryptography en el entorno del proyecto para usar la copia USB.') from None
    return AESGCM(key)


def encode_key(key):
    return base64.urlsafe_b64encode(key).decode('ascii')


def decode_key(text):
    try:
        key = base64.b64decode(text.strip(), altchars=b'-_', validate=True)
        if len(key) != 32:
            raise ValueError()
        return key
    except Exception:
        raise ValueError('La clave de recuperación no tiene el formato esperado.') from None


def seal(raw, key):
    nonce = secrets.token_bytes(12)
    return MAGIC + nonce + aesgcm(key).encrypt(nonce, raw, AAD)


def unseal(raw, key):
    if not raw.startswith(MAGIC) or len(raw) < len(MAGIC) + 28:
        raise ValueError('Paquete cifrado no reconocido.')
    nonce = raw[len(MAGIC):len(MAGIC) + 12]
    try:
        return aesgcm(key).decrypt(nonce, raw[len(MAGIC) + 12:], AAD)
    except Exception:
        raise ValueError('Clave incorrecta o copia cifrada alterada; no se ha restaurado.') from None


def private_write(path, raw):
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def safe_path(root, name):
    relative = PurePosixPath(name)
    if (not name or '\\' in name or ':' in name or relative.is_absolute()
            or any(part in ('', '.', '..') for part in name.split('/'))):
        raise ValueError('Ruta no válida en el inventario de la copia.')
    target = Path(root).joinpath(*relative.parts)
    if not target.resolve().is_relative_to(Path(root).resolve()):
        raise ValueError('Ruta fuera del destino de la copia.')
    return target


def model_files(root):
    root = Path(root)
    if root.is_symlink():
        raise ValueError('No se admiten modelos enlazados fuera de la copia.')
    if not root.exists():
        return
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('No se admiten enlaces simbólicos entre los modelos.')
        if path.is_file() and '.cache' not in path.relative_to(root).parts:
            yield path


def db_snapshot(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('No se encuentra una base de datos local regular.')
    source = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    target = sqlite3.connect(':memory:')
    try:
        source.backup(target)
        target.execute('PRAGMA secure_delete=ON')
        tables = {r[0] for r in target.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in SESSION_TABLES:
            if table in tables:
                target.execute('DELETE FROM ' + table)
        target.commit()
        target.execute('VACUUM')
        return target.serialize()
    finally:
        source.close()
        target.close()


def export_bundle(destination, recovery_file=None, data_dir=None, models_dir=None, store=None, plaintext=False):
    """Creates a new folder. Recovery key is deliberately outside that folder."""
    destination = Path(destination).resolve()
    recovery_file = Path(recovery_file).resolve() if recovery_file else None
    if not plaintext and recovery_file is None:
        raise ValueError('La copia cifrada necesita un archivo separado para la clave.')
    if destination.exists() or recovery_file is not None and recovery_file.exists():
        raise ValueError('El destino o el archivo de clave ya existe; elige nombres nuevos.')
    if recovery_file is not None and (recovery_file == destination or recovery_file.is_relative_to(destination)):
        raise ValueError('Guarda la clave de recuperación fuera de la carpeta USB.')
    if destination == ROOT or destination.is_relative_to(ROOT):
        raise ValueError('La copia privada debe quedar fuera del repositorio.')
    data_dir = Path(data_dir or os.environ.get('BOBIK2_DATA_DIR', SERVER / 'data')).resolve()
    models_dir = Path(models_dir or SERVER / 'models').resolve()
    if destination == models_dir or destination.is_relative_to(models_dir):
        raise ValueError('El destino no puede estar entre los modelos.')
    if store is None:
        from backend.security import DPAPIStore
        store = DPAPIStore(data_dir / 'secrets')
    credentials = {}
    for name in sorted(ALLOWED_SECRETS):
        value = store.get(name)
        if value is not None:
            credentials[name] = value
    database = db_snapshot(data_dir / 'bobik.db')
    key = secrets.token_bytes(32) if not plaintext else None
    # Plaintext is an explicit user-selected migration mode, never the default.
    vault_bytes = json.dumps(credentials).encode('utf-8') if plaintext else seal(json.dumps(credentials).encode('utf-8'), key)
    database_bytes = database if plaintext else seal(database, key)
    destination.mkdir(parents=True)
    if not plaintext:
        recovery_file.parent.mkdir(parents=True, exist_ok=True)
        private_write(recovery_file, (encode_key(key) + '\n').encode('ascii'))
    vault_name, database_name = ('credentials.json', 'bobik.db') if plaintext else ('vault.bobik', 'database.bobik')
    private_write(destination / vault_name, vault_bytes)
    private_write(destination / database_name, database_bytes)
    manifest = {'version': 1, 'mode': 'plaintext' if plaintext else 'encrypted',
                'encrypted': [] if plaintext else ['vault.bobik', 'database.bobik'],
                'files': [], 'credentials_count': len(credentials),
                'excluded': ['pairing_sessions', 'TLS_private_keys', 'recordings', 'logs', 'caches', 'virtualenvs']}
    model_roots = {'models': models_dir}
    if models_dir == (SERVER / 'models').resolve() and (SERVER / 'models-lite').is_dir():
        model_roots['models-lite'] = SERVER / 'models-lite'
    for label, model_root in model_roots.items():
        for source in model_files(model_root):
            relative = label + '/' + source.relative_to(model_root).as_posix()
            target = safe_path(destination, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            manifest['files'].append({'path': relative, 'bytes': target.stat().st_size, 'sha256': digest(target)})
    for name in (vault_name, database_name):
        path = destination / name
        manifest['files'].append({'path': name, 'bytes': path.stat().st_size, 'sha256': digest(path)})
    private_write(destination / 'manifest.json', json.dumps(manifest, indent=2).encode('utf-8'))
    return {'files': len(manifest['files']), 'credentials': len(credentials),
            'bytes': sum(item['bytes'] for item in manifest['files'])}


class EncryptedStore:
    """Portable vault unlocked once per process, authenticated on every write."""
    def __init__(self, path, key):
        self.path, self.key = Path(path), key
        self.values = json.loads(unseal(self.path.read_bytes(), key))
        if not isinstance(self.values, dict) or any(k not in ALLOWED_SECRETS or not isinstance(v, str) for k, v in self.values.items()):
            raise ValueError('Inventario de credenciales no válido.')

    def get(self, name):
        return self.values.get(name)

    def _save(self, updated):
        raw = seal(json.dumps(updated).encode('utf-8'), self.key)
        temporary = self.path.with_name(self.path.name + '.' + secrets.token_hex(6) + '.tmp')
        private_write(temporary, raw)
        temporary.replace(self.path)
        self.values = updated

    def put(self, name, value):
        if name not in ALLOWED_SECRETS or not isinstance(value, str):
            raise ValueError('Esta bóveda admite credenciales de proveedores y Google Calendar.')
        self._save({**self.values, name: value})

    def delete(self, name):
        self._save({k: v for k, v in self.values.items() if k != name})


class PlaintextStore(EncryptedStore):
    """Explicit private migration mode requested by the owner; never a fallback."""
    def __init__(self, path):
        self.path = Path(path)
        self.values = json.loads(self.path.read_text(encoding='utf-8'))
        if not isinstance(self.values, dict) or any(k not in ALLOWED_SECRETS or not isinstance(v, str) for k, v in self.values.items()):
            raise ValueError('Inventario de credenciales no válido.')

    def _save(self, updated):
        temporary = self.path.with_name(self.path.name + '.' + secrets.token_hex(6) + '.tmp')
        private_write(temporary, json.dumps(updated).encode('utf-8'))
        temporary.replace(self.path)
        self.values = updated


def import_bundle(bundle, key=None, data_dir=None, models_dir=None, lite=False):
    bundle = Path(bundle).resolve()
    data_dir = Path(data_dir or SERVER / ('data-usb-lite' if lite else 'data-usb')).resolve()
    models_dir = Path(models_dir or SERVER / 'models').resolve()
    if data_dir.exists():
        raise ValueError('El destino de datos ya existe; usa una carpeta nueva para conservarlo.')
    if models_dir.is_symlink() or data_dir == models_dir or data_dir.is_relative_to(bundle):
        raise ValueError('Destinos de restauración no válidos.')
    manifest = json.loads((bundle / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('version') != 1 or not isinstance(manifest.get('files'), list):
        raise ValueError('Versión de copia USB no compatible.')
    mode = manifest.get('mode', 'encrypted')
    if mode not in ('plaintext', 'encrypted'):
        raise ValueError('Modo de copia USB no reconocido.')
    plaintext = mode == 'plaintext'
    vault_name, database_name = ('credentials.json', 'bobik.db') if plaintext else ('vault.bobik', 'database.bobik')
    seen = set()
    models = []
    for item in manifest['files']:
        name = item['path']
        if name in seen or not (name in (vault_name, database_name) or name.startswith(('models/', 'models-lite/'))):
            raise ValueError('Inventario USB no válido.')
        seen.add(name)
        source = safe_path(bundle, name)
        if source.is_symlink() or not source.is_file() or source.stat().st_size != item['bytes'] or digest(source) != item['sha256']:
            raise ValueError('Archivo USB ausente o alterado.')
        if name.startswith(('models/', 'models-lite/')):
            label, relative = name.split('/', 1)
            model_root = models_dir if label == 'models' else models_dir.with_name('models-lite')
            if model_root.is_symlink():
                raise ValueError('No se admiten destinos de modelos enlazados.')
            target = safe_path(model_root, relative)
            if target.exists() and (not target.is_file() or digest(target) != item['sha256']):
                raise ValueError('Hay un modelo distinto en el destino; usa otra carpeta de proyecto.')
            models.append((source, target))
    if not {database_name, vault_name} <= seen:
        raise ValueError('La copia no incluye datos y bóveda.')
    if lite and not {'models-lite/whisper/model.bin', 'models-lite/piper/es_MX-ald-x_low.onnx',
                     'models-lite/piper/es_MX-ald-x_low.onnx.json', 'models-lite/piper/uk_UA-lada-x_low.onnx',
                     'models-lite/piper/uk_UA-lada-x_low.onnx.json'} <= seen:
        raise ValueError('La copia no contiene los modelos Lite; prepara primero ese perfil en el PC original.')
    # Authenticate everything private before creating data or models.
    database = (bundle / database_name).read_bytes()
    if plaintext:
        PlaintextStore(bundle / vault_name)
    else:
        database = unseal(database, key)
        EncryptedStore(bundle / vault_name, key)
    memory = sqlite3.connect(':memory:')
    try:
        memory.deserialize(database)
        if memory.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('La base de datos de la copia está dañada.')
        if lite:
            row = memory.execute("SELECT value FROM settings WHERE key='voice'").fetchone()
            voice = json.loads(row[0]) if row else {}
            voice.update(voice='es_MX-ald-x_low', ukrainian_voice='uk_UA-lada-x_low', speaker_id=None, ukrainian_speaker_id=None)
            memory.execute("INSERT OR REPLACE INTO settings VALUES('voice',?)", (json.dumps(voice),))
            memory.commit()
            database = memory.serialize()
    finally:
        memory.close()
    data_dir.mkdir(parents=True)
    private_write(data_dir / 'bobik.db', database)
    private_write(data_dir / ('credentials.json' if plaintext else 'portable-vault.bobik'), (bundle / vault_name).read_bytes())
    private_write(data_dir / 'usb-profile.json', json.dumps({'lite': lite, 'plaintext': plaintext}).encode('utf-8'))
    for source, target in models:
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    return {'models': len(models), 'data_dir': str(data_dir)}
