"""Utilidades comunes para todos los endpoints de la API."""

import functools
import json
import logging

from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.http import request

_logger = logging.getLogger(__name__)

API_PREFIX = "/api/v1"


def json_response(data, status=200):
    """Devuelve una respuesta JSON."""
    return request.make_json_response(data, status=status)


def json_error(message, status=400):
    """Devuelve un error JSON con formato estándar."""
    return json_response({"error": {"code": status, "message": message}}, status)


def get_json_body():
    """Lee el cuerpo de la petición como JSON."""
    if request.httprequest.mimetype != "application/json":
        raise ValueError("Falta la cabecera Content-Type: application/json")
    raw = request.httprequest.get_data(as_text=True)
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ValueError("El cuerpo de la petición no es un JSON válido") from exc
    if not isinstance(data, dict):
        raise ValueError("El cuerpo de la petición debe ser un objeto JSON")
    return data


def serialize_record(record, fields):
    """Convierte un registro en diccionario. Los vacíos de Odoo (False) pasan a None."""
    data = record.read(fields)[0]
    return {
        name: value if value is not False or record._fields[name].type == "boolean" else None
        for name, value in data.items()
    }


def get_int_param(name, default, minimum=0, maximum=None):
    """Lee un parámetro numérico de la URL con valor por defecto y límites."""
    value = request.params.get(name)
    if value in (None, ""):
        return default
    try:
        value = int(value)
    except ValueError as exc:
        raise ValueError(f"El parámetro '{name}' debe ser un número entero") from exc
    value = max(value, minimum)
    if maximum is not None:
        value = min(value, maximum)
    return value


def api_endpoint(func):
    """Convierte las excepciones de Odoo en respuestas JSON y deshace cambios a medias."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except MissingError as exc:
            request.env.cr.rollback()
            return json_error(str(exc), 404)
        except AccessError as exc:
            request.env.cr.rollback()
            return json_error(str(exc), 403)
        except (ValidationError, UserError, ValueError) as exc:
            request.env.cr.rollback()
            return json_error(str(exc), 400)
        except Exception:
            request.env.cr.rollback()
            _logger.exception("Error inesperado en la API")
            return json_error("Error interno del servidor", 500)

    return wrapper
