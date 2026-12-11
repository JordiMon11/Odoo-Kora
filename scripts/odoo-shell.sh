#!/bin/bash
# Abre una consola Python de Odoo conectada a la base de datos.
set -e
cd "$(dirname "$0")/.."
source scripts/_env.sh

docker compose exec odoo bash /opt/kora/entrypoint.sh odoo shell -d "${ODOO_DB:-kora}" --no-http "$@"
