"""Pagos de la tienda con el módulo Stripe oficial de Odoo (payment_stripe).

Cada compra es un pedido de venta de Odoo con una transacción de pago (payment.transaction).
Stripe solo cobra: el importe sale del pedido de Odoo, Odoo verifica la firma del webhook y el
importe recibido, y al completarse el pago confirma el pedido, crea la factura y registra el cobro.
"""

import logging

from odoo import models
from odoo.addons.payment import utils as payment_utils
from odoo.addons.payment_stripe import const
from odoo.addons.payment_stripe.controllers.main import StripeController

_logger = logging.getLogger(__name__)


class PaymentTransaction(models.Model):
    _inherit = "payment.transaction"

    def _kora_order(self):
        self.ensure_one()
        return self.sale_order_ids.filtered("kora_bag_id")[:1]

    def _kora_amount_cents(self, amount=None):
        self.ensure_one()
        return payment_utils.to_minor_currency_units(
            self.amount if amount is None else amount,
            self.currency_id,
            arbitrary_decimal_number=const.CURRENCY_DECIMALS.get(self.currency_id.name),
        )

    def _stripe_prepare_payment_intent_payload(self):
        """Para la tienda: los métodos de pago activados en Stripe (como en Spring) y datos de la bolsa."""
        payload = super()._stripe_prepare_payment_intent_payload()
        order = self._kora_order()
        if not order or self.operation != "online_direct":
            return payload
        # La web usa el Payment Element de Stripe: métodos de pago automáticos
        payload.pop("payment_method_types[]", None)
        payload["automatic_payment_methods[enabled]"] = "true"
        # La dirección de envío es texto libre en Kora: no se envía a Stripe
        payload = {key: value for key, value in payload.items() if not key.startswith("shipping[")}
        payload["metadata[bagId]"] = order.kora_bag_id.uuid
        payload["metadata[order]"] = order.name
        if order.kora_promotion_id:
            payload["metadata[promoCode]"] = order.kora_promotion_id.code
        return payload

    def _kora_sync_amount(self):
        """Ajusta el importe de la transacción y del PaymentIntent al total del pedido.

        Se usa al aplicar o quitar un código promocional con la página de pago abierta.
        Devuelve el PaymentIntent actualizado.
        """
        self.ensure_one()
        order = self._kora_order()
        intent = self._send_api_request("GET", f"payment_intents/{self.provider_reference}")
        if self.state != "draft" or intent.get("status") not in (
            "requires_payment_method", "requires_confirmation", "requires_action"
        ):
            return intent
        if self.currency_id.compare_amounts(self.amount, order.amount_total) != 0:
            intent = self._send_api_request(
                "POST", f"payment_intents/{self.provider_reference}",
                data={
                    "amount": self._kora_amount_cents(order.amount_total),
                    "metadata[promoCode]": order.kora_promotion_id.code or "",
                },
            )
            self.amount = order.amount_total
        return intent

    def _kora_fetch_and_process(self):
        """Consulta el PaymentIntent en Stripe y lo procesa como haría el webhook."""
        self.ensure_one()
        intent = self._send_api_request(
            "GET", f"payment_intents/{self.provider_reference}", data={"expand[]": "payment_method"}
        )
        if intent.get("description") != self.reference:
            _logger.warning("El PaymentIntent %s no corresponde a la transacción %s", intent.get("id"), self.reference)
            return
        payment_data = {"reference": self.reference}
        StripeController._include_payment_intent_in_payment_data(intent, payment_data)
        self._process("stripe", payment_data)

    def _set_done(self, **kwargs):
        """Al confirmarse un pago de la tienda, el pedido se confirma enseguida (sin esperar al cron)."""
        result = super()._set_done(**kwargs)
        if any(tx.sale_order_ids.filtered("kora_bag_id") for tx in self):
            self.env.ref("payment.cron_post_process_payment_tx")._trigger()
        return result

    def _post_process(self):
        """Después de crear y publicar la factura, se envía el correo de KORA con el PDF."""
        result = super()._post_process()
        orders = self.filtered(lambda tx: tx.state == "done").sale_order_ids
        orders.filtered(lambda o: o.kora_bag_id and o.state == "sale")._kora_send_confirmation()
        return result

    def _send_invoice(self):
        """Los clientes de la tienda reciben el correo de KORA con su factura, no el de Odoo."""
        return super(PaymentTransaction, self.filtered(lambda tx: not tx.sale_order_ids.filtered("kora_bag_id")))._send_invoice()
