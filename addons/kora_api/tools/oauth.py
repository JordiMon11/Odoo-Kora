"""Comprobación en Odoo de los inicios de sesión con Google y Facebook.

La web (NextAuth) hace el inicio de sesión con Google o Facebook y envía a Odoo el token de acceso
que le han dado. Odoo pregunta directamente a Google o a Facebook:

- que el token es válido,
- que se emitió para la aplicación de KORA (y no para otra web),
- cuál es el email, el nombre y la foto de esa persona.

Así nadie puede entrar como otra persona enviando un email inventado.
"""

import hashlib
import hmac

import requests

TIMEOUT = 15
GOOGLE_TOKENINFO = "https://www.googleapis.com/oauth2/v3/tokeninfo"
GOOGLE_USERINFO = "https://www.googleapis.com/oauth2/v3/userinfo"
FACEBOOK_GRAPH = "https://graph.facebook.com/v19.0"
PROVIDERS = ("google", "facebook")


class OAuthError(Exception):
    """El token no es válido o no es de la aplicación de KORA."""


class OAuthNotConfigured(Exception):
    """Faltan los datos de la aplicación (Google o Facebook) en los Ajustes de Odoo."""


def _get(url, params=None, headers=None):
    try:
        response = requests.get(url, params=params, headers=headers, timeout=TIMEOUT)
    except requests.RequestException as exc:
        raise OAuthError(f"No se pudo conectar con el proveedor: {exc}") from exc
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.status_code >= 400:
        raise OAuthError("El token de acceso no es válido o ha caducado")
    return data


def verify_google(access_token, client_id):
    if not client_id:
        raise OAuthNotConfigured("El login con Google no está configurado en Odoo")
    info = _get(GOOGLE_TOKENINFO, params={"access_token": access_token})
    if client_id not in (info.get("aud"), info.get("azp")):
        raise OAuthError("El token de Google no es de la aplicación de KORA")
    if str(info.get("email_verified")).lower() != "true" or not info.get("email"):
        raise OAuthError("La cuenta de Google no tiene un email verificado")
    profile = _get(GOOGLE_USERINFO, headers={"Authorization": f"Bearer {access_token}"})
    return {
        "uid": info.get("sub"),
        "email": info["email"].lower(),
        "name": profile.get("name") or "",
        "picture": profile.get("picture") or "",
    }


def verify_facebook(access_token, app_id, app_secret):
    if not app_id or not app_secret:
        raise OAuthNotConfigured("El login con Facebook no está configurado en Odoo")
    debug = _get(f"{FACEBOOK_GRAPH}/debug_token",
                 params={"input_token": access_token, "access_token": f"{app_id}|{app_secret}"}).get("data") or {}
    if not debug.get("is_valid") or str(debug.get("app_id")) != str(app_id):
        raise OAuthError("El token de Facebook no es de la aplicación de KORA")
    proof = hmac.new(app_secret.encode(), access_token.encode(), hashlib.sha256).hexdigest()
    me = _get(f"{FACEBOOK_GRAPH}/me", params={
        "fields": "id,name,email,picture.width(400).height(400)",
        "access_token": access_token,
        "appsecret_proof": proof,
    })
    if not me.get("email"):
        raise OAuthError("Tu cuenta de Facebook no comparte el email. Revisa los permisos o usa otro método")
    return {
        "uid": me.get("id"),
        "email": me["email"].lower(),
        "name": me.get("name") or "",
        "picture": ((me.get("picture") or {}).get("data") or {}).get("url") or "",
    }


def verify(provider, access_token, config):
    """Devuelve {uid, email, name, picture} de la persona, comprobado con el proveedor."""
    if provider == "google":
        return verify_google(access_token, config.get("google_client_id"))
    if provider == "facebook":
        return verify_facebook(access_token, config.get("facebook_app_id"), config.get("facebook_app_secret"))
    raise OAuthError("Proveedor no admitido")
