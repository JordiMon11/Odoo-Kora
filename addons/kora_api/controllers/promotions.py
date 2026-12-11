"""Códigos promocionales: gestión (admin) y validación pública."""

from datetime import datetime

from odoo import http
from odoo.http import request

from .orders import sync_payment_amount
from .serializers import promotion_data
from .utils import KoraApiError, get_json_body, json_response, kora_route, to_float, to_int

DISCOUNT_TYPES = ("PERCENTAGE", "FIXED")


def _promotions():
    return request.env["kora.promotion"].sudo()


def _get_promotion(promotion_id):
    promo = _promotions().browse(promotion_id).exists()
    if not promo:
        raise KoraApiError(404, "Promoción no encontrada")
    return promo


def _parse_date(value):
    if not value or not str(value).strip():
        return False
    try:
        return datetime.fromisoformat(str(value).strip().replace(" ", "T").replace("Z", "")).replace(tzinfo=None)
    except ValueError as exc:
        raise KoraApiError(400, f"Fecha no válida: {value}") from exc


def _values_from_body(body):
    """Traduce el JSON de la API a valores del modelo. Solo incluye las claves presentes."""
    mapping = {
        "description": ("description", lambda v: v or False),
        "discountValue": ("discount_value", lambda v: to_float(v) or 0.0),
        "minOrderAmount": ("min_order_amount", lambda v: to_float(v) or 0.0),
        "maxUses": ("max_uses", lambda v: to_int(v) or 0),
        "active": ("is_active", bool),
        "startDate": ("start_date", _parse_date),
        "endDate": ("end_date", _parse_date),
        "applicableCategory": ("applicable_category", lambda v: v or False),
    }
    values = {field: convert(body[key]) for key, (field, convert) in mapping.items() if key in body}
    if "discountType" in body:
        if body["discountType"] not in DISCOUNT_TYPES:
            raise KoraApiError(400, "Tipo de descuento no válido")
        values["discount_type"] = body["discountType"]
    return values


class KoraPromotionsController(http.Controller):

    @kora_route("/api/promotions", ["GET"], auth="admin")
    def list_promotions(self):
        return json_response([promotion_data(p) for p in _promotions().search([])])

    @kora_route("/api/promotions/<int:promotion_id>", ["GET"], auth="admin")
    def get_promotion(self, promotion_id):
        return json_response(promotion_data(_get_promotion(promotion_id)))

    @kora_route("/api/promotions", ["POST"], auth="admin")
    def create_promotion(self):
        body = get_json_body()
        code = (body.get("code") or "").strip().upper()
        if not code:
            raise KoraApiError(400, "El código es obligatorio")
        if _promotions().kora_code_exists(code):
            raise KoraApiError(409, "Ya existe una promoción con ese código")
        values = {"discount_type": "PERCENTAGE", "is_active": True, **_values_from_body(body), "code": code, "current_uses": 0}
        return json_response(promotion_data(_promotions().create(values)), 201)

    @kora_route("/api/promotions/<int:promotion_id>", ["PUT"], auth="admin")
    def update_promotion(self, promotion_id):
        promo = _get_promotion(promotion_id)
        body = get_json_body()
        values = _values_from_body(body)
        if body.get("code"):
            code = body["code"].strip().upper()
            if _promotions().kora_code_exists(code, exclude_id=promo.id):
                raise KoraApiError(409, "Ya existe una promoción con ese código")
            values["code"] = code
        promo.write(values)
        return json_response(promotion_data(promo))

    @kora_route("/api/promotions/<int:promotion_id>", ["DELETE"], auth="admin")
    def delete_promotion(self, promotion_id):
        _get_promotion(promotion_id).unlink()
        return json_response(status=204)

    @kora_route("/api/promotions/<int:promotion_id>/toggle", ["PATCH"], auth="admin")
    def toggle_promotion(self, promotion_id):
        promo = _get_promotion(promotion_id)
        promo.is_active = not promo.is_active
        return json_response(promotion_data(promo))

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
