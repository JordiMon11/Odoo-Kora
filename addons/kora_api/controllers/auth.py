"""Autenticación: registro, login, OAuth, 2FA, contraseñas y perfil."""

import hmac
import logging
import re

from odoo import fields, http
from odoo.http import request

from ..tools import images as image_tools
from ..tools import oauth
from .serializers import user_data
from .utils import (
    KoraApiError, get_config, get_json_body, issue_purpose_token, issue_token, json_error, json_response, kora_route,
    rate_limit, read_purpose_token, session_payload,
)

_logger = logging.getLogger(__name__)

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TWO_FACTOR_CHALLENGE_SECONDS = 15 * 60     # tiempo para meter el código tras la contraseña
TRUSTED_DEVICE_SECONDS = 30 * 24 * 60 * 60  # «Recuérdame»: 30 días sin pedir el código


def _users():
    return request.env["res.users"].sudo()


def _require_email(body):
    email = (body.get("email") or "").strip().lower()
    if not EMAIL_PATTERN.match(email):
        raise KoraApiError(400, "Email no válido")
    return email


class KoraAuthController(http.Controller):

    @kora_route("/auth/check-email", ["POST"])
    def check_email(self):
        email = _require_email(get_json_body())
        rate_limit("check_email")
        return json_response({"nextStep": "LOGIN" if _users().kora_find_by_email(email) else "REGISTER"})

    @kora_route("/auth/check-username", ["POST"])
    def check_username(self):
        username = (get_json_body().get("username") or "").strip()
        if not username:
            raise KoraApiError(400, "El username es obligatorio")
        return json_response(not _users().kora_username_exists(username))

    @kora_route("/auth/register", ["POST"])
    def register(self):
        body = get_json_body()
        email = _require_email(body)
        name = (body.get("name") or "").strip()
        username = (body.get("username") or "").strip()
        if not name:
            raise KoraApiError(400, "El nombre es obligatorio")
        _users().kora_validate_password(body.get("password"))
        if _users().kora_find_by_email(email):
            raise KoraApiError(409, "El email ya está registrado")
        if _users().kora_username_exists(username):
            raise KoraApiError(409, "El nombre de usuario ya está en uso")
        user = _users().kora_create_customer(name, username, email, body.get("password"))
        # Acaba de crear la cuenta con su contraseña: entra directamente
        return json_response({**user_data(user), "token": issue_token(user)})

    @kora_route("/auth/login", ["POST"])
    def login(self):
        """Primer paso del inicio de sesión: la contraseña.

        Si el dispositivo es de confianza (lo marcó «Recuérdame» y Odoo lo firmó) entra
        directamente. Si no, Odoo envía el código por correo y devuelve un «challenge»: sin
        él y sin el código no se consigue la sesión (la verificación en dos pasos la exige Odoo,
        no la web).
        """
        body = get_json_body()
        rate_limit("login", body.get("email"))
        user = _users().kora_find_by_email(body.get("email"))
        if not user or not user.active or not user.kora_check_password(body.get("password")):
            raise KoraApiError(401, "Credenciales incorrectas")
        if read_purpose_token("trusted", body.get("trustedDevice")) == user:
            return json_response({"token": issue_token(user)})
        rate_limit("2fa_send", user.login)
        self._send_two_factor_code(user)
        return json_response({
            "twoFactorRequired": True,
            "challenge": issue_purpose_token("2fa", user, TWO_FACTOR_CHALLENGE_SECONDS),
        })

    @staticmethod
    def _send_two_factor_code(user):
        code = request.env["kora.two.factor.code"].kora_generate(user.login)
        template = request.env.ref("kora_api.mail_template_two_factor").sudo()
        mail = request.env["mail.mail"].sudo().browse(template.send_mail(code.id))
        try:
            mail.send(raise_exception=True)
        except Exception:
            _logger.exception("No se pudo enviar el código 2FA")
            raise KoraApiError(503, "No se pudo enviar el código. Comprueba la configuración del correo.")

    @kora_route("/auth/oauth-login", ["POST"])
    def oauth_login(self):
        """Login con Google o Facebook.

        La web envía el token de acceso que le dio Google o Facebook y Odoo lo comprueba con ellos:
        el email, el nombre y la foto salen del proveedor, no de lo que envía la web.
        """
        expected_secret = get_config("oauth_secret")
        received_secret = request.httprequest.headers.get("X-Kora-OAuth-Secret", "")
        if expected_secret and not hmac.compare_digest(expected_secret, received_secret):
            raise KoraApiError(403, "Origen OAuth no autorizado")

        body = get_json_body()
        provider = (body.get("provider") or "").lower()
        access_token = body.get("accessToken") or ""
        if provider not in oauth.PROVIDERS:
            raise KoraApiError(400, "Proveedor no admitido: usa google o facebook")
        if not access_token:
            raise KoraApiError(400, "Falta el token de acceso del proveedor")
        config = {key: get_config(key) for key in ("google_client_id", "facebook_app_id", "facebook_app_secret")}
        try:
            profile = oauth.verify(provider, access_token, config)
        except oauth.OAuthNotConfigured as exc:
            raise KoraApiError(503, str(exc)) from exc
        except oauth.OAuthError as exc:
            raise KoraApiError(401, str(exc)) from exc

        email = profile["email"]
        name = profile["name"] or email.split("@")[0]
        user = _users().kora_find_by_email(email)
        if not user:
            base = re.sub(r"[^a-z0-9_]", "", name.lower())[:15] or "user"
            base = base if len(base) >= 3 else f"{base}user"
            username, suffix = base, 1
            while _users().kora_username_exists(username):
                username, suffix = f"{base}{suffix}", suffix + 1
            user = _users().kora_create_customer(name, username, email)
        if not user.active:
            raise KoraApiError(403, "Cuenta desactivada")
        user.write({"name": name})
        if profile["picture"] and not user.kora_photo_url:
            user.kora_set_photo_from_url(profile["picture"])
        return json_response({"token": issue_token(user)})

    @kora_route("/auth/change-password", ["POST"], auth="user")
    def change_password(self, user):
        body = get_json_body()
        if not user.kora_check_password(body.get("currentPassword")):
            raise KoraApiError(401, "Contraseña actual incorrecta")
        _users().kora_validate_password(body.get("newPassword"))
        user.password = body["newPassword"]
        # Se cierran las demás sesiones; esta sigue con el token nuevo
        user.kora_close_sessions()
        request.env.ref("kora_api.mail_template_password_changed").sudo().send_mail(user.id, force_send=True)
        return json_response({"token": issue_token(user)})

    @kora_route("/auth/logout", ["POST"], auth="user")
    def logout(self):
        """Cierra esta sesión: el token deja de valer aunque alguien lo hubiera copiado."""
        request.env["kora.revoked.token"].kora_revoke(session_payload())
        return json_response()

    @kora_route("/auth/forgot-password", ["POST"])
    def forgot_password(self):
        email = get_json_body().get("email")
        rate_limit("forgot_password", email)
        user = _users().kora_find_by_email(email)
        # Siempre la misma respuesta: no se revela si el correo tiene cuenta
        if user and user.active:
            record, token = request.env["kora.password.reset.token"].kora_issue(user)
            request.env.ref("kora_api.mail_template_password_reset").sudo().with_context(
                kora_reset_token=token).send_mail(record.id, force_send=True)
        return json_response()

    @kora_route("/auth/reset-password", ["POST"])
    def reset_password(self):
        body = get_json_body()
        rate_limit("reset_password")
        token = request.env["kora.password.reset.token"].kora_find(body.get("token"))
        if not token:
            raise KoraApiError(400, "Token inválido")
        if token.used:
            raise KoraApiError(400, "El token ya ha sido usado")
        if token.expires_at < fields.Datetime.now():
            raise KoraApiError(400, "El token ha expirado")
        _users().kora_validate_password(body.get("newPassword"))
        user = token.user_id
        user.password = body["newPassword"]
        token.used = True
        # Fuera todas las sesiones y dispositivos de confianza: si alguien tenía la contraseña, ya no entra
        user.kora_close_sessions()
        request.env.ref("kora_api.mail_template_password_changed").sudo().send_mail(user.id, force_send=True)
        return json_response()

    @kora_route(["/auth/2fa/send", "/auth/2fa/resend"], ["POST"])
    def two_factor_send(self):
        """Reenvía el código. Exige el «challenge» del login: sin la contraseña no se piden códigos."""
        user = read_purpose_token("2fa", get_json_body().get("challenge"))
        if not user:
            raise KoraApiError(401, "Vuelve a iniciar sesión")
        rate_limit("2fa_send", user.login)
        self._send_two_factor_code(user)
        return json_response({"message": "Código enviado"})

    @kora_route("/auth/2fa/verify", ["POST"])
    def two_factor_verify(self):
        """Segundo paso: el código del correo. Devuelve la sesión y, con «Recuérdame», el
        dispositivo de confianza (firmado por Odoo, 30 días)."""
        body = get_json_body()
        user = read_purpose_token("2fa", body.get("challenge"))
        if not user:
            raise KoraApiError(401, "Vuelve a iniciar sesión")
        rate_limit("2fa_verify", user.login)
        if not request.env["kora.two.factor.code"].kora_validate(user.login, body.get("code")):
            # Sin excepción: así se guarda el intento fallido (tras 5 el código caduca)
            return json_error("Código inválido o expirado", 401)
        result = {"token": issue_token(user)}
        if body.get("rememberMe"):
            result["trustedDevice"] = issue_purpose_token("trusted", user, TRUSTED_DEVICE_SECONDS)
        return json_response(result)


class KoraUsersController(http.Controller):

    @kora_route("/users/me", ["GET"], auth="user")
    def get_me(self, user):
        return json_response(user_data(user))

    @kora_route("/users/me", ["PUT"], auth="user")
    def update_me(self, user):
        body = get_json_body()
        username = (body.get("username") or "").strip()
        if username and username != user.kora_username:
            if _users().kora_username_exists(username, exclude_id=user.id):
                raise KoraApiError(409, "El nombre de usuario ya está en uso")
            user.kora_username = username
        email = (body.get("email") or "").strip().lower()
        if email and email != user.login:
            if _users().kora_find_by_email(email):
                raise KoraApiError(409, "El email ya está registrado")
            user.write({"login": email, "email": email})
        if body.get("name"):
            user.name = body["name"]
        if "address" in body:
            user.partner_id.street = body.get("address") or False
        if "photoURL" in body:
            user.kora_set_photo_from_url(body.get("photoURL"))
        return json_response(user_data(user))

    @kora_route("/users/me/photo", ["POST"], auth="user")
    def upload_photo(self, user):
        """Sube la foto de perfil. Se guarda en Odoo (antes iba a Cloudinary)."""
        upload = request.httprequest.files.get("file")
        if not upload:
            raise KoraApiError(400, "Falta el archivo")
        content = upload.read()
        try:
            image_tools.check_image(content, upload.mimetype)
        except image_tools.ImageError as exc:
            raise KoraApiError(400, str(exc)) from exc
        user.kora_set_photo(content)
        return json_response(user_data(user))

    @http.route("/users/<int:user_id>/photo", type="http", auth="public", methods=["GET"], save_session=False)
    def user_photo(self, user_id, **_kwargs):
        user = _users().browse(user_id).exists()
        if not user or not user.kora_photo_url or not user.partner_id.image_1920:
            return request.not_found()
        stream = request.env["ir.binary"]._get_image_stream_from(user.partner_id, "image_512")
        return stream.get_response(max_age=86400)
