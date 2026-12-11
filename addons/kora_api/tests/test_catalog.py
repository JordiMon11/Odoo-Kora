from odoo.tests import tagged

from .common import KoraApiCase


@tagged("post_install", "-at_install", "kora_api")
class TestCatalog(KoraApiCase):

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

    def test_admin_only(self):
        self.assertEqual(self.call("POST", "/products", {"name": "X"}).status_code, 401)
        self.assertEqual(self.call("POST", "/products", {"name": "X"}, user=self.customer).status_code, 403)

    def test_create_update_delete(self):
        body = {
            "name": "Bota", "description": "Piel", "price": 120, "category": "Botas", "brand": "Kora",
            "gender": "MEN", "images": ["https://img/a.jpg"], "sizes": [{"size": "42", "stock": 2}],
        }
        created = self.call("POST", "/products", body, user=self.admin).json()
        self.assertEqual(created["category"], "Botas")
        self.assertEqual(created["gender"], "MEN")
        self.assertEqual(created["sizes"][0]["stock"], 2)

        updated = self.call("PUT", f"/products/{created['id']}", {"price": 99.5, "sizes": [{"size": "43", "stock": 7}]}, user=self.admin).json()
        self.assertEqual(updated["price"], 99.5)
        self.assertEqual([(s["size"], s["stock"]) for s in updated["sizes"]], [("43", 7)])

        self.assertEqual(self.call("DELETE", f"/products/{created['id']}", user=self.admin).status_code, 200)
        self.assertEqual(self.call("GET", f"/products/{created['id']}").status_code, 404)

    def test_images(self):
        path = f"/products/{self.product.id}"
        self.call("PUT", path, {"images": ["https://img/1.jpg", "https://img/2.jpg"]}, user=self.admin)
        reordered = self.call("PUT", f"{path}/images/order", {"images": ["https://img/2.jpg", "https://img/1.jpg"]}, user=self.admin).json()
        self.assertEqual(reordered["images"], ["https://img/2.jpg", "https://img/1.jpg"])
        remaining = self.call("DELETE", f"{path}/images", {"url": "https://img/2.jpg"}, user=self.admin).json()
        self.assertEqual(remaining["images"], ["https://img/1.jpg"])

    def test_bulk_images(self):
        entries = [{"productId": self.product.id, "urls": ["https://img/b1.jpg"]}, {"productId": 999999, "urls": ["x"]}]
        preview = self.call("POST", "/api/admin/bulk-images/preview", entries, user=self.admin).json()
        self.assertEqual(preview["productsNotFound"], 1)
        result = self.call("POST", "/api/admin/bulk-images", entries, user=self.admin).json()
        self.assertEqual(result["inserted"], 1)
        self.assertFalse(result["ok"])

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
