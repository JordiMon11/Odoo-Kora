"""Panel de administración, mensajes de contacto e importación masiva de imágenes."""

import hmac

from odoo import http
from odoo.http import request

from .serializers import order_data, report_data, user_data
from .utils import KoraApiError, get_config, get_json_body, json_response, kora_route, to_int

REPORT_STATES = ("PENDING", "READ", "REPLIED", "CLOSED")


def _get_report(report_id):
    report = request.env["kora.contact.report"].sudo().browse(report_id).exists()
    if not report:
        raise KoraApiError(404, "Reporte no encontrado")
    return report


class KoraAdminController(http.Controller):

    @kora_route("/api/admin/verify", ["POST"], auth="admin")
    def verify(self, user):
        password = get_json_body().get("password")
        if not password:
            raise KoraApiError(400, "Contraseña requerida")
        if not user.kora_check_password(password):
            raise KoraApiError(401, "Verificación fallida")
        return json_response({"status": "ok"})

    @kora_route("/api/admin/promote", ["POST"])
    def promote(self):
        body = get_json_body()
        expected = get_config("admin_setup_secret")
        if not expected or not hmac.compare_digest(expected, body.get("secret") or ""):
            raise KoraApiError(403, "Secreto inválido")
        if not body.get("email"):
            raise KoraApiError(400, "Email requerido")
        user = request.env["res.users"].kora_find_by_email(body["email"])
        if not user:
            raise KoraApiError(404, "Usuario no encontrado")
        user.kora_role = "admin"
        return json_response({"status": "ok", "message": f"{user.name} ahora es ADMIN"})

    @kora_route("/api/admin/users", ["GET"], auth="admin")
    def list_users(self):
        users = request.env["res.users"].sudo().search(
            ["|", ("kora_customer", "=", True), ("kora_role", "=", "admin")], order="id"
        )
        return json_response([user_data(u) for u in users])

    @kora_route("/api/admin/orders", ["GET"], auth="admin")
    def list_orders(self):
        orders = request.env["sale.order"].sudo().search(
            [("kora_user_id", "!=", False), ("state", "!=", "cancel")], order="date_order desc"
        )
        return json_response([order_data(o, with_items=False) for o in orders])

    @kora_route("/api/admin/orders/<int:order_id>/status", ["PATCH"], auth="admin")
    def update_order_status(self, order_id):
        status = get_json_body().get("status")
        if not status:
            raise KoraApiError(400, "Status requerido")
        order = request.env["sale.order"].sudo().browse(order_id).exists()
        if not order or not order.kora_user_id:
            raise KoraApiError(404, "Pedido no encontrado")
        order.kora_set_status(status)
        return json_response(order_data(order, with_items=False))

    @kora_route("/api/admin/bulk-images", ["POST"], auth="admin")
    def bulk_images(self):
        entries = get_json_body(default=[])
        if not isinstance(entries, list):
            raise KoraApiError(400, "Se esperaba una lista")
        inserted, skipped, errors = 0, 0, []
        Template = request.env["product.template"].sudo()
        for entry in entries:
            product_id = to_int(entry.get("productId"))
            if not product_id:
                errors.append(f"Entrada sin productId: {entry}")
                continue
            urls = entry.get("urls") or []
            if not urls:
                skipped += 1
                continue
            product = Template.browse(product_id).exists()
            if not product:
                errors.append(f"Producto no encontrado: {product_id}")
                skipped += 1
                continue
            if entry.get("replace"):
                product.kora_set_images(urls)
                inserted += len(urls)
            else:
                current = product.kora_image_urls()
                new_urls = [url for url in urls if url not in current]
                product.kora_add_images(new_urls)
                inserted += len(new_urls)
        return json_response({"inserted": inserted, "skipped": skipped, "errors": errors, "ok": not errors})

    @kora_route("/api/admin/bulk-images/preview", ["POST"], auth="admin")
    def bulk_images_preview(self):
        entries = get_json_body(default=[])
        if not isinstance(entries, list):
            raise KoraApiError(400, "Se esperaba una lista")
        total, not_found, detail = 0, 0, []
        Template = request.env["product.template"].sudo()
        for entry in entries:
            product_id = to_int(entry.get("productId"))
            if not product_id:
                continue
            count = len(entry.get("urls") or [])
            product = Template.browse(product_id).exists()
            row = {"productId": product_id, "urlCount": count}
            if product:
                row.update(productName=product.name, currentImages=len(product.kora_image_ids), found=True)
                total += count
            else:
                row.update(productName="— NO ENCONTRADO —", found=False)
                not_found += 1
            detail.append(row)
        return json_response({"totalUrls": total, "productsNotFound": not_found, "detail": detail})


class KoraContactController(http.Controller):

    @kora_route("/api/contact", ["POST"])
    def submit(self):
        body = get_json_body()
        if not (body.get("email") or "").strip() or not (body.get("message") or "").strip():
            raise KoraApiError(400, "Email y mensaje son obligatorios")
        request.env["kora.contact.report"].sudo().create({
            "name": body.get("name"),
            "email": body["email"].strip(),
            "subject": body.get("subject") or "Sin asunto",
            "message": body["message"],
        })
        return json_response({"message": "Mensaje enviado correctamente"})

    @kora_route("/api/admin/reports", ["GET"], auth="admin")
    def list_reports(self):
        return json_response([report_data(r) for r in request.env["kora.contact.report"].sudo().search([])])

    @kora_route("/api/admin/reports/<int:report_id>/status", ["PATCH"], auth="admin")
    def update_status(self, report_id):
        report = _get_report(report_id)
        status = get_json_body().get("status")
        if status not in REPORT_STATES:
            raise KoraApiError(400, "Estado no válido")
        report.status = status
        return json_response(report_data(report))

    @kora_route("/api/admin/reports/<int:report_id>/reply", ["POST"], auth="admin")
    def reply(self, report_id):
        report = _get_report(report_id)
        report.kora_reply(get_json_body().get("reply"))
        return json_response(report_data(report))

    @kora_route("/api/admin/reports/<int:report_id>", ["DELETE"], auth="admin")
    def delete(self, report_id):
        _get_report(report_id).unlink()
        return json_response(status=204)
