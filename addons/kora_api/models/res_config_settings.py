from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    """Ajustes > Kora: todo lo que la tienda necesita configurar se cambia desde Odoo."""

    _inherit = "res.config.settings"

    kora_frontend_url = fields.Char("Dirección de la web", config_parameter="kora.frontend_url")
    kora_help_email = fields.Char("Correo de ayuda", config_parameter="kora.help_email")
    kora_mail_from = fields.Char("Remitente de los correos", config_parameter="kora.mail_from")
    kora_google_client_id = fields.Char("ID de cliente de Google", config_parameter="kora.google_client_id")
    kora_facebook_app_id = fields.Char("ID de la app de Facebook", config_parameter="kora.facebook_app_id")
    kora_facebook_app_secret = fields.Char("Clave secreta de la app de Facebook", config_parameter="kora.facebook_app_secret")
    kora_stripe_state = fields.Char("Estado de Stripe", compute="_compute_kora_stripe_state")

    def _compute_kora_stripe_state(self):
        provider = self.env["payment.provider"].sudo().search([("code", "=", "stripe")], limit=1)
        label = dict(provider._fields["state"]._description_selection(self.env)).get(provider.state, "")
        for settings in self:
            settings.kora_stripe_state = label or "No instalado"

    def action_kora_open_stripe(self):
        provider = self.env.ref("payment.payment_provider_stripe")
        return {
            "type": "ir.actions.act_window",
            "res_model": "payment.provider",
            "res_id": provider.id,
            "view_mode": "form",
            "target": "current",
        }
