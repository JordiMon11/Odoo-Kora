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
    kora_test_email = fields.Char("Enviar a", default=lambda self: self.env.user.email)

    # Datos fiscales del emisor de las facturas (son los de la compañía de Odoo)
    kora_company_name = fields.Char("Razón social", related="company_id.name", readonly=False)
    kora_company_vat = fields.Char("NIF", related="company_id.vat", readonly=False)
    kora_company_street = fields.Char("Dirección", related="company_id.street", readonly=False)
    kora_company_zip = fields.Char("Código postal", related="company_id.zip", readonly=False)
    kora_company_city = fields.Char("Ciudad", related="company_id.city", readonly=False)
    kora_company_phone = fields.Char("Teléfono", related="company_id.phone", readonly=False)
    kora_company_registry = fields.Char("Registro mercantil", related="company_id.company_registry", readonly=False)

    def _compute_kora_stripe_state(self):
        provider = self.env["payment.provider"].sudo().search([("code", "=", "stripe")], limit=1)
        label = dict(provider._fields["state"]._description_selection(self.env)).get(provider.state, "")
        for settings in self:
            settings.kora_stripe_state = label or "No instalado"

    def action_kora_preview_invoice(self):
        """Abre la factura del último pedido de la tienda para ver cómo queda."""
        order = self.env["sale.order"].search([("kora_user_id", "!=", False), ("state", "=", "sale")], limit=1, order="id desc")
        if not order:
            return {"type": "ir.actions.client", "tag": "display_notification", "params": {
                "type": "warning", "message": "Todavía no hay ningún pedido de la tienda para ver su factura."}}
        return self.env.ref("kora_api.action_report_kora_invoice").report_action(order, config=False)

    def action_kora_send_test_mails(self):
        """Envía todos los correos de la tienda, con datos de ejemplo, para revisar el diseño."""
        self.ensure_one()
        result = self.env["kora.mail.layout"].kora_send_test_mails(self.kora_test_email)
        if result["errors"]:
            params = {"type": "danger", "sticky": True, "message": "No se han podido enviar %s correos por %s: %s" % (
                len(result["errors"]), result["server"], result["errors"][0])}
        else:
            message = "Enviados %s correos de prueba a %s a través de %s." % (
                result["sent"], self.kora_test_email, result["server"])
            if result["server"].startswith("mailpit"):
                message += (" Es el buzón de pruebas: los correos están en http://localhost:8025."
                            " Para que lleguen a Gmail, pon SMTP_HOST=smtp.gmail.com en el .env.")
            params = {"type": "success", "sticky": True, "message": message}
        return {"type": "ir.actions.client", "tag": "display_notification", "params": params}

    def action_kora_open_stripe(self):
        provider = self.env.ref("payment.payment_provider_stripe")
        return {
            "type": "ir.actions.act_window",
            "res_model": "payment.provider",
            "res_id": provider.id,
            "view_mode": "form",
            "target": "current",
        }
