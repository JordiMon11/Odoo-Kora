"""Importación de datos desde la base de datos PostgreSQL del backend Spring.

Uso (lo hace ./scripts/migrate-spring.sh):
    env["kora.spring.import"].kora_run(dsn)

- Se puede repetir: lo ya importado se reconoce por su ID de Spring y no se duplica.
- Los productos y pedidos conservan su ID de Spring cuando es posible, para que
  las URL de la web (/product/12) y los números KOR-000012 sigan siendo los mismos.
- Las contraseñas BCrypt se guardan aparte y se convierten en el primer acceso.
- Las fotos (Cloudinary o disco de Spring) se descargan y se guardan dentro de Odoo.
"""

import logging
import re
from contextlib import closing

import psycopg2
import psycopg2.extras

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

USERNAME_CLEAN = re.compile(r"[^a-zA-Z0-9_]")
ORDER_STATES = {"PENDING", "SHIPPED", "IN_TRANSIT", "DELIVERED"}
GENDERS = {"MEN", "WOMEN", "KIDS", "UNISEX"}


class SpringSource:
    """Lectura de las tablas de Spring tolerante a nombres de columna distintos."""

    def __init__(self, connection):
        self.cr = connection.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        self.cr.execute("""
            SELECT table_name, column_name FROM information_schema.columns
            WHERE table_schema = ANY(current_schemas(false))
        """)
        self.columns = {}
        for row in self.cr.fetchall():
            self.columns.setdefault(row["table_name"], set()).add(row["column_name"])

    def has(self, table):
        return table in self.columns

    def col(self, table, *candidates):
        """El primer nombre de columna que exista (p. ej. photourl / photo_url)."""
        return next((c for c in candidates if c in self.columns.get(table, ())), None)

    def rows(self, table, order="id"):
        if not self.has(table):
            return []
        order_by = f" ORDER BY {order}" if order and order.split()[0] in self.columns[table] else ""
        self.cr.execute(f'SELECT * FROM "{table}"{order_by}')  # noqa: S608 (nombres de tabla fijos)
        return self.cr.fetchall()

    def get(self, row, table, *candidates):
        column = self.col(table, *candidates)
        return row.get(column) if column else None


class KoraSpringImport(models.AbstractModel):
    _name = "kora.spring.import"
    _description = "Importación de datos desde Spring"

    @api.model
    def kora_run(self, dsn, download_images=True):
        with closing(psycopg2.connect(dsn)) as connection:
            src = SpringSource(connection)
            self = self.sudo().with_context(tracking_disable=True, mail_notrack=True, no_reset_password=True)
            stats = {}
            users = self._import_users(src, stats)
            sizes = {row["id"]: row["name"] for row in src.rows("size")}
            discount_vals = self._kora_release_discount_product()
            products = self._import_products(src, sizes, stats, download_images)
            if discount_vals:
                self._kora_restore_discount_product(discount_vals)
            self._import_reviews(src, users, products, stats)
            self._import_wishlist(src, users, products, stats)
            self._import_promotions(src, stats)
            self._import_contact_reports(src, stats)
            self._import_orders(src, users, products, sizes, stats)
            self.env.flush_all()
            return stats

    # ── utilidades ──────────────────────────────────────────────────────────

    DISCOUNT_XMLID = "product_kora_discount"

    def _kora_release_discount_product(self):
        """El producto interno de descuento se crea al instalar con un ID bajo (normalmente el 1) e impediría
        conservar los IDs de los productos de Spring. Si todavía no se ha usado en ningún pedido ni factura,
        se borra para dejar libre su ID y se vuelve a crear después de importar los productos.

        Devuelve los valores para recrearlo, o None si no hace falta o no se puede.
        """
        template = self.env.ref(f"kora_api.{self.DISCOUNT_XMLID}", raise_if_not_found=False)
        if not template:
            return None
        variants = template.with_context(active_test=False).product_variant_ids
        used = self.env["sale.order.line"].search_count([("product_id", "in", variants.ids)], limit=1) or (
            self.env["account.move.line"].search_count([("product_id", "in", variants.ids)], limit=1)
        )
        if used:
            return None
        vals = {
            "name": template.name,
            "type": template.type,
            "list_price": 0,
            "sale_ok": True,
            "purchase_ok": False,
            "kora_published": False,
            "taxes_id": [fields.Command.clear()],
        }
        template.unlink()
        return vals

    def _kora_restore_discount_product(self, vals):
        template = self.env["product.template"].create(vals)
        self.env["ir.model.data"].create({
            "module": "kora_api",
            "name": self.DISCOUNT_XMLID,
            "model": "product.template",
            "res_id": template.id,
            "noupdate": True,
        })
        return template

    def _keep_id(self, model, legacy_id):
        """Hace que el próximo registro de `model` reciba legacy_id, si ese ID está libre.

        Devuelve True si se podrá conservar el ID de Spring.
        """
        table = self.env[model]._table
        self.env.flush_all()
        self.env.cr.execute(f"SELECT COALESCE(MAX(id), 0) FROM {table}")  # noqa: S608
        current_max = self.env.cr.fetchone()[0]
        if not legacy_id or legacy_id <= current_max:
            return False
        # setval(..., false): el próximo nextval() devuelve legacy_id (vale también para el ID 1)
        self.env.cr.execute("SELECT setval(pg_get_serial_sequence(%s, 'id'), %s, false)", [table, legacy_id])
        return True

    def _fix_sequence(self, model):
        table = self.env[model]._table
        self.env.flush_all()
        self.env.cr.execute(
            f"SELECT setval(pg_get_serial_sequence(%s, 'id'), GREATEST((SELECT MAX(id) FROM {table}), 1), true)",  # noqa: S608
            [table],
        )

    def _set_create_date(self, record, value):
        if value:
            self.env.flush_all()
            self.env.cr.execute(f"UPDATE {record._table} SET create_date = %s WHERE id = %s", [value, record.id])  # noqa: S608
            record.invalidate_recordset(["create_date"])

    def _username(self, wanted, email):
        Users = self.env["res.users"]
        base = USERNAME_CLEAN.sub("", wanted or email.split("@")[0])[:17] or "user"
        base = base if len(base) >= 3 else f"{base}usr"
        username, suffix = base, 1
        while Users.kora_username_exists(username):
            username, suffix = f"{base[:17]}{suffix}", suffix + 1
        return username

    # ── usuarios ────────────────────────────────────────────────────────────

    def _import_users(self, src, stats):
        Users = self.env["res.users"].with_context(active_test=False)
        mapping, created = {}, 0
        for row in src.rows("users"):
            email = (row.get("email") or "").strip().lower()
            if not email:
                continue
            user = Users.search([("kora_legacy_id", "=", row["id"])], limit=1) or Users.kora_find_by_email(email)
            if not user:
                user = Users.kora_create_customer(
                    row.get("name") or email.split("@")[0],
                    self._username(row.get("username"), email),
                    email,
                )
                created += 1
            values = {"kora_legacy_id": row["id"]}
            if (row.get("role") or "").upper() == "ADMIN":
                values["kora_role"] = "admin"
            photo = src.get(row, "users", "photourl", "photo_url", "photo_u_r_l")
            if photo and not user.kora_photo_url:
                values["kora_photo_url"] = photo
            password = row.get("password") or ""
            if password.startswith(("$2a$", "$2b$", "$2y$")) and not user.kora_legacy_id:
                values["kora_legacy_hash"] = password
            user.write(values)
            if row.get("address") and not user.partner_id.street:
                user.partner_id.street = row["address"]
            mapping[row["id"]] = user
        stats["usuarios"] = f"{len(mapping)} ({created} nuevos)"
        return mapping

    # ── productos ───────────────────────────────────────────────────────────

    def _product_images(self, src):
        images = {}
        table = "product_images" if src.has("product_images") else None
        if not table:
            return images
        url_col = src.col(table, "images", "image", "url")
        src.cr.execute(f'SELECT product_id, "{url_col}" AS url FROM "{table}" ORDER BY ctid')  # noqa: S608
        for row in src.cr.fetchall():
            if row["url"]:
                images.setdefault(row["product_id"], []).append(row["url"])
        return images

    def _import_products(self, src, sizes, stats, download_images):
        Template = self.env["product.template"].with_context(active_test=False)
        images = self._product_images(src)
        stock_rows = {}
        for row in src.rows("product_size"):
            stock_rows.setdefault(row["product_id"], []).append(row)
        mapping, kept, created = {}, 0, 0
        for row in src.rows("product"):
            template = Template.search([("kora_legacy_id", "=", row["id"])], limit=1)
            if not template:
                kept += self._keep_id("product.template", row["id"])
                gender = (row.get("gender") or "").upper()
                template = Template.create({
                    "name": row.get("name") or f"Producto {row['id']}",
                    "description_sale": row.get("description") or False,
                    "list_price": row.get("price") or 0.0,
                    "type": "consu",
                    "categ_id": Template.kora_category(row.get("category")).id,
                    "kora_brand": row.get("brand") or False,
                    "kora_gender": gender if gender in GENDERS else False,
                    "kora_legacy_id": row["id"],
                })
                created += 1
                # Las fotos (Cloudinary o disco de Spring) se copian dentro de Odoo
                for index, url in enumerate(images.get(row["id"], [])):
                    image = self.env["kora.product.image"].create({
                        "product_tmpl_id": template.id, "external_url": url, "sequence": index})
                    if download_images:
                        image.kora_localize()
                template.kora_set_sizes([
                    {"size": sizes.get(stock["size_id"], ""), "stock": stock.get("stock") or 0}
                    for stock in stock_rows.get(row["id"], [])
                ])
            mapping[row["id"]] = template
        self._fix_sequence("product.template")
        stats["productos"] = f"{len(mapping)} ({created} nuevos, {kept} con el mismo ID)"
        return mapping

    # ── reseñas, favoritos, promociones, contacto ───────────────────────────

    def _import_reviews(self, src, users, products, stats):
        Review, count = self.env["kora.review"], 0
        for row in src.rows("review"):
            user, product = users.get(row["user_id"]), products.get(row["product_id"])
            if not user or not product or not 1 <= (row.get("rating") or 0) <= 5:
                continue
            if Review.search_count([("user_id", "=", user.id), ("product_tmpl_id", "=", product.id)]):
                continue
            review = Review.create({"user_id": user.id, "product_tmpl_id": product.id,
                                    "rating": row["rating"], "comment": row.get("comment") or False})
            self._set_create_date(review, row.get("created_at"))
            count += 1
        stats["reseñas"] = count

    def _import_wishlist(self, src, users, products, stats):
        Wishlist, count = self.env["kora.wishlist"], 0
        for row in src.rows("wishlist"):
            user, product = users.get(row["user_id"]), products.get(row["product_id"])
            if not user or not product:
                continue
            if Wishlist.search_count([("user_id", "=", user.id), ("product_tmpl_id", "=", product.id)]):
                continue
            item = Wishlist.create({"user_id": user.id, "product_tmpl_id": product.id})
            self._set_create_date(item, row.get("added_at"))
            count += 1
        stats["favoritos"] = count

    def _import_promotions(self, src, stats):
        Promotion, count = self.env["kora.promotion"], 0
        for row in src.rows("promotions"):
            code = (row.get("code") or "").strip().upper()
            if not code or Promotion.kora_code_exists(code):
                continue
            Promotion.create({
                "code": code,
                "description": row.get("description") or False,
                "discount_type": row.get("discount_type") if row.get("discount_type") in ("PERCENTAGE", "FIXED") else "PERCENTAGE",
                "discount_value": row.get("discount_value") or 0.0,
                "min_order_amount": row.get("min_order_amount") or 0.0,
                "max_uses": row.get("max_uses") or 0,
                "current_uses": row.get("current_uses") or 0,
                "start_date": row.get("start_date") or False,
                "end_date": row.get("end_date") or False,
                "is_active": bool(row.get("active")),
                "applicable_category": row.get("applicable_category") or False,
            })
            count += 1
        stats["promociones"] = count

    def _import_contact_reports(self, src, stats):
        Report, count = self.env["kora.contact.report"], 0
        for row in src.rows("contact_reports"):
            if Report.search_count([("kora_legacy_id", "=", row["id"])]) or not row.get("email"):
                continue
            report = Report.create({
                "name": row.get("name") or False,
                "email": row["email"],
                "subject": row.get("subject") or "Sin asunto",
                "message": row.get("message") or "",
                "status": row.get("status") if row.get("status") in ("PENDING", "READ", "REPLIED", "CLOSED") else "PENDING",
                "admin_reply": row.get("admin_reply") or False,
                "replied_at": row.get("replied_at") or False,
                "kora_legacy_id": row["id"],
            })
            self._set_create_date(report, row.get("created_at"))
            count += 1
        stats["mensajes de contacto"] = count

    # ── pedidos ─────────────────────────────────────────────────────────────

    def _import_orders(self, src, users, products, sizes, stats):
        SaleOrder = self.env["sale.order"]
        items = {}
        for row in src.rows("order_items"):
            items.setdefault(row["order_id"], []).append(row)
        count, kept, skipped = 0, 0, 0
        for row in src.rows("orders"):
            if SaleOrder.search_count([("kora_legacy_id", "=", row["id"])]):
                continue
            user = users.get(row.get("user_id"))
            lines = []
            for item in items.get(row["id"], []):
                template = products.get(item.get("product_id"))
                if not template:
                    continue
                size_name = (sizes.get(item.get("size_id")) or "").strip().upper()
                variant = template.product_variant_ids.filtered(
                    lambda v: (v.kora_size_value_id.name or "").upper() == size_name
                )[:1] or template.product_variant_ids[:1]
                lines.append(fields.Command.create({
                    "product_id": variant.id,
                    "product_uom_qty": item.get("quantity") or 1,
                    "price_unit": item.get("unit_price") or 0.0,
                    "tax_ids": [fields.Command.clear()],
                }))
            if not user or not lines:
                skipped += 1
                continue
            same_id = self._keep_id("sale.order", row["id"])
            kept += same_id
            status = (row.get("status") or "PENDING").upper()
            order = SaleOrder.create({
                "partner_id": user.partner_id.id,
                "kora_user_id": user.id,
                "kora_status": status if status in ORDER_STATES else "PENDING",
                "kora_delivery_days": row.get("delivery_days") or 7,
                "kora_shipping_address": row.get("shipping_address") or False,
                "kora_payment_state": "paid",
                "kora_amount_paid": row.get("total") or 0.0,
                "kora_legacy_id": row["id"],
                "order_line": lines,
            })
            order.action_confirm()
            # El número es el de Spring aunque el ID de Odoo no se haya podido conservar
            order.write({"name": SaleOrder.kora_invoice_number(row["id"]), "date_order": row.get("date") or order.date_order})
            count += 1
        self._fix_sequence("sale.order")
        stats["pedidos"] = f"{count} ({kept} con el mismo ID, {skipped} sin cliente o sin artículos)"
