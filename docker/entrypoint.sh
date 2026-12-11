#!/bin/bash
# Arranque de Odoo Kora.
# Uso: entrypoint.sh init | server [opciones de odoo]
set -e

TEMPLATE=/opt/kora/odoo.conf.template
export ODOO_RC=/tmp/odoo.conf

# Genera el odoo.conf final sustituyendo los {{VARIABLES}} por las del .env
python3 - "$TEMPLATE" "$ODOO_RC" <<'PY'
import os, re, sys
src, dst = sys.argv[1], sys.argv[2]
with open(src, encoding="utf-8") as f:
    text = f.read()
text = re.sub(r"\{\{(\w+)\}\}", lambda m: os.environ.get(m.group(1), ""), text)
with open(dst, "w", encoding="utf-8") as f:
    f.write(text)
PY

case "$1" in
    init)
        echo "[kora] Instalando módulos: ${ODOO_MODULES}. Actualizando: ${ODOO_UPDATE_MODULES:-ninguno}"
        UPDATE_ARGS=()
        if [ -n "$ODOO_UPDATE_MODULES" ]; then
            UPDATE_ARGS=(-u "$ODOO_UPDATE_MODULES")
        fi
        /entrypoint.sh odoo -d "$ODOO_DB" -i "$ODOO_MODULES" "${UPDATE_ARGS[@]}" \
            --load-language="$ODOO_LANG" --stop-after-init

        echo "[kora] Aplicando configuración"
        /entrypoint.sh odoo shell -d "$ODOO_DB" --no-http --log-level=warn <<'PY'
import os
import secrets
from odoo.exceptions import AccessDenied

# Contraseña de admin: solo si sigue siendo la de por defecto
admin = env.ref("base.user_admin")
try:
    admin.with_user(admin)._check_credentials({"type": "password", "password": "admin"}, {"interactive": False})
    admin.password = os.environ["ODOO_ADMIN_PASSWORD"]
    if os.environ.get("ODOO_LANG"):
        admin.lang = os.environ["ODOO_LANG"]
    print("[kora] Contraseña de admin actualizada")
except AccessDenied:
    pass

# Parámetros de Kora: el .env es la fuente de verdad
params = env["ir.config_parameter"].sudo()
mapping = {
    "kora.frontend_url": "KORA_FRONTEND_URL",
    "kora.mail_from": "KORA_MAIL_FROM",
    "kora.stripe_secret_key": "STRIPE_SECRET_KEY",
    "kora.stripe_webhook_secret": "STRIPE_WEBHOOK_SECRET",
    "kora.admin_setup_secret": "KORA_ADMIN_SETUP_SECRET",
    "kora.oauth_secret": "KORA_OAUTH_SECRET",
    "kora.help_email": "KORA_HELP_EMAIL",
    "kora.rate_limit": "KORA_RATE_LIMIT",
    "kora.cloudinary_cloud_name": "CLOUDINARY_CLOUD_NAME",
    "kora.cloudinary_api_key": "CLOUDINARY_API_KEY",
    "kora.cloudinary_api_secret": "CLOUDINARY_API_SECRET",
}
defaults = {"kora.help_email": "koramailhelp@gmail.com", "kora.rate_limit": "1"}
for key, var in mapping.items():
    params.set_param(key, os.environ.get(var) or defaults.get(key, ""))

jwt_secret = os.environ.get("KORA_JWT_SECRET") or params.get_param("kora.jwt_secret") or secrets.token_urlsafe(48)
params.set_param("kora.jwt_secret", jwt_secret)

# Moneda EUR: se aplica aquí porque el plan contable genérico de Odoo se carga en USD
env["res.company"]._kora_setup_currency()

if os.environ.get("KORA_PUBLIC_URL"):
    params.set_param("web.base.url", os.environ["KORA_PUBLIC_URL"].rstrip("/"))
    params.set_param("web.base.url.freeze", "True")

env.cr.commit()
PY
        echo "[kora] Inicialización completada"
        ;;
    server)
        shift
        exec /entrypoint.sh odoo "$@"
        ;;
    *)
        exec /entrypoint.sh "$@"
        ;;
esac
