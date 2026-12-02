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
        echo "[kora] Instalando módulos: ${ODOO_MODULES}"
        /entrypoint.sh odoo -d "$ODOO_DB" -i "$ODOO_MODULES" \
            --load-language="$ODOO_LANG" --stop-after-init

        echo "[kora] Revisando la contraseña del usuario admin"
        /entrypoint.sh odoo shell -d "$ODOO_DB" --no-http --log-level=warn <<'PY'
import os
from odoo.exceptions import AccessDenied

admin = env.ref("base.user_admin")
try:
    # Si sigue con la contraseña por defecto, se cambia por la del .env
    admin.with_user(admin)._check_credentials({"type": "password", "password": "admin"}, {"interactive": False})
    admin.password = os.environ["ODOO_ADMIN_PASSWORD"]
    if os.environ.get("ODOO_LANG"):
        admin.lang = os.environ["ODOO_LANG"]
    env.cr.commit()
    print("[kora] Contraseña de admin actualizada")
except AccessDenied:
    print("[kora] La contraseña de admin ya estaba personalizada")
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
