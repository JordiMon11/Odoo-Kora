import json

from odoo.tests import HttpCase

PASSWORD = "Secreta1!"


class KoraApiCase(HttpCase):
    """Base de las pruebas: usuarios cliente y admin, y un producto con tallas."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["ir.config_parameter"].sudo().set_param("kora.jwt_secret", "secreto-de-pruebas-kora")
        # Sin Stripe activo, las pruebas de la tienda crean pedidos sin cobro (modo desarrollo).
        # El cobro real se prueba en test_payment.py.
        cls.env["ir.config_parameter"].sudo().set_param("kora.allow_unpaid_orders", "1")
        cls.env["ir.config_parameter"].sudo().set_param("kora.rate_limit", "0")
        cls.env["res.company"]._kora_setup_currency()
        Users = cls.env["res.users"]
        cls.customer = Users.kora_create_customer("Ana", "ana_test", "ana@kora-tests.local", PASSWORD)
        cls.admin = Users.kora_create_customer("Jefa", "jefa_test", "jefa@kora-tests.local", PASSWORD)
        cls.admin.kora_role = "admin"
        cls.product = cls.env["product.template"].create({"name": "Zapatilla Test", "type": "consu", "list_price": 50.0})
        cls.product.kora_set_sizes([{"size": "40", "stock": 3}, {"size": "41", "stock": 1}])
        cls.size_40 = cls.product.kora_size_value("40")

    def call(self, method, path, body=None, user=None, raw=None, headers=None):
        all_headers = {"Content-Type": "application/json", **(headers or {})}
        if user:
            all_headers["Authorization"] = f"Bearer {self.token(user)}"
        data = raw if raw is not None else (json.dumps(body) if body is not None else None)
        return self.url_open(path, data=data, headers=all_headers, method=method)

    def post(self, path, body):
        return self.url_open(path, data=json.dumps(body), headers={"Content-Type": "application/json"}, method="POST")

    def last_code(self, user):
        return self.env["kora.two.factor.code"].search([("email", "=", user.login)], limit=1).code

    def token(self, user):
        """Inicia sesión como en la web: contraseña y después el código que llega por correo."""
        challenge = self.post("/auth/login", {"email": user.login, "password": PASSWORD}).json()["challenge"]
        return self.post("/auth/2fa/verify", {"challenge": challenge, "code": self.last_code(user)}).json()["token"]

    def stock_of(self, size_value):
        variant = self.product.product_variant_ids.filtered(lambda v: v.kora_size_value_id == size_value)
        variant.invalidate_recordset(["kora_stock"])
        return variant.kora_stock
