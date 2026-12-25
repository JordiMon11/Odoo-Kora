"""Límite de peticiones por IP y por email para login, 2FA y recuperar contraseña."""

from datetime import timedelta

from odoo import api, fields, models

# acción: (intentos permitidos, ventana en minutos)
LIMITS = {
    "login": (10, 15),
    "check_email": (30, 15),
    "2fa_send": (5, 15),
    "2fa_verify": (10, 15),
    "forgot_password": (5, 60),
    "reset_password": (10, 15),
}
KEEP_HOURS = 24


class KoraRateLimit(models.Model):
    _name = "kora.rate.limit"
    _description = "Intento registrado para el límite de peticiones"
    _order = "id desc"

    action = fields.Char(required=True, index=True)
    key = fields.Char(required=True, index=True)

    @api.model
    def kora_hit(self, action, keys):
        """Registra un intento y devuelve False si alguna de las claves supera el límite.

        Se guarda con un cursor propio para que cuente aunque la petición falle y se deshaga.
        """
        if self.env["ir.config_parameter"].sudo().get_param("kora.rate_limit", "1") in ("0", "False", "false"):
            return True
        limit, minutes = LIMITS[action]
        keys = [key for key in keys if key]
        since = fields.Datetime.now() - timedelta(minutes=minutes)
        with self.env.registry.cursor() as cr:
            env = self.env(cr=cr, su=True)
            Model = env[self._name]
            allowed = all(
                Model.search_count([("action", "=", action), ("key", "=", key), ("create_date", ">=", since)]) < limit
                for key in keys
            )
            Model.create([{"action": action, "key": key} for key in keys])
        return allowed

    @api.model
    def _cron_cleanup(self):
        self.sudo().search([("create_date", "<", fields.Datetime.now() - timedelta(hours=KEEP_HOURS))]).unlink()
