"""Diseño común de los correos de la tienda e iconos incrustados en el propio correo."""

import logging
import re

from odoo import api, fields, models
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
