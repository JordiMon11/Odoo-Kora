from odoo import _, api, fields, models
from odoo.exceptions import UserError

ORDER_STATES = [
    ("PENDING", "Pendiente"),
    ("SHIPPED", "Enviado"),
    ("IN_TRANSIT", "En tránsito"),
    ("DELIVERED", "Entregado"),
]


class SaleOrder(models.Model):
    _inherit = "sale.order"

    kora_status = fields.Selection(ORDER_STATES, string="Estado Kora", default="PENDING", copy=False)
    kora_delivery_days = fields.Integer("Días de entrega", default=7)
    kora_shipping_address = fields.Char("Dirección de envío")
    kora_bag_id = fields.Many2one("kora.bag", string="Bolsa Kora", copy=False, readonly=True, index=True)
    kora_user_id = fields.Many2one("res.users", string="Cliente Kora", copy=False, index=True)

    _kora_bag_unique = models.Constraint("UNIQUE(kora_bag_id)", "Ya existe un pedido para esta bolsa.")

    @api.model
    def kora_create_from_bag(self, bag, user, shipping_address=None):
        """Crea y confirma el pedido de una bolsa pagada. Si ya existe, lo devuelve."""
        if bag.order_id:
            if shipping_address and not bag.order_id.kora_shipping_address:
                bag.order_id.kora_shipping_address = shipping_address
            return bag.order_id
        if not bag.line_ids:
            raise UserError(_("La bolsa está vacía"))

        order = self.sudo().create({
            "partner_id": user.partner_id.id,
            "kora_user_id": user.id,
            "kora_bag_id": bag.id,
            "kora_shipping_address": shipping_address or user.partner_id.street or False,
            "order_line": [
                fields.Command.create({
                    "product_id": line.product_id.id,
                    "product_uom_qty": line.quantity,
                    "price_unit": line.product_id.lst_price,
                    "tax_ids": [fields.Command.clear()],
                })
                for line in bag.line_ids
            ],
        })
        order.action_confirm()
        bag.write({"state": "PAID", "order_id": order.id, "user_id": user.id})
        order._kora_send_mail("kora_api.mail_template_order_confirmation")
        return order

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
