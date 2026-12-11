import secrets
import uuid
from datetime import timedelta

from odoo import api, fields, models

TWO_FACTOR_MINUTES = 10
TWO_FACTOR_MAX_ATTEMPTS = 5
RESET_TOKEN_MINUTES = 30


class KoraTwoFactorCode(models.Model):
    _name = "kora.two.factor.code"
    _description = "Código de verificación en dos pasos"
    _order = "create_date desc, id desc"

    email = fields.Char(required=True, index=True)
    code = fields.Char(required=True)
    expires_at = fields.Datetime(required=True)
    used = fields.Boolean(default=False)
    attempts = fields.Integer("Intentos fallidos", default=0)

    @api.model
    def kora_generate(self, email):
        """Crea un código nuevo (anulando los anteriores) y devuelve el registro."""
        self.sudo().search([("email", "=", email)]).unlink()
        return self.sudo().create({
            "email": email,
            "code": f"{secrets.randbelow(1_000_000):06d}",
            "expires_at": fields.Datetime.now() + timedelta(minutes=TWO_FACTOR_MINUTES),
        })

    @api.model
    def kora_validate(self, email, code):
        record = self.sudo().search([
            ("email", "=", email),
            ("used", "=", False),
            ("expires_at", ">", fields.Datetime.now()),
        ], limit=1)
        if not record:
            return False
        if not code or not secrets.compare_digest(record.code, str(code)):
            # Tras 5 fallos el código deja de valer y hay que pedir otro
            record.attempts += 1
            if record.attempts >= TWO_FACTOR_MAX_ATTEMPTS:
                record.used = True
            return False
        record.used = True
        return True


class KoraPasswordResetToken(models.Model):
    _name = "kora.password.reset.token"
    _description = "Token de restablecimiento de contraseña"

    token = fields.Char(required=True, index=True, default=lambda self: str(uuid.uuid4()))
    user_id = fields.Many2one("res.users", required=True, ondelete="cascade")
    expires_at = fields.Datetime(required=True,
                                 default=lambda self: fields.Datetime.now() + timedelta(minutes=RESET_TOKEN_MINUTES))
    used = fields.Boolean(default=False)

    _token_unique = models.Constraint("UNIQUE(token)", "El token debe ser único.")

    def kora_reset_link(self):
        self.ensure_one()
        base = self.env["ir.config_parameter"].sudo().get_param("kora.frontend_url", "")
        return f"{base.rstrip('/')}/reset-password?token={self.token}"
