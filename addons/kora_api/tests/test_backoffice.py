from unittest.mock import MagicMock, patch

from odoo.tests import tagged

from .common import KoraApiCase


@tagged("post_install", "-at_install", "kora_api")
class TestBackoffice(KoraApiCase):
    """La gestión de la tienda se hace en Odoo: la web ya no tiene panel /admin."""

    def _order(self):
        bag_id = self.call("POST", "/bag/guest").json()["id"]
        self.call("POST", "/bag/items", {"bagId": bag_id, "productId": self.product.id, "sizeId": self.size_40.id, "quantity": 1})
        order_id = self.call("POST", f"/orders/from-bag/{bag_id}", {}, user=self.customer).json()["id"]
        return self.env["sale.order"].browse(order_id)

    def test_admin_api_removed(self):
        for method, path in [("GET", "/api/admin/orders"), ("GET", "/api/admin/users"),
                             ("GET", "/api/admin/reports"), ("POST", "/api/admin/promote"),
                             ("GET", "/api/promotions")]:
            response = self.call(method, path, {} if method == "POST" else None, user=self.admin)
            self.assertIn(response.status_code, (404, 405), f"{method} {path} ya no debe existir")
        self.assertIn(self.call("POST", "/products", {"name": "X"}, user=self.admin).status_code, (404, 405))
        self.assertIn(self.call("DELETE", f"/products/{self.product.id}", user=self.admin).status_code, (404, 405))
        self.assertTrue(self.product.active)

    def test_order_status_buttons(self):
        order = self._order()
        self.assertEqual(order.kora_status, "PENDING")
        order.with_context(kora_status="SHIPPED").action_kora_set_status()
        self.assertEqual(order.kora_status, "SHIPPED")
        mail = self.env["mail.mail"].search([("subject", "=", f"Tu pedido {order.name} ya ha salido — KORA")], limit=1)
        self.assertTrue(mail, "El cliente recibe un correo al cambiar el estado")
        self.assertEqual(self.call("GET", f"/orders/{order.id}", user=self.customer).json()["status"], "SHIPPED")
        with self.assertRaises(Exception):
            order.with_context(kora_status="PERDIDO").action_kora_set_status()

    def test_contact_message_buttons(self):
        self.assertEqual(self.call("POST", "/api/contact", {"email": "x@x.test"}).status_code, 400)
        self.call("POST", "/api/contact", {"name": "Luis", "email": "luis@x.test", "subject": "Talla", "message": "Hola"})
        report = self.env["kora.contact.report"].search([("email", "=", "luis@x.test")])
        self.assertEqual(report.status, "PENDING")

        report.action_kora_mark_read()
        self.assertEqual(report.status, "READ")
        with self.assertRaises(Exception):
            report.action_kora_send_reply()  # sin texto no se envía
        report.admin_reply = "Respuesta"
        report.action_kora_send_reply()
        self.assertEqual(report.status, "REPLIED")
        self.assertTrue(report.replied_at)
        self.assertTrue(self.env["mail.mail"].search([("email_to", "ilike", "luis@x.test")], limit=1))
        report.action_kora_close()
        self.assertEqual(report.status, "CLOSED")
        report.action_kora_reopen()
        self.assertEqual(report.status, "READ")

    def test_admin_role(self):
        """El rol de administrador (para borrar reseñas en la web) se asigna en Odoo."""
        self.customer.kora_role = "admin"
        self.assertEqual(self.call("GET", "/users/me", user=self.customer).json()["role"], "ADMIN")

    def test_mail_icons_travel_inside_the_email(self):
        """El logo y las imágenes de los correos van incrustados (CID): se ven aunque Odoo no sea público."""
        body = ('<p>Hola</p><img src="http://localhost:8069/kora_api/static/img/mail/logo.png">'
                '<img src="http://localhost:8069/kora_api/static/img/mail/logo.png">')
        msg = self.env["ir.mail_server"]._build_email__(
            "kora@x.test", ["ana@x.test"], "Prueba", body, subtype="html")
        html = msg.get_body(("html",)).get_content()
        self.assertIn('src="cid:kora-logo"', html)
        self.assertNotIn("static/img/mail", html)
        images = [part for part in msg.walk() if part.get_content_type() == "image/png"]
        self.assertEqual(len(images), 1, "Cada icono se adjunta una sola vez")
        self.assertEqual(images[0]["Content-ID"], "<kora-logo>")
        plain = msg.get_body(("plain",)).get_content()
        self.assertIn("Hola", plain)
        self.assertNotIn("logo", plain, "La versión de texto no lleva las imágenes")

    def test_invoice_prefix(self):
        """Las facturas se numeran FAC/2026/00001 (sin facturas publicadas todavía)."""
        journal = self.env["account.journal"].search(
            [("type", "=", "sale"), ("company_id", "=", self.env.ref("base.main_company").id)], limit=1)
        self.env["account.move"].search([("journal_id", "=", journal.id)]).unlink()
        self.env["res.company"]._kora_setup_invoicing()
        self.assertEqual(journal.code, "FAC")

    def test_invoice_data_in_settings(self):
        """Los datos fiscales se rellenan en Kora > Configuración > Ajustes y salen en la factura."""
        settings = self.env["res.config.settings"].create({
            "kora_company_name": "KORA Fashion Store", "kora_company_vat": "B87654321",
            "kora_company_street": "Calle Nueva 5", "kora_company_zip": "46001", "kora_company_city": "Valencia",
        })
        settings.execute()
        company = self.env.company
        self.assertEqual((company.vat, company.street, company.city), ("B87654321", "Calle Nueva 5", "Valencia"))
        order = self._order()
        info = order.kora_company_info()
        self.assertEqual(info["vat"], "B87654321")
        self.assertIn("46001 Valencia", info["address"])
        action = settings.action_kora_preview_invoice()
        self.assertEqual(action.get("report_name"), "kora_api.report_kora_invoice", action)

    def test_send_test_mails(self):
        """El botón de los ajustes manda todos los correos a la dirección de prueba y no guarda nada."""
        sent = []
        server = type(self.env["ir.mail_server"])

        def capture(_server, message, *args, **kwargs):
            sent.append(message)
            return message["Message-Id"]

        with patch.object(server, "_disable_send", lambda _self: False), \
                patch.object(server, "_connect__", lambda *a, **k: MagicMock()), \
                patch.object(server, "send_email", capture):
            opened = self.env["res.config.settings"].create({}).action_kora_send_test_mails()
            wizard = self.env[opened["res_model"]].create({"email": "revisa@demo.test"})
            action = wizard.action_send()
        self.assertEqual(action["params"]["type"], "success", action)
        self.assertEqual(len(sent), 9)
        self.assertEqual({m["To"] for m in sent}, {"revisa@demo.test"})
        subjects = " | ".join(str(m["Subject"]) for m in sent)
        for text in ("Tu código de verificación", "Restablece tu contraseña", "Pedido confirmado KOR-PRUEBA",
                     "Re: Cambio de talla"):
            self.assertIn(text, subjects)
        self.assertFalse(self.env["sale.order"].search([("name", "=", "KOR-PRUEBA")]))
        self.assertFalse(self.env["res.users"].search([("login", "=", "ana.prueba@kora.invalid")]))
