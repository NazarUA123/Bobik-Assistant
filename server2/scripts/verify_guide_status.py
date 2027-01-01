"""Read-only final service/device evidence; never alters phone preferences."""
import hashlib
import json
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
from datetime import datetime, timezone
import xml.etree.ElementTree as ET

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.tls import verified_context

report = {'checked_at': datetime.now(timezone.utc).isoformat(), 'read_only': True}
with httpx.Client(trust_env=False, timeout=10, verify=verified_context()) as client:
    report['health'] = client.get('http://127.0.0.1:8000/api/health').json()
    report['administration_http_status'] = client.get('http://127.0.0.1:3000').status_code
    client.get('http://127.0.0.1:8000/api/session').raise_for_status()
    calendar = client.get('http://127.0.0.1:8000/api/calendar/google/status').json()
    report['google_calendar'] = {key: calendar.get(key) for key in ('configured', 'connected')}

context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
context.load_verify_locations(cadata=(ROOT / 'data/mobile-tls/server.pem').read_text(encoding='ascii'))
observed_issuers = []

class DiagnosticSocket(ssl.SSLSocket):
    def do_handshake(self, *args, **kwargs):
        try:
            return super().do_handshake(*args, **kwargs)
        except ssl.SSLCertVerificationError:
            inspect_chain = getattr(self._sslobj, 'get_unverified_chain', None)
            if inspect_chain:
                observed_issuers.extend(str(item.get_info().get('issuer')) for item in inspect_chain() or [])
            raise

context.sslsocket_class = DiagnosticSocket
try:
    with httpx.Client(verify=context, trust_env=False, timeout=10) as client:
        response = client.get('https://192.168.0.42:9443/')
        report['lan'] = {'url': 'https://192.168.0.42:9443', 'http_status': response.status_code,
                         'verified_with_explicit_local_certificate': True,
                         'system_certificate_trust_tested': False}
except httpx.HTTPError as exc:
    report['lan'] = {'url': 'https://192.168.0.42:9443', 'error': str(exc),
                     'verified_with_explicit_local_certificate': False,
                     'observed_issuers_on_failed_handshake': observed_issuers}
    try:
        with socket.create_connection(('192.168.0.42', 9443), timeout=5):
            report['lan']['tcp_reachable'] = True
    except OSError:
        report['lan']['tcp_reachable'] = False
    # Independently distinguish a dead service from an already-trusted local
    # HTTPS scanner. This never disables certificate/hostname verification and
    # must not be reported as a successful pin or client trust installation.
    try:
        from cryptography import x509
        with httpx.Client(verify=verified_context(), trust_env=False, timeout=10) as client:
            with client.stream('GET', 'https://192.168.0.42:9443/') as response:
                peer = response.extensions['network_stream'].get_extra_info('ssl_object').getpeercert(binary_form=True)
                certificate = x509.load_der_x509_certificate(peer)
                report['lan']['existing_trust_roots_check'] = {
                    'http_status': response.status_code,
                    'observed_certificate_sha256': hashlib.sha256(peer).hexdigest(),
                    'observed_issuer': certificate.issuer.rfc4514_string(),
                    'certificate_and_hostname_verified': True,
                }
    except (httpx.HTTPError, OSError) as fallback_exc:
        report['lan']['existing_trust_roots_error'] = str(fallback_exc)

serial = 'TWZ9KJFYYSUWPFSG'
adb = Path.home() / 'AppData/Local/Android/Sdk/platform-tools/adb.exe'
mobile = {'serial': serial, 'read_only': True, 'connected': False}

def run_adb(*args):
    result = subprocess.run([str(adb), *args], capture_output=True, timeout=15)
    if result.returncode:
        raise RuntimeError('ADB command failed')
    return result.stdout.decode('utf-8', errors='replace')

try:
    devices = run_adb('devices')
    mobile['connected'] = bool(re.search(r'^' + re.escape(serial) + r'\s+device\s*$', devices, re.M))
    if mobile['connected']:
        package = run_adb('-s', serial, 'shell', 'dumpsys', 'package', 'com.example.catface')
        mobile['version'] = re.search(r'versionName=([^\s]+)', package)[1]
        mobile['version_code'] = int(re.search(r'versionCode=(\d+)', package)[1])
        prefs = ET.fromstring(run_adb('-s', serial, 'shell', 'run-as', 'com.example.catface',
                                     'cat', 'shared_prefs/bobik.xml'))
        wanted = {'do_not_disturb', 'mic', 'server2_hands_free', 'server2_speak'}
        mobile['preferences'] = {item.get('name'): item.get('value') for item in prefs
                                 if item.get('name') in wanted}
except (OSError, RuntimeError, subprocess.TimeoutExpired, ET.ParseError, TypeError) as exc:
    mobile['read_error'] = type(exc).__name__

installed = ROOT.parent / 'android/build/installed-hands-free/base.apk'
delivery = ROOT.parents[1] / 'APK/BOBIK-2.10.4-INDICADORES-UCRANIANO-debug.apk'
if installed.is_file() and delivery.is_file():
    hashes = {label: hashlib.sha256(path.read_bytes()).hexdigest().upper()
              for label, path in [('previously_extracted_apk', installed), ('delivery_apk', delivery)]}
    mobile['local_apk_hashes'] = hashes
    mobile['local_apks_match'] = len(set(hashes.values())) == 1
report['mobile'] = mobile
out = ROOT / 'data/browser-check/assistant-final-status.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(report, ensure_ascii=True, indent=2))
