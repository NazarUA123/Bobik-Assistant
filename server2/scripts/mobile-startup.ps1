# Wi-Fi startup is an explicit local preference, never inferred from certificates.
function Test-BobikWifiConfiguration {
    param([string]$Root, [string]$Address)
    $ip = $null
    if (-not [System.Net.IPAddress]::TryParse($Address, [ref]$ip)) { throw 'Indica la IPv4 privada del PC.' }
    $localAddresses = @([System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
        Where-Object { $_.OperationalStatus -eq 'Up' } |
        ForEach-Object { $_.GetIPProperties().UnicastAddresses } |
        ForEach-Object { $_.Address.ToString() })
    if ($Address -notin $localAddresses) { throw 'La IP WiFi guardada no está disponible en este PC. Configura de nuevo su IPv4 privada.' }
    foreach ($file in @('data/mobile-tls/server.pem','data/mobile-tls/server-key.pem','data/bobik.db')) {
        if (-not (Test-Path -LiteralPath (Join-Path $Root $file))) { throw 'Primero prepara HTTPS y empareja el móvil con pair-mobile.ps1.' }
    }
    $python = Join-Path $Root '.venv/Scripts/python.exe'
    # Existing files are required above: certificate() cannot provision a new identity here.
    $validation = @'
import pathlib, sqlite3, sys, time
root = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(root / 'scripts'))
sys.path.insert(0, str(root))
from mobile_access import certificate
from backend.security import DPAPIStore
certificate(sys.argv[2])
password = DPAPIStore(root / 'data/secrets').get('mobile_tls')
if not password:
    raise RuntimeError('Falta la protección TLS de este usuario Windows')
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography import x509
key = load_pem_private_key((root / 'data/mobile-tls/server-key.pem').read_bytes(), password.encode())
cert = x509.load_pem_x509_certificate((root / 'data/mobile-tls/server.pem').read_bytes())
if key.public_key().public_numbers() != cert.public_key().public_numbers():
    raise RuntimeError('La clave no coincide con el certificado')
with sqlite3.connect((root / 'data/bobik.db').resolve().as_uri() + '?mode=ro', uri=True) as db:
    if not db.execute('SELECT 1 FROM mobile_access WHERE revoked=0 AND expires>? LIMIT 1', (time.time(),)).fetchone():
        raise RuntimeError('No hay ningún móvil emparejado vigente')
'@
    $validation | & $python - $Root $Address
    if ($LASTEXITCODE) { throw 'No se pudo validar el HTTPS móvil existente. Revisa el emparejamiento local.' }
}

function Set-BobikWifiStartup {
    param([string]$Root, [string]$Address, [switch]$Disable)
    $path = Join-Path $Root 'data/mobile-startup.local.json'
    if ($Disable) {
        @{ enabled=$false } | ConvertTo-Json | Set-Content -LiteralPath $path -Encoding UTF8
        return
    }
    Test-BobikWifiConfiguration -Root $Root -Address $Address
    @{ enabled=$true; address=$Address } | ConvertTo-Json | Set-Content -LiteralPath $path -Encoding UTF8
}
