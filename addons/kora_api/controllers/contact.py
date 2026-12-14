"""Formulario de contacto de la web. Los mensajes se gestionan en Odoo (Kora › Mensajes de contacto)."""

from odoo import http
from odoo.http import request

from .utils import KoraApiError, get_json_body, json_response, kora_route


class KoraContactController(http.Controller):

    @kora_route("/api/contact", ["POST"])
    def submit(self):
        body = get_json_body()
        if not (body.get("email") or "").strip() or not (body.get("message") or "").strip():
            raise KoraApiError(400, "Email y mensaje son obligatorios")
        request.env["kora.contact.report"].sudo().create({
            "name": body.get("name"),
            "email": body["email"].strip(),
            "subject": body.get("subject") or "Sin asunto",
            "message": body["message"],
        })
        return json_response({"message": "Mensaje enviado correctamente"})
