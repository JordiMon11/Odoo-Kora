"""Ejemplo CRUD de contactos. Sirve de plantilla para migrar el resto de endpoints."""

from odoo import http
from odoo.http import request

from .utils import API_PREFIX, api_endpoint, get_int_param, get_json_body, json_error, json_response, serialize_record

# Campos que se devuelven en la API
PARTNER_FIELDS = ["id", "name", "email", "phone", "is_company", "active"]

# Campos que el cliente puede enviar al crear o editar
PARTNER_WRITABLE = {"name", "email", "phone", "is_company"}


def _serialize(partner):
    """Convierte un contacto en un diccionario JSON."""
    return serialize_record(partner, PARTNER_FIELDS)


def _clean_values(body):
    """Se queda solo con los campos permitidos."""
    unknown = set(body) - PARTNER_WRITABLE
    if unknown:
        raise ValueError(f"Campos no permitidos: {', '.join(sorted(unknown))}")
    return body


def _get_partner(partner_id):
    """Busca un contacto por id respetando los permisos del usuario."""
    partner = request.env["res.partner"].browse(partner_id).exists()
    if not partner:
        return None
    partner.check_access("read")
    return partner


class KoraPartnersController(http.Controller):

    @http.route(f"{API_PREFIX}/partners", type="http", auth="bearer", methods=["GET"], csrf=False, save_session=False)
    @api_endpoint
    def list_partners(self):
        """Lista contactos. Parámetros: limit, offset, search."""
        limit = get_int_param("limit", 50, minimum=1, maximum=500)
        offset = get_int_param("offset", 0)
        domain = []
        search = request.params.get("search")
        if search:
            domain = ["|", ("name", "ilike", search), ("email", "ilike", search)]

        partners = request.env["res.partner"]
        records = partners.search(domain, limit=limit, offset=offset, order="id")
        return json_response({
            "count": partners.search_count(domain),
            "limit": limit,
            "offset": offset,
            "results": [_serialize(p) for p in records],
        })

    @http.route(f"{API_PREFIX}/partners/<int:partner_id>", type="http", auth="bearer", methods=["GET"], csrf=False, save_session=False)
    @api_endpoint
    def get_partner(self, partner_id):
        """Devuelve un contacto."""
        partner = _get_partner(partner_id)
        if not partner:
            return json_error("Contacto no encontrado", 404)
        return json_response(_serialize(partner))

    @http.route(f"{API_PREFIX}/partners", type="http", auth="bearer", methods=["POST"], csrf=False, save_session=False)
    @api_endpoint
    def create_partner(self):
        """Crea un contacto. El campo 'name' es obligatorio."""
        values = _clean_values(get_json_body())
        if not values.get("name"):
            raise ValueError("El campo 'name' es obligatorio")
        partner = request.env["res.partner"].create(values)
        return json_response(_serialize(partner), 201)

    @http.route(f"{API_PREFIX}/partners/<int:partner_id>", type="http", auth="bearer", methods=["PUT", "PATCH"], csrf=False, save_session=False)
    @api_endpoint
    def update_partner(self, partner_id):
        """Modifica un contacto."""
        partner = _get_partner(partner_id)
        if not partner:
            return json_error("Contacto no encontrado", 404)
        partner.write(_clean_values(get_json_body()))
        return json_response(_serialize(partner))

    @http.route(f"{API_PREFIX}/partners/<int:partner_id>", type="http", auth="bearer", methods=["DELETE"], csrf=False, save_session=False)
    @api_endpoint
    def delete_partner(self, partner_id):
        """Archiva un contacto (no lo borra físicamente)."""
        partner = _get_partner(partner_id)
        if not partner:
            return json_error("Contacto no encontrado", 404)
        partner.action_archive()
        return json_response({"id": partner_id, "archived": True})
