"""Real TLS handshake and pinned certificate material, no network exposure."""
import socket
import ssl
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import mobile_access
from backend.database import Database
from backend.mobile import create_mobile_app
from backend.security import DPAPIStore


@pytest.fixture
def tls_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(mobile_access, 'ROOT', tmp_path)
    # DPAPI itself has dedicated real Windows tests. Isolate TLS from OS vault.
    class Vault:
        value = None
        def __init__(self, path): pass
        def put(self, name, value): Vault.value = value
    monkeypatch.setattr(mobile_access, 'DPAPIStore', Vault)
    fingerprint = mobile_access.certificate('192.168.1.10')
    assert len(fingerprint) == 64
    assert mobile_access.certificate('192.168.1.10') == fingerprint
    cert = tmp_path / 'data/mobile-tls/server.pem'
    key = tmp_path / 'data/mobile-tls/server-key.pem'
    assert b'ENCRYPTED PRIVATE KEY' in key.read_bytes()
    return fingerprint, cert, key, Vault.value


def test_tls_identity_and_hostname_without_socket_interception(tls_identity):
    """Exercise real OpenSSL handshakes without a socket-scanning intermediary."""
    import hashlib

    fingerprint, cert, key, password = tls_identity
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(str(cert), str(key), password=password)

    def handshake(hostname):
        client_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        client_context.load_verify_locations(cadata=cert.read_text(encoding='ascii'))
        assert client_context.check_hostname
        assert client_context.verify_mode == ssl.CERT_REQUIRED
        client_in, client_out = ssl.MemoryBIO(), ssl.MemoryBIO()
        server_in, server_out = ssl.MemoryBIO(), ssl.MemoryBIO()
        client = client_context.wrap_bio(client_in, client_out, server_hostname=hostname)
        server = server_context.wrap_bio(server_in, server_out, server_side=True)
        completed = set()
        for _ in range(20):
            for name, connection in (('client', client), ('server', server)):
                if name not in completed:
                    try:
                        connection.do_handshake()
                        completed.add(name)
                    except ssl.SSLWantReadError:
                        pass
            server_in.write(client_out.read())
            client_in.write(server_out.read())
            if len(completed) == 2:
                return client, server, client_out, server_in
        pytest.fail('El intercambio TLS no terminó')

    client, server, client_out, server_in = handshake('192.168.1.10')
    assert hashlib.sha256(client.getpeercert(binary_form=True)).hexdigest() == fingerprint
    payload = b'GET /api/health HTTP/1.1\r\nHost: 192.168.1.10\r\n\r\n'
    client.write(payload)
    encrypted = client_out.read()
    assert payload not in encrypted
    server_in.write(encrypted)
    assert server.read() == payload
    with pytest.raises(ssl.SSLCertVerificationError, match='IP address mismatch'):
        handshake('192.168.1.11')


def test_real_tls_gateway(tmp_path, tls_identity):
    fingerprint, cert, key, password = tls_identity
    app = create_mobile_app(Database(tmp_path / 'test.db'), transport=httpx.MockTransport(lambda req: httpx.Response(200,json={})))
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port,
        ssl_certfile=str(cert), ssl_keyfile=str(key), ssl_keyfile_password=password,
        log_level='error', access_log=False, proxy_headers=False))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started: break
            time.sleep(.02)
        assert server.started
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cadata=cert.read_text(encoding='ascii'))

        class DiagnosticSocket(ssl.SSLSocket):
            def do_handshake(self, *args, **kwargs):
                try:
                    return super().do_handshake(*args, **kwargs)
                except ssl.SSLCertVerificationError as exc:
                    # Preserve the verification failure; show whether a local
                    # socket scanner substituted the explicitly trusted cert.
                    inspect_chain = getattr(self._sslobj, 'get_unverified_chain', None)
                    if inspect_chain:
                        chain = inspect_chain() or []
                        exc.add_note(f'Expected pinned certificate SHA256: {fingerprint}; '
                                     'expected issuer: CN=192.168.1.10; '
                                     f'observed issuers: {[item.get_info().get("issuer") for item in chain]}')
                    raise

        context.sslsocket_class = DiagnosticSocket
        with socket.create_connection(('127.0.0.1',port), timeout=5) as raw:
            with context.wrap_socket(raw, server_hostname='192.168.1.10') as tls:
                import hashlib
                assert hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest() == fingerprint
                tls.sendall(b'GET /api/health HTTP/1.1\r\nHost: 192.168.1.10\r\nConnection: close\r\n\r\n')
                assert b'401 Unauthorized' in tls.recv(4096)
    finally:
        server.should_exit = True
        thread.join(5)
    assert not thread.is_alive()
