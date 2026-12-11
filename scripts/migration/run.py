# Se ejecuta dentro de "odoo shell" (variable env disponible). Lo lanza scripts/migrate-spring.sh.
import os

from psycopg2.extensions import make_dsn

dsn = make_dsn(
    host=os.environ.get("SPRING_DB_HOST") or "db",
    port=os.environ.get("SPRING_DB_PORT") or "5432",
    dbname=os.environ.get("SPRING_DB_NAME") or "kora_spring",
    user=os.environ.get("SPRING_DB_USER") or os.environ.get("USER") or "odoo",
    password=os.environ.get("SPRING_DB_PASSWORD") or os.environ.get("PASSWORD") or "",
)
download = (os.environ.get("SPRING_DOWNLOAD_IMAGES") or "1") not in ("0", "false", "False")
print("[kora] Importando datos de Spring...")
stats = env["kora.spring.import"].kora_run(dsn, download_images=download)
env.cr.commit()
for key, value in stats.items():
    print(f"[kora]   {key}: {value}")
print("[kora] Importación terminada")
