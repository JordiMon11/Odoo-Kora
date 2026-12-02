#!/bin/bash
# Ejecuta las pruebas de un módulo. Uso: ./scripts/test.sh [modulo]
set -e
cd "$(dirname "$0")/.."
source .env

MODULE="${1:-kora_api}"

# Se para el servidor para liberar el puerto durante las pruebas
docker compose stop odoo
docker compose run --rm --entrypoint bash odoo -c \
    "bash /opt/kora/entrypoint.sh odoo -d ${ODOO_DB:-kora} -u ${MODULE} --test-tags /${MODULE} --stop-after-init"
docker compose up -d odoo
