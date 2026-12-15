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

# Parámetros de Kora. Todo se puede cambiar después en Odoo (Ajustes > Kora).
# Una variable del .env con valor sustituye a lo guardado en Odoo; vacía, no toca nada.
params = env["ir.config_parameter"].sudo()
mapping = {
    "kora.frontend_url": "KORA_FRONTEND_URL",
    "kora.mail_from": "KORA_MAIL_FROM",
    "kora.oauth_secret": "KORA_OAUTH_SECRET",
    "kora.help_email": "KORA_HELP_EMAIL",
    "kora.rate_limit": "KORA_RATE_LIMIT",
    "kora.allow_unpaid_orders": "KORA_ALLOW_UNPAID_ORDERS",
    "kora.google_client_id": "GOOGLE_CLIENT_ID",
    "kora.facebook_app_id": "FACEBOOK_APP_ID",
    "kora.facebook_app_secret": "FACEBOOK_APP_SECRET",
}
defaults = {
    "kora.help_email": "koramailhelp@gmail.com",
    "kora.mail_from": "KORA <koramailhelp@gmail.com>",
    "kora.frontend_url": "http://localhost:3000",
    "kora.rate_limit": "1",
}
for key, var in mapping.items():
    value = os.environ.get(var)
    if value:
        params.set_param(key, value)
    elif key in defaults and not params.get_param(key):
        params.set_param(key, defaults[key])

# Stripe: las claves se guardan en el proveedor de pago Stripe de Odoo (Facturación > Configuración
# > Proveedores de pago). Si vienen en el .env, se copian ahí y se activa el modo que corresponde.
stripe_values = {
    "stripe_publishable_key": os.environ.get("STRIPE_PUBLISHABLE_KEY"),
    "stripe_secret_key": os.environ.get("STRIPE_SECRET_KEY"),
    "stripe_webhook_secret": os.environ.get("STRIPE_WEBHOOK_SECRET"),
}
stripe_values = {field: value for field, value in stripe_values.items() if value}
provider = env.ref("payment.payment_provider_stripe", raise_if_not_found=False)
if provider and stripe_values:
    provider.write(stripe_values)
    if provider.stripe_secret_key and provider.stripe_publishable_key:
        live = provider.stripe_secret_key.startswith("sk_live")
        provider.write({"state": "enabled" if live else "test", "is_published": True})
        print(f"[kora] Stripe activado en modo {'producción' if live else 'prueba'}")

# Datos fiscales de la compañía: salen en la factura como emisor (Ajustes > Compañías)
company = env.ref("base.main_company")
company_values = {
    field: os.environ[var]
    for field, var in {
        "name": "KORA_COMPANY_NAME",
        "vat": "KORA_COMPANY_VAT",
        "street": "KORA_COMPANY_STREET",
        "zip": "KORA_COMPANY_ZIP",
        "city": "KORA_COMPANY_CITY",
        "phone": "KORA_COMPANY_PHONE",
    }.items()
    if os.environ.get(var)
}
if not company.country_id:
    company_values["country_id"] = env.ref("base.es").id
if "name" not in company_values and company.name in ("My Company", "YourCompany"):
    company_values["name"] = "KORA Fashion Store"
if company_values:
    company.write(company_values)
if not company.vat:
    print("[kora] Aviso: la compañía no tiene NIF. Ponlo en KORA_COMPANY_VAT o en Ajustes > Compañías: es obligatorio en las facturas")

jwt_secret = os.environ.get("KORA_JWT_SECRET") or params.get_param("kora.jwt_secret") or secrets.token_urlsafe(48)
params.set_param("kora.jwt_secret", jwt_secret)

# Moneda EUR: se aplica aquí porque el plan contable genérico de Odoo se carga en USD
env["res.company"]._kora_setup_currency()
env["res.company"]._kora_setup_invoicing()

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
