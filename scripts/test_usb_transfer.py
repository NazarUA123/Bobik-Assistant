"""Regression checks for private USB migration; uses synthetic secrets only."""
import json
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from usb_transfer import EncryptedStore, PlaintextStore, export_bundle, import_bundle, decode_key, digest, safe_path


class MemoryStore:
    def get(self, name):
        return 'SYNTHETIC-PRIVATE-KEY' if name == 'nvidia' else None


class UsbMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bobik-usb-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data, self.models = self.root / 'data', self.root / 'models'
        self.data.mkdir()
        self.models.mkdir()
        with closing(sqlite3.connect(self.data / 'bobik.db')) as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT)')
            db.execute('CREATE TABLE web_sessions(hash TEXT)')
            db.execute("INSERT INTO web_sessions VALUES('PRIVATE-SESSION')")
            db.execute("INSERT INTO settings VALUES('voice', '{}')")
            db.commit()
        (self.models / 'model.bin').write_bytes(b'SYNTHETIC-MODEL')
        self.bundle, self.keyfile = self.root / 'usb', self.root / 'recovery.txt'

    def export(self):
        return export_bundle(self.bundle, self.keyfile, self.data, self.models, MemoryStore())

    def test_roundtrip_authentication_and_persistent_encrypted_store(self):
        result = self.export()
        self.assertEqual(result['credentials'], 1)
        key = decode_key(self.keyfile.read_text())
        for path in self.bundle.rglob('*'):
            if path.is_file():
                self.assertNotIn(b'SYNTHETIC-PRIVATE-KEY', path.read_bytes())
                self.assertNotIn(b'PRIVATE-SESSION', path.read_bytes())
        target = self.root / 'restored'
        target_models = self.root / 'target-models'
        import_bundle(self.bundle, key, target, target_models)
        with closing(sqlite3.connect(target / 'bobik.db')) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM web_sessions').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM settings').fetchone()[0], 1)
        store = EncryptedStore(target / 'portable-vault.bobik', key)
        self.assertEqual(store.get('nvidia'), 'SYNTHETIC-PRIVATE-KEY')
        store.put('groq', 'ANOTHER-SYNTHETIC-KEY')
        self.assertEqual(EncryptedStore(target / 'portable-vault.bobik', key).get('groq'), 'ANOTHER-SYNTHETIC-KEY')
        self.assertNotIn(b'ANOTHER-SYNTHETIC-KEY', (target / 'portable-vault.bobik').read_bytes())
        self.assertEqual(digest(target_models / 'model.bin'), digest(self.models / 'model.bin'))

    def test_wrong_key_and_tampered_data_create_no_destination(self):
        self.export()
        target = self.root / 'restored'
        with self.assertRaises(ValueError):
            import_bundle(self.bundle, bytes(32), target, self.root / 'other-models')
        self.assertFalse(target.exists())
        with (self.bundle / 'database.bobik').open('ab') as stream:
            stream.write(b'x')
        with self.assertRaises(ValueError):
            import_bundle(self.bundle, decode_key(self.keyfile.read_text()), target, self.root / 'other-models')
        self.assertFalse(target.exists())

    def test_existing_files_not_overwritten(self):
        self.export()
        key = decode_key(self.keyfile.read_text())
        with self.assertRaises(ValueError):
            import_bundle(self.bundle, key, self.data, self.models)
        other = self.root / 'other-models'
        other.mkdir()
        (other / 'model.bin').write_bytes(b'EXISTING-DIFFERENT')
        with self.assertRaises(ValueError):
            import_bundle(self.bundle, key, self.root / 'restored', other)
        self.assertEqual((other / 'model.bin').read_bytes(), b'EXISTING-DIFFERENT')

    def test_rejects_paths_and_recovery_key_inside_bundle(self):
        for name in ('../escape', '/absolute', 'models/../../bad', 'C:/bad', 'models\\bad', 'models//bad'):
            with self.assertRaises(ValueError):
                safe_path(self.root, name)
        with self.assertRaises(ValueError):
            export_bundle(self.bundle, self.bundle / 'key.txt', self.data, self.models, MemoryStore())

    def test_untrusted_manifest_path_rejected(self):
        self.export()
        manifest = json.loads((self.bundle / 'manifest.json').read_text())
        manifest['files'][0]['path'] = 'models/../../escape'
        (self.bundle / 'manifest.json').write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            import_bundle(self.bundle, decode_key(self.keyfile.read_text()), self.root / 'restored', self.root / 'other-models')

    def test_plaintext_explicit_roundtrip_without_key(self):
        export_bundle(self.bundle, None, self.data, self.models, MemoryStore(), plaintext=True)
        self.assertFalse(self.keyfile.exists())
        self.assertEqual(json.loads((self.bundle / 'manifest.json').read_text())['mode'], 'plaintext')
        self.assertIn(b'SYNTHETIC-PRIVATE-KEY', (self.bundle / 'credentials.json').read_bytes())
        target = self.root / 'restored'
        import_bundle(self.bundle, data_dir=target, models_dir=self.root / 'other-models')
        store = PlaintextStore(target / 'credentials.json')
        self.assertEqual(store.get('nvidia'), 'SYNTHETIC-PRIVATE-KEY')
        store.put('gemini', 'SYNTHETIC-GEMINI')
        self.assertEqual(PlaintextStore(target / 'credentials.json').get('gemini'), 'SYNTHETIC-GEMINI')
        self.assertTrue(json.loads((target / 'usb-profile.json').read_text())['plaintext'])

    def test_lite_models_and_voice_override_only_in_new_copy(self):
        lite_models = self.root / 'models-lite'
        for name in ('whisper/model.bin', 'piper/es_MX-ald-x_low.onnx', 'piper/es_MX-ald-x_low.onnx.json',
                     'piper/uk_UA-lada-x_low.onnx', 'piper/uk_UA-lada-x_low.onnx.json'):
            path = lite_models / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'SYNTHETIC-LITE-MODEL')
        with patch('usb_transfer.SERVER', self.root):
            export_bundle(self.bundle, None, self.data, self.models, MemoryStore(), plaintext=True)
        destination = self.root / 'restored'
        import_bundle(self.bundle, data_dir=destination, models_dir=self.root / 'target' / 'models', lite=True)
        with closing(sqlite3.connect(destination / 'bobik.db')) as db:
            voice = json.loads(db.execute("SELECT value FROM settings WHERE key='voice'").fetchone()[0])
            self.assertEqual(voice['voice'], 'es_MX-ald-x_low')
            self.assertEqual(voice['ukrainian_voice'], 'uk_UA-lada-x_low')
        with closing(sqlite3.connect(self.data / 'bobik.db')) as db:
            self.assertEqual(json.loads(db.execute("SELECT value FROM settings WHERE key='voice'").fetchone()[0]), {})
        self.assertTrue((self.root / 'target' / 'models-lite' / 'whisper/model.bin').is_file())


if __name__ == '__main__':
    unittest.main()
