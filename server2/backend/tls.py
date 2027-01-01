"""Verified outbound TLS without OpenSSL's Windows stdio certificate loader."""
from functools import lru_cache
from pathlib import Path
import ssl
import sys

import certifi


@lru_cache(maxsize=1)
def verified_context():
    # The embedded Windows Python can terminate in OPENSSL_Applink while
    # loading a CA file through C stdio. Loading the same trusted certifi bundle
    # as PEM data avoids that path and keeps hostname/certificate verification.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cadata=Path(certifi.where()).read_text(encoding='ascii'))
    # Preserve the Windows account's existing trust roots (including managed
    # network CAs) without installing any certificate or disabling validation.
    if sys.platform == 'win32':
        for store in ('CA', 'ROOT'):
            for certificate, encoding, trust in ssl.enum_certificates(store):
                if encoding == 'x509_asn' and (trust is True or ssl.Purpose.SERVER_AUTH.oid in trust):
                    try:
                        context.load_verify_locations(cadata=certificate)
                    except ssl.SSLError:
                        continue  # Same tolerance as Python's default loader.
    return context
