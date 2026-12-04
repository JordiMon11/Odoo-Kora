from odoo.tests import tagged

from .common import PASSWORD, KoraApiCase


@tagged("post_install", "-at_install", "kora_api")
class TestAdmin(KoraApiCase):

    def test_verify(self):
        self.assertEqual(self.call("POST", "/api/admin/verify", {"password": PASSWORD}, user=self.admin).json(), {"status": "ok"})
        self.assertEqual(self.call("POST", "/api/admin/verify", {"password": "mala"}, user=self.admin).status_code, 401)
        self.assertEqual(self.call("POST", "/api/admin/verify", {"password": PASSWORD}, user=self.customer).status_code, 403)

    def test_promote(self):
        body = {"secret": "abc", "email": "ana@kora-tests.local"}
        self.assertEqual(self.call("POST", "/api/admin/promote", body).status_code, 403)
        self.env["ir.config_parameter"].sudo().set_param("kora.admin_setup_secret", "abc")
        self.assertEqual(self.call("POST", "/api/admin/promote", body).status_code, 200)
        self.assertEqual(self.customer.kora_role, "admin")

    def test_users(self):
        users = self.call("GET", "/api/admin/users", user=self.admin).json()
        roles = {u["username"]: u["role"] for u in users}
        self.assertEqual(roles["ana_test"], "USER")
        self.assertEqual(roles["jefa_test"], "ADMIN")

    def test_orders_status(self):
        bag_id = self.call("POST", "/bag/guest").json()["id"]
        self.call("POST", "/bag/items", {"bagId": bag_id, "productId": self.product.id, "sizeId": self.size_40.id, "quantity": 1})
        order_id = self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).json()["id"]

        orders = self.call("GET", "/api/admin/orders", user=self.admin).json()
        self.assertIsNone(orders[0]["items"])
        self.assertEqual(orders[0]["userEmail"], "ana@kora-tests.local")

        path = f"/api/admin/orders/{order_id}/status"
        self.assertEqual(self.call("PATCH", path, {"status": "SHIPPED"}, user=self.admin).json()["status"], "SHIPPED")
        self.assertEqual(self.call("PATCH", path, {"status": "PERDIDO"}, user=self.admin).status_code, 400)

    def test_contact_reports(self):
        self.assertEqual(self.call("POST", "/api/contact", {"email": "x@x.test"}).status_code, 400)
        self.call("POST", "/api/contact", {"name": "Luis", "email": "luis@x.test", "subject": "Talla", "message": "Hola"})
        report = self.call("GET", "/api/admin/reports", user=self.admin).json()[0]
        self.assertEqual(report["status"], "PENDING")

        base = f"/api/admin/reports/{report['id']}"
        self.assertEqual(self.call("PATCH", f"{base}/status", {"status": "READ"}, user=self.admin).json()["status"], "READ")
        replied = self.call("POST", f"{base}/reply", {"reply": "Respuesta"}, user=self.admin).json()
        self.assertEqual(replied["status"], "REPLIED")
        self.assertEqual(replied["adminReply"], "Respuesta")
        self.assertEqual(self.call("DELETE", base, user=self.admin).status_code, 204)
