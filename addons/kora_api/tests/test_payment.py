"""Pruebas del cobro con el módulo Stripe de Odoo (payment_stripe).

Stripe se simula en memoria sustituyendo payment.provider._send_api_request, que es por donde
pasan todas las llamadas de Odoo a la API de Stripe.
"""

from ast import literal_eval
import base64
import hashlib
import hmac
import json
import time
from unittest.mock import patch

from odoo.tests import tagged

from .common import KoraApiCase


class FakeStripe:
    """API de Stripe mínima: clientes y PaymentIntents."""

    def __init__(self):
        self.intents = {}
        self.payloads = []

    def __call__(self, provider, method, endpoint, *, params=None, data=None, json=None, **kwargs):
        data = dict(data or {})
        if endpoint == "customers":
            return {"id": "cus_kora"}
        if endpoint == "payment_intents" and method == "POST":
            self.payloads.append(data)
            intent_id = f"pi_test_{len(self.intents) + 1}"
            self.intents[intent_id] = {
                "id": intent_id,
                "object": "payment_intent",
                "amount": int(data["amount"]),
                "currency": data["currency"],
                "description": data["description"],
                "metadata": {k[9:-1]: v for k, v in data.items() if k.startswith("metadata[")},
                "status": "requires_payment_method",
                "client_secret": f"{intent_id}_secret_x",
                "payment_method": None,
            }
            return dict(self.intents[intent_id])
        intent_id = endpoint.split("/")[1]
        intent = self.intents[intent_id]
        if method == "POST":
            if "amount" in data:
                intent["amount"] = int(data["amount"])
            intent["metadata"].update({k[9:-1]: v for k, v in data.items() if k.startswith("metadata[")})
        return dict(intent)

    def pay(self, intent_id, amount=None):
        intent = self.intents[intent_id]
        intent.update(
            status="succeeded",
            amount_received=intent["amount"] if amount is None else amount,
            payment_method={"id": "pm_1", "type": "card", "card": {"brand": "visa", "last4": "4242"}},
        )
        if amount is not None:
            intent["amount"] = amount
        return dict(intent)


@tagged("post_install", "-at_install", "kora_api")
class TestStripePayment(KoraApiCase):

    def setUp(self):
        super().setUp()
        self.env["ir.config_parameter"].sudo().set_param("kora.allow_unpaid_orders", "0")
        self.provider = self.env.ref("payment.payment_provider_stripe")
        self.provider.write({
            "stripe_publishable_key": "pk_test_kora",
            "stripe_secret_key": "sk_test_kora",
            "stripe_webhook_secret": "whsec_kora",
            "state": "test",
        })
        self.fake = FakeStripe()
        patcher = patch.object(type(self.env["payment.provider"]), "_send_api_request", autospec=True,
                               side_effect=self.fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    # ── utilidades ──────────────────────────────────────────────────────────

    def _bag_with(self, quantity=2, user=None):
        user = user or self.customer
        bag_id = self.call("POST", "/bag/me", user=user).json()["id"]
        body = {"bagId": bag_id, "productId": self.product.id, "sizeId": self.size_40.id, "quantity": quantity}
        self.call("POST", "/bag/items", body)
        return bag_id

    def _checkout(self, bag_id, user=None):
        return self.call("POST", f"/checkout/create-payment-intent/{bag_id}", user=user)

    def _webhook(self, intent):
        payload = json.dumps({"type": "payment_intent.succeeded", "data": {"object": intent}})
        timestamp = str(int(time.time()))
        signature = hmac.new(b"whsec_kora", f"{timestamp}.{payload}".encode(), hashlib.sha256).hexdigest()
        return self.url_open("/payment/stripe/webhook", data=payload, method="POST", headers={
            "Content-Type": "application/json", "Stripe-Signature": f"t={timestamp},v1={signature}"})

    def _order(self, bag_id):
        return self.env["sale.order"].search([("kora_bag_id.uuid", "=", bag_id)])

    # ── pruebas ─────────────────────────────────────────────────────────────

    def test_checkout_creates_odoo_order_and_transaction(self):
        bag_id = self._bag_with(2)
        data = self._checkout(bag_id).json()
        self.assertEqual(data["publishableKey"], "pk_test_kora")
        self.assertEqual(data["amount"], 100.0)

        order = self._order(bag_id)
        self.assertEqual(order.state, "draft", "El pedido existe en Odoo antes de pagar")
        self.assertEqual(order.name, f"KOR-{order.id:06d}")
        tx = order.transaction_ids
        self.assertEqual((tx.provider_id, tx.amount, tx.state), (self.provider, 100.0, "draft"))
        self.assertEqual(tx.reference, order.name)

        intent = self.fake.intents[tx.provider_reference]
        self.assertEqual(intent["amount"], 10000)
        self.assertEqual(intent["description"], tx.reference, "Stripe identifica el pago por la referencia de Odoo")
        payload = self.fake.payloads[0]
        self.assertEqual(payload["automatic_payment_methods[enabled]"], "true")
        self.assertFalse([key for key in payload if key.startswith("shipping[")])

        # Un presupuesto sin pagar no aparece como pedido del cliente ni en Kora › Pedidos de Odoo
        self.assertEqual(self.call("GET", "/orders", user=self.customer).json(), [])
        action = self.env.ref("kora_api.action_kora_orders")
        self.assertNotIn(order, self.env["sale.order"].search(literal_eval(action.domain)))

        # Al recargar la página de pago se reutiliza el mismo cobro
        again = self._checkout(bag_id).json()
        self.assertEqual(again["clientSecret"], data["clientSecret"])
        self.assertEqual(len(self.fake.intents), 1)

    def test_paid_order_is_confirmed_invoiced_and_emailed(self):
        promo = self.env["kora.promotion"].create({"code": "KORA10", "discount_type": "PERCENTAGE", "discount_value": 10})
        bag_id = self._bag_with(2)
        self._checkout(bag_id)
        order = self._order(bag_id)
        tx = order.transaction_ids

        # Aplicar el código con la página de pago abierta cambia el pedido y el cobro
        self.call("POST", "/api/promotions/apply", {"code": "KORA10", "orderTotal": 100, "bagId": bag_id})
        self.assertEqual(order.amount_total, 90.0)
        self.assertEqual(tx.amount, 90.0)
        self.assertEqual(self.fake.intents[tx.provider_reference]["amount"], 9000)
        self.assertEqual(self.fake.intents[tx.provider_reference]["metadata"]["promoCode"], "KORA10")

        # Sin pagar no hay pedido
        self.assertEqual(self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).status_code, 402)

        self.fake.pay(tx.provider_reference)
        response = self.call("POST", f"/orders/from-bag/{bag_id}", {"shippingAddress": "Calle 2"}, user=self.customer)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["id"], order.id)
        self.assertEqual(response.json()["total"], 90.0)

        order.invalidate_recordset()
        self.assertEqual(order.state, "sale")
        self.assertEqual(tx.state, "done")
        self.assertEqual((order.kora_payment_state, order.kora_amount_paid), ("paid", 90.0))
        self.assertEqual(promo.current_uses, 1)
        self.assertEqual(order.kora_bag_id.state, "PAID")

        # Factura y cobro registrados en la contabilidad de Odoo
        invoice = order.invoice_ids
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice.state, "posted")
        self.assertEqual(invoice.amount_total, 90.0)
        self.assertIn(invoice.payment_state, ("paid", "in_payment"))
        self.assertTrue(tx.payment_id)

        # El cliente recibe el correo de KORA (no el de Odoo), con la factura ya numerada por Odoo
        mails = self.env["mail.mail"].search([("model", "=", "sale.order"), ("res_id", "=", order.id)])
        confirmation = mails.filtered(lambda m: order.name in (m.subject or ""))
        self.assertEqual(len(confirmation), 1)
        self.assertTrue(order.kora_confirmation_sent)
        data = order.kora_invoice_data()
        self.assertEqual(data["number"], invoice.name, "La factura lleva el número de la factura de Odoo")
        self.assertEqual(data["total"], 90.0)
        self.assertEqual(round(data["lines_total"] - data["discount"], 2), data["base"])
        attachment = base64.b64decode(confirmation.attachment_ids.datas).decode()
        self.assertIn(invoice.name, attachment)

        # Repetir la llamada no crea nada nuevo
        self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer)
        self.assertEqual(promo.current_uses, 1)
        self.assertEqual(len(order.invoice_ids), 1)

    def test_webhook_confirms_order(self):
        bag_id = self._bag_with(1)
        self._checkout(bag_id)
        order = self._order(bag_id)
        tx = order.transaction_ids
        intent = self.fake.pay(tx.provider_reference)

        # Firma incorrecta: Odoo lo rechaza
        payload = json.dumps({"type": "payment_intent.succeeded", "data": {"object": intent}})
        bad = self.url_open("/payment/stripe/webhook", data=payload, method="POST", headers={
            "Content-Type": "application/json", "Stripe-Signature": f"t={int(time.time())},v1=falsa"})
        self.assertEqual(bad.status_code, 403)
        self.assertEqual(tx.state, "draft")

        self.assertEqual(self._webhook(intent).status_code, 200)
        tx.invalidate_recordset()
        self.assertEqual(tx.state, "done")
        self.env.ref("payment.cron_post_process_payment_tx").method_direct_trigger()
        order.invalidate_recordset()
        self.assertEqual(order.state, "sale")
        self.assertEqual(order.kora_bag_id.order_id, order)
        self.assertTrue(order.invoice_ids)

        # La dirección antigua del webhook también funciona
        self.assertEqual(self.url_open("/stripe/webhook", data=payload, method="POST", headers={
            "Content-Type": "application/json", "Stripe-Signature": "t=1,v1=x"}).status_code, 403)

    def test_amount_mismatch_is_rejected(self):
        bag_id = self._bag_with(1)
        self._checkout(bag_id)
        tx = self._order(bag_id).transaction_ids
        self.fake.pay(tx.provider_reference, amount=100)  # 1 € en vez de 50 €
        self.assertEqual(self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).status_code, 402)
        self.assertNotEqual(tx.state, "done")
        self.assertEqual(self._order(bag_id).state, "draft")

    def test_guest_must_log_in_to_pay(self):
        bag_id = self.call("POST", "/bag/guest").json()["id"]
        self.call("POST", "/bag/items", {"bagId": bag_id, "productId": self.product.id, "sizeId": self.size_40.id, "quantity": 1})
        self.assertEqual(self._checkout(bag_id).status_code, 401)
        response = self._checkout(bag_id, user=self.customer)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self._order(bag_id).partner_id, self.customer.partner_id)

    def test_other_user_cannot_pay_bag(self):
        bag_id = self._bag_with(1, user=self.admin)
        self.assertEqual(self._checkout(bag_id, user=self.customer).status_code, 404)

    def test_stripe_disabled(self):
        self.provider.state = "disabled"
        bag_id = self._bag_with(1)
        self.assertEqual(self._checkout(bag_id).status_code, 503)
        self.assertEqual(self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).status_code, 402)

    def test_minimum_amount(self):
        self.env["kora.promotion"].create({"code": "GRATIS", "discount_type": "PERCENTAGE", "discount_value": 100})
        bag_id = self._bag_with(1)
        self.call("POST", "/api/promotions/apply", {"code": "GRATIS", "bagId": bag_id})
        self.assertEqual(self._checkout(bag_id).status_code, 400)

    def test_expired_bag_cancels_draft_order(self):
        bag_id = self._bag_with(1)
        self._checkout(bag_id)
        order = self._order(bag_id)
        order.kora_bag_id.kora_expire()
        self.assertEqual(order.state, "cancel")
        self.assertEqual(order.transaction_ids.state, "cancel")
