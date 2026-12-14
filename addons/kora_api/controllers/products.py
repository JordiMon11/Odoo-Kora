"""Catálogo: productos, imágenes y reseñas."""

from odoo import http
from odoo.http import request

from ..tools import images as image_tools
from .serializers import product_data, review_data
from .utils import KoraApiError, get_json_body, json_response, kora_route, to_float, to_int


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


def _apply_product_values(product, body):
    values = {}
    if body.get("name") is not None:
        values["name"] = body["name"]
    if body.get("description") is not None:
        values["description_sale"] = body["description"]
    if body.get("price") is not None:
        price = to_float(body["price"])
        if price is None or price < 0:
            raise KoraApiError(400, "Precio no válido")
        values["list_price"] = price
    if body.get("category") is not None:
        values["categ_id"] = _templates().kora_category(body["category"]).id
    if body.get("brand") is not None:
        values["kora_brand"] = body["brand"]
    if body.get("gender") is not None:
        values["kora_gender"] = body["gender"] or False
    product.write(values)
    if body.get("images") is not None:
        product.kora_set_images(body["images"])
    if body.get("sizes") is not None:
        product.kora_set_sizes(body["sizes"])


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

    @kora_route("/products", ["POST"], auth="admin")
    def create_product(self):
        body = get_json_body()
        if not body.get("name"):
            raise KoraApiError(400, "El nombre es obligatorio")
        product = _templates().create({
            "name": body["name"],
            "type": "consu",
            "sale_ok": True,
            "purchase_ok": False,
            "taxes_id": [(5, 0, 0)],
        })
        _apply_product_values(product, body)
        return json_response(product_data(product))

    @kora_route("/products/<int:product_id>", ["PUT"], auth="admin")
    def update_product(self, product_id):
        product = _get_product(product_id)
        _apply_product_values(product, get_json_body())
        return json_response(product_data(product))

    @kora_route("/products/<int:product_id>", ["DELETE"], auth="admin")
    def delete_product(self, product_id):
        """Archiva el producto para conservar el histórico de pedidos."""
        _get_product(product_id).action_archive()
        return json_response()

    @kora_route("/products/<int:product_id>/images", ["POST"], auth="admin")
    def upload_images(self, product_id):
        """Sube fotos al producto. Se guardan dentro de Odoo."""
        product = _get_product(product_id)
        for upload in request.httprequest.files.getlist("files"):
            if not upload or not upload.filename:
                continue
            content = upload.read()
            try:
                image_tools.check_image(content, upload.mimetype)
            except image_tools.ImageError as exc:
                raise KoraApiError(400, str(exc)) from exc
            product.kora_add_image_content(content, upload.filename)
        return json_response(product_data(product))

    @kora_route("/products/<int:product_id>/images", ["DELETE"], auth="admin")
    def delete_image(self, product_id):
        product = _get_product(product_id)
        product._kora_find_image(get_json_body().get("url")).unlink()
        return json_response(product_data(product))

    @kora_route("/products/<int:product_id>/images/order", ["PUT"], auth="admin")
    def reorder_images(self, product_id):
        product = _get_product(product_id)
        product.kora_set_images(get_json_body().get("images") or [])
        return json_response(product_data(product))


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
