"""Pruebas de las funciones que igualan Odoo con Spring: número KOR, factura, correos,
2FA, límites, promociones en el cobro de Stripe, contraseñas BCrypt y Cloudinary."""

import hashlib
import hmac
import json
import time
from unittest.mock import patch

from odoo.tests import tagged

from ..tools import cloudinary, stripe
from ..tools.legacy_password import bcrypt_matches
from .common import PASSWORD, KoraApiCase

# Hash BCrypt de "Secreta1!" generado por Spring (BCryptPasswordEncoder, coste 10)
SPRING_HASH = "$2a$10$K6BylIrDD95vSUWX4EYRt.v9Y.x3aDl.sg4PO9U.nf9IyZUh1vm/q"


class FakeStripe:
    """Sustituye a la API de Stripe guardando los PaymentIntent en memoria."""

    def __init__(self):
        self.intents = {}
        self.created = 0

    def create(self, secret_key, amount, currency, metadata):
        self.created += 1
        intent_id = f"pi_test_{self.created}"
        self.intents[intent_id] = {
            "id": intent_id, "amount": amount, "currency": currency, "metadata": dict(metadata),
            "status": "requires_payment_method", "client_secret": f"{intent_id}_secret",
        }
        return dict(self.intents[intent_id])

    def update(self, secret_key, intent_id, amount, metadata=None):
        self.intents[intent_id]["amount"] = amount
        self.intents[intent_id]["metadata"].update(metadata or {})
        return dict(self.intents[intent_id])

    def retrieve(self, secret_key, intent_id):
        return dict(self.intents[intent_id])

    def pay(self, intent_id):
        intent = self.intents[intent_id]
        intent.update(status="succeeded", amount_received=intent["amount"])
        return dict(intent)


@tagged("post_install", "-at_install", "kora_api")
class TestParity(KoraApiCase):

    def setUp(self):
        super().setUp()
        self.fake = FakeStripe()
        for name, fake in (("create_payment_intent", self.fake.create),
                           ("update_payment_intent", self.fake.update),
                           ("retrieve_payment_intent", self.fake.retrieve)):
            patcher = patch.object(stripe, name, side_effect=fake)
            patcher.start()
            self.addCleanup(patcher.stop)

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

    def _enable_stripe(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("kora.stripe_secret_key", "sk_test_kora")
        params.set_param("kora.stripe_webhook_secret", "whsec_kora")

    def _webhook(self, intent):
        payload = json.dumps({"type": "payment_intent.succeeded", "data": {"object": intent}})
        timestamp = str(int(time.time()))
        signature = hmac.new(b"whsec_kora", f"{timestamp}.{payload}".encode(), hashlib.sha256).hexdigest()
        return self.url_open("/stripe/webhook", data=payload, method="POST",
                             headers={"Stripe-Signature": f"t={timestamp},v1={signature}"})

    # ── número de pedido, correo y factura ──────────────────────────────────

    def test_order_number_and_confirmation_email(self):
        bag_id = self._bag_with(2)
        order = self.call("POST", f"/orders/from-bag/{bag_id}", {"shippingAddress": "Calle 1"}, user=self.customer).json()
        sale = self.env["sale.order"].browse(order["id"])
        self.assertEqual(sale.name, f"KOR-{sale.id:06d}")

        mail = self.env["mail.mail"].search([("subject", "=", f"Pedido confirmado {sale.name} — KORA")], limit=1)
        self.assertTrue(mail, "Debe enviarse el correo de confirmación con el asunto de Spring")
        self.assertIn("Hola Ana, tu pedido", mail.body_html)
        self.assertIn("Subtotal (sin IVA)", mail.body_html)
        self.assertIn("82.64 €", mail.body_html)  # 100 / 1.21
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
        for text in ("FACTURA", f"KOR-{order['id']:06d}", "DATOS DEL CLIENTE", "DATOS DEL PEDIDO",
                     "Zapatilla Test", "IVA (21%)", "50.00 €", "Conserva este documento"):
            self.assertIn(text, html)
        pdf, _ = self.env["ir.actions.report"].with_context(force_report_rendering=True)._render_qweb_pdf(
            report.report_name, [order["id"]])
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_status_email(self):
        bag_id = self._bag_with(1)
        order = self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).json()
        response = self.call("PATCH", f"/api/admin/orders/{order['id']}/status", {"status": "SHIPPED"}, user=self.admin)
        self.assertEqual(response.status_code, 200)
        sale = self.env["sale.order"].browse(order["id"])
        mail = self.env["mail.mail"].search([("subject", "=", f"📦 Pedido {sale.name} — Enviado | KORA")], limit=1)
        self.assertTrue(mail)
        self.assertIn("Progreso del pedido", mail.body_html)
        self.assertIn("← Actual", mail.body_html)

    def test_two_factor_email_matches_spring(self):
        self.call("POST", "/auth/2fa/send", {"email": self.customer.login})
        mail = self.env["mail.mail"].search([("subject", "=", "Tu código de verificación — KORA")], limit=1)
        self.assertIn("Verificación en dos pasos", mail.body_html)
        self.assertIn("© 2025 KORA", mail.body_html)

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

    def test_stripe_charges_discounted_amount(self):
        self._enable_stripe()
        self._promo("KORA10", 10)
        bag_id = self._bag_with(2)
        secret = self.call("POST", f"/checkout/create-payment-intent/{bag_id}").json()["clientSecret"]
        intent_id = secret.replace("_secret", "")
        self.assertEqual(self.fake.intents[intent_id]["amount"], 10000)

        # Al recargar la página de pago se reutiliza el mismo PaymentIntent
        again = self.call("POST", f"/checkout/create-payment-intent/{bag_id}").json()["clientSecret"]
        self.assertEqual(again, secret)
        self.assertEqual(self.fake.created, 1)

        # Aplicar el código actualiza el importe que cobrará Stripe
        self.call("POST", "/api/promotions/apply", {"code": "KORA10", "orderTotal": 100, "bagId": bag_id})
        self.assertEqual(self.fake.intents[intent_id]["amount"], 9000)
        self.assertEqual(self.fake.intents[intent_id]["metadata"]["promoCode"], "KORA10")

        # Sin pagar no hay pedido; pagado, sí, con el importe cobrado
        self.assertEqual(self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).status_code, 402)
        self.fake.pay(intent_id)
        order = self.call("POST", f"/orders/from-bag/{bag_id}", {"shippingAddress": "Calle 2"}, user=self.customer).json()
        self.assertEqual(order["total"], 90.0)
        sale = self.env["sale.order"].browse(order["id"])
        self.assertEqual((sale.kora_payment_state, sale.kora_amount_paid, sale.kora_payment_intent),
                         ("paid", 90.0, intent_id))
        self.assertIn("dashboard.stripe.com/test/payments/", sale.kora_stripe_url)

    def test_stripe_amount_mismatch_rejected(self):
        self._enable_stripe()
        bag_id = self._bag_with(1)
        secret = self.call("POST", f"/checkout/create-payment-intent/{bag_id}").json()["clientSecret"]
        intent_id = secret.replace("_secret", "")
        self.fake.intents[intent_id]["amount"] = 100  # 1 € en vez de 50 €
        self.fake.pay(intent_id)
        self.assertEqual(self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).status_code, 402)

    def test_stripe_webhook_creates_order(self):
        self._enable_stripe()
        bag_id = self._bag_with(1, user=self.customer)
        secret = self.call("POST", f"/checkout/create-payment-intent/{bag_id}").json()["clientSecret"]
        intent = self.fake.pay(secret.replace("_secret", ""))

        tampered = dict(intent, amount_received=1)
        self.assertEqual(self._webhook(tampered).status_code, 200)
        bag = self.env["kora.bag"].kora_get(bag_id)
        self.assertFalse(bag.order_id, "Un pago por otro importe no crea pedido")

        self.assertEqual(self._webhook(intent).status_code, 200)
        bag.invalidate_recordset()
        self.assertEqual(bag.state, "PAID")
        self.assertTrue(bag.order_id.name.startswith("KOR-"))
        self.assertEqual(bag.order_id.kora_amount_paid, 50.0)

    def test_minimum_amount(self):
        self._enable_stripe()
        self._promo("GRATIS", 100)
        bag_id = self._bag_with(1)
        self.call("POST", "/api/promotions/apply", {"code": "GRATIS", "bagId": bag_id})
        response = self.call("POST", f"/checkout/create-payment-intent/{bag_id}")
        self.assertEqual(response.status_code, 400)

    # ── Cloudinary ──────────────────────────────────────────────────────────

    def test_cloudinary_helpers(self):
        url = "https://res.cloudinary.com/demo/image/upload/v1712/kora/products/5/foto_abc.jpg"
        self.assertEqual(cloudinary.public_id_from_url(url), "kora/products/5/foto_abc")
        self.assertIsNone(cloudinary.public_id_from_url("http://localhost:8069/web/image/1/a.png"))
        # Firma según la documentación de Cloudinary (parámetros ordenados + secreto, SHA-1)
        self.assertEqual(cloudinary._sign({"public_id": "sample_image", "timestamp": 1315060510}, "abcd"),
                         "b4ad47fb4e25c7bf5f92a20089f9db59bc302313")

    def test_cloudinary_upload_when_configured(self):
        params = self.env["ir.config_parameter"].sudo()
        for key in ("cloud_name", "api_key", "api_secret"):
            params.set_param(f"kora.cloudinary_{key}", "x")
        cloud_url = "https://res.cloudinary.com/x/image/upload/v1/kora/products/1/a.png"
        with patch.object(cloudinary, "upload", return_value=cloud_url) as upload, \
                patch.object(cloudinary, "destroy", return_value=True) as destroy:
            response = self.url_open(
                f"/products/{self.product.id}/images",
                files={"files": ("a.png", b"\x89PNG fake", "image/png")},
                headers={"Authorization": f"Bearer {self.token(self.admin)}"},
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertIn(cloud_url, response.json()["images"])
            upload.assert_called_once()
            self.call("DELETE", f"/products/{self.product.id}/images", {"url": cloud_url}, user=self.admin)
            destroy.assert_called_once()
