import base64
import json
import re
from unittest.mock import patch

from odoo.tests import tagged

from ..tools import images as image_tools
from ..tools import oauth
from .common import PASSWORD, KoraApiCase

# Imagen PNG de 1x1 píxel
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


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
        # Acaba de elegir su contraseña: entra sin pedir código
        new_session = response.json()["token"]
        self.assertEqual(self.call("GET", "/users/me", headers={"Authorization": f"Bearer {new_session}"}).status_code, 200)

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
        with patch.object(image_tools, "download", return_value=(PNG, "p.jpg")):
            data = self.call("PUT", "/users/me", body, user=self.customer).json()
        self.assertEqual(data["username"], "ana_maria")
        self.assertEqual(data["address"], "Calle 1")
        # La foto externa se copia a Odoo y la web recibe la dirección de Odoo
        self.assertIn(f"/users/{self.customer.id}/photo", data["photoUrl"])
        conflict = self.call("PUT", "/users/me", {"username": "jefa_test"}, user=self.customer)
        self.assertEqual(conflict.status_code, 409)

    def test_change_password(self):
        bad = self.call("POST", "/auth/change-password", {"currentPassword": "mala", "newPassword": "Nueva1!x"}, user=self.customer)
        self.assertEqual(bad.status_code, 401)
        old_token = self.token(self.customer)
        ok = self.call("POST", "/auth/change-password", {"currentPassword": PASSWORD, "newPassword": "Nueva1!x"},
                       headers={"Authorization": f"Bearer {old_token}"})
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(self.customer.kora_check_password("Nueva1!x"))
        # Las sesiones anteriores se cierran; la web sigue con el token nuevo
        self.assertEqual(self.call("GET", "/users/me", headers={"Authorization": f"Bearer {old_token}"}).status_code, 401)
        new_token = ok.json()["token"]
        self.assertEqual(self.call("GET", "/users/me", headers={"Authorization": f"Bearer {new_token}"}).status_code, 200)

    def _reset_token_from_mail(self):
        mail = self.env["mail.mail"].search([("subject", "=", "Restablece tu contraseña — KORA")], order="id desc", limit=1)
        match = re.search(r"reset-password\?token=([\w-]+)", mail.body_html)
        self.assertTrue(match, "El correo lleva el botón con el enlace")
        return match.group(1)

    def test_reset_password(self):
        session = self.token(self.customer)
        self.assertEqual(self.call("POST", "/auth/forgot-password", {"email": "ana@kora-tests.local"}).status_code, 200)
        self.assertEqual(self.call("POST", "/auth/forgot-password", {"email": "nadie@kora.test"}).status_code, 200)
        first = self._reset_token_from_mail()
        self.assertEqual(self.call("POST", "/auth/forgot-password", {"email": "ana@kora-tests.local"}).status_code, 200)
        token = self._reset_token_from_mail()
        # En la base de datos solo está la huella del enlace, nunca el enlace
        records = self.env["kora.password.reset.token"].search([("user_id", "=", self.customer.id)])
        self.assertNotIn(token, records.mapped("token_hash"))
        self.assertEqual(self.call("POST", "/auth/reset-password", {"token": first, "newPassword": "Cambio1!x"}).status_code,
                         400, "Pedir un enlace nuevo anula el anterior")

        response = self.call("POST", "/auth/reset-password", {"token": token, "newPassword": "Cambio1!x"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.customer.kora_check_password("Cambio1!x"))
        reused = self.call("POST", "/auth/reset-password", {"token": token, "newPassword": "Cambio2!x"})
        self.assertEqual(reused.status_code, 400)
        # Las sesiones abiertas antes del cambio ya no valen
        self.assertEqual(self.call("GET", "/users/me", headers={"Authorization": f"Bearer {session}"}).status_code, 401)

    def test_reset_mail_has_no_raw_link(self):
        self.call("POST", "/auth/forgot-password", {"email": "ana@kora-tests.local"})
        mail = self.env["mail.mail"].search([("subject", "=", "Restablece tu contraseña — KORA")], order="id desc", limit=1)
        self.assertEqual(mail.body_html.count("reset-password?token="), 1, "El enlace solo va en el botón")
        self.assertIn("Pide un enlace nuevo", mail.body_html)

    def test_two_factor_is_required_by_odoo(self):
        """La contraseña sola no da la sesión: hace falta el código del correo."""
        login = self.post("/auth/login", {"email": "ana@kora-tests.local", "password": PASSWORD}).json()
        self.assertNotIn("token", login)
        self.assertTrue(login["twoFactorRequired"])
        challenge = login["challenge"]
        # El challenge no sirve como sesión
        self.assertEqual(self.call("GET", "/users/me", headers={"Authorization": f"Bearer {challenge}"}).status_code, 401)
        # Sin challenge no se pueden pedir ni comprobar códigos
        self.assertEqual(self.post("/auth/2fa/send", {"email": "ana@kora-tests.local"}).status_code, 401)
        self.assertEqual(self.post("/auth/2fa/verify", {"email": "ana@kora-tests.local", "code": "123456"}).status_code, 401)
        self.assertEqual(self.post("/auth/2fa/resend", {"challenge": challenge}).status_code, 200)
        code = self.last_code(self.customer)
        wrong = "000000" if code != "000000" else "111111"
        self.assertEqual(self.post("/auth/2fa/verify", {"challenge": challenge, "code": wrong}).status_code, 401)
        ok = self.post("/auth/2fa/verify", {"challenge": challenge, "code": code}).json()
        self.assertIn("token", ok)
        self.assertNotIn("trustedDevice", ok)
        self.assertEqual(self.post("/auth/2fa/verify", {"challenge": challenge, "code": code}).status_code, 401,
                         "Cada código vale una sola vez")

    def test_trusted_device(self):
        """«Recuérdame»: Odoo firma el dispositivo y deja de pedir el código; se anula al cambiar la contraseña."""
        challenge = self.post("/auth/login", {"email": "ana@kora-tests.local", "password": PASSWORD}).json()["challenge"]
        trusted = self.post("/auth/2fa/verify", {"challenge": challenge, "code": self.last_code(self.customer),
                                                 "rememberMe": True}).json()["trustedDevice"]
        again = self.post("/auth/login", {"email": "ana@kora-tests.local", "password": PASSWORD, "trustedDevice": trusted}).json()
        self.assertIn("token", again)
        # Un dispositivo falso, o el de otra cuenta, no sirve
        fake = self.post("/auth/login", {"email": "ana@kora-tests.local", "password": PASSWORD, "trustedDevice": "ana@kora-tests.local"}).json()
        self.assertNotIn("token", fake)
        other = self.post("/auth/login", {"email": "jefa@kora-tests.local", "password": PASSWORD, "trustedDevice": trusted}).json()
        self.assertNotIn("token", other)
        # Sin contraseña correcta no sirve de nada
        self.assertEqual(self.post("/auth/login", {"email": "ana@kora-tests.local", "password": "mala", "trustedDevice": trusted}).status_code, 401)
        self.customer.kora_close_sessions()
        after = self.post("/auth/login", {"email": "ana@kora-tests.local", "password": PASSWORD, "trustedDevice": trusted}).json()
        self.assertNotIn("token", after)

    # ── Google y Facebook (Odoo comprueba el token con el proveedor) ─────────

    def _fake_provider(self, responses):
        """Simula las respuestas de Google/Facebook según la URL pedida."""
        calls = []

        def fake_get(url, params=None, headers=None):
            calls.append((url, params or {}, headers or {}))
            for fragment, answer in responses.items():
                if fragment in url:
                    if isinstance(answer, Exception):
                        raise answer
                    return answer
            raise AssertionError(url)

        patcher = patch.object(oauth, "_get", side_effect=fake_get)
        patcher.start()
        self.addCleanup(patcher.stop)
        return calls

    def test_oauth_google(self):
        self.env["ir.config_parameter"].sudo().set_param("kora.google_client_id", "kora-app.apps.googleusercontent.com")
        self._fake_provider({
            "tokeninfo": {"aud": "kora-app.apps.googleusercontent.com", "sub": "123", "email": "G@gmail.com", "email_verified": "true"},
            "userinfo": {"name": "José Pérez", "picture": ""},
        })
        body = {"provider": "google", "accessToken": "ya29.token", "email": "otro@falso.com"}
        response = self.call("POST", "/auth/oauth-login", body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("token", response.json())
        user = self.env["res.users"].kora_find_by_email("g@gmail.com")
        self.assertTrue(user.kora_customer)
        self.assertEqual(user.name, "José Pérez")
        self.assertFalse(self.env["res.users"].kora_find_by_email("otro@falso.com"),
                         "El email lo dice Google, no la petición")

    def test_oauth_google_other_app_rejected(self):
        self.env["ir.config_parameter"].sudo().set_param("kora.google_client_id", "kora-app.apps.googleusercontent.com")
        self._fake_provider({
            "tokeninfo": {"aud": "otra-web.apps.googleusercontent.com", "email": "g@gmail.com", "email_verified": "true"},
        })
        response = self.call("POST", "/auth/oauth-login", {"provider": "google", "accessToken": "x"})
        self.assertEqual(response.status_code, 401)

    def test_oauth_invalid_token(self):
        self.env["ir.config_parameter"].sudo().set_param("kora.google_client_id", "kora-app")
        self._fake_provider({"tokeninfo": oauth.OAuthError("El token de acceso no es válido o ha caducado")})
        self.assertEqual(self.call("POST", "/auth/oauth-login", {"provider": "google", "accessToken": "x"}).status_code, 401)

    def test_oauth_facebook(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("kora.facebook_app_id", "999")
        params.set_param("kora.facebook_app_secret", "fb-secret")
        calls = self._fake_provider({
            "debug_token": {"data": {"is_valid": True, "app_id": "999", "user_id": "55"}},
            "/me": {"id": "55", "name": "Lucía", "email": "lucia@fb.com"},
        })
        response = self.call("POST", "/auth/oauth-login", {"provider": "facebook", "accessToken": "EAAB"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(self.env["res.users"].kora_find_by_email("lucia@fb.com"))
        me_call = [c for c in calls if c[0].endswith("/me")][0]
        self.assertIn("appsecret_proof", me_call[1])

    def test_oauth_not_configured_and_bad_requests(self):
        self.assertEqual(self.call("POST", "/auth/oauth-login", {"provider": "google", "accessToken": "x"}).status_code, 503)
        self.assertEqual(self.call("POST", "/auth/oauth-login", {"provider": "google"}).status_code, 400)
        self.assertEqual(self.call("POST", "/auth/oauth-login", {"provider": "twitter", "accessToken": "x"}).status_code, 400)
        # El formato antiguo (solo email, sin token) ya no permite entrar
        self.assertEqual(self.call("POST", "/auth/oauth-login", {"email": "g@gmail.com", "name": "G"}).status_code, 400)

    def test_oauth_secret(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("kora.oauth_secret", "s3cr3t")
        params.set_param("kora.google_client_id", "kora-app")
        self._fake_provider({
            "tokeninfo": {"aud": "kora-app", "email": "h@gmail.com", "email_verified": "true"},
            "userinfo": {"name": "H"},
        })
        body = {"provider": "google", "accessToken": "x"}
        self.assertEqual(self.call("POST", "/auth/oauth-login", body).status_code, 403)
        response = self.call("POST", "/auth/oauth-login", body, headers={"X-Kora-OAuth-Secret": "s3cr3t"})
        self.assertEqual(response.status_code, 200)

    # ── foto de perfil en Odoo ──────────────────────────────────────────────

    def test_profile_photo_stored_in_odoo(self):
        response = self.url_open("/users/me/photo", files={"file": ("yo.png", PNG, "image/png")},
                                 headers={"Authorization": f"Bearer {self.token(self.customer)}"})
        self.assertEqual(response.status_code, 200, response.text)
        url = response.json()["photoUrl"]
        self.assertIn(f"/users/{self.customer.id}/photo", url)
        self.assertTrue(self.customer.partner_id.image_1920)
        photo = self.url_open(url[url.index("/users/"):])
        self.assertEqual(photo.status_code, 200)
        self.assertTrue(photo.headers["Content-Type"].startswith("image/"))
        # Guardar el perfil con la misma URL no cambia la foto
        self.call("PUT", "/users/me", {"photoURL": url}, user=self.customer)
        self.assertEqual(self.customer.kora_photo_url, url)
        bad = self.url_open("/users/me/photo", files={"file": ("a.txt", b"hola", "text/plain")},
                            headers={"Authorization": f"Bearer {self.token(self.customer)}"})
        self.assertEqual(bad.status_code, 400)

    def test_cors_preflight(self):
        response = self.url_open("/bag/items/1", method="OPTIONS", headers={"Origin": "http://localhost:3000"})
        self.assertEqual(response.status_code, 204)
        self.assertIn("PATCH", response.headers["Access-Control-Allow-Methods"])
        self.assertIn("DELETE", response.headers["Access-Control-Allow-Methods"])


@tagged("post_install", "-at_install", "kora_api")
class TestSessionSecurity(KoraApiCase):
    """Que no se pueda aprovechar una sesión ajena ni saltarse los pasos del login."""

    def bearer(self, token):
        return {"Authorization": f"Bearer {token}"}

    def test_logout_revokes_the_token(self):
        token = self.token(self.customer)
        other = self.token(self.customer)  # otra sesión (otro dispositivo)
        self.assertEqual(self.call("GET", "/users/me", headers=self.bearer(token)).status_code, 200)
        self.assertEqual(self.call("POST", "/auth/logout", {}, headers=self.bearer(token)).status_code, 200)
        # Aunque alguien hubiera copiado el token, después de cerrar sesión ya no sirve
        self.assertEqual(self.call("GET", "/users/me", headers=self.bearer(token)).status_code, 401)
        self.assertEqual(self.call("GET", "/users/me", headers=self.bearer(other)).status_code, 200,
                         "Cerrar sesión en un dispositivo no cierra los demás")

    def test_tampered_or_foreign_tokens_are_rejected(self):
        token = self.token(self.customer)
        header, body, signature = token.split(".")
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        # Cambiar el usuario o el rol del token rompe la firma
        for change in ({"id": self.admin.id}, {"role": "ADMIN"}, {"exp": claims["exp"] + 999999}):
            forged = base64.urlsafe_b64encode(json.dumps({**claims, **change}).encode()).decode().rstrip("=")
            response = self.call("GET", "/users/me", headers=self.bearer(f"{header}.{forged}.{signature}"))
            self.assertEqual(response.status_code, 401, change)
        # Sin firma («alg: none») tampoco
        none = base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').decode().rstrip("=")
        self.assertEqual(self.call("GET", "/users/me", headers=self.bearer(f"{none}.{body}.")).status_code, 401)
        # El challenge del primer paso y el dispositivo de confianza no sirven como sesión
        login = self.post("/auth/login", {"email": self.customer.login, "password": PASSWORD}).json()
        verify = self.post("/auth/2fa/verify", {"challenge": login["challenge"], "code": self.last_code(self.customer),
                                                "rememberMe": True}).json()
        for not_a_session in (login["challenge"], verify["trustedDevice"]):
            self.assertEqual(self.call("GET", "/users/me", headers=self.bearer(not_a_session)).status_code, 401)

    def test_challenge_of_one_user_does_not_work_for_another(self):
        challenge = self.post("/auth/login", {"email": self.customer.login, "password": PASSWORD}).json()["challenge"]
        self.post("/auth/login", {"email": self.admin.login, "password": PASSWORD})
        admin_code = self.last_code(self.admin)
        response = self.post("/auth/2fa/verify", {"challenge": challenge, "code": admin_code})
        self.assertEqual(response.status_code, 401, "El código de otra cuenta no vale")

    def test_reset_password_with_rate_limit_on(self):
        self.env["ir.config_parameter"].sudo().set_param("kora.rate_limit", "1")
        # Con el límite activado responde con normalidad (antes faltaba en la tabla de límites)
        response = self.post("/auth/reset-password", {"token": "falso", "newPassword": "Cambio1!x"})
        self.assertEqual(response.status_code, 400)
        # Probar enlaces a ciegas se corta a los 10 intentos
        # (en las pruebas los intentos fallidos se deshacen con la petición; aquí se cuentan directamente)
        RateLimit = self.env["kora.rate.limit"]
        results = [RateLimit.kora_hit("reset_password", ["ip:9.9.9.9"]) for _ in range(11)]
        self.assertEqual(results, [True] * 10 + [False])
