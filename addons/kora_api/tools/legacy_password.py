"""Comprobación de contraseñas BCrypt importadas de Spring ($2a$, $2b$, $2y$)."""

import hmac
import logging

_logger = logging.getLogger(__name__)


def _system_crypt(password, hashed):
    try:
        import crypt  # noqa: deprecated, existe hasta Python 3.12

        return crypt.crypt(password, hashed)
    except ImportError:
        pass
    # Python 3.13+: llamada directa a libcrypt
    try:
        import ctypes
        import ctypes.util

        name = ctypes.util.find_library("crypt") or "libcrypt.so.1"
        libcrypt = ctypes.CDLL(name)
        libcrypt.crypt.restype = ctypes.c_char_p
        libcrypt.crypt.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        result = libcrypt.crypt(password.encode("utf-8"), hashed.encode())
        return result.decode() if result else None
    except (OSError, AttributeError):
        return None


def bcrypt_matches(password, hashed):
    if not password or not hashed or not hashed.startswith(("$2a$", "$2b$", "$2y$")):
        return False
    pwd = password.encode("utf-8")
    # 1. Paquete bcrypt (el más rápido)
    try:
        import bcrypt
        # bcrypt solo acepta $2a$ / $2b$: $2y$ es equivalente
        return bcrypt.checkpw(pwd, hashed.replace("$2y$", "$2b$", 1).encode())
    except ImportError:
        pass
    except ValueError:
        return False
    # 2. crypt del sistema (libxcrypt de Ubuntu/Debian entiende bcrypt)
    result = _system_crypt(password, hashed)
    if result:
        return hmac.compare_digest(result, hashed)
    # 3. passlib (dependencia de Odoo), si tiene un backend bcrypt disponible
    try:
        from passlib.hash import bcrypt as passlib_bcrypt
        return passlib_bcrypt.verify(password, hashed)
    except Exception:  # noqa: BLE001
        _logger.error("No hay ninguna librería para comprobar contraseñas BCrypt. Instala el paquete python 'bcrypt'.")
        return False
