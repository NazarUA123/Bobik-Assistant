"""OS-bound secrets. No portable fallback key, no plaintext secret files."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
from typing import Protocol


class SecretStore(Protocol):
    def put(self, name: str, value: str) -> None: ...
    def get(self, name: str) -> str | None: ...
    def delete(self, name: str) -> None: ...


class Blob(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_byte))]


class DPAPIStore:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def _path(self, name):
        if not name or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789_-' for c in name):
            raise ValueError('Identificador de credencial inválido')
        return self.root / (name + '.dpapi')

    @staticmethod
    def _convert(raw: bytes, protect: bool) -> bytes:
        if os.name != 'nt':
            raise RuntimeError('Credenciales requieren Windows DPAPI; Linux necesita un adaptador Secret Service')
        buffer = ctypes.create_string_buffer(raw)
        source = Blob(len(raw), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))
        target = Blob()
        crypt = ctypes.WinDLL('crypt32', use_last_error=True)
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        # CRYPTPROTECT_UI_FORBIDDEN, CurrentUser (never LOCAL_MACHINE).
        if protect:
            fn = crypt.CryptProtectData
            fn.argtypes = [ctypes.POINTER(Blob), wintypes.LPCWSTR, ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
            ok = fn(ctypes.byref(source), 'BOBIK Server 2', None, None, None, 1, ctypes.byref(target))
        else:
            fn = crypt.CryptUnprotectData
            fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
            ok = fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target))
        if not ok:
            raise RuntimeError('DPAPI no pudo proteger o recuperar la credencial de este usuario (Windows %s)' % ctypes.get_last_error())
        try:
            return ctypes.string_at(target.data, target.size)
        finally:
            kernel.LocalFree.argtypes = [ctypes.c_void_p]
            kernel.LocalFree(ctypes.cast(target.data, ctypes.c_void_p))

    def put(self, name, value):
        dest = self._path(name)
        encrypted = self._convert(value.encode('utf-8'), True)
        tmp = dest.with_suffix('.dpapi.tmp')
        tmp.write_bytes(encrypted)
        tmp.replace(dest)

    def get(self, name):
        path = self._path(name)
        return self._convert(path.read_bytes(), False).decode('utf-8') if path.exists() else None

    def delete(self, name):
        self._path(name).unlink(missing_ok=True)
