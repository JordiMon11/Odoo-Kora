"""Catálogo (solo lectura), fotos y reseñas. Los productos se gestionan en Odoo (Kora › Catálogo)."""

from odoo import http
from odoo.http import request

from .serializers import product_data, review_data
from .utils import KoraApiError, get_json_body, json_response, kora_route, to_int


PUBLISHED_DOMAIN = [("kora_published", "=", True), ("sale_ok", "=", True), ("type", "=", "consu")]


# Tamaño máximo que se puede pedir para una foto (el mismo con el que se guardan)
PHOTO_MAX_SIZE = 1920
# Una foto con "v" no cambia nunca (si se cambia la foto, cambia "v"): el navegador la guarda un año
PHOTO_CACHE_VERSIONED = 365 * 24 * 3600
PHOTO_CACHE_DEFAULT = 24 * 3600


def _photo_size(value):
    """Ancho o alto pedido en la dirección de la foto (0 = tamaño original)."""
    size = to_int(value) or 0
    return min(max(size, 0), PHOTO_MAX_SIZE)


def _templates():
    return request.env["product.template"].sudo()


def _get_product(product_id):
    product = _templates().browse(product_id).exists()
    if not product or not product.active or not product.kora_published:
        raise KoraApiError(404, "Producto no encontrado")
    return product


class KoraProductsController(http.Controller):

    @http.route("/kora/fotos/<int:photo_id>", type="http", auth="public", methods=["GET"], save_session=False)
    def product_photo(self, photo_id, w=None, h=None, v=None, **_kwargs):
        """Foto de producto con dirección limpia: /kora/fotos/<id>?w=600&h=750.

        Odoo la entrega ya reducida al tamaño pedido (w = ancho, h = alto) y sin cambiar su proporción.
        """
        photo = request.env["kora.product.image"].sudo().browse(photo_id).exists()
        if not photo or not photo.image:
            return request.not_found()
        stream = request.env["ir.binary"]._get_image_stream_from(
            photo, "image", width=_photo_size(w), height=_photo_size(h))
        if v:
            return stream.get_response(max_age=PHOTO_CACHE_VERSIONED, immutable=True)
        return stream.get_response(max_age=PHOTO_CACHE_DEFAULT)

    @kora_route("/products", ["GET"])
    def list_products(self, gender=None, brand=None, category=None, featured=None, sort=None, limit=None):
        """Catálogo publicado. Filtros opcionales: gender, brand, category, featured=1,
        sort=newest (los últimos añadidos primero) y limit."""
        domain = PUBLISHED_DOMAIN[:]
        if gender:
            domain.append(("kora_gender", "=", gender.upper()))
        if brand:
            domain.append(("kora_brand", "=ilike", brand))
        if category:
            domain.append(("categ_id.name", "=ilike", category))
        if featured in ("1", "true"):
            domain.append(("kora_featured", "=", True))
        order = "id desc" if sort == "newest" else "id"
        limit = to_int(limit)
        products = _templates().search(domain, order=order, limit=limit if limit and limit > 0 else None)
        return json_response([product_data(p) for p in products])

    @kora_route("/products/categories", ["GET"])
    def list_categories(self):
        """Categorías que tienen productos publicados (filtros de la web y panel de administración).
        Las categorías internas de Odoo sin productos de la tienda no salen."""
        root = request.env.ref("product.product_category_all", raise_if_not_found=False)
        categories = _templates().search(PUBLISHED_DOMAIN).categ_id - (root or request.env["product.category"])
        return json_response(sorted(set(categories.mapped("name")), key=str.lower))

    @kora_route("/products/<int:product_id>", ["GET"])
    def get_product(self, product_id):
        return json_response(product_data(_get_product(product_id)))


class KoraReviewsController(http.Controller):

    @kora_route("/products/<int:product_id>/reviews", ["GET"])
    def list_reviews(self, product_id):
        product = _get_product(product_id)
        return json_response([review_data(r) for r in product.kora_review_ids.sorted("create_date", reverse=True)])

    @kora_route("/products/<int:product_id>/reviews", ["POST"], auth="user")
    def add_review(self, product_id, user):
        product = _get_product(product_id)
        body = get_json_body()
        rating = body.get("rating")
        if not isinstance(rating, int) or not 1 <= rating <= 5:
            raise KoraApiError(400, "La valoración debe estar entre 1 y 5")
        Review = request.env["kora.review"].sudo()
        review = Review.search([("user_id", "=", user.id), ("product_tmpl_id", "=", product.id)], limit=1)
        values = {"rating": rating, "comment": body.get("comment")}
        if review:
            review.write(values)
        else:
            review = Review.create({**values, "user_id": user.id, "product_tmpl_id": product.id})
        return json_response(review_data(review))

    @kora_route("/reviews/<int:review_id>", ["DELETE"], auth="user")
    def delete_review(self, review_id, user):
        review = request.env["kora.review"].sudo().browse(review_id).exists()
        if not review:
            raise KoraApiError(404, "Reseña no encontrada")
        if review.user_id != user and not user.kora_is_admin():
            raise KoraApiError(403, "No puedes eliminar esta reseña")
        review.unlink()
        return json_response(status=204)
