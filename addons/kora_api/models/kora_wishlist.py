from odoo import fields, models


class KoraWishlist(models.Model):
    _name = "kora.wishlist"
    _description = "Favorito Kora"
    _order = "create_date desc, id desc"

    user_id = fields.Many2one("res.users", string="Cliente", required=True, ondelete="cascade", index=True)
    product_tmpl_id = fields.Many2one("product.template", string="Producto", required=True, ondelete="cascade")

    _user_product_unique = models.Constraint(
        "UNIQUE(user_id, product_tmpl_id)", "El producto ya está en favoritos."
    )
