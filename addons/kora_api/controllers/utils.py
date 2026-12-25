"""Utilidades comunes de la API: autenticación JWT, JSON, errores y CORS."""

import functools
import inspect
import json
import logging
import os
import secrets

from psycopg2 import IntegrityError

from odoo import http
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.http import request

from ..tools import jwt

_logger = logging.getLogger(__name__)

API_PREFIX = "/api/v1"
CORS_ORIGIN = os.environ.get("KORA_FRONTEND_URL") or "http://localhost:3000"
CORS_HEADERS = {
    "Access-Control-Allow-Origin": CORS_ORIGIN,
    "Access-Control-Allow-Credentials": "true",
    "Vary": "Origin",
}
PREFLIGHT_HEADERS = {
    **CORS_HEADERS,
    "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept, Origin, X-Requested-With, X-Kora-OAuth-Secret",
    "Access-Control-Max-Age": "3600",
}


class KoraApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def json_response(data=None, status=200):
    """Respuesta JSON. Con data=None devuelve el cuerpo vacío, como Spring."""
    if data is None:
        return request.make_response("", headers=list(CORS_HEADERS.items()), status=status)
    return request.make_json_response(data, headers=CORS_HEADERS, status=status)


def json_error(message, status=400):
    return json_response({"status": status, "error": message, "message": message}, status)


def get_json_body(default=None):
    raw = request.httprequest.get_data(as_text=True)
    if not raw or not raw.strip():
        return {} if default is None else default
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise KoraApiError(400, "El cuerpo de la petición no es un JSON válido") from exc


def get_config(key, default=""):
    return request.env["ir.config_parameter"].sudo().get_param(f"kora.{key}", default) or default


def rate_limit(action, email=None):
    """Corta con 429 si la IP o el email superan los intentos permitidos para esta acción."""
    ip = request.httprequest.remote_addr or "unknown"
    keys = [f"ip:{ip}"]
    if email:
        keys.append(f"email:{str(email).strip().lower()}")
    if not request.env["kora.rate.limit"].sudo().kora_hit(action, keys):
        raise KoraApiError(429, "Demasiados intentos. Espera unos minutos y vuelve a intentarlo.")


def issue_token(user):
    """Genera el JWT con los mismos claims que el backend Spring."""
    claims = {
        "sub": user.login,
        "id": user.id,
        "name": user.name,
        "username": user.kora_username,
        "role": "ADMIN" if user.kora_is_admin() else "USER",
        "sv": user.kora_session_version,
        "jti": secrets.token_hex(16),  # identifica esta sesión: al cerrar sesión se revoca
    }
    return jwt.encode(claims, get_config("jwt_secret"))


def issue_purpose_token(purpose, user, lifetime):
    """Token firmado para un solo uso concreto («2fa», «trusted»...). No sirve como sesión:
    se firma con otra clave derivada del secreto JWT."""
    claims = {"purpose": purpose, "id": user.id, "sv": user.kora_session_version}
    return jwt.encode(claims, _purpose_secret(purpose), lifetime=lifetime)


def read_purpose_token(purpose, token):
    """Devuelve el usuario de un token de propósito válido, o un recordset vacío."""
    Users = request.env["res.users"].sudo()
    if not token or not get_config("jwt_secret"):
        return Users.browse()
    try:
        payload = jwt.decode(str(token), _purpose_secret(purpose))
    except jwt.InvalidToken:
        return Users.browse()
    user = Users.browse(int(payload.get("id") or 0)).exists()
    if (payload.get("purpose") != purpose or not user or not user.active
            or payload.get("sv", 0) != user.kora_session_version):
        return Users.browse()
    return user


def _purpose_secret(purpose):
    return f"{get_config('jwt_secret')}:{purpose}"


def session_payload():
    """Contenido del token Bearer de la petición, ya comprobado (firma y caducidad), o None."""
    header = request.httprequest.headers.get("Authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    secret = get_config("jwt_secret")
    if not secret:
        raise KoraApiError(500, "JWT no configurado en el servidor")
    try:
        return jwt.decode(header[7:].strip(), secret)
    except jwt.InvalidToken as exc:
        raise KoraApiError(401, str(exc)) from exc


def authenticated_user(required=True):
    """Devuelve el usuario del token Bearer, o None si no hay token y no es obligatorio."""
    payload = session_payload()
    if payload is None:
        if required:
            raise KoraApiError(401, "No autenticado")
        return None
    if payload.get("purpose"):
        raise KoraApiError(401, "Token no válido")
    user = request.env["res.users"].sudo().browse(int(payload.get("id") or 0)).exists()
    if not user or not user.active:
        raise KoraApiError(401, "Usuario no encontrado")
    # Tras cambiar o restablecer la contraseña, las sesiones anteriores dejan de valer
    if payload.get("sv", 0) != user.kora_session_version:
        raise KoraApiError(401, "La sesión ha caducado. Vuelve a iniciar sesión.")
    # Sesión cerrada con «Cerrar sesión»
    if request.env["kora.revoked.token"].kora_is_revoked(payload.get("jti")):
        raise KoraApiError(401, "La sesión está cerrada. Vuelve a iniciar sesión.")
    return user


def kora_route(routes, methods, auth=None):
    """Declara un endpoint de la API Kora.

    auth: None (público), "optional" o "user".
    Si la función tiene un parámetro "user", recibe el usuario autenticado.
    """

    def decorator(func):
        accepted = set(inspect.signature(func).parameters)

        @functools.wraps(func)
        def wrapper(self, **kwargs):
            if request.httprequest.method == "OPTIONS":
                return request.make_response("", headers=list(PREFLIGHT_HEADERS.items()), status=204)
            try:
                if auth:
                    user = authenticated_user(required=auth != "optional")
                    kwargs["user"] = user
                return func(self, **{key: value for key, value in kwargs.items() if key in accepted})
            except KoraApiError as exc:
                request.env.cr.rollback()
                return json_error(exc.message, exc.status)
            except MissingError as exc:
                request.env.cr.rollback()
                return json_error(str(exc), 404)
            except AccessError as exc:
                request.env.cr.rollback()
                return json_error(str(exc), 403)
            except IntegrityError:
                request.env.cr.rollback()
                return json_error("El registro ya existe", 409)
            except (ValidationError, UserError) as exc:
                request.env.cr.rollback()
                return json_error(exc.args[0] if exc.args else str(exc), 400)
            except Exception:
                request.env.cr.rollback()
                _logger.exception("Error inesperado en %s", request.httprequest.path)
                return json_error("Error interno del servidor", 500)

        return http.route(
            routes, type="http", auth="public", methods=methods, csrf=False, save_session=False,
        )(wrapper)

    return decorator


def to_float(value):
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def to_int(value):
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
