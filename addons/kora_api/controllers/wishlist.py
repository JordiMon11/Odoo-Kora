"""Lista de favoritos del cliente."""

from odoo import http
from odoo.http import request

from .serializers import wishlist_data
from .utils import KoraApiError, json_response, kora_route


def _wishlist():
    return request.env["kora.wishlist"].sudo()


def _get_product(product_id):
    product = request.env["product.template"].sudo().browse(product_id).exists()
    if not product:
        raise KoraApiError(404, "Producto no encontrado")
    return product


class KoraWishlistController(http.Controller):

    @kora_route("/wishlist", ["GET"], auth="user")
    def get_wishlist(self, user):
        items = _wishlist().search([("user_id", "=", user.id), ("product_tmpl_id.active", "=", True)])
        return json_response([wishlist_data(item) for item in items])

    @kora_route("/wishlist/<int:product_id>", ["POST"], auth="user")
    def add(self, product_id, user):
        product = _get_product(product_id)
        domain = [("user_id", "=", user.id), ("product_tmpl_id", "=", product.id)]
        item = _wishlist().search(domain, limit=1) or _wishlist().create(
            {"user_id": user.id, "product_tmpl_id": product.id}
        )
        return json_response(wishlist_data(item))

    @kora_route("/wishlist/<int:product_id>", ["DELETE"], auth="user")
    def remove(self, product_id, user):
        product = _get_product(product_id)
        _wishlist().search([("user_id", "=", user.id), ("product_tmpl_id", "=", product.id)]).unlink()
        return json_response(status=204)
