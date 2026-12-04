"""Pedidos del cliente, pago con Stripe y webhook."""

import json
import logging

from odoo import http
from odoo.http import request

from ..tools import stripe
from .serializers import order_data
from .utils import KoraApiError, get_config, get_json_body, json_response, kora_route, to_int

_logger = logging.getLogger(__name__)


def _user_orders(user):
    return request.env["sale.order"].sudo().search(
        [("kora_user_id", "=", user.id), ("state", "!=", "cancel")], order="date_order desc"
    )


def _ensure_paid(bag):
    """Con Stripe configurado, solo se crean pedidos de bolsas pagadas."""
    secret_key = get_config("stripe_secret_key")
    if bag.state == "PAID" or not secret_key:
        return
    if not bag.stripe_payment_intent:
        raise KoraApiError(402, "La bolsa no tiene un pago asociado")
    try:
        intent = stripe.retrieve_payment_intent(secret_key, bag.stripe_payment_intent)
    except stripe.StripeError as exc:
        raise KoraApiError(502, str(exc)) from exc
    if intent.get("status") != "succeeded":
        raise KoraApiError(402, "El pago no se ha completado")


class KoraOrdersController(http.Controller):

    @kora_route("/orders", ["GET"], auth="user")
    def list_orders(self, user, year=None):
        orders = _user_orders(user)
        year = to_int(year)
        if year:
            orders = orders.filtered(lambda o: o.date_order.year == year)
        return json_response([order_data(o, with_customer=False) for o in orders])

    @kora_route("/orders/<int:order_id>", ["GET"], auth="user")
    def get_order(self, order_id, user):
        order = _user_orders(user).filtered(lambda o: o.id == order_id)
        if not order:
            raise KoraApiError(404, "Pedido no encontrado")
        return json_response(order_data(order))

    @kora_route("/orders/from-bag/<string:bag_id>", ["POST"], auth="user")
    def create_from_bag(self, bag_id, user):
        bag = request.env["kora.bag"].kora_get(bag_id)
        if not bag or (bag.user_id and bag.user_id != user):
            raise KoraApiError(404, "Bolsa no encontrada")
        if not bag.order_id:
            if not bag.line_ids:
                raise KoraApiError(400, "La bolsa está vacía")
            _ensure_paid(bag)
        shipping_address = (get_json_body().get("shippingAddress") or "").strip() or None
        order = request.env["sale.order"].kora_create_from_bag(bag, user, shipping_address)
        return json_response(order_data(order))


class KoraCheckoutController(http.Controller):

    @kora_route("/checkout/create-payment-intent/<string:bag_id>", ["POST"])
    def create_payment_intent(self, bag_id):
        secret_key = get_config("stripe_secret_key")
        if not secret_key:
            raise KoraApiError(503, "Stripe no está configurado")
        bag = request.env["kora.bag"].kora_get(bag_id)
        if not bag:
            raise KoraApiError(404, "Bolsa no encontrada")
        if not bag.line_ids:
            raise KoraApiError(400, "La bolsa está vacía")
        try:
            intent = stripe.create_payment_intent(secret_key, bag.kora_amount_cents(), "eur", {"bagId": bag.uuid})
        except stripe.StripeError as exc:
            raise KoraApiError(502, str(exc)) from exc
        bag.stripe_payment_intent = intent["id"]
        return json_response({"clientSecret": intent["client_secret"]})

    @http.route("/stripe/webhook", type="http", auth="public", methods=["POST"], csrf=False, save_session=False)
    def stripe_webhook(self):
        payload = request.httprequest.get_data(as_text=True)
        signature = request.httprequest.headers.get("Stripe-Signature")
        if not stripe.verify_webhook(payload, signature, get_config("stripe_webhook_secret")):
            _logger.warning("Webhook de Stripe con firma no válida")
            return request.make_response("Invalid signature", status=400)

        event = json.loads(payload)
        if event.get("type") == "payment_intent.succeeded":
            self._handle_payment_succeeded(event["data"]["object"])
        return request.make_response("Success", status=200)

    def _handle_payment_succeeded(self, intent):
        bag = request.env["kora.bag"].kora_get((intent.get("metadata") or {}).get("bagId"))
        if not bag:
            return
        bag.write({"state": "PAID", "stripe_payment_intent": intent.get("id")})
        if bag.user_id and bag.line_ids:
            try:
                with request.env.cr.savepoint():
                    request.env["sale.order"].kora_create_from_bag(bag, bag.user_id)
            except Exception:
                _logger.exception("Error creando el pedido de la bolsa %s", bag.uuid)
