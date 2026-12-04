from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class KoraReview(models.Model):
    _name = "kora.review"
    _description = "Reseña de producto Kora"
    _order = "create_date desc, id desc"

    user_id = fields.Many2one("res.users", string="Cliente", required=True, ondelete="cascade", index=True)
    product_tmpl_id = fields.Many2one("product.template", string="Producto", required=True, ondelete="cascade", index=True)
    rating = fields.Integer("Valoración", required=True)
    comment = fields.Text("Comentario")

    _user_product_unique = models.Constraint(
        "UNIQUE(user_id, product_tmpl_id)", "Ya has valorado este producto."
    )

    @api.constrains("rating")
    def _check_rating(self):
        for review in self:
            if not 1 <= review.rating <= 5:
                raise ValidationError(_("La valoración debe estar entre 1 y 5"))
