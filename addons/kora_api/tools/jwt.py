"""JWT HS256 compatible con el token que emitía el backend Spring."""

import base64
import hashlib
import hmac
import json
import time

TOKEN_LIFETIME = 24 * 60 * 60


class InvalidToken(Exception):
    pass


def _b64encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64decode(data):
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _sign(message, secret):
    return hmac.new(secret.encode(), message.encode(), hashlib.sha256).digest()


def encode(claims, secret, lifetime=TOKEN_LIFETIME):
    now = int(time.time())
    payload = {**claims, "iat": now, "exp": now + lifetime}
    header = _b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64encode(json.dumps(payload, separators=(",", ":")).encode())
    signature = _b64encode(_sign(f"{header}.{body}", secret))
    return f"{header}.{body}.{signature}"


def decode(token, secret):
    try:
        header, body, signature = token.split(".")
        expected = _b64encode(_sign(f"{header}.{body}", secret))
        if not hmac.compare_digest(signature, expected):
            raise InvalidToken("Firma no válida")
        if json.loads(_b64decode(header)).get("alg") != "HS256":
            raise InvalidToken("Algoritmo no soportado")
        payload = json.loads(_b64decode(body))
    except (ValueError, TypeError) as exc:
        raise InvalidToken("Token mal formado") from exc
    if payload.get("exp", 0) < time.time():
        raise InvalidToken("Token caducado")
    return payload
