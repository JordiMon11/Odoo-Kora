from odoo import _, api, fields, models
from odoo.exceptions import UserError

GENDERS = [("MEN", "Hombre"), ("WOMEN", "Mujer"), ("KIDS", "Niños"), ("UNISEX", "Unisex")]


class ProductTemplate(models.Model):
    _inherit = "product.template"

    kora_published = fields.Boolean("Publicado en Kora", default=True, help="Visible en la tienda Kora.")
    kora_brand = fields.Char("Marca")
    kora_gender = fields.Selection(GENDERS, string="Género")
    kora_image_ids = fields.One2many("kora.product.image", "product_tmpl_id", string="Imágenes Kora")
    kora_review_ids = fields.One2many("kora.review", "product_tmpl_id", string="Reseñas")
    kora_legacy_id = fields.Integer("ID en Spring", copy=False, index=True, readonly=True)

    def kora_image_urls(self):
        self.ensure_one()
        return self.kora_image_ids.sorted("sequence").mapped("url")

    def kora_set_images(self, urls):
        """Sustituye la lista de imágenes manteniendo el orden recibido."""
        self.ensure_one()
        existing = {image.url: image for image in self.kora_image_ids}
        kept = self.env["kora.product.image"]
        for index, url in enumerate(dict.fromkeys(url for url in urls or [] if url)):
            if url in existing:
                existing[url].sequence = index
                kept |= existing[url]
            else:
                kept |= kept.create({"product_tmpl_id": self.id, "url": url, "sequence": index})
        (self.kora_image_ids - kept).unlink()

    def kora_add_images(self, urls):
        self.ensure_one()
        current = self.kora_image_urls()
        self.kora_set_images(current + [url for url in urls if url not in current])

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
    _description = "Imagen de producto Kora"
    _order = "sequence, id"

    product_tmpl_id = fields.Many2one("product.template", required=True, ondelete="cascade", index=True)
    url = fields.Char("URL", required=True)
    sequence = fields.Integer(default=0)
    attachment_id = fields.Many2one("ir.attachment", string="Archivo", ondelete="set null")

    def unlink(self):
        attachments = self.attachment_id
        result = super().unlink()
        attachments.sudo().unlink()
        return result
