"""4.0.0: las fotos pasan a guardarse dentro de Odoo. La antigua columna url se conserva como external_url."""


def migrate(cr, version):
    cr.execute("""
        SELECT column_name FROM information_schema.columns
        WHERE table_name = 'kora_product_image' AND column_name IN ('url', 'external_url')
    """)
    columns = {row[0] for row in cr.fetchall()}
    if "url" in columns and "external_url" not in columns:
        cr.execute("ALTER TABLE kora_product_image RENAME COLUMN url TO external_url")
