"""Cliente mínimo de la API de Stripe (PaymentIntents y webhooks)."""

import hashlib
import hmac
import time

import requests

STRIPE_API = "https://api.stripe.com/v1"
MIN_AMOUNT_CENTS = 50  # Stripe no acepta cobros menores de 0,50 €
# Estados en los que el PaymentIntent aún se puede modificar y reutilizar
REUSABLE_STATES = ("requires_payment_method", "requires_confirmation", "requires_action")
WEBHOOK_TOLERANCE = 300
TIMEOUT = 20


class StripeError(Exception):
    pass


def _request(method, path, secret_key, data=None):
    try:
        response = requests.request(
            method, f"{STRIPE_API}{path}", data=data, auth=(secret_key, ""), timeout=TIMEOUT
        )
    except requests.RequestException as exc:
        raise StripeError(f"No se pudo conectar con Stripe: {exc}") from exc
    payload = response.json()
    if response.status_code >= 400:
        raise StripeError(payload.get("error", {}).get("message", "Error de Stripe"))
    return payload


def create_payment_intent(secret_key, amount_cents, currency, metadata):
    data = {
        "amount": amount_cents,
        "currency": currency,
        "automatic_payment_methods[enabled]": "true",
    }
    for key, value in metadata.items():
        data[f"metadata[{key}]"] = value
    return _request("POST", "/payment_intents", secret_key, data)


def update_payment_intent(secret_key, intent_id, amount_cents, metadata=None):
    data = {"amount": amount_cents}
    for key, value in (metadata or {}).items():
        data[f"metadata[{key}]"] = value
    return _request("POST", f"/payment_intents/{intent_id}", secret_key, data)


def retrieve_payment_intent(secret_key, intent_id):
    return _request("GET", f"/payment_intents/{intent_id}", secret_key)


def verify_webhook(payload, signature_header, webhook_secret):
    """Valida la cabecera Stripe-Signature. Devuelve True si es auténtica."""
    if not signature_header or not webhook_secret:
        return False
    pairs = [item.strip().split("=", 1) for item in signature_header.split(",") if "=" in item]
    timestamp = next((value for key, value in pairs if key == "t"), None)
    signatures = [value for key, value in pairs if key == "v1"]
    if not timestamp or not timestamp.isdigit() or abs(time.time() - int(timestamp)) > WEBHOOK_TOLERANCE:
        return False
    expected = hmac.new(webhook_secret.encode(), f"{timestamp}.{payload}".encode(), hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, sig) for sig in signatures)
