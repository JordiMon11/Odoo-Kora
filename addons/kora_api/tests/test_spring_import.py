"""Migración desde Spring con una base de datos simulada con las tablas que crea Hibernate."""

from contextlib import closing
from unittest.mock import patch

import psycopg2
from psycopg2.extensions import make_dsn

from odoo.tests import tagged
from odoo.tools import config

from ..tools import images as image_tools
from .common import KoraApiCase
from .test_auth import PNG
from .test_parity import SPRING_HASH

SCHEMA = "kora_spring_fake"

SPRING_SQL = f"""
DROP SCHEMA IF EXISTS {SCHEMA} CASCADE;
CREATE SCHEMA {SCHEMA};
SET search_path = {SCHEMA};
CREATE TABLE users (id bigserial PRIMARY KEY, name varchar NOT NULL, username varchar, email varchar NOT NULL,
                    password varchar NOT NULL, role varchar NOT NULL, address varchar, photourl varchar);
CREATE TABLE size (id bigserial PRIMARY KEY, name varchar);
CREATE TABLE product (id bigserial PRIMARY KEY, name varchar, description varchar, price float8, category varchar,
                      brand varchar, gender varchar);
CREATE TABLE product_images (product_id bigint, images varchar);
CREATE TABLE product_size (id bigserial PRIMARY KEY, product_id bigint, size_id bigint, stock int);
CREATE TABLE review (id bigserial PRIMARY KEY, user_id bigint, product_id bigint, rating int, comment varchar,
                     created_at timestamp);
CREATE TABLE wishlist (id bigserial PRIMARY KEY, user_id bigint, product_id bigint, added_at timestamp);
CREATE TABLE promotions (id bigserial PRIMARY KEY, code varchar, description varchar, discount_type varchar,
                         discount_value float8, min_order_amount float8, max_uses int, current_uses int,
                         start_date timestamp, end_date timestamp, active boolean, applicable_category varchar);
CREATE TABLE contact_reports (id bigserial PRIMARY KEY, name varchar, email varchar, subject varchar, message varchar,
                              status varchar, created_at timestamp, admin_reply varchar, replied_at timestamp);
CREATE TABLE orders (id bigserial PRIMARY KEY, date timestamp, total float8, status varchar, delivery_days int,
                     shipping_address varchar, user_id bigint);
CREATE TABLE order_items (id bigserial PRIMARY KEY, order_id bigint, product_id bigint, size_id bigint,
                          quantity int, unit_price float8);

INSERT INTO users VALUES
  (7, 'Marta Ruiz', 'marta.r', 'Marta@Example.com', '{SPRING_HASH}', 'USER', 'Calle Sol 3, Sevilla', 'https://x/m.png'),
  (8, 'Admin Kora', 'admin', 'admin@kora.es', '{SPRING_HASH}', 'ADMIN', NULL, NULL);
INSERT INTO size VALUES (1, 'S'), (2, 'M');
INSERT INTO product VALUES (5000, 'Camiseta Lila', 'Algodón', 19.9, 'Camisetas', 'KORA', 'WOMEN');
INSERT INTO product_images VALUES (5000, 'https://res.cloudinary.com/x/image/upload/v1/kora/products/5000/a.jpg'),
                                  (5000, 'https://res.cloudinary.com/x/image/upload/v1/kora/products/5000/b.jpg');
INSERT INTO product_size VALUES (1, 5000, 1, 4), (2, 5000, 2, 0);
INSERT INTO review VALUES (1, 7, 5000, 5, 'Genial', '2025-05-01 10:00');
INSERT INTO wishlist VALUES (1, 7, 5000, '2025-05-02 10:00');
INSERT INTO promotions VALUES (1, 'verano25', '25%', 'PERCENTAGE', 25, NULL, 100, 3, NULL, NULL, true, NULL);
INSERT INTO contact_reports VALUES (1, 'Marta', 'marta@example.com', 'Talla', '¿Hay talla L?', 'REPLIED',
                                    '2025-05-03 09:00', 'Sí, la semana que viene', '2025-05-03 12:00');
INSERT INTO orders VALUES (9000, '2025-05-04 18:30', 39.8, 'DELIVERED', 7, 'Calle Sol 3, Sevilla', 7);
INSERT INTO order_items VALUES (1, 9000, 5000, 2, 2, 19.9);
"""


@tagged("post_install", "-at_install", "kora_api")
class TestSpringImport(KoraApiCase):

    def _dsn(self, schema=True):
        params = {
            "dbname": self.env.cr.dbname,
            "host": config["db_host"] or None,
            "port": config["db_port"] or None,
            "user": config["db_user"] or None,
            "password": config["db_password"] or None,
        }
        if schema:
            params["options"] = f"-c search_path={SCHEMA}"
        return make_dsn(**{k: v for k, v in params.items() if v})

    def setUp(self):
        super().setUp()
        with closing(psycopg2.connect(self._dsn(schema=False))) as connection, connection.cursor() as cr:
            cr.execute(SPRING_SQL)
            connection.commit()
        self.addCleanup(self._drop_schema)

    def _drop_schema(self):
        with closing(psycopg2.connect(self._dsn(schema=False))) as connection, connection.cursor() as cr:
            cr.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
            connection.commit()

    def test_import(self):
        # Las fotos de Spring (Cloudinary) se descargan y se guardan en Odoo
        with patch.object(image_tools, "download", return_value=(PNG, "a.jpg")) as download:
            stats = self.env["kora.spring.import"].kora_run(self._dsn())
        self.assertEqual(download.call_count, 2)
        self.assertTrue(stats)

        marta = self.env["res.users"].kora_find_by_email("marta@example.com")
        self.assertEqual((marta.name, marta.kora_username, marta.partner_id.street),
                         ("Marta Ruiz", "martar", "Calle Sol 3, Sevilla"))
        admin = self.env["res.users"].kora_find_by_email("admin@kora.es")
        self.assertEqual(admin.kora_role, "admin")

        # La contraseña de Spring sirve para entrar
        login = self.call("POST", "/auth/login", {"email": "marta@example.com", "password": "Secreta1!"})
        self.assertEqual(login.status_code, 200)

        product = self.env["product.template"].search([("kora_legacy_id", "=", 5000)])
        self.assertEqual(product.id, 5000, "El producto conserva su ID de Spring")
        data = self.call("GET", f"/products/{product.id}").json()
        self.assertEqual(data["category"], "Camisetas")
        self.assertEqual(len(data["images"]), 2)
        self.assertTrue(all("/web/image/kora.product.image/" in url for url in data["images"]))
        self.assertEqual({s["size"]: s["stock"] for s in data["sizes"]}, {"S": 4, "M": 0})

        self.assertEqual(self.env["kora.review"].search([("product_tmpl_id", "=", product.id)]).comment, "Genial")
        self.assertTrue(self.env["kora.wishlist"].search([("user_id", "=", marta.id)]))
        promo = self.env["kora.promotion"].kora_find("VERANO25")
        self.assertEqual((promo.current_uses, promo.max_uses), (3, 100))
        report = self.env["kora.contact.report"].search([("kora_legacy_id", "=", 1)])
        self.assertEqual(report.status, "REPLIED")

        order = self.env["sale.order"].search([("kora_legacy_id", "=", 9000)])
        self.assertEqual((order.id, order.name, order.kora_status), (9000, "KOR-009000", "DELIVERED"))
        self.assertEqual(order.amount_total, 39.8)
        self.assertEqual(order.order_line.product_id.kora_size_value_id.name, "M")
        listed = self.call("GET", "/orders", user=marta).json()
        self.assertEqual([(o["id"], o["status"]) for o in listed], [(9000, "DELIVERED")])

        # Repetir la importación no duplica nada
        self.env["kora.spring.import"].kora_run(self._dsn(), download_images=False)
        self.assertEqual(self.env["sale.order"].search_count([("kora_legacy_id", "=", 9000)]), 1)
        self.assertEqual(self.env["product.template"].search_count([("kora_legacy_id", "=", 5000)]), 1)

        # Los pedidos nuevos siguen la numeración
        bag = self.env["kora.bag"].kora_create(marta)
        self.env.flush_all()
        bag.kora_add_item(product.product_variant_ids.filtered(lambda v: v.kora_stock)[:1], 1)
        new_order = self.env["sale.order"].kora_create_from_bag(bag, marta)
        self.assertGreater(new_order.id, 9000)
        self.assertEqual(new_order.name, f"KOR-{new_order.id:06d}")
