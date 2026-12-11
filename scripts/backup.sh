#!/bin/bash
# Copia de seguridad de la base de datos y los archivos adjuntos.
# Resultado: backups/AAAA-MM-DD_HHMMSS/{db.dump,filestore.tar.gz}
set -e
cd "$(dirname "$0")/.."
source scripts/_env.sh

DB="${ODOO_DB:-kora}"
DEST="backups/$(date +%Y-%m-%d_%H%M%S)"
mkdir -p "$DEST"

echo "Guardando base de datos..."
docker compose exec -T db pg_dump -U "${POSTGRES_USER:-odoo}" -Fc "$DB" > "$DEST/db.dump"

echo "Guardando archivos adjuntos..."
docker compose exec -T odoo tar -C /var/lib/odoo/filestore -czf - "$DB" > "$DEST/filestore.tar.gz"

echo "Copia creada en $DEST"
