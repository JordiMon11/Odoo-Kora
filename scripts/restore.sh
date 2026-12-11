#!/bin/bash
# Restaura una copia creada con backup.sh. Uso: ./scripts/restore.sh backups/AAAA-MM-DD_HHMMSS
# Atención: sustituye la base de datos actual.
set -e
cd "$(dirname "$0")/.."
source scripts/_env.sh

SRC="$1"
DB="${ODOO_DB:-kora}"
PGUSER="${POSTGRES_USER:-odoo}"

if [ ! -f "$SRC/db.dump" ] || [ ! -f "$SRC/filestore.tar.gz" ]; then
    echo "Uso: $0 backups/AAAA-MM-DD_HHMMSS"
    exit 1
fi

read -r -p "Se borrará la base de datos '$DB' actual. ¿Continuar? (s/N) " answer
[ "$answer" = "s" ] || exit 0

docker compose stop odoo

echo "Restaurando base de datos..."
docker compose exec -T db dropdb -U "$PGUSER" --if-exists "$DB"
docker compose exec -T db createdb -U "$PGUSER" "$DB"
docker compose exec -T db pg_restore -U "$PGUSER" -d "$DB" --no-owner < "$SRC/db.dump"

echo "Restaurando archivos adjuntos..."
docker compose run --rm -T --entrypoint bash odoo -c \
    "rm -rf /var/lib/odoo/filestore/$DB && mkdir -p /var/lib/odoo/filestore && tar -C /var/lib/odoo/filestore -xzf -" \
    < "$SRC/filestore.tar.gz"

docker compose up -d odoo
echo "Restauración completada"
