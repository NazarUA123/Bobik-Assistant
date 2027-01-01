"""Explicit local device provisioning. Never writes a plaintext bearer token."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import json
from pathlib import Path
import secrets
import sys
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.database import Database
from backend.mobile import create_mobile_app
from backend.security import DPAPIStore


def certificate(address):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    ip = ipaddress.ip_address(address)
    if ip.version != 4 or not ip.is_private or ip.is_loopback or ip.is_unspecified or ip.is_link_local:
        raise ValueError('Usa la IPv4 privada del PC en tu Wi-Fi, no localhost ni 0.0.0.0')
    folder = ROOT / 'data' / 'mobile-tls'
    folder.mkdir(parents=True, exist_ok=True)
    cert_path, key_path = folder / 'server.pem', folder / 'server-key.pem'
    if cert_path.exists() != key_path.exists():
        raise RuntimeError('Certificado incompleto; no se sobrescribe. Revisa data/mobile-tls.')
    if not cert_path.exists():
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, address)])
        now = datetime.now(timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip)]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(key, hashes.SHA256()))
        password = secrets.token_urlsafe(48)
        DPAPIStore(ROOT / 'data' / 'secrets').put('mobile_tls', password)
        key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(password.encode())))
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    if ip not in cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress):
        raise RuntimeError('La IP no coincide con el certificado existente. Conserva la IP o renueva explícitamente el certificado.')
    if cert.not_valid_after_utc <= datetime.now(timezone.utc):
        raise RuntimeError('Certificado caducado; necesita renovación explícita.')
    return cert.fingerprint(hashes.SHA256()).hex()


def main():
    parser = argparse.ArgumentParser(description='Empareja/revoca móviles; ejecuta solo en el PC BOBIK.')
    parser.add_argument('--address')
    parser.add_argument('--name', default='Mi Android')
    parser.add_argument('--revoke')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--gui', action='store_true', help='Muestra los datos de emparejamiento en una ventana local, sin imprimir el token.')
    args = parser.parse_args()
    db = Database(ROOT / 'data' / 'bobik.db')
    create_mobile_app(db)
    if args.list:
        with db.connect() as conn:
            print(json.dumps([dict(r) for r in conn.execute('SELECT id,name,expires,revoked FROM mobile_access')], indent=2))
        return
    if args.revoke:
        with db.connect() as conn:
            conn.execute('UPDATE mobile_access SET revoked=1 WHERE id=?', (args.revoke,))
        db.audit('mobile.revoked', {'device': args.revoke}, 'complete')
        print('Dispositivo revocado')
        return
    if not args.address:
        parser.error('Indica --address IPv4_PRIVADA, --list o --revoke ID')
    fingerprint = certificate(args.address)
    token, device = secrets.token_urlsafe(48), str(uuid4())
    with db.connect() as conn:
        conn.execute('INSERT INTO mobile_access VALUES(?,?,?,?,0)',
            (device, args.name[:80], hashlib.sha256(token.encode()).hexdigest(), time.time() + 90 * 86400))
    db.audit('mobile.paired', {'device': device}, 'complete')
    if args.gui:
        import tkinter as tk
        from tkinter import ttk
        window = tk.Tk()
        window.title('BOBIK - Emparejar Android por Wi-Fi')
        window.geometry('720x320')
        ttk.Label(window, text='Copia estos datos en Ajustes de BOBIK Android.', padding=12).pack(anchor='w')
        for label, value in [('URL', 'https://' + args.address + ':9443'), ('Huella SHA256', fingerprint), ('Token de dispositivo', token), ('ID para revocar', device)]:
            ttk.Label(window, text=label).pack(anchor='w', padx=12)
            entry = ttk.Entry(window)
            entry.insert(0, value)
            entry.configure(state='readonly')
            entry.pack(fill='x', padx=12, pady=(0, 8))
        ttk.Label(window, text='Token valido 90 dias. La API key de NVIDIA permanece en el PC.').pack(anchor='w', padx=12)
        window.mainloop()
        return
    # Interactive output only; launcher and backend never log this token.
    print('URL: https://' + args.address + ':9443')
    print('SHA256: ' + fingerprint)
    print('Dispositivo: ' + device)
    print('Token (se muestra solo ahora; caduca en 90 dias): ' + token)


if __name__ == '__main__':
    main()
