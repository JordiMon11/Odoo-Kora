import base64
import logging
import re
import secrets
import time

from odoo import _, api, fields, models
from odoo.exceptions import AccessDenied, ValidationError

from ..tools import images as image_tools
from ..tools.legacy_password import bcrypt_matches

_logger = logging.getLogger(__name__)

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_]{3,20}$")
PASSWORD_PATTERN = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&]).{6,}$")


class ResUsers(models.Model):
    _inherit = "res.users"

    kora_username = fields.Char("Usuario Kora", copy=False, index=True)
    # Va dentro de cada token de sesión: al subirla, todas las sesiones abiertas dejan de valer
    kora_session_version = fields.Integer("Versión de sesión Kora", default=0, copy=False)
    kora_role = fields.Selection(
        [("user", "Usuario"), ("admin", "Administrador")],
        string="Rol Kora",
        default="user",
    )
    kora_photo_url = fields.Char("Foto Kora", help="Dirección pública de la foto de perfil, servida por Odoo.")
    kora_customer = fields.Boolean("Cliente Kora", help="Usuario creado desde la tienda Kora.")
    kora_legacy_hash = fields.Char("Contraseña de Spring (BCrypt)", copy=False, groups="base.group_system",
                                   help="Se usa solo en el primer acceso y después se borra.")
    kora_legacy_id = fields.Integer("ID en Spring", copy=False, index=True, readonly=True)

    _kora_username_unique = models.Constraint(
        "UNIQUE(kora_username)",
        "El nombre de usuario ya está en uso.",
    )

    # ── Foto de perfil (guardada en Odoo, como imagen del contacto) ──────────

    def _kora_photo_path(self):
        return f"/users/{self.id}/photo"

    def kora_set_photo(self, content):
        """Guarda la foto de perfil dentro de Odoo y actualiza su dirección pública."""
        self.ensure_one()
        user = self.sudo()
        user.partner_id.image_1920 = base64.b64encode(content) if content else False
        if content:
            base = self.env["ir.config_parameter"].sudo().get_param("web.base.url", "").rstrip("/")
            user.kora_photo_url = f"{base}{self._kora_photo_path()}?v={int(time.time())}"
        else:
            user.kora_photo_url = False

    def kora_set_photo_from_url(self, url):
        """Foto recibida como URL (Google, Facebook, la web antigua...): se copia a Odoo."""
        self.ensure_one()
        if not url:
            self.kora_set_photo(None)
            return
        if self._kora_photo_path() in url:
            return  # ya es la foto guardada en Odoo
        try:
            content, _name = image_tools.download(url)
        except image_tools.ImageError as exc:
            _logger.warning("No se pudo copiar la foto de perfil: %s", exc)
            return
        self.kora_set_photo(content)

    @api.constrains("kora_username")
    def _check_kora_username(self):
        for user in self:
            if user.kora_username and not USERNAME_PATTERN.match(user.kora_username):
                raise ValidationError(_("El username debe tener entre 3 y 20 caracteres: letras, números o guion bajo."))

    @api.model
    def kora_find_by_email(self, email):
        if not email:
            return self.browse()
        return self.sudo().with_context(active_test=False).search([("login", "=", email.strip().lower())], limit=1)

    @api.model
    def kora_username_exists(self, username, exclude_id=None):
        domain = [("kora_username", "=", username)]
        if exclude_id:
            domain.append(("id", "!=", exclude_id))
        return bool(self.sudo().with_context(active_test=False).search_count(domain, limit=1))

    @api.model
    def kora_validate_password(self, password):
        if not password or not PASSWORD_PATTERN.match(password):
            raise ValidationError(_("La contraseña debe tener mínimo 6 caracteres, mayúscula, minúscula, número y símbolo."))

    @api.model
    def kora_create_customer(self, name, username, email, password=None):
        """Crea un usuario portal para un cliente de la tienda."""
        email = email.strip().lower()
        return self.sudo().with_context(no_reset_password=True).create({
            "name": name,
            "login": email,
            "email": email,
            "kora_username": username,
            "kora_role": "user",
            "kora_customer": True,
            "password": password or secrets.token_urlsafe(32),
            "group_ids": [fields.Command.set([self.env.ref("base.group_portal").id])],
        })

    def kora_close_sessions(self):
        """Cierra todas las sesiones de la web (y los dispositivos de confianza) del usuario."""
        for user in self.sudo():
            user.kora_session_version += 1

    def kora_check_password(self, password):
        """Devuelve True si la contraseña es la del usuario."""
        self.ensure_one()
        if not password:
            return False
        try:
            self.with_user(self)._check_credentials(
                {"type": "password", "password": password}, {"interactive": False}
            )
        except AccessDenied:
            return False
        return True

    def _check_credentials(self, credential, env):
        """Acepta la contraseña BCrypt de Spring y la convierte al formato de Odoo en el primer acceso."""
        try:
            return super()._check_credentials(credential, env)
        except AccessDenied:
            user = self.env.user.sudo()
            password = credential.get("password") if credential.get("type") == "password" else None
            if not password or not user.kora_legacy_hash or not bcrypt_matches(password, user.kora_legacy_hash):
                raise
            user.write({"password": password, "kora_legacy_hash": False})
            return {"uid": user.id, "auth_method": "password", "mfa": "default"}

    def _notify_security_setting_update(self, subject, content, mail_values=None, **kwargs):
        """Los clientes de la tienda reciben el aviso con la plantilla de Kora."""
        return super(ResUsers, self.filtered(lambda u: not u.kora_customer))._notify_security_setting_update(
            subject, content, mail_values=mail_values, **kwargs
        )

    def kora_is_admin(self):
        self.ensure_one()
        return self.kora_role == "admin"

    def kora_display_name(self):
        self.ensure_one()
        return self.name or self.kora_username or "cliente"
