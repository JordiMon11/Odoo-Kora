"""Pedidos del cliente, pago con Stripe y webhook."""

import logging

from odoo import http
from odoo.addons.payment_stripe.controllers.main import StripeController
from odoo.exceptions import UserError, ValidationError
from odoo.http import request

from .serializers import order_data
from .utils import KoraApiError, get_config, get_json_body, json_response, kora_route, to_int

_logger = logging.getLogger(__name__)


def _user_orders(user):
    return request.env["sale.order"].sudo().search(
        [("kora_user_id", "=", user.id), ("state", "=", "sale")], order="date_order desc"
    )


MIN_AMOUNT = 0.50  # Stripe no acepta cobros menores de 0,50 €


def _allow_unpaid_orders():
    """Solo desarrollo: crear pedidos sin cobro cuando Stripe no está activo en Odoo."""
    return get_config("allow_unpaid_orders").lower() in ("1", "true", "yes")


def _bag_for(bag_id, user=None):
    bag = request.env["kora.bag"].kora_get(bag_id)
    if not bag or (user and bag.user_id and bag.user_id != user):
        raise KoraApiError(404, "Bolsa no encontrada")
    return bag


def sync_payment_amount(bag):
    """Al cambiar el código promocional con la página de pago abierta, actualiza el pedido y el cobro."""
    order = bag.kora_draft_order()
    if not order or not bag.user_id:
        return
    if bag.amount_due < MIN_AMOUNT:
        raise KoraApiError(400, "El importe mínimo de pago es 0,50 €")
    request.env["sale.order"].kora_prepare_from_bag(bag, bag.user_id)
    tx = order.kora_transaction()
    if tx and tx.state == "draft" and tx.provider_reference:
        try:
            tx._kora_sync_amount()
        except ValidationError as exc:
            raise KoraApiError(502, str(exc)) from exc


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
        """Devuelve el pedido de la bolsa una vez pagado.

        La web lo llama al volver de Stripe. El pedido ya existe en Odoo (se creó al abrir la página
        de pago); aquí solo se comprueba con Stripe que el pago está hecho. Si el webhook ya lo
        procesó, el pedido ya está confirmado.
        """
        bag = _bag_for(bag_id, user)
        shipping_address = (get_json_body().get("shippingAddress") or "").strip() or None
        if bag.order_id:
            order = bag.order_id
        else:
            order = bag.kora_draft_order()
            if order and request.env["sale.order"].kora_stripe_provider():
                try:
                    order.kora_check_payment()
                except ValidationError as exc:
                    raise KoraApiError(502, str(exc)) from exc
                if order.state != "sale":
                    raise KoraApiError(402, "El pago no se ha completado")
            elif _allow_unpaid_orders():
                if not bag.line_ids:
                    raise KoraApiError(400, "La bolsa está vacía")
                order = request.env["sale.order"].kora_create_from_bag(bag, user, shipping_address)
            else:
                raise KoraApiError(402, "La bolsa no tiene un pago asociado")
        if shipping_address and order.kora_shipping_address != shipping_address:
            order.sudo().kora_shipping_address = shipping_address
        return json_response(order_data(order))


class KoraCheckoutController(http.Controller):

    @kora_route("/checkout/create-payment-intent/<string:bag_id>", ["POST"], auth="optional")
    def create_payment_intent(self, bag_id, user):
        """Prepara el cobro: pedido en Odoo (presupuesto) + transacción de Stripe de Odoo.

        El importe sale siempre del pedido de Odoo, nunca de la web.
        """
        SaleOrder = request.env["sale.order"]
        provider = SaleOrder.kora_stripe_provider()
        if not provider:
            raise KoraApiError(503, "Stripe no está activado en Odoo")
        bag = _bag_for(bag_id, user)
        owner = bag.user_id or user
        if not owner:
            raise KoraApiError(401, "Inicia sesión para pagar")
        if bag.order_id or bag.state == "PAID":
            raise KoraApiError(400, "La bolsa ya está pagada")
        if not bag.line_ids:
            raise KoraApiError(400, "La bolsa está vacía")
        try:
            bag.kora_check_active()
        except UserError as exc:
            raise KoraApiError(400, str(exc)) from exc
        if bag.amount_due < MIN_AMOUNT:
            raise KoraApiError(400, "El importe mínimo de pago es 0,50 €")
        bag.kora_refresh()
        order = SaleOrder.kora_prepare_from_bag(bag, owner)
        try:
            tx, intent = order.kora_payment_intent_for_checkout()
        except (ValidationError, UserError) as exc:
            raise KoraApiError(502, str(exc)) from exc
        bag.stripe_payment_intent = intent["id"]
        return json_response({
            "clientSecret": intent["client_secret"],
            "publishableKey": provider.sudo()._stripe_get_publishable_key(),
            "orderId": order.id,
            "reference": tx.reference,
            "amount": tx.amount,
        })

    @http.route("/stripe/webhook", type="http", auth="public", methods=["POST"], csrf=False, save_session=False)
    def stripe_webhook(self):
        """Dirección antigua del webhook: lo procesa el módulo Stripe de Odoo (/payment/stripe/webhook)."""
        return StripeController().stripe_webhook()
