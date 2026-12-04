import hashlib
import hmac
import time

from odoo.tests import BaseCase, tagged

from ..tools import jwt, stripe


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

    def test_stripe_signature(self):
        payload = '{"type":"payment_intent.succeeded"}'
        timestamp = str(int(time.time()))
        signature = hmac.new(b"whsec", f"{timestamp}.{payload}".encode(), hashlib.sha256).hexdigest()
        self.assertTrue(stripe.verify_webhook(payload, f"t={timestamp},v1={signature}", "whsec"))
        self.assertFalse(stripe.verify_webhook(payload, f"t={timestamp},v1=falsa", "whsec"))
        self.assertFalse(stripe.verify_webhook(payload, f"t=1,v1={signature}", "whsec"))
        self.assertFalse(stripe.verify_webhook(payload, None, "whsec"))
