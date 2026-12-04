"""Bolsa de compra: invitado y usuario, con reserva de stock."""

from odoo import http
from odoo.http import request

from .serializers import bag_data
from .utils import KoraApiError, get_json_body, json_response, kora_route, to_int


def _bags():
    return request.env["kora.bag"].sudo()


def _get_line(item_id):
    line = request.env["kora.bag.line"].sudo().browse(item_id).exists()
    if not line:
        raise KoraApiError(404, "Item no encontrado")
    return line


class KoraBagController(http.Controller):

    @kora_route("/bag/me", ["GET"], auth="user")
    def get_my_bag(self, user):
        return json_response(bag_data(_bags().kora_active_for_user(user)))

    @kora_route("/bag/me", ["POST"], auth="user")
    def get_or_create_my_bag(self, user):
        bag = _bags().kora_active_for_user(user) or _bags().kora_create(user)
        return json_response(bag_data(bag))

    @kora_route("/bag/guest", ["POST"])
    def create_guest_bag(self):
        return json_response(bag_data(_bags().kora_create()))

    @kora_route("/bag/<string:bag_id>", ["GET"])
    def get_bag(self, bag_id):
        bag = _bags().kora_get(bag_id)
        if not bag:
            raise KoraApiError(404, "Bolsa no encontrada")
        bag.kora_check_active()
        return json_response(bag_data(bag))

    @kora_route("/bag/items", ["POST"])
    def add_item(self):
        body = get_json_body()
        bag = _bags().kora_get(body.get("bagId"))
        if not bag:
            raise KoraApiError(404, "Bolsa no encontrada")
        template = request.env["product.template"].sudo().browse(to_int(body.get("productId")) or 0).exists()
        if not template or not template.active:
            raise KoraApiError(404, "Producto no encontrado")
        size_id = to_int(body.get("sizeId"))
        variant = template.kora_size_variants().filtered(lambda v: v.kora_size_value_id.id == size_id)
        if not variant:
            raise KoraApiError(404, "Stock no encontrado para esta talla")
        bag.kora_add_item(variant, to_int(body.get("quantity")) or 0)
        return json_response(bag_data(bag))

    @kora_route("/bag/items/<int:item_id>", ["DELETE"])
    def delete_item(self, item_id):
        line = _get_line(item_id)
        bag = line.bag_id
        line.kora_remove()
        return json_response(bag_data(bag))

    @kora_route("/bag/items/<int:item_id>", ["PATCH"])
    def update_quantity(self, item_id):
        line = _get_line(item_id)
        line.kora_set_quantity(to_int(get_json_body().get("quantity")))
        return json_response(bag_data(line.bag_id))
