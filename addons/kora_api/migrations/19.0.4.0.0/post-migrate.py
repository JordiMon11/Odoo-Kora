"""4.0.0: mueve las fotos subidas antes (adjuntos sueltos) al campo de foto y copia a Odoo las externas."""

import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    cr.execute("""
        SELECT column_name FROM information_schema.columns
        WHERE table_name = 'kora_product_image' AND column_name = 'attachment_id'
    """)
    if cr.fetchone():
        cr.execute("SELECT id, attachment_id FROM kora_product_image WHERE attachment_id IS NOT NULL")
        for image_id, attachment_id in cr.fetchall():
            attachment = env["ir.attachment"].browse(attachment_id).exists()
            image = env["kora.product.image"].browse(image_id)
            if attachment and attachment.datas:
                image.write({"image": attachment.datas, "name": attachment.name, "external_url": False})
                attachment.unlink()
        cr.execute("ALTER TABLE kora_product_image DROP COLUMN attachment_id")
    pending = env["kora.product.image"].search([("external_url", "!=", False), ("image", "=", False)])
    copied = pending.kora_localize()
    _logger.info("Fotos copiadas a Odoo: %s de %s", copied, len(pending))
    env["product.template"].search([("kora_image_ids", "!=", False)])._kora_sync_main_image()
