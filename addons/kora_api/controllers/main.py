"""Endpoints generales: estado del servicio y usuario autenticado."""

from odoo import http, release
from odoo.http import request

from .utils import API_PREFIX, api_endpoint, json_response


class KoraApiController(http.Controller):

    @http.route(f"{API_PREFIX}/health", type="http", auth="none", methods=["GET"], csrf=False, save_session=False)
    def health(self):
        """Comprueba que el servicio responde. No requiere autenticación."""
        return json_response({"status": "ok", "odoo_version": release.version})

    @http.route(f"{API_PREFIX}/me", type="http", auth="bearer", methods=["GET"], csrf=False, save_session=False)
    @api_endpoint
    def me(self):
        """Devuelve los datos del usuario dueño de la API Key."""
        user = request.env.user
        return json_response({
            "id": user.id,
            "name": user.name,
            "login": user.login,
            "email": user.email or None,
            "company": {"id": user.company_id.id, "name": user.company_id.name},
            "lang": user.lang,
            "tz": user.tz or None,
        })
