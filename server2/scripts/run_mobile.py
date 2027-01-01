"""Explicit TLS listener on one private address, access log disabled."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mobile_access import certificate
from backend.security import DPAPIStore

parser = argparse.ArgumentParser()
parser.add_argument('--address', required=True)
args = parser.parse_args()
fingerprint = certificate(args.address)
password = DPAPIStore(ROOT / 'data' / 'secrets').get('mobile_tls')
if not password:
    raise RuntimeError('Falta la protección TLS de este usuario Windows')
print('BOBIK móvil HTTPS: https://' + args.address + ':9443')
print('SHA256: ' + fingerprint)
print('Web LAN emparejada y API Android. Sin acceso a ajustes privados ni apertura a Internet.')
import uvicorn
uvicorn.run('backend.mobile:app_factory', factory=True, host=args.address, port=9443,
    ssl_keyfile=str(ROOT / 'data/mobile-tls/server-key.pem'),
    ssl_certfile=str(ROOT / 'data/mobile-tls/server.pem'), ssl_keyfile_password=password,
    access_log=False, proxy_headers=False)
