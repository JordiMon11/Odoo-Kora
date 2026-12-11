#!/bin/bash
# Actualiza uno o varios módulos tras cambiar su código. Uso: ./scripts/update-module.sh kora_api
set -e
cd "$(dirname "$0")/.."
source scripts/_env.sh

MODULES="${1:-kora_api}"

docker compose stop odoo
docker compose run --rm --entrypoint bash odoo -c \
    "bash /opt/kora/entrypoint.sh odoo -d ${ODOO_DB:-kora} -u ${MODULES} --stop-after-init"
docker compose up -d odoo
