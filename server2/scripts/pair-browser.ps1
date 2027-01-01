param([switch]$RevokeAll)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv/Scripts/python.exe'
Push-Location $root
try {
    if ($RevokeAll) {
        & $python -c "from pathlib import Path; from backend.database import Database; from backend.browser import prepare; db=Database(Path('data/bobik.db')); prepare(db); c=db.connect(); conn=c.__enter__(); conn.execute('DELETE FROM web_sessions'); conn.execute('DELETE FROM web_pairing'); c.__exit__(None,None,None); print('Navegadores y codigos revocados. Android conserva su acceso.')"
    } else {
        # Only the local session endpoint can issue a code. Nothing in a URL.
        $session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
        $null = Invoke-RestMethod 'http://127.0.0.1:8000/api/session' -WebSession $session
        $pair = Invoke-RestMethod 'http://127.0.0.1:8000/api/web/pairing' -Method Post -ContentType 'application/json' -Body '{}' -WebSession $session
        Write-Host "Abre https://192.168.0.42:9443 · Código: $($pair.code) · Válido 10 minutos, un solo uso."
    }
} finally { Pop-Location }
