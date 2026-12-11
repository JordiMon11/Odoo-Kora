#!/bin/bash
# Ejecuta las pruebas de un módulo en una base de datos temporal. Uso: ./scripts/test.sh [modulo]
set -e
cd "$(dirname "$0")/.."
source scripts/_env.sh

MODULE="${1:-kora_api}"
TEST_DB="${ODOO_DB:-kora}_test"

docker compose up -d db
docker compose exec -T db dropdb -U "${POSTGRES_USER:-odoo}" --if-exists "$TEST_DB"
docker compose run --rm --no-deps -T --entrypoint bash odoo -c \
    "bash /opt/kora/entrypoint.sh odoo -d ${TEST_DB} -i ${MODULE} --test-tags /${MODULE} --stop-after-init --http-port 8070 --db-filter=^${TEST_DB}\$"
docker compose exec -T db dropdb -U "${POSTGRES_USER:-odoo}" --if-exists "$TEST_DB"
