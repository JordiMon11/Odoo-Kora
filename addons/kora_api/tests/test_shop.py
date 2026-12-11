from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from .common import KoraApiCase


@tagged("post_install", "-at_install", "kora_api")
class TestShop(KoraApiCase):

    def _guest_bag(self):
        return self.call("POST", "/bag/guest").json()["id"]

    def _add(self, bag_id, quantity, size=None):
        body = {"bagId": bag_id, "productId": self.product.id, "sizeId": (size or self.size_40).id, "quantity": quantity}
        return self.call("POST", "/bag/items", body)

    def test_stock_reservation(self):
        bag_id = self._guest_bag()
        data = self._add(bag_id, 2).json()
        self.assertEqual(data["items"][0]["quantity"], 2)
        self.assertEqual(self.stock_of(self.size_40), 1)
        self.assertEqual(self._add(bag_id, 5).status_code, 400)

        item_id = data["items"][0]["id"]
        self.call("PATCH", f"/bag/items/{item_id}", {"quantity": 3})
        self.assertEqual(self.stock_of(self.size_40), 0)
        emptied = self.call("DELETE", f"/bag/items/{item_id}").json()
        self.assertEqual(emptied["status"], "EXPIRED")
        self.assertEqual(self.stock_of(self.size_40), 3)

    def test_user_bag(self):
        self.assertEqual(self.call("GET", "/bag/me", user=self.customer).text, "")
        created = self.call("POST", "/bag/me", user=self.customer).json()
        again = self.call("POST", "/bag/me", user=self.customer).json()
        self.assertEqual(created["id"], again["id"])
        self.assertEqual(self.call("GET", "/bag/me", user=self.customer).json()["id"], created["id"])

    def test_expiration_releases_stock(self):
        bag_id = self._guest_bag()
        self._add(bag_id, 2)
        bag = self.env["kora.bag"].search([("uuid", "=", bag_id)])
        bag.expires_at = fields.Datetime.now() - timedelta(minutes=1)
        self.env["kora.bag"]._cron_expire_bags()
        self.assertEqual(bag.state, "EXPIRED")
        self.assertEqual(self.stock_of(self.size_40), 3)

    def test_order_from_bag(self):
        bag_id = self._guest_bag()
        self._add(bag_id, 2)
        order = self.call("POST", f"/orders/from-bag/{bag_id}", {"shippingAddress": "Calle 1"}, user=self.customer).json()
        self.assertEqual(order["total"], 100.0)
        self.assertEqual(order["status"], "PENDING")
        self.assertEqual(order["userAddress"], "Calle 1")
        self.assertEqual(order["items"][0]["sizeName"], "40")

        again = self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).json()
        self.assertEqual(again["id"], order["id"])
        sale = self.env["sale.order"].browse(order["id"])
        self.assertEqual(sale.state, "sale")
        self.assertEqual(sale.currency_id.name, "EUR")

        listed = self.call("GET", "/orders", user=self.customer).json()
        self.assertEqual([o["id"] for o in listed], [order["id"]])
        self.assertEqual(self.call("GET", f"/orders/{order['id']}", user=self.admin).status_code, 404)
        self.assertEqual(self.call("GET", f"/orders?year=2000", user=self.customer).json(), [])

    def test_order_from_other_user_bag(self):
        bag_id = self.call("POST", "/bag/me", user=self.admin).json()["id"]
        self._add(bag_id, 1)
        self.assertEqual(self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).status_code, 404)

    def test_order_requires_payment_by_default(self):
        # Sin el modo desarrollo, no se crea ningún pedido sin cobro
        self.env["ir.config_parameter"].sudo().set_param("kora.allow_unpaid_orders", "0")
        bag_id = self._guest_bag()
        self._add(bag_id, 1)
        self.assertEqual(self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).status_code, 402)

    def test_promotions(self):
        promo = {"code": "verano", "discountType": "PERCENTAGE", "discountValue": 25, "minOrderAmount": 50}
        created = self.call("POST", "/api/promotions", promo, user=self.admin)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["code"], "VERANO")
        self.assertEqual(self.call("POST", "/api/promotions", promo, user=self.admin).status_code, 409)

        applied = self.call("POST", "/api/promotions/apply", {"code": "Verano", "orderTotal": 100}).json()
        self.assertEqual((applied["discount"], applied["newTotal"]), (25.0, 75.0))
        self.assertEqual(self.call("POST", "/api/promotions/apply", {"code": "VERANO", "orderTotal": 10}).status_code, 400)
        self.assertEqual(self.call("POST", "/api/promotions/apply", {"code": "NOEXISTE"}).status_code, 404)

        self.call("PATCH", f"/api/promotions/{created.json()['id']}/toggle", user=self.admin)
        self.assertEqual(self.call("POST", "/api/promotions/apply", {"code": "VERANO"}).status_code, 410)
        self.assertEqual(self.call("GET", "/api/promotions", user=self.customer).status_code, 403)
