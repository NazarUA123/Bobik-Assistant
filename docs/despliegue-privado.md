# Despliegue por SSH

Los scripts históricos `legacy/desplegar_servidor.sh` y `legacy/versiones/v0.1/desplegar_servidor.sh` utilizan OpenSSH y el perfil `bobik-zima`. No forman parte de la instalación actual. Define el perfil en `~/.ssh/config` del equipo que hace el despliegue, fuera del repositorio. Ejemplo con datos ficticios:

```sshconfig
Host bobik-zima
    HostName servidor.example.invalid
    User usuario_de_despliegue
    IdentityFile ~/.ssh/id_ed25519_bobik
    IdentitiesOnly yes
```

Configura el nombre real del servidor y tu usuario. Usa una clave privada protegida con frase de paso y un agente SSH. Verifica la huella del servidor con el administrador por un canal independiente antes de registrar el host en `known_hosts`. Los scripts exigen un host conocido y autenticación sin interacción. Si el perfil o la autenticación faltan, el despliegue se interrumpe.

El punto de entrada conservado es `bash legacy/desplegar_servidor.sh` desde la raíz; el script resuelve la carpeta actual `android/` respecto a su ubicación. La copia de `versiones/v0.1/` conserva el comportamiento de su época y requiere revisión manual. Puedes seleccionar otro alias privado mediante `BOBIK_SSH_HOST`. El paquete excluye archivos locales, claves y directorios de compilación; revisa que tus archivos fuente no contengan secretos antes de desplegar. No se ha validado un despliegue remoto después de archivar estos scripts.

No guardes contraseñas, claves privadas, copias del historial ni registros de ejecución en Git. Rota de inmediato cualquier credencial que haya estado publicada, aunque se retire del historial.
