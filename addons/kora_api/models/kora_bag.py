import uuid
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

BAG_LIFETIME_MINUTES = 30
DELETE_EXPIRED_AFTER_HOURS = 24
BAG_STATES = [("ACTIVE", "Activa"), ("PAID", "Pagada"), ("EXPIRED", "Caducada")]


class KoraBagError(UserError):
    """Error de negocio de la bolsa (bolsa inactiva o caducada)."""


class KoraBag(models.Model):
    _name = "kora.bag"
    _description = "Bolsa de compra Kora"
    _order = "write_date desc"
    _rec_name = "uuid"

    uuid = fields.Char("Identificador", required=True, readonly=True, copy=False, index=True,
                       default=lambda self: str(uuid.uuid4()))
    user_id = fields.Many2one("res.users", string="Cliente", index=True, ondelete="cascade")
    state = fields.Selection(BAG_STATES, string="Estado", default="ACTIVE", required=True, index=True)
    expires_at = fields.Datetime("Caduca", required=True,
                                 default=lambda self: fields.Datetime.now() + timedelta(minutes=BAG_LIFETIME_MINUTES))
    line_ids = fields.One2many("kora.bag.line", "bag_id", string="Artículos")
    stripe_payment_intent = fields.Char("PaymentIntent de Stripe", copy=False, index=True)
    order_id = fields.Many2one("sale.order", string="Pedido", copy=False, readonly=True)
    amount_total = fields.Float("Total", compute="_compute_amount_total")
    promotion_id = fields.Many2one("kora.promotion", string="Código promocional", ondelete="set null")
    discount_amount = fields.Float("Descuento", compute="_compute_amount_total")
    amount_due = fields.Float("A pagar", compute="_compute_amount_total")

    _uuid_unique = models.Constraint("UNIQUE(uuid)", "El identificador de la bolsa debe ser único.")

    @api.depends("line_ids.quantity", "line_ids.product_id.lst_price", "promotion_id")
    def _compute_amount_total(self):
        for bag in self:
            total = sum(line.product_id.lst_price * line.quantity for line in bag.line_ids)
            bag.amount_total = total
            bag.discount_amount = bag._kora_discount_for(total)
            bag.amount_due = round(total - bag.discount_amount, 2)

    def _kora_discount_for(self, total, force=False):
        """Descuento del código guardado en la bolsa. 0 si ya no es válido o no llega al mínimo.

        force=True no mira fechas ni usos: sirve para un pago ya hecho con el código cuando era válido.
        """
        promo = self.promotion_id
        if not promo or not total or not (force or promo.is_valid):
            return 0.0
        if promo.min_order_amount and total < promo.min_order_amount:
            return 0.0
        return round(promo.kora_compute_discount(total), 2)

    @api.model
    def kora_get(self, bag_uuid):
        return self.sudo().search([("uuid", "=", bag_uuid)], limit=1) if bag_uuid else self.sudo().browse()

    @api.model
    def kora_active_for_user(self, user):
        return self.sudo().search([
            ("user_id", "=", user.id),
            ("state", "=", "ACTIVE"),
            ("expires_at", ">", fields.Datetime.now()),
        ], limit=1)

    @api.model
    def kora_create(self, user=None):
        return self.sudo().create({"user_id": user.id if user else False})

    def kora_refresh(self):
        self.write({"expires_at": fields.Datetime.now() + timedelta(minutes=BAG_LIFETIME_MINUTES)})

    def kora_check_active(self):
        """Comprueba que la bolsa está activa. Si ha caducado, libera el stock."""
        self.ensure_one()
        if self.state != "ACTIVE":
            raise KoraBagError(_("La bolsa no está activa"))
        if self.expires_at < fields.Datetime.now():
            self.kora_expire()
            raise KoraBagError(_("La bolsa ha expirado"))

    def kora_expire(self):
        for bag in self:
            for line in bag.line_ids:
                line.product_id.kora_release(line.quantity)
            bag.state = "EXPIRED"
            # El presupuesto de la página de pago ya no sirve
            order = bag.kora_draft_order()
            if order:
                order.transaction_ids.filtered(lambda t: t.state == "draft")._set_canceled()
                order._action_cancel()

    def kora_add_item(self, variant, quantity):
        self.ensure_one()
        if quantity < 1:
            raise UserError(_("La cantidad debe ser mayor que 0"))
        self.kora_check_active()
        variant.kora_reserve(quantity)
        line = self.line_ids.filtered(lambda l: l.product_id == variant)
        if line:
            line.quantity += quantity
        else:
            self.env["kora.bag.line"].sudo().create({"bag_id": self.id, "product_id": variant.id, "quantity": quantity})
        self.kora_refresh()

    def kora_draft_order(self):
        """Pedido en presupuesto de la bolsa (creado al abrir la página de pago), si existe."""
        self.ensure_one()
        return self.env["sale.order"].sudo().search(
            [("kora_bag_id", "=", self.id), ("state", "in", ("draft", "sent"))], limit=1)

    def _kora_payment_in_progress(self):
        """La bolsa tiene un pago iniciado en Stripe (no se debe caducar ni liberar el stock)."""
        self.ensure_one()
        order = self.kora_draft_order()
        return bool(order and order.transaction_ids.filtered(lambda t: t.state in ("pending", "authorized", "done")))

    @api.model
    def _cron_expire_bags(self):
        now = fields.Datetime.now()
        expired = self.sudo().search([("state", "=", "ACTIVE"), ("expires_at", "<", now)])
        expired.filtered(lambda bag: not bag._kora_payment_in_progress()).kora_expire()
        self.sudo().search([
            ("state", "=", "EXPIRED"),
            ("write_date", "<", now - timedelta(hours=DELETE_EXPIRED_AFTER_HOURS)),
        ]).unlink()


class KoraBagLine(models.Model):
    _name = "kora.bag.line"
    _description = "Artículo de bolsa Kora"
    _order = "id"

    bag_id = fields.Many2one("kora.bag", required=True, ondelete="cascade", index=True)
    product_id = fields.Many2one("product.product", string="Producto", required=True, ondelete="cascade")
    quantity = fields.Integer("Cantidad", required=True, default=1)

    _bag_product_unique = models.Constraint(
        "UNIQUE(bag_id, product_id)", "El producto ya está en la bolsa."
    )

    def kora_remove(self):
        """Elimina el artículo devolviendo el stock. Si la bolsa queda vacía, caduca."""
        self.ensure_one()
        bag = self.bag_id
        bag.kora_check_active()
        self.product_id.kora_release(self.quantity)
        self.unlink()
        if bag.line_ids:
            bag.kora_refresh()
        else:
            bag.state = "EXPIRED"

    def kora_set_quantity(self, quantity):
        self.ensure_one()
        if not quantity or quantity < 1:
            raise UserError(_("La cantidad debe ser mayor que 0"))
        self.bag_id.kora_check_active()
        difference = quantity - self.quantity
        if difference > 0:
            self.product_id.kora_reserve(difference)
        elif difference < 0:
            self.product_id.kora_release(-difference)
        self.quantity = quantity
        self.bag_id.kora_refresh()
