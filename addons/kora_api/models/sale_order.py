from odoo import _, api, fields, models
from odoo.exceptions import UserError

ORDER_STATES = [
    ("PENDING", "Pendiente"),
    ("SHIPPED", "Enviado"),
    ("IN_TRANSIT", "En tránsito"),
    ("DELIVERED", "Entregado"),
]

# Textos, iconos y colores del correo de cambio de estado (EmailService.java de Spring)
STATUS_ICONS = {"PENDING": "⏳", "SHIPPED": "📦", "IN_TRANSIT": "🚚", "DELIVERED": "✅"}
STATUS_COLORS = {"PENDING": "#f59e0b", "SHIPPED": "#3b82f6", "IN_TRANSIT": "#8b5cf6", "DELIVERED": "#10b981"}
STATUS_MESSAGES = {
    "PENDING": "Tu pedido ha sido registrado y está siendo preparado por nuestro equipo.",
    "SHIPPED": "Tu pedido ha salido de nuestro almacén y está en manos del transportista.",
    "IN_TRANSIT": "Tu pedido está en camino. El transportista lo entregará en los próximos días.",
    "DELIVERED": "Tu pedido ha sido entregado. ¡Esperamos que lo disfrutes!",
}
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
VAT_RATE = 0.21

PAYMENT_STATES = [
    ("none", "Sin pago"),
    ("pending", "Pendiente"),
    ("paid", "Pagado"),
]


class SaleOrder(models.Model):
    _inherit = "sale.order"

    kora_status = fields.Selection(ORDER_STATES, string="Estado Kora", default="PENDING", copy=False)
    kora_delivery_days = fields.Integer("Días de entrega", default=7)
    kora_shipping_address = fields.Char("Dirección de envío")
    kora_bag_id = fields.Many2one("kora.bag", string="Bolsa Kora", copy=False, readonly=True, index=True)
    kora_user_id = fields.Many2one("res.users", string="Cliente Kora", copy=False, index=True)
    kora_promotion_id = fields.Many2one("kora.promotion", string="Código promocional", copy=False, readonly=True)
    kora_discount = fields.Float("Descuento", copy=False, readonly=True)
    kora_payment_intent = fields.Char("PaymentIntent de Stripe", copy=False, readonly=True, index=True)
    kora_payment_state = fields.Selection(PAYMENT_STATES, string="Pago", default="none", copy=False, readonly=True)
    kora_amount_paid = fields.Float("Importe cobrado", copy=False, readonly=True)
    kora_stripe_url = fields.Char("Ver en Stripe", compute="_compute_kora_stripe_url")
    kora_legacy_id = fields.Integer("ID en Spring", copy=False, index=True, readonly=True)

    def _compute_kora_stripe_url(self):
        key = self.env["ir.config_parameter"].sudo().get_param("kora.stripe_secret_key") or ""
        prefix = "https://dashboard.stripe.com/test" if key.startswith("sk_test") else "https://dashboard.stripe.com"
        for order in self:
            order.kora_stripe_url = f"{prefix}/payments/{order.kora_payment_intent}" if order.kora_payment_intent else False

    _kora_bag_unique = models.Constraint("UNIQUE(kora_bag_id)", "Ya existe un pedido para esta bolsa.")

    # ── Número de pedido ────────────────────────────────────────────────────

    @api.model
    def kora_invoice_number(self, order_id):
        return f"KOR-{order_id:06d}"

    def _kora_apply_number(self):
        """Los pedidos de la tienda se numeran KOR-000012 (como la web y Spring)."""
        for order in self:
            order.name = self.kora_invoice_number(order.id)

    # ── Creación desde la bolsa ─────────────────────────────────────────────

    @api.model
    def kora_discount_product(self):
        return self.env.ref("kora_api.product_kora_discount").sudo().product_variant_id

    @api.model
    def kora_create_from_bag(self, bag, user, shipping_address=None, payment=None):
        """Crea y confirma el pedido de una bolsa pagada. Si ya existe, lo devuelve.

        payment: {"intent_id", "amount", "discount"} del pago de Stripe, o None sin Stripe.
        """
        if bag.order_id:
            if shipping_address and not bag.order_id.kora_shipping_address:
                bag.order_id.kora_shipping_address = shipping_address
            return bag.order_id
        if not bag.line_ids:
            raise UserError(_("La bolsa está vacía"))

        lines = [
            fields.Command.create({
                "product_id": line.product_id.id,
                "product_uom_qty": line.quantity,
                "price_unit": line.product_id.lst_price,
                "tax_ids": [fields.Command.clear()],
            })
            for line in bag.line_ids
        ]
        discount = bag.discount_amount
        if payment and payment.get("discount") is not None:
            discount = payment["discount"]
        promotion = bag.promotion_id if discount else self.env["kora.promotion"]
        if promotion:
            lines.append(fields.Command.create({
                "product_id": self.kora_discount_product().id,
                "name": _("Descuento %s", promotion.code),
                "product_uom_qty": 1,
                "price_unit": -discount,
                "tax_ids": [fields.Command.clear()],
            }))

        intent_id = (payment or {}).get("intent_id") or False
        order = self.sudo().create({
            "partner_id": user.partner_id.id,
            "kora_user_id": user.id,
            "kora_bag_id": bag.id,
            "kora_shipping_address": shipping_address or user.partner_id.street or False,
            "kora_promotion_id": promotion.id or False,
            "kora_discount": discount if promotion else 0.0,
            "kora_payment_intent": intent_id,
            "kora_payment_state": "paid" if intent_id else "none",
            "kora_amount_paid": payment["amount"] if intent_id else 0.0,
            "order_line": lines,
        })
        order._kora_apply_number()
        order.action_confirm()
        if promotion:
            promotion.sudo().current_uses += 1
        bag.write({"state": "PAID", "order_id": order.id, "user_id": user.id})
        order._kora_send_mail("kora_api.mail_template_order_confirmation")
        return order

    # ── Estado ──────────────────────────────────────────────────────────────

    def kora_set_status(self, status):
        self.ensure_one()
        if status not in dict(ORDER_STATES):
            raise UserError(_("Status inválido: %s", status))
        if self.kora_status != status:
            self.kora_status = status
            self._kora_send_mail("kora_api.mail_template_order_status")

    def _kora_send_mail(self, template_xmlid):
        self.ensure_one()
        if self.partner_id.email:
            self.env.ref(template_xmlid).sudo().send_mail(self.id, force_send=True)

    # ── Datos para correos y factura (mismo contenido que Spring) ────────────

    def kora_product_lines(self):
        """Líneas de artículos, sin la línea de descuento."""
        discount_product = self.kora_discount_product()
        return self.order_line.filtered(lambda l: not l.display_type and l.product_id != discount_product)

    def kora_customer_name(self):
        self.ensure_one()
        user = self.kora_user_id
        if user:
            return user.kora_display_name()
        return self.partner_id.name or "cliente"

    def kora_customer_email(self):
        self.ensure_one()
        return self.kora_user_id.login or self.partner_id.email or ""

    def kora_date_text(self):
        """Fecha como en Spring: «4 de diciembre de 2026»."""
        self.ensure_one()
        date = fields.Datetime.context_timestamp(self.with_context(tz="Europe/Madrid"), self.date_order)
        return f"{date.day} de {MONTHS[date.month - 1]} de {date.year}"

    def kora_vat_breakdown(self):
        """Subtotal sin IVA e IVA incluidos en el total (21 %), como en la factura de Spring."""
        self.ensure_one()
        total = self.amount_total
        subtotal = total / (1 + VAT_RATE)
        return {"subtotal": subtotal, "vat": total - subtotal, "total": total}

    def kora_money(self, amount):
        return "%.2f €" % (amount or 0.0)

    def kora_status_info(self):
        self.ensure_one()
        status = self.kora_status or "PENDING"
        states = [code for code, _label in ORDER_STATES]
        current = states.index(status)
        return {
            "label": dict(ORDER_STATES)[status],
            "icon": STATUS_ICONS[status],
            "color": STATUS_COLORS[status],
            "message": STATUS_MESSAGES[status],
            "timeline": [
                {"label": label, "done": index <= current, "current": index == current}
                for index, (_code, label) in enumerate(ORDER_STATES)
            ],
        }

    def kora_frontend_url(self):
        return (self.env["ir.config_parameter"].sudo().get_param("kora.frontend_url") or "").rstrip("/")

    def kora_help_email(self):
        return self.env["ir.config_parameter"].sudo().get_param("kora.help_email") or "koramailhelp@gmail.com"
