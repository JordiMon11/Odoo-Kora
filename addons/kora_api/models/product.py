import base64
import logging
import re

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..tools import images as image_tools

_logger = logging.getLogger(__name__)
# Id de la foto en su dirección: /kora/fotos/<id> (actual) o /web/image/kora.product.image/<id>/... (antigua)
IMAGE_URL_ID = re.compile(r"(?:/kora/fotos/|/web/image/kora\.product\.image/)(\d+)\b")
PHOTO_PATH = "/kora/fotos"

GENDERS = [("MEN", "Hombre"), ("WOMEN", "Mujer"), ("KIDS", "Niños"), ("UNISEX", "Unisex")]


class ProductTemplate(models.Model):
    _inherit = "product.template"

    kora_published = fields.Boolean("Publicado en Kora", default=True, help="Visible en la tienda Kora.")
    kora_brand = fields.Char("Marca")
    kora_gender = fields.Selection(GENDERS, string="Género")
    kora_featured = fields.Boolean(
        "Destacado", help="Sale en la portada y en las colecciones de la web (Hombre, Mujer, Kids, Sneakers)."
    )
    kora_image_ids = fields.One2many("kora.product.image", "product_tmpl_id", string="Imágenes Kora")
    kora_has_external_images = fields.Boolean(compute="_compute_kora_has_external_images")
    kora_review_ids = fields.One2many("kora.review", "product_tmpl_id", string="Reseñas")
    kora_legacy_id = fields.Integer("ID en Spring", copy=False, index=True, readonly=True)

    @api.depends("kora_image_ids.external_url")
    def _compute_kora_has_external_images(self):
        for template in self:
            template.kora_has_external_images = bool(template.kora_image_ids.filtered("external_url"))

    def kora_image_urls(self):
        """Fotos que ve la web: solo las guardadas en Odoo (las externas pendientes no se publican)."""
        self.ensure_one()
        return self.kora_image_ids.filtered("image").sorted("sequence").mapped("url")

    def _kora_find_image(self, url):
        match = IMAGE_URL_ID.search(url or "")
        if match:
            return self.kora_image_ids.filtered(lambda image: image.id == int(match.group(1)))[:1]
        return self.kora_image_ids.filtered(lambda image: url in (image.url, image.external_url))[:1]

    def kora_add_image_content(self, content, filename, sequence=None):
        """Guarda una foto subida (bytes) en Odoo."""
        self.ensure_one()
        if sequence is None:
            sequence = max(self.kora_image_ids.mapped("sequence") or [-1]) + 1
        return self.env["kora.product.image"].sudo().create({
            "product_tmpl_id": self.id,
            "name": filename,
            "image": base64.b64encode(content),
            "sequence": sequence,
        })

    def kora_set_images(self, urls):
        """Deja las fotos en el orden recibido. Las URL externas se descargan a Odoo."""
        self.ensure_one()
        kept = self.env["kora.product.image"]
        for index, url in enumerate(dict.fromkeys(url for url in urls or [] if url)):
            image = self._kora_find_image(url)
            if image:
                image.sequence = index
            elif url.startswith(("http://", "https://")):
                try:
                    content, name = image_tools.download(url)
                except image_tools.ImageError as exc:
                    raise UserError(str(exc)) from exc
                image = self.kora_add_image_content(content, name, index)
            else:
                continue
            kept |= image
        (self.kora_image_ids - kept).unlink()

    def kora_add_images(self, urls):
        self.ensure_one()
        current = self.kora_image_urls()
        self.kora_set_images(current + [url for url in urls if url not in current])

    def _kora_sync_main_image(self):
        """La primera foto de la tienda es también la imagen del producto en Odoo."""
        for template in self:
            first = template.kora_image_ids.filtered("image").sorted("sequence")[:1]
            if (template.image_1920 or False) != (first.image or False):
                template.image_1920 = first.image or False

    def action_kora_download_external_images(self):
        """Botón: copia a Odoo las fotos que aún apuntan a otra web (Cloudinary, Spring...)."""
        self.mapped("kora_image_ids").filtered("external_url").kora_localize()

    @api.model
    def kora_category(self, name):
        """Devuelve la categoría de producto con ese nombre, creándola si no existe."""
        if not name:
            return self.env.ref("product.product_category_all", raise_if_not_found=False) or self.env["product.category"]
        Category = self.env["product.category"].sudo()
        root = self.env.ref("product.product_category_all", raise_if_not_found=False)
        return Category.search([("name", "=ilike", name.strip())], limit=1) or Category.create(
            {"name": name.strip(), "parent_id": root.id if root else False}
        )

    @api.model
    def kora_size_value(self, name):
        """Devuelve el valor de talla con ese nombre, creándolo si no existe."""
        attribute = self.env.ref("kora_api.attribute_size")
        Value = self.env["product.attribute.value"].sudo()
        name = name.strip().upper()
        return Value.search([("attribute_id", "=", attribute.id), ("name", "=ilike", name)], limit=1) or Value.create(
            {"attribute_id": attribute.id, "name": name}
        )

    def kora_set_sizes(self, entries):
        """Define las tallas y su stock. entries: [{"size": "M", "stock": 5}, ...]."""
        self.ensure_one()
        attribute = self.env.ref("kora_api.attribute_size")
        stock_by_value = {}
        for entry in entries or []:
            size = (entry.get("size") or "").strip()
            if size:
                stock_by_value[self.kora_size_value(size).id] = int(entry.get("stock") or 0)

        line = self.attribute_line_ids.filtered(lambda l: l.attribute_id == attribute)
        if stock_by_value:
            value_ids = list(stock_by_value)
            if line:
                line.value_ids = [fields.Command.set(value_ids)]
            else:
                self.attribute_line_ids = [fields.Command.create({"attribute_id": attribute.id, "value_ids": [fields.Command.set(value_ids)]})]
        elif line:
            line.unlink()

        for variant in self.product_variant_ids:
            value = variant.kora_size_value_id
            variant.kora_stock = stock_by_value.get(value.id, 0) if value else 0

    def kora_size_variants(self):
        """Variantes activas con talla, ordenadas como en Odoo."""
        self.ensure_one()
        return self.product_variant_ids.filtered("kora_size_value_id").sorted(
            lambda v: (v.kora_size_value_id.sequence, v.kora_size_value_id.id)
        )


class ProductProduct(models.Model):
    _inherit = "product.product"

    kora_stock = fields.Integer("Stock Kora", default=0)
    kora_size_value_id = fields.Many2one(
        "product.attribute.value", string="Talla", compute="_compute_kora_size_value_id"
    )

    @api.depends("product_template_attribute_value_ids")
    def _compute_kora_size_value_id(self):
        attribute = self.env.ref("kora_api.attribute_size", raise_if_not_found=False)
        for variant in self:
            ptav = variant.product_template_attribute_value_ids.filtered(lambda v: v.attribute_id == attribute)
            variant.kora_size_value_id = ptav.product_attribute_value_id[:1]

    def kora_reserve(self, quantity):
        """Descuenta stock. Lanza error si no hay suficiente."""
        self.ensure_one()
        self.env.cr.execute("SELECT kora_stock FROM product_product WHERE id = %s FOR UPDATE", [self.id])
        if self.env.cr.fetchone()[0] < quantity:
            raise UserError(_("No hay stock suficiente"))
        self.kora_stock -= quantity

    def kora_release(self, quantity):
        self.ensure_one()
        self.kora_stock += quantity


class KoraProductImage(models.Model):
    _name = "kora.product.image"
    _description = "Foto de producto Kora"
    _order = "sequence, id"

    product_tmpl_id = fields.Many2one("product.template", string="Producto", required=True, ondelete="cascade", index=True)
    name = fields.Char("Nombre")
    sequence = fields.Integer(default=0)
    image = fields.Image("Foto", max_width=1920, max_height=1920)
    external_url = fields.Char(
        "URL externa", readonly=True,
        help="Solo en fotos antiguas que todavía no se han copiado a Odoo. "
             "Usa «Copiar fotos externas a Odoo» para traerlas.")
    url = fields.Char("URL pública", compute="_compute_url")

    @api.depends("image", "external_url", "write_date")
    def _compute_url(self):
        base = self.env["ir.config_parameter"].sudo().get_param("web.base.url", "").rstrip("/")
        for record in self:
            if record.image and record.id:
                unique = fields.Datetime.to_datetime(record.write_date).strftime("%Y%m%d%H%M%S") if record.write_date else ""
                # Dirección corta y propia de KORA. "v" cambia al cambiar la foto: el navegador no usa la antigua.
                record.url = f"{base}{PHOTO_PATH}/{record.id}?v={unique}"
            else:
                record.url = record.external_url or False

    def kora_localize(self):
        """Descarga a Odoo las fotos con URL externa. Devuelve cuántas se han copiado."""
        copied = 0
        for record in self.filtered("external_url"):
            try:
                content, name = image_tools.download(record.external_url)
            except image_tools.ImageError as exc:
                _logger.warning("%s", exc)
                continue
            record.write({"image": base64.b64encode(content), "name": record.name or name, "external_url": False})
            copied += 1
        return copied

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.product_tmpl_id._kora_sync_main_image()
        return records

    def write(self, vals):
        result = super().write(vals)
        if {"image", "sequence", "product_tmpl_id"} & set(vals):
            self.product_tmpl_id._kora_sync_main_image()
        return result

    def unlink(self):
        templates = self.product_tmpl_id
        result = super().unlink()
        templates.exists()._kora_sync_main_image()
        return result
