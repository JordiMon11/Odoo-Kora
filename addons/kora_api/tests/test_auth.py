import base64
import json

from odoo.tests import tagged

from .common import PASSWORD, KoraApiCase


@tagged("post_install", "-at_install", "kora_api")
class TestAuth(KoraApiCase):

    def test_health(self):
        response = self.url_open("/api/v1/health")
        self.assertEqual(response.json()["status"], "ok")

    def test_check_email(self):
        self.assertEqual(self.call("POST", "/auth/check-email", {"email": "ana@kora-tests.local"}).json(), {"nextStep": "LOGIN"})
        self.assertEqual(self.call("POST", "/auth/check-email", {"email": "nuevo@kora.test"}).json(), {"nextStep": "REGISTER"})

    def test_check_username(self):
        self.assertFalse(self.call("POST", "/auth/check-username", {"username": "ana_test"}).json())
        self.assertTrue(self.call("POST", "/auth/check-username", {"username": "libre_99"}).json())

    def test_register(self):
        body = {"name": "Luis", "username": "luis_k", "email": "Luis@Kora.test", "password": PASSWORD}
        response = self.call("POST", "/auth/register", body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["email"], "luis@kora.test")
        self.assertEqual(response.json()["role"], "USER")

        self.assertEqual(self.call("POST", "/auth/register", body).status_code, 409)
        weak = {**body, "email": "otro@kora.test", "username": "otro_k", "password": "123456"}
        self.assertEqual(self.call("POST", "/auth/register", weak).status_code, 400)

    def test_register_duplicate_username_returns_message(self):
        body = {"name": "X", "username": "ana_test", "email": "x@kora.test", "password": PASSWORD}
        response = self.call("POST", "/auth/register", body)
        self.assertEqual(response.status_code, 409)
        self.assertIn("message", response.json())

    def test_login_token_claims(self):
        token = self.token(self.customer)
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        self.assertEqual(claims["sub"], "ana@kora-tests.local")
        self.assertEqual(claims["id"], self.customer.id)
        self.assertEqual(claims["username"], "ana_test")
        self.assertEqual(claims["role"], "USER")
        self.assertGreater(claims["exp"], claims["iat"])

    def test_login_wrong_password(self):
        response = self.call("POST", "/auth/login", {"email": "ana@kora-tests.local", "password": "mala"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.call("POST", "/auth/login", {"email": "nadie@kora.test", "password": "x"}).status_code, 401)

    def test_invalid_token(self):
        response = self.call("GET", "/users/me", headers={"Authorization": "Bearer a.b.c"})
        self.assertEqual(response.status_code, 401)

    def test_profile(self):
        self.assertEqual(self.call("GET", "/users/me", user=self.customer).json()["username"], "ana_test")
        body = {"name": "Ana María", "username": "ana_maria", "email": "ana@kora-tests.local", "address": "Calle 1", "photoURL": "https://x/p.jpg"}
        data = self.call("PUT", "/users/me", body, user=self.customer).json()
        self.assertEqual(data["username"], "ana_maria")
        self.assertEqual(data["address"], "Calle 1")
        self.assertEqual(data["photoUrl"], "https://x/p.jpg")
        conflict = self.call("PUT", "/users/me", {"username": "jefa_test"}, user=self.customer)
        self.assertEqual(conflict.status_code, 409)

    def test_change_password(self):
        bad = self.call("POST", "/auth/change-password", {"currentPassword": "mala", "newPassword": "Nueva1!x"}, user=self.customer)
        self.assertEqual(bad.status_code, 401)
        ok = self.call("POST", "/auth/change-password", {"currentPassword": PASSWORD, "newPassword": "Nueva1!x"}, user=self.customer)
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(self.customer.kora_check_password("Nueva1!x"))

    def test_reset_password(self):
        self.assertEqual(self.call("POST", "/auth/forgot-password", {"email": "ana@kora-tests.local"}).status_code, 200)
        self.assertEqual(self.call("POST", "/auth/forgot-password", {"email": "nadie@kora.test"}).status_code, 200)
        token = self.env["kora.password.reset.token"].search([("user_id", "=", self.customer.id)], limit=1)
        self.assertIn(f"reset-password?token={token.token}", token.kora_reset_link())

        response = self.call("POST", "/auth/reset-password", {"token": token.token, "newPassword": "Cambio1!x"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.customer.kora_check_password("Cambio1!x"))
        reused = self.call("POST", "/auth/reset-password", {"token": token.token, "newPassword": "Cambio2!x"})
        self.assertEqual(reused.status_code, 400)

    def test_two_factor(self):
        self.assertEqual(self.call("POST", "/auth/2fa/send", {"email": "nadie@kora.test"}).status_code, 404)
        self.assertEqual(self.call("POST", "/auth/2fa/send", {"email": "ana@kora-tests.local"}).status_code, 200)
        code = self.env["kora.two.factor.code"].search([("email", "=", "ana@kora-tests.local")], limit=1).code
        self.assertEqual(self.call("POST", "/auth/2fa/verify", {"email": "ana@kora-tests.local", "code": "000000" if code != "000000" else "111111"}).status_code, 401)
        self.assertIn("token", self.call("POST", "/auth/2fa/verify", {"email": "ana@kora-tests.local", "code": code}).json())
        self.assertEqual(self.call("POST", "/auth/2fa/verify", {"email": "ana@kora-tests.local", "code": code}).status_code, 401)

    def test_oauth_login(self):
        response = self.call("POST", "/auth/oauth-login", {"email": "g@gmail.com", "name": "José Pérez", "photoUrl": "https://x/p.jpg"})
        self.assertIn("token", response.json())
        user = self.env["res.users"].kora_find_by_email("g@gmail.com")
        self.assertTrue(user.kora_customer)
        self.assertTrue(user.kora_username)

    def test_oauth_secret(self):
        self.env["ir.config_parameter"].sudo().set_param("kora.oauth_secret", "s3cr3t")
        body = {"email": "h@gmail.com", "name": "H"}
        self.assertEqual(self.call("POST", "/auth/oauth-login", body).status_code, 403)
        response = self.call("POST", "/auth/oauth-login", body, headers={"X-Kora-OAuth-Secret": "s3cr3t"})
        self.assertEqual(response.status_code, 200)

    def test_cors_preflight(self):
        response = self.url_open("/bag/items/1", method="OPTIONS", headers={"Origin": "http://localhost:3000"})
        self.assertEqual(response.status_code, 204)
        self.assertIn("PATCH", response.headers["Access-Control-Allow-Methods"])
        self.assertIn("DELETE", response.headers["Access-Control-Allow-Methods"])
