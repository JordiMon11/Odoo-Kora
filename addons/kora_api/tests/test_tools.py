from odoo.tests import BaseCase, tagged

from ..tools import jwt


@tagged("post_install", "-at_install", "kora_api")
class TestTools(BaseCase):

    def test_jwt_roundtrip(self):
        token = jwt.encode({"sub": "a@b.c", "id": 1}, "secret")
        self.assertEqual(jwt.decode(token, "secret")["sub"], "a@b.c")

    def test_jwt_rejects_bad_signature_and_expired(self):
        token = jwt.encode({"id": 1}, "secret")
        with self.assertRaises(jwt.InvalidToken):
            jwt.decode(token, "otro")
        with self.assertRaises(jwt.InvalidToken):
            jwt.decode(jwt.encode({"id": 1}, "secret", lifetime=-10), "secret")
        with self.assertRaises(jwt.InvalidToken):
            jwt.decode("basura", "secret")
