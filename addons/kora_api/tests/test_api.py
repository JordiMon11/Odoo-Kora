"""Pruebas de los endpoints de la API."""

import json
from datetime import datetime, timedelta

from odoo.tests import HttpCase, new_test_user, tagged


@tagged("post_install", "-at_install", "kora_api")
class TestKoraApi(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = new_test_user(cls.env, login="kora_api_test", groups="base.group_user,base.group_partner_manager")
        cls.api_key = cls.env["res.users.apikeys"].with_user(cls.user)._generate(None, "tests", datetime.now() + timedelta(days=1))

    def _call(self, method, path, body=None, auth=True):
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = f"Bearer {self.api_key}"
        data = json.dumps(body) if body is not None else None
        return self.url_open(path, data=data, headers=headers, method=method)

    def test_health(self):
        response = self._call("GET", "/api/v1/health", auth=False)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_me_requires_api_key(self):
        response = self._call("GET", "/api/v1/me", auth=False)
        self.assertEqual(response.status_code, 401)

    def test_me(self):
        response = self._call("GET", "/api/v1/me")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["login"], "kora_api_test")

    def test_partner_crud(self):
        response = self._call("POST", "/api/v1/partners", {"name": "Cliente Kora", "email": "cliente@kora.test"})
        self.assertEqual(response.status_code, 201)
        partner_id = response.json()["id"]

        response = self._call("GET", f"/api/v1/partners/{partner_id}")
        self.assertEqual(response.json()["email"], "cliente@kora.test")

        response = self._call("PUT", f"/api/v1/partners/{partner_id}", {"phone": "600000000"})
        self.assertEqual(response.json()["phone"], "600000000")

        response = self._call("GET", "/api/v1/partners?search=Cliente Kora")
        self.assertEqual(response.json()["count"], 1)

        response = self._call("DELETE", f"/api/v1/partners/{partner_id}")
        self.assertTrue(response.json()["archived"])

    def test_partner_validation(self):
        response = self._call("POST", "/api/v1/partners", {"email": "sin-nombre@kora.test"})
        self.assertEqual(response.status_code, 400)

        response = self._call("POST", "/api/v1/partners", {"name": "X", "campo_raro": 1})
        self.assertEqual(response.status_code, 400)

        response = self._call("GET", "/api/v1/partners/999999999")
        self.assertEqual(response.status_code, 404)
