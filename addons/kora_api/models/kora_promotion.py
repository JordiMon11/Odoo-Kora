from odoo import _, api, fields, models
from odoo.exceptions import UserError

DISCOUNT_TYPES = [("PERCENTAGE", "Porcentaje"), ("FIXED", "Importe fijo")]


class KoraPromotion(models.Model):
    _name = "kora.promotion"
    _description = "Código promocional Kora"
    _order = "id desc"
    _rec_name = "code"

    code = fields.Char("Código", required=True, index=True)
    description = fields.Char("Descripción")
    discount_type = fields.Selection(DISCOUNT_TYPES, string="Tipo", required=True, default="PERCENTAGE")
    discount_value = fields.Float("Valor del descuento")
    min_order_amount = fields.Float("Importe mínimo")
    max_uses = fields.Integer("Usos máximos", help="0 = ilimitado")
    current_uses = fields.Integer("Usos actuales", default=0)
    start_date = fields.Datetime("Inicio")
    end_date = fields.Datetime("Fin")
    is_active = fields.Boolean("Activa", default=True)
    applicable_category = fields.Char("Categoría aplicable", help="Vacío = toda la tienda")
    is_valid = fields.Boolean("Válida ahora", compute="_compute_is_valid")

    _code_unique = models.Constraint("UNIQUE(code)", "Ya existe una promoción con ese código.")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("code"):
                vals["code"] = vals["code"].strip().upper()
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("code"):
            vals["code"] = vals["code"].strip().upper()
        return super().write(vals)

    def _compute_is_valid(self):
        now = fields.Datetime.now()
        for promo in self:
            promo.is_valid = bool(
                promo.is_active
                and (not promo.start_date or promo.start_date <= now)
                and (not promo.end_date or promo.end_date >= now)
                and (not promo.max_uses or promo.current_uses < promo.max_uses)
            )

    @api.model
    def kora_find(self, code):
        return self.sudo().search([("code", "=ilike", (code or "").strip())], limit=1)

    @api.model
    def kora_code_exists(self, code, exclude_id=None):
        domain = [("code", "=ilike", code.strip())]
        if exclude_id:
            domain.append(("id", "!=", exclude_id))
        return bool(self.sudo().search_count(domain, limit=1))

    def kora_compute_discount(self, order_total):
        """Devuelve el descuento aplicable a un importe. Lanza error si no se cumple el mínimo."""
        self.ensure_one()
        if order_total is None:
            return 0.0
        if self.min_order_amount and order_total < self.min_order_amount:
            raise UserError(_("Importe mínimo para este código: %.2f €", self.min_order_amount))
        if self.discount_type == "PERCENTAGE":
            discount = order_total * self.discount_value / 100.0
        else:
            discount = self.discount_value
        return min(discount, order_total)
