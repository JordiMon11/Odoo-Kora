"""Pruebas de las funciones que igualan Odoo con Spring: número KOR, factura, correos,
2FA, límites, promociones y contraseñas BCrypt. El cobro con Stripe está en test_payment.py."""

from datetime import date

from odoo.tests import tagged

from ..tools.legacy_password import bcrypt_matches
from .common import PASSWORD, KoraApiCase

# Hash BCrypt de "Secreta1!" generado por Spring (BCryptPasswordEncoder, coste 10)
SPRING_HASH = "$2a$10$K6BylIrDD95vSUWX4EYRt.v9Y.x3aDl.sg4PO9U.nf9IyZUh1vm/q"


@tagged("post_install", "-at_install", "kora_api")
class TestParity(KoraApiCase):

    # ── utilidades ──────────────────────────────────────────────────────────

    def _bag_with(self, quantity=2, user=None):
        bag_id = (self.call("POST", "/bag/me", user=user).json() if user else self.call("POST", "/bag/guest").json())["id"]
        body = {"bagId": bag_id, "productId": self.product.id, "sizeId": self.size_40.id, "quantity": quantity}
        self.call("POST", "/bag/items", body)
        return bag_id

    def _promo(self, code="KORA10", value=10, discount_type="PERCENTAGE", **extra):
        return self.env["kora.promotion"].create({
            "code": code, "discount_type": discount_type, "discount_value": value, **extra,
        })

    # ── número de pedido, correo y factura ──────────────────────────────────

    def test_order_number_and_confirmation_email(self):
        bag_id = self._bag_with(2)
        order = self.call("POST", f"/orders/from-bag/{bag_id}", {"shippingAddress": "Calle 1"}, user=self.customer).json()
        sale = self.env["sale.order"].browse(order["id"])
        self.assertEqual(sale.name, f"KOR-{sale.id:06d}")

        mail = self.env["mail.mail"].search([("subject", "=", f"Pedido confirmado {sale.name} — KORA")], limit=1)
        self.assertTrue(mail, "Debe enviarse el correo de confirmación con el asunto de Spring")
        self.assertIn("Gracias por tu compra, Ana", mail.body_html)
        self.assertIn("Calle 1", mail.body_html)
        self.assertIn("IVA incluido (17.36 €)", mail.body_html)  # 100 - 100 / 1.21
        self.assertIn("/kora_api/static/img/mail/logo.png", mail.body_html)
        self.assertIn("koramailhelp@gmail.com", mail.body_html)
        self.assertEqual(mail.email_to, "ana@kora-tests.local")
        # En modo prueba Odoo adjunta el informe en HTML; en producción es KOR-000012_factura.pdf
        self.assertEqual(len(mail.attachment_ids), 1)
        self.assertTrue(mail.attachment_ids.name.startswith(f"{sale.name}_factura."))

    def test_invoice_pdf(self):
        bag_id = self._bag_with(1)
        order = self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).json()
        report = self.env.ref("kora_api.action_report_kora_invoice")
        html = self.env["ir.actions.report"]._render_qweb_html(report.report_name, [order["id"]])[0].decode()
        sale = self.env["sale.order"].browse(order["id"])
        sale.company_id.write({"name": "KORA Fashion Store", "vat": "B12345678", "street": "Calle Mayor 1",
                               "zip": "08001", "city": "Barcelona"})
        html = self.env["ir.actions.report"]._render_qweb_html(report.report_name, [order["id"]])[0].decode()
        # Lo que exige el RD 1619/2012: número y fecha, emisor con NIF y domicilio, cliente,
        # conceptos sin IVA, tipo, base imponible, cuota y total
        for text in ("Factura", f"KOR-{order['id']:06d}", "Fecha de expedición", "Emisor", "KORA Fashion Store",
                     "NIF B12345678", "Calle Mayor 1", "08001 Barcelona", "Cliente", "Ana", "Zapatilla Test",
                     "Precios unitarios e importes sin IVA", "Base imponible", "41.32 €", "IVA 21%", "8.68 €",
                     "50.00 €", "Desglose del IVA", "Conserva este documento", "data:image/png;base64,"):
            self.assertIn(text, html)
        data = sale.kora_invoice_data()
        self.assertEqual(round(sum(line["amount"] for line in data["lines"]), 2), data["base"])
        self.assertEqual(round(data["base"] + data["vat"], 2), data["total"])
        pdf, _ = self.env["ir.actions.report"].with_context(force_report_rendering=True)._render_qweb_pdf(
            report.report_name, [order["id"]])
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_status_email(self):
        bag_id = self._bag_with(1)
        order = self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).json()
        sale = self.env["sale.order"].browse(order["id"])
        sale.with_context(kora_status="SHIPPED").action_kora_set_status()  # botón «Marcar enviado» en Odoo
        mail = self.env["mail.mail"].search([("subject", "=", f"Tu pedido {sale.name} ya ha salido — KORA")], limit=1)
        self.assertTrue(mail)
        self.assertIn("Progreso del pedido", mail.body_html)
        self.assertIn("/kora_api/static/img/mail/logo.png", mail.body_html, "Logo de la tienda arriba")
        self.assertIn("step-current.png", mail.body_html)

    def test_two_factor_email_matches_spring(self):
        self.call("POST", "/auth/2fa/send", {"email": self.customer.login})
        mail = self.env["mail.mail"].search([("subject", "=", "Tu código de verificación — KORA")], limit=1)
        self.assertIn("Verificación en dos pasos", mail.body_html)
        self.assertIn(f"© {date.today().year} KORA", mail.body_html)
        self.assertIn("koramailhelp@gmail.com", mail.body_html)

    # ── seguridad ───────────────────────────────────────────────────────────

    def test_two_factor_max_attempts(self):
        self.call("POST", "/auth/2fa/send", {"email": self.customer.login})
        code = self.env["kora.two.factor.code"].search([("email", "=", self.customer.login)]).code
        wrong = "000000" if code != "000000" else "111111"
        for _attempt in range(5):
            response = self.call("POST", "/auth/2fa/verify", {"email": self.customer.login, "code": wrong})
            self.assertEqual(response.status_code, 401)
        # El código bueno ya no vale tras 5 fallos
        response = self.call("POST", "/auth/2fa/verify", {"email": self.customer.login, "code": code})
        self.assertEqual(response.status_code, 401)

    def test_rate_limit(self):
        self.env["ir.config_parameter"].sudo().set_param("kora.rate_limit", "1")
        RateLimit = self.env["kora.rate.limit"]
        results = [RateLimit.kora_hit("login", ["ip:1.2.3.4", "email:x@y.z"]) for _ in range(11)]
        self.assertEqual(results, [True] * 10 + [False])
        self.assertTrue(RateLimit.kora_hit("login", ["ip:5.6.7.8"]), "Otra IP no queda bloqueada")
        # Por HTTP: 5 peticiones de recuperar contraseña por hora
        body = {"email": self.customer.login}
        statuses = [self.call("POST", "/auth/forgot-password", body).status_code for _ in range(6)]
        self.assertEqual(statuses, [200] * 5 + [429])
        self.assertIn("Demasiados intentos", self.call("POST", "/auth/forgot-password", body).json()["error"])

    def test_spring_bcrypt_password(self):
        self.assertTrue(bcrypt_matches(PASSWORD, SPRING_HASH))
        self.assertFalse(bcrypt_matches("otra", SPRING_HASH))
        user = self.env["res.users"].kora_create_customer("Legado", "legado", "legado@kora-tests.local")
        user.sudo().kora_legacy_hash = SPRING_HASH
        self.assertEqual(self.call("POST", "/auth/login", {"email": user.login, "password": "otra"}).status_code, 401)
        ok = self.call("POST", "/auth/login", {"email": user.login, "password": PASSWORD})
        self.assertEqual(ok.status_code, 200)
        self.assertFalse(user.sudo().kora_legacy_hash, "Tras el primer acceso se pasa al formato de Odoo")
        self.assertTrue(user.kora_check_password(PASSWORD))

    # ── promociones y Stripe ────────────────────────────────────────────────

    def test_promotion_discount_without_stripe(self):
        promo = self._promo("KORA10", 10)
        bag_id = self._bag_with(2)
        applied = self.call("POST", "/api/promotions/apply", {"code": "kora10", "orderTotal": 100, "bagId": bag_id}).json()
        self.assertEqual((applied["discount"], applied["newTotal"]), (10.0, 90.0))
        order = self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).json()
        self.assertEqual(order["total"], 90.0)
        self.assertEqual(len(order["items"]), 1, "La línea de descuento no se muestra como artículo")
        self.assertEqual((order["promoCode"], order["promoSaving"]), ("KORA10", 10.0))
        self.assertEqual(promo.current_uses, 1)
        sale = self.env["sale.order"].browse(order["id"])
        self.assertEqual(sale.kora_promotion_id, promo)

    def test_remove_promotion(self):
        self._promo("FIJO5", 5, "FIXED")
        bag_id = self._bag_with(1)
        self.call("POST", "/api/promotions/apply", {"code": "FIJO5", "bagId": bag_id})
        bag = self.env["kora.bag"].kora_get(bag_id)
        self.assertEqual(bag.amount_due, 45.0)
        self.call("POST", "/api/promotions/remove", {"bagId": bag_id})
        bag.invalidate_recordset()
        self.assertEqual(bag.amount_due, 50.0)
