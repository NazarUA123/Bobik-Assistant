# scripts/install.ps1
# Instalador de dependencias para Windows 10
# Ejecuta este script con PowerShell como administrador si es necesario.
# Se asume que Python ya está instalado.

# Si quieres usar un entorno virtual, descomenta las líneas siguientes.
# $env:VIRTUAL_ENV = "$env:USERPROFILE\venv_bobik"
# python -m venv $env:VIRTUAL_ENV
# .\$env:VIRTUAL_ENV\Scripts\Activate.ps1

# Instalamos pip y luego las dependencias
python -m pip install --upgrade pip
pip install -r ..\src\backend\requirements.txt

Write-Host "Instalación completada. Ahora puedes ejecutar el backend con:`n  uvicorn src.backend.main:app --reload`"
