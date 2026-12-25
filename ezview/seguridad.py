"""Contraseñas, sesiones y claves de las pulseras."""

import hashlib
import hmac
import secrets
import time

_N, _R, _P = 2**14, 8, 5


def cifrar_clave(clave: str) -> str:
    sal = secrets.token_bytes(16)
    return f"{sal.hex()}${_scrypt(clave, sal).hex()}"


def clave_correcta(clave: str, guardada: str) -> bool:
    sal, resumen = guardada.split("$")
    return hmac.compare_digest(_scrypt(clave, bytes.fromhex(sal)), bytes.fromhex(resumen))


def _scrypt(clave: str, sal: bytes) -> bytes:
    return hashlib.scrypt(clave.encode(), salt=sal, n=_N, r=_R, p=_P, maxmem=64 * 1024 * 1024)


def nuevo_token() -> str:
    return secrets.token_urlsafe(32)


def resumen(token: str) -> str:
    """Los tokens son largos y aleatorios: basta con guardar su SHA-256."""
    return hashlib.sha256(token.encode()).hexdigest()


# Se usa cuando el correo no existe, para que la respuesta tarde lo mismo.
CLAVE_FICTICIA = cifrar_clave(secrets.token_urlsafe(16))


class LimiteIntentos:
    """Frena los intentos repetidos. Vive en memoria: sirve para un solo proceso."""

    def __init__(self, maximo: int = 5, segundos: int = 300):
        self.maximo, self.segundos = maximo, segundos
        self._fallos: dict[str, list[float]] = {}

    def bloqueado(self, quien: str) -> bool:
        ahora = time.monotonic()
        for k in list(self._fallos):
            self._fallos[k] = [t for t in self._fallos[k] if ahora - t < self.segundos]
            if not self._fallos[k]:
                del self._fallos[k]
        return len(self._fallos.get(quien, [])) >= self.maximo

    def fallo(self, quien: str) -> None:
        self._fallos.setdefault(quien, []).append(time.monotonic())

    def limpiar(self, quien: str) -> None:
        self._fallos.pop(quien, None)
