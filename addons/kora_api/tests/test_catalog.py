import base64
import io
from unittest.mock import patch

from PIL import Image

from odoo.tests import tagged

from ..tools import images as image_tools
from .common import KoraApiCase
from .test_auth import PNG

ODOO_IMAGE = "/kora/fotos/"


@tagged("post_install", "-at_install", "kora_api")
class TestCatalog(KoraApiCase):

    def setUp(self):
        super().setUp()
        # Las URL externas se descargan a Odoo: se simula la descarga
        self.downloads = []

        def fake_download(url):
            self.downloads.append(url)
            return PNG, url.rsplit("/", 1)[-1]

        patcher = patch.object(image_tools, "download", side_effect=fake_download)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_list_and_detail(self):
        products = self.call("GET", "/products").json()
        product = next(p for p in products if p["id"] == self.product.id)
        self.assertEqual(product["price"], 50.0)
        self.assertEqual([s["size"] for s in product["sizes"]], ["40", "41"])
        self.assertEqual(self.call("GET", f"/products/{self.product.id}").json()["name"], "Zapatilla Test")
        self.assertEqual(self.call("GET", "/products/999999").status_code, 404)

    def test_filters(self):
        self.product.write({"kora_gender": "WOMEN", "kora_brand": "Kora"})
        ids = [p["id"] for p in self.call("GET", "/products?gender=WOMEN&brand=kora").json()]
        self.assertIn(self.product.id, ids)
        self.assertNotIn(self.product.id, [p["id"] for p in self.call("GET", "/products?gender=MEN").json()])

    def test_featured_category_newest(self):
        newer = self.product.copy({"name": "Zapatilla Nueva"})
        self.product.write({"kora_featured": True, "categ_id": self.env["product.template"].kora_category("Sneakers").id})

        featured = [p["id"] for p in self.call("GET", "/products?featured=1").json()]
        self.assertIn(self.product.id, featured)
        self.assertNotIn(newer.id, featured)

        by_category = [p["id"] for p in self.call("GET", "/products?category=sneakers").json()]
        self.assertIn(self.product.id, by_category)
        self.assertNotIn(newer.id, by_category)

        newest = self.call("GET", "/products?sort=newest&limit=1").json()
        self.assertEqual([p["id"] for p in newest], [newer.id])

        categories = self.call("GET", "/products/categories").json()
        self.assertIn("Sneakers", categories)
        self.assertNotIn("Services", categories)  # categoría interna de Odoo sin productos

    def test_photos_are_served_by_odoo(self):
        """Las fotos se suben en Odoo (Kora › Catálogo › Productos › Fotos) y la web las recibe de Odoo."""
        Photo = self.env["kora.product.image"]
        first = Photo.create({"product_tmpl_id": self.product.id, "name": "1.png", "sequence": 0,
                              "image": base64.b64encode(PNG)})
        second = Photo.create({"product_tmpl_id": self.product.id, "name": "2.png", "sequence": 1,
                               "image": base64.b64encode(PNG)})
        images = self.call("GET", f"/products/{self.product.id}").json()["images"]
        self.assertEqual(len(images), 2)
        url = images[0]
        self.assertIn(f"{ODOO_IMAGE}{first.id}", url, "La web recibe la foto servida por Odoo")
        self.assertTrue(self.product.image_1920, "La primera foto es la imagen del producto en Odoo")

        # La foto se ve sin iniciar sesión
        response = self.url_open(url[url.index(ODOO_IMAGE):])
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["Content-Type"].startswith("image/"))
        self.assertIn("immutable", response.headers.get("Cache-Control", ""), "Con ?v= el navegador la guarda")

        # Se puede pedir a un tamaño concreto y Odoo la reduce sin deformarla
        big = io.BytesIO()
        Image.new("RGB", (200, 100), "white").save(big, format="PNG")
        first.image = base64.b64encode(big.getvalue())
        small = self.url_open(f"{ODOO_IMAGE}{first.id}?w=50")
        self.assertEqual(small.status_code, 200)
        self.assertEqual(Image.open(io.BytesIO(small.content)).size, (50, 25))
        self.assertEqual(self.url_open(f"{ODOO_IMAGE}999999").status_code, 404)

        # El orden se cambia en Odoo arrastrando las fotos (campo sequence)
        second.sequence = -1
        images = self.call("GET", f"/products/{self.product.id}").json()["images"]
        self.assertIn(f"{ODOO_IMAGE}{second.id}", images[0])
        first.unlink()
        self.assertEqual(len(self.call("GET", f"/products/{self.product.id}").json()["images"]), 1)

    def test_external_images_are_copied(self):
        image = self.env["kora.product.image"].create({
            "product_tmpl_id": self.product.id, "external_url": "https://res.cloudinary.com/x/a.jpg"})
        self.assertEqual(self.product.kora_image_urls(), [], "Una foto externa no se publica hasta copiarla")
        self.assertTrue(self.product.kora_has_external_images)
        self.product.action_kora_download_external_images()
        self.assertFalse(image.external_url)
        self.assertIn(ODOO_IMAGE, self.product.kora_image_urls()[0])

    def test_reviews(self):
        path = f"/products/{self.product.id}/reviews"
        self.assertEqual(self.call("POST", path, {"rating": 7}, user=self.customer).status_code, 400)
        first = self.call("POST", path, {"rating": 5, "comment": "Top"}, user=self.customer).json()
        second = self.call("POST", path, {"rating": 4, "comment": "Bien"}, user=self.customer).json()
        self.assertEqual(first["id"], second["id"])
        reviews = self.call("GET", path).json()
        self.assertEqual([(r["rating"], r["userName"]) for r in reviews], [(4, "Ana")])
        self.assertTrue(reviews[0]["userId"])
        self.assertEqual(self.call("DELETE", f"/reviews/{first['id']}", user=self.admin).status_code, 204)

    def test_wishlist(self):
        self.call("POST", f"/wishlist/{self.product.id}", user=self.customer)
        self.call("POST", f"/wishlist/{self.product.id}", user=self.customer)
        items = self.call("GET", "/wishlist", user=self.customer).json()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["productId"], self.product.id)
        self.assertEqual(self.call("DELETE", f"/wishlist/{self.product.id}", user=self.customer).status_code, 204)
        self.assertEqual(self.call("GET", "/wishlist", user=self.customer).json(), [])
