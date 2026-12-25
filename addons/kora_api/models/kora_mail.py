"""Diseño común de los correos de la tienda e iconos incrustados en el propio correo."""

import logging
import re

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import config
from odoo.tools import html2plaintext
from odoo.tools.misc import file_open

_logger = logging.getLogger(__name__)

ICON_DIR = "kora_api/static/img/mail"
# Iconos de las plantillas: <img src=".../kora_api/static/img/mail/<nombre>.png">
ICON_SRC = re.compile(r'src="[^"]*?/kora_api/static/img/mail/([\w-]+)\.png"')
# Lo que no debe salir en la versión de texto: estilos, iconos y el texto de vista previa
PLAIN_TEXT_NOISE = re.compile(r'<style.*?</style>|<img[^>]*>|<div style="display:none[^>]*>.*?</div>', re.S)


def _plain_text(html):
    """Versión de texto del correo, limpia: sin estilos, iconos, asteriscos ni líneas vacías de más."""
    text = html2plaintext(PLAIN_TEXT_NOISE.sub("", html))
    text = re.sub(r"\*+", "", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


class KoraMailLayout(models.AbstractModel):
    _name = "kora.mail.layout"
    _description = "Diseño de los correos Kora"

    @api.model
    def kora_mail_context(self):
        """Datos del pie y de los botones, comunes a todos los correos."""
        params = self.env["ir.config_parameter"].sudo()
        return {
            "help_email": params.get_param("kora.help_email") or "koramailhelp@gmail.com",
            "shop_url": (params.get_param("kora.frontend_url") or "").rstrip("/"),
            "year": fields.Date.context_today(self).year,
        }

    @api.model
    def kora_send_test_mails(self, email_to):
        """Envía a ``email_to`` todos los correos de la tienda con datos de ejemplo.

        Sirve para revisar el diseño en un buzón real. El cliente, los productos, el pedido y el
        mensaje de ejemplo se crean dentro de un punto de guardado que se deshace al terminar,
        así que en la base de datos no queda nada. Devuelve el número de correos enviados y los
        errores de envío.
        """
        email_to = (email_to or "").strip()
        if not email_to:
            raise UserError(_("Escribe la dirección a la que enviar los correos de prueba."))
        env = self.env(su=True)
        with env.cr.savepoint() as savepoint:
            mails = self._kora_test_mails(env, email_to)
            mails.send(raise_exception=False)
            failed = mails.exists().filtered(lambda m: m.state == "exception")
            result = {
                "server": self._kora_smtp_description(),
                "sent": len(mails) - len(failed),
                "errors": [m.failure_reason or _("Error desconocido") for m in failed],
            }
            savepoint.rollback()
        return result

    @api.model
    def _kora_smtp_description(self):
        """Servidor por el que sale el correo: el de Ajustes > Técnico o, si no hay, el del .env (SMTP_*)."""
        server = self.env["ir.mail_server"].sudo().search([], order="sequence", limit=1)
        if server:
            return "%s:%s" % (server.smtp_host, server.smtp_port)
        return "%s:%s" % (config.get("smtp_server") or "localhost", config.get("smtp_port") or 25)

    @api.model
    def _kora_test_mails(self, env, email_to):
        """Crea los datos de ejemplo y un correo de cada plantilla (sin enviarlos)."""
        user = env["res.users"].kora_create_customer("Ana García", "ana_prueba", "ana.prueba@kora.invalid")
        products = []
        for name, price, size in (("Zapatilla Nube Blanca", 79.95, "40"), ("Sudadera Oversize Lila", 49.90, "M")):
            product = env["product.template"].create({"name": name, "type": "consu", "list_price": price})
            product.kora_set_sizes([{"size": size, "stock": 5}])
            products.append(product)
        order = env["sale.order"].create({
            "partner_id": user.partner_id.id,
            "kora_user_id": user.id,
            "kora_shipping_address": "Calle Mayor 12, 2º B, 08001 Barcelona",
            "order_line": [
                fields.Command.create({"product_id": products[0].product_variant_id.id, "product_uom_qty": 1,
                                       "price_unit": 79.95, "tax_ids": [fields.Command.clear()]}),
                fields.Command.create({"product_id": products[1].product_variant_id.id, "product_uom_qty": 2,
                                       "price_unit": 49.90, "tax_ids": [fields.Command.clear()]}),
            ],
        })
        order.name = "KOR-PRUEBA"
        code = env["kora.two.factor.code"].kora_generate(user.login)
        token, plain_token = env["kora.password.reset.token"].kora_issue(user)
        report = env["kora.contact.report"].create({
            "name": "Ana García",
            "email": user.login,
            "subject": "Cambio de talla",
            "message": "Hola, compré unas zapatillas en la talla 40 y me quedan pequeñas.\n¿Puedo cambiarlas por una 41?",
            "admin_reply": "Hola Ana:\n\nClaro que sí. Puedes devolverlas en los próximos 30 días desde tu área "
                           "de cliente y te enviamos la talla 41 sin coste.\n\nUn saludo.",
        })
        # Solo a la dirección de prueba, nunca al cliente de ejemplo
        values = {"email_to": email_to, "recipient_ids": [fields.Command.clear()]}
        Mail = env["mail.mail"]

        def build(xmlid, record, **context):
            template = env.ref(xmlid).with_context(**context)
            return Mail.browse(template.send_mail(record.id, email_values=values))

        mails = build("kora_api.mail_template_two_factor", code)
        mails |= build("kora_api.mail_template_password_reset", token, kora_reset_token=plain_token)
        mails |= build("kora_api.mail_template_password_changed", user)
        mails |= build("kora_api.mail_template_order_confirmation", order)
        for status in ("PENDING", "SHIPPED", "IN_TRANSIT", "DELIVERED"):
            order.kora_status = status
            mails |= build("kora_api.mail_template_order_status", order)
        mails |= build("kora_api.mail_template_contact_reply", report)
        return mails


class IrMailServer(models.Model):
    _inherit = "ir.mail_server"

    def _build_email__(self, email_from, email_to, subject, body, *args, **kwargs):  # noqa: PLW3201
        """Los iconos de los correos Kora viajan dentro del correo (imágenes CID).

        Así se ven en Gmail, Outlook o Apple Mail aunque Odoo no sea accesible desde
        Internet (por ejemplo, en local) y sin que el cliente tenga que «mostrar imágenes».
        """
        icons = []

        def to_cid(match):
            if match.group(1) not in icons:
                icons.append(match.group(1))
            return f'src="cid:kora-{match.group(1)}"'

        if body and "/kora_api/static/img/mail/" in body:
            body = ICON_SRC.sub(to_cid, str(body))
            kwargs["body_alternative"] = _plain_text(body)
            kwargs["subtype_alternative"] = "plain"
        msg = super()._build_email__(email_from, email_to, subject, body, *args, **kwargs)
        html = msg.get_body(("html",)) if icons else None
        for name in icons if html is not None else []:
            try:
                with file_open(f"{ICON_DIR}/{name}.png", "rb") as image:
                    content = image.read()
            except FileNotFoundError:
                _logger.warning("Icono de correo no encontrado: %s", name)
                continue
            html.add_related(content, "image", "png", cid=f"<kora-{name}>", filename=f"{name}.png",
                             disposition="inline")
        return msg


class KoraTestMailWizard(models.TransientModel):
    """Ventana de Ajustes > Kora para mandar todos los correos de la tienda a una dirección."""

    _name = "kora.test.mail.wizard"
    _description = "Enviar correos de prueba"

    email = fields.Char("Enviar a", required=True, default=lambda self: self.env.user.email)

    def action_send(self):
        self.ensure_one()
        result = self.env["kora.mail.layout"].kora_send_test_mails(self.email)
        if result["errors"]:
            params = {"type": "danger", "sticky": True, "message": "No se han podido enviar %s correos por %s: %s" % (
                len(result["errors"]), result["server"], result["errors"][0])}
        else:
            message = "Enviados %s correos de prueba a %s a través de %s." % (result["sent"], self.email, result["server"])
            if result["server"].startswith("mailpit"):
                message += (" Es el buzón de pruebas: los correos están en http://localhost:8025."
                            " Para que lleguen a Gmail, pon SMTP_HOST=smtp.gmail.com en el .env.")
            params = {"type": "success", "sticky": True, "message": message}
        params["next"] = {"type": "ir.actions.act_window_close"}
        return {"type": "ir.actions.client", "tag": "display_notification", "params": params}
