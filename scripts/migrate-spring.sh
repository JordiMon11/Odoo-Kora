#!/bin/bash
# Importa en Odoo los datos del backend Spring: usuarios (con su contraseña), productos, tallas,
# stock, imágenes, reseñas, favoritos, promociones, mensajes de contacto y pedidos.
#
# Uso:
#   ./scripts/migrate-spring.sh kora-spring.dump   Restaura el volcado en el contenedor db e importa
#   ./scripts/migrate-spring.sh data.sql           Igual con un .sql (volcado o el data.sql de Spring, que solo trae INSERT)
#   ./scripts/migrate-spring.sh                    Importa desde la BD indicada en SPRING_DB_* (.env)
#
# Se puede repetir sin duplicar datos. Haz antes una copia: ./scripts/backup.sh
set -e
cd "$(dirname "$0")/.."
source scripts/_env.sh

DUMP="$1"
PGUSER="${POSTGRES_USER:-odoo}"
SPRING_DB="${SPRING_DB_NAME:-kora_spring}"

docker compose up -d db

if [ -n "$DUMP" ]; then
    if [ ! -f "$DUMP" ]; then
        echo "No existe el archivo $DUMP"
        exit 1
    fi
    echo "Restaurando $DUMP en la base de datos '$SPRING_DB' del contenedor db..."
    docker compose exec -T db dropdb -U "$PGUSER" --if-exists "$SPRING_DB"
    docker compose exec -T db createdb -U "$PGUSER" "$SPRING_DB"
    if head -c 5 "$DUMP" | grep -q "PGDMP"; then
        docker compose exec -T db pg_restore -U "$PGUSER" -d "$SPRING_DB" --no-owner --no-acl < "$DUMP"
    else
        # Un data.sql de Spring solo trae INSERT: primero se crean las tablas que creaba Hibernate
        if ! grep -qi "CREATE TABLE" "$DUMP"; then
            echo "El archivo solo tiene datos: creando antes las tablas de Spring..."
            docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U "$PGUSER" -d "$SPRING_DB" \
                < scripts/migration/spring-schema.sql > /dev/null
        fi
        docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U "$PGUSER" -d "$SPRING_DB" < "$DUMP" > /dev/null
    fi
    # El volcado está en el mismo servidor que Odoo
    export SPRING_DB_HOST=db SPRING_DB_PORT=5432 SPRING_DB_USER="$PGUSER" SPRING_DB_PASSWORD="$POSTGRES_PASSWORD"
fi

docker compose run --rm -T --no-deps \
    -e SPRING_DB_HOST="${SPRING_DB_HOST:-db}" -e SPRING_DB_PORT="${SPRING_DB_PORT:-5432}" \
    -e SPRING_DB_NAME="$SPRING_DB" -e SPRING_DB_USER="${SPRING_DB_USER:-$PGUSER}" \
    -e SPRING_DB_PASSWORD="${SPRING_DB_PASSWORD:-$POSTGRES_PASSWORD}" \
    --entrypoint bash odoo -c \
    "bash /opt/kora/entrypoint.sh odoo shell -d ${ODOO_DB:-kora} --no-http --log-level=warn < /opt/kora/migration/run.py"
