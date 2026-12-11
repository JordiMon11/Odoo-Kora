"""Catálogo: productos, imágenes y reseñas."""

import base64
import logging

from odoo import http
from odoo.http import request

from ..tools import cloudinary
from .serializers import product_data, review_data
from .utils import KoraApiError, get_config, get_json_body, json_response, kora_route, to_float

_logger = logging.getLogger(__name__)

MAX_IMAGE_SIZE = 10 * 1024 * 1024


def _cloudinary_config():
    """Claves de Cloudinary. Si falta alguna, las imágenes se guardan en Odoo."""
    config = {key: get_config(f"cloudinary_{key}") for key in ("cloud_name", "api_key", "api_secret")}
    return config if all(config.values()) else None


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


def _base_url():
    return request.env["ir.config_parameter"].sudo().get_param("web.base.url", "").rstrip("/")


class KoraProductsController(http.Controller):

    @kora_route("/products", ["GET"])
    def list_products(self, gender=None, brand=None):
        domain = [("kora_published", "=", True), ("sale_ok", "=", True), ("type", "=", "consu")]
        if gender:
            domain.append(("kora_gender", "=", gender.upper()))
        if brand:
            domain.append(("kora_brand", "=ilike", brand))
        return json_response([product_data(p) for p in _templates().search(domain, order="id")])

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
        product = _get_product(product_id)
        files = request.httprequest.files.getlist("files")
        cloud = _cloudinary_config()
        urls = []
        for upload in files:
            if not upload or not upload.filename:
                continue
            if not (upload.mimetype or "").startswith("image/"):
                raise KoraApiError(400, "Solo se permiten imágenes")
            content = upload.read()
            if len(content) > MAX_IMAGE_SIZE:
                raise KoraApiError(400, "La imagen supera el tamaño máximo de 10 MB")
            if cloud:
                try:
                    url = cloudinary.upload(cloud, content, upload.filename, product.id)
                except cloudinary.CloudinaryError as exc:
                    raise KoraApiError(502, str(exc)) from exc
                request.env["kora.product.image"].sudo().create({
                    "product_tmpl_id": product.id,
                    "url": url,
                    "sequence": len(product.kora_image_ids) + len(urls),
                })
                urls.append(url)
                continue
            attachment = request.env["ir.attachment"].sudo().create({
                "name": upload.filename,
                "datas": base64.b64encode(content),
                "mimetype": upload.mimetype,
                "res_model": "product.template",
                "res_id": product.id,
                "public": True,
            })
            url = f"{_base_url()}/web/image/{attachment.id}/{attachment.name}"
            request.env["kora.product.image"].sudo().create({
                "product_tmpl_id": product.id,
                "url": url,
                "sequence": len(product.kora_image_ids) + len(urls),
                "attachment_id": attachment.id,
            })
            urls.append(url)
        return json_response(product_data(product))

    @kora_route("/products/<int:product_id>/images", ["DELETE"], auth="admin")
    def delete_image(self, product_id):
        product = _get_product(product_id)
        url = get_json_body().get("url")
        product.kora_image_ids.filtered(lambda image: image.url == url).unlink()
        cloud = _cloudinary_config()
        if cloud and url and "res.cloudinary.com" in url:
            try:
                cloudinary.destroy(cloud, url)
            except cloudinary.CloudinaryError:
                _logger.exception("No se pudo borrar la imagen de Cloudinary: %s", url)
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
