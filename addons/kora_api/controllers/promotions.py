"""Códigos promocionales en la bolsa. Se crean y gestionan en Odoo (Kora › Catálogo › Promociones)."""

from odoo import http
from odoo.http import request

from .orders import sync_payment_amount
from .utils import KoraApiError, get_json_body, json_response, kora_route, to_float


def _promotions():
    return request.env["kora.promotion"].sudo()


class KoraPromotionsController(http.Controller):

    @kora_route("/api/promotions/apply", ["POST"])
    def apply_code(self):
        """Valida un código. Con bagId además lo guarda en la bolsa y ajusta el cobro de Stripe."""
        body = get_json_body()
        code = (body.get("code") or "").strip()
        if not code:
            raise KoraApiError(400, "Código requerido")
        promo = _promotions().kora_find(code)
        if not promo:
            raise KoraApiError(404, "Código de descuento no válido")
        if not promo.is_valid:
            raise KoraApiError(410, "Este código ha expirado o no está disponible")
        bag = _active_bag(body.get("bagId"))
        order_total = bag.amount_total if bag else to_float(body.get("orderTotal"))
        discount = promo.kora_compute_discount(order_total)
        if bag:
            bag.promotion_id = promo
            sync_payment_amount(bag)
        return json_response({
            "valid": True,
            "code": promo.code,
            "description": promo.description or "",
            "discountType": promo.discount_type,
            "discountValue": promo.discount_value,
            "discount": round(discount, 2),
            "newTotal": round(order_total - discount, 2) if order_total is not None else 0,
        })

    @kora_route("/api/promotions/remove", ["POST"])
    def remove_code(self):
        """Quita el código de la bolsa y devuelve el cobro de Stripe al importe sin descuento."""
        bag = _active_bag(get_json_body().get("bagId"))
        if not bag:
            raise KoraApiError(404, "Bolsa no encontrada")
        bag.promotion_id = False
        sync_payment_amount(bag)
        return json_response({"removed": True, "total": round(bag.amount_total, 2)})


def _active_bag(bag_id):
    if not bag_id:
        return None
    bag = request.env["kora.bag"].kora_get(bag_id)
    if not bag:
        raise KoraApiError(404, "Bolsa no encontrada")
    if bag.state != "ACTIVE":
        raise KoraApiError(400, "La bolsa no está activa")
    return bag
