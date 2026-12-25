"""Sesiones cerradas: los tokens de los que se ha cerrado sesión dejan de valer al momento."""

from datetime import datetime, timezone

from odoo import api, fields, models


class KoraRevokedToken(models.Model):
    _name = "kora.revoked.token"
    _description = "Sesión cerrada (token revocado)"

    jti = fields.Char("Identificador del token", required=True, index=True)
    expires_at = fields.Datetime(required=True)

    _jti_unique = models.Constraint("UNIQUE(jti)", "El token ya está revocado.")

    @api.model
    def kora_revoke(self, payload):
        jti = payload.get("jti")
        if not jti or self.sudo().search_count([("jti", "=", jti)]):
            return
        expires = datetime.fromtimestamp(int(payload.get("exp", 0)), tz=timezone.utc).replace(tzinfo=None)
        # Los que ya han caducado no hace falta guardarlos
        self.sudo().search([("expires_at", "<", fields.Datetime.now())]).unlink()
        self.sudo().create({"jti": jti, "expires_at": expires})

    @api.model
    def kora_is_revoked(self, jti):
        return bool(jti) and bool(self.sudo().search_count([("jti", "=", jti)]))
