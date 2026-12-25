import base64

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import file_open

ORDER_STATES = [
    ("PENDING", "Pendiente"),
    ("SHIPPED", "Enviado"),
    ("IN_TRANSIT", "En tránsito"),
    ("DELIVERED", "Entregado"),
]

# Correo de cambio de estado: icono (static/img/mail), asunto, título, texto y color de cada estado
STATUS_SUBJECTS = {
    "PENDING": "Tu pedido {name} se está preparando",
    "SHIPPED": "Tu pedido {name} ya ha salido",
    "IN_TRANSIT": "Tu pedido {name} está en camino",
    "DELIVERED": "Tu pedido {name} se ha entregado",
}
STATUS_TITLES = {
    "PENDING": "Estamos preparando tu pedido",
    "SHIPPED": "Tu pedido ya ha salido",
    "IN_TRANSIT": "Tu pedido está en camino",
    "DELIVERED": "Tu pedido se ha entregado",
}
STATUS_MESSAGES = {
    "PENDING": "Hemos registrado tu pedido y nuestro equipo lo está preparando con cuidado.",
    "SHIPPED": "Tu pedido ha salido de nuestro almacén y ya está en manos del transportista.",
    "IN_TRANSIT": "El transportista lo tiene en ruta y lo entregará en los próximos días.",
    "DELIVERED": "Tu pedido ha llegado a su destino. Esperamos que lo disfrutes.",
}
# Pasos que ve el cliente (los mismos textos que en la web)
STATUS_STEPS = {"PENDING": "Realizado", "SHIPPED": "Enviado", "IN_TRANSIT": "En camino", "DELIVERED": "Entregado"}
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
VAT_RATE = 0.21

# Estados de un PaymentIntent que todavía se pueden pagar y modificar
REUSABLE_INTENT_STATES = ("requires_payment_method", "requires_confirmation", "requires_action")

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
    kora_confirmation_sent = fields.Boolean("Correo de confirmación enviado", copy=False, readonly=True)

    def _compute_kora_stripe_url(self):
        provider = self.env["payment.provider"].sudo().search([("code", "=", "stripe")], limit=1)
        prefix = "https://dashboard.stripe.com/test" if provider.state == "test" else "https://dashboard.stripe.com"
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

    def _kora_lines_from_bag(self, bag):
        lines = [
            fields.Command.create({
                "product_id": line.product_id.id,
                "product_uom_qty": line.quantity,
                "price_unit": line.product_id.lst_price,
                "tax_ids": [fields.Command.clear()],
            })
            for line in bag.line_ids
        ]
        if bag.discount_amount:
            lines.append(fields.Command.create({
                "product_id": self.kora_discount_product().id,
                "name": _("Descuento %s", bag.promotion_id.code),
                "product_uom_qty": 1,
                "price_unit": -bag.discount_amount,
                "tax_ids": [fields.Command.clear()],
            }))
        return lines

    @api.model
    def kora_prepare_from_bag(self, bag, user, shipping_address=None):
        """Pedido de la bolsa en estado presupuesto, con las líneas al día.

        El pedido existe en Odoo antes del pago: el cobro de Stripe se hace sobre él y, al
        confirmarse el pago, Odoo lo confirma, crea la factura y registra el pago.
        Si el pedido ya está confirmado se devuelve sin cambios.
        """
        if not bag.line_ids:
            raise UserError(_("La bolsa está vacía"))
        order = self.sudo().search([("kora_bag_id", "=", bag.id)], limit=1)
        if order and order.state not in ("draft", "sent"):
            return order
        promotion = bag.promotion_id if bag.discount_amount else self.env["kora.promotion"]
        values = {
            "partner_id": user.partner_id.id,
            "kora_user_id": user.id,
            "kora_shipping_address": shipping_address or order.kora_shipping_address or user.partner_id.street or False,
            "kora_promotion_id": promotion.id or False,
            "kora_discount": bag.discount_amount if promotion else 0.0,
        }
        if order:
            order.write({**values, "order_line": [fields.Command.clear()] + self._kora_lines_from_bag(bag)})
        else:
            order = self.sudo().create({**values, "kora_bag_id": bag.id, "order_line": self._kora_lines_from_bag(bag)})
            order._kora_apply_number()
        if not bag.user_id:
            bag.user_id = user
        return order

    @api.model
    def kora_create_from_bag(self, bag, user, shipping_address=None):
        """Crea y confirma el pedido SIN cobro. Solo para desarrollo (kora.allow_unpaid_orders)."""
        if bag.order_id:
            return bag.order_id
        order = self.kora_prepare_from_bag(bag, user, shipping_address)
        if order.state in ("draft", "sent"):
            order.action_confirm()
        return order

    # ── Confirmación (por el pago de Stripe o sin cobro en desarrollo) ───────

    def action_confirm(self):
        result = super().action_confirm()
        self.filtered("kora_bag_id")._kora_after_confirm()
        return result

    def _kora_after_confirm(self):
        """Lo que hacía Spring al crear el pedido: cerrar la bolsa, contar el código y enviar el correo."""
        for order in self.sudo():
            tx = order.transaction_ids.filtered(lambda t: t.state in ("done", "authorized")).sorted("id")[-1:]
            order.write({
                "kora_payment_intent": tx.provider_reference or False,
                "kora_payment_state": "paid" if tx else "none",
                "kora_amount_paid": tx.amount if tx else 0.0,
            })
            if order.kora_promotion_id:
                order.kora_promotion_id.current_uses += 1
            order.kora_bag_id.write({
                "state": "PAID",
                "order_id": order.id,
                "user_id": order.kora_user_id.id,
                "stripe_payment_intent": tx.provider_reference or False,
            })
            # Pagado con Stripe: el correo sale después, cuando Odoo ya ha creado la factura
            # (payment.transaction._post_process), para que el PDF lleve el número de factura.
            if not tx:
                order._kora_send_confirmation()

    def _kora_send_confirmation(self):
        """Correo «Pedido confirmado» con la factura PDF. Una sola vez por pedido."""
        for order in self.filtered(lambda o: o.kora_bag_id and not o.kora_confirmation_sent):
            order.kora_confirmation_sent = True
            order._kora_send_mail("kora_api.mail_template_order_confirmation")

    def _send_order_confirmation_mail(self):
        # Los pedidos de la tienda usan el correo de KORA (enviado en _kora_after_confirm)
        return super(SaleOrder, self.filtered(lambda o: not o.kora_bag_id))._send_order_confirmation_mail()

    def _send_payment_succeeded_for_order_mail(self):
        return super(SaleOrder, self.filtered(lambda o: not o.kora_bag_id))._send_payment_succeeded_for_order_mail()

    # ── Pago con Stripe (módulo payment_stripe de Odoo) ──────────────────────

    @api.model
    def kora_stripe_provider(self):
        """Proveedor de pago Stripe de Odoo, si está activo (modo prueba o producción)."""
        return self.env["payment.provider"].sudo().search([
            ("code", "=", "stripe"),
            ("state", "in", ("enabled", "test")),
            ("company_id", "=", self.env.company.id),
        ], limit=1)

    def kora_transaction(self):
        """Última transacción de Stripe del pedido que no está cancelada ni en error."""
        self.ensure_one()
        return self.sudo().transaction_ids.filtered(
            lambda t: t.provider_code == "stripe" and t.state not in ("cancel", "error")
        ).sorted("id")[-1:]

    def kora_payment_intent_for_checkout(self):
        """Devuelve (transacción, PaymentIntent) para cobrar el pedido. Reutiliza el abierto."""
        self.ensure_one()
        provider = self.kora_stripe_provider()
        tx = self.kora_transaction()
        if tx and tx.state != "draft":
            raise UserError(_("Este pedido ya tiene un pago en curso o completado"))
        if tx and tx.provider_reference:
            intent = tx._kora_sync_amount()
            if intent.get("status") in REUSABLE_INTENT_STATES:
                return tx, intent
            tx._set_canceled()
        tx = self.env["payment.transaction"].sudo().create({
            "provider_id": provider.id,
            "payment_method_id": self.env.ref("payment.payment_method_card").id,
            "reference": self.env["payment.transaction"].sudo()._compute_reference(
                "stripe", sale_order_ids=[fields.Command.set(self.ids)]),
            "amount": self.amount_total,
            "currency_id": self.currency_id.id,
            "partner_id": self.partner_id.id,
            "sale_order_ids": [fields.Command.set(self.ids)],
            "operation": "online_direct",
        })
        intent = tx._stripe_create_intent()
        if not intent:
            raise UserError(tx.state_message or _("Stripe no ha podido crear el pago"))
        tx.provider_reference = intent["id"]
        return tx, intent

    def kora_check_payment(self):
        """Pregunta a Stripe por el pago y lo procesa si el webhook aún no lo ha hecho.

        Odoo comprueba el importe y la moneda; si el pago está completado, confirma el pedido,
        crea la factura y registra el cobro (post-procesado de la transacción).
        """
        self.ensure_one()
        tx = self.kora_transaction()
        if not tx:
            return tx
        if tx.state in ("draft", "pending") and tx.provider_reference:
            tx._kora_fetch_and_process()
        if tx.state in ("done", "authorized") and not tx.is_post_processed:
            tx._post_process()
        return tx

    # ── Estado ──────────────────────────────────────────────────────────────

    def kora_set_status(self, status):
        self.ensure_one()
        if status not in dict(ORDER_STATES):
            raise UserError(_("Status inválido: %s", status))
        if self.kora_status != status:
            self.kora_status = status
            self._kora_send_mail("kora_api.mail_template_order_status")

    def action_kora_set_status(self):
        """Botones del pedido en Odoo: cambian el estado y avisan al cliente por correo."""
        status = self.env.context.get("kora_status")
        for order in self:
            order.kora_set_status(status)
        return True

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

    def kora_invoice_data(self):
        """Todo lo que tiene que salir en la factura (Real Decreto 1619/2012, art. 6).

        Los precios de la tienda llevan el IVA incluido. En la factura cada línea se muestra sin IVA
        y abajo la base imponible, el tipo y la cuota de IVA y el total. Las líneas se ajustan al
        céntimo para que sumen exactamente la base imponible.
        """
        self.ensure_one()
        invoice = self.invoice_ids.filtered(lambda m: m.move_type == "out_invoice" and m.state == "posted")[:1]
        totals = self.kora_vat_breakdown()
        base = round(totals["subtotal"], 2)
        lines = []
        for line in self.kora_product_lines():
            amount = round(line.price_unit * line.product_uom_qty / (1 + VAT_RATE), 2)
            lines.append({
                "name": line.product_id.product_tmpl_id.name or "Producto",
                "size": line.product_id.kora_size_value_id.name or "",
                "qty": int(line.product_uom_qty),
                "unit": round(line.price_unit / (1 + VAT_RATE), 2),
                "amount": amount,
            })
        lines_total = round(sum(line["amount"] for line in lines), 2)
        discount = round(lines_total - base, 2) if self.kora_discount else 0.0
        if lines and not self.kora_discount and lines_total != base:
            lines[-1]["amount"] = round(lines[-1]["amount"] + base - lines_total, 2)
            lines_total = base
        issue_date = invoice.invoice_date or fields.Date.context_today(self, self.date_order)
        order_date = fields.Datetime.context_timestamp(self.with_context(tz="Europe/Madrid"), self.date_order).date()
        return {
            "number": invoice.name or self.name,
            "date": issue_date.strftime("%d/%m/%Y"),
            "order_date": order_date.strftime("%d/%m/%Y"),
            "lines": lines,
            "lines_total": lines_total,
            "discount": discount,
            "base": base,
            "vat_rate": int(VAT_RATE * 100),
            "vat": round(totals["total"] - base, 2),
            "total": round(totals["total"], 2),
            "paid": self.kora_payment_state == "paid",
        }

    @api.model
    def kora_invoice_logo(self):
        """Logo de la tienda para la factura, incrustado en el PDF (no depende de que Odoo sea accesible)."""
        with file_open("kora_api/static/img/kora-logo.png", "rb") as logo:
            return "data:image/png;base64," + base64.b64encode(logo.read()).decode()

    def kora_company_info(self):
        """Datos fiscales de quien emite la factura (Ajustes > Compañías en Odoo)."""
        self.ensure_one()
        company = self.company_id
        city = " ".join(filter(None, [company.zip, company.city]))
        return {
            "name": company.name,
            "vat": company.vat,
            "address": [part for part in (company.street, company.street2, city, company.state_id.name) if part],
            "email": self.kora_help_email(),
            "phone": company.phone,
            "registry": company.company_registry,
        }

    def kora_money(self, amount):
        return "%.2f €" % (amount or 0.0)

    def kora_status_info(self):
        self.ensure_one()
        status = self.kora_status or "PENDING"
        states = [code for code, _label in ORDER_STATES]
        current = states.index(status)
        return {
            "label": dict(ORDER_STATES)[status],
            "subject": STATUS_SUBJECTS[status].format(name=self.name),
            "title": STATUS_TITLES[status],
            "message": STATUS_MESSAGES[status],
            "timeline": [
                {"label": STATUS_STEPS[code], "current": index == current,
                 "done": index < current or (index == current and status == "DELIVERED")}
                for index, code in enumerate(states)
            ],
        }

    def kora_frontend_url(self):
        return (self.env["ir.config_parameter"].sudo().get_param("kora.frontend_url") or "").rstrip("/")

    def kora_help_email(self):
        return self.env["ir.config_parameter"].sudo().get_param("kora.help_email") or "koramailhelp@gmail.com"
