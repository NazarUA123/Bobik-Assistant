import ssl

from backend.tls import verified_context


def test_windows_compatible_context_preserves_ca_and_hostname_verification():
    context = verified_context()
    assert context.check_hostname is True
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.cert_store_stats()['x509_ca'] > 100
    assert verified_context() is context
