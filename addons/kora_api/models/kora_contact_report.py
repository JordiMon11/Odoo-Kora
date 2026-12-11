from odoo import _, fields, models
from odoo.exceptions import UserError

REPORT_STATES = [("PENDING", "Pendiente"), ("READ", "Leído"), ("REPLIED", "Respondido"), ("CLOSED", "Cerrado")]


class KoraContactReport(models.Model):
    _name = "kora.contact.report"
    _description = "Mensaje de contacto Kora"
    _order = "create_date desc, id desc"
    _rec_name = "subject"

    name = fields.Char("Nombre")
    email = fields.Char("Email", required=True)
    subject = fields.Char("Asunto", default="Sin asunto")
    message = fields.Text("Mensaje", required=True)
    status = fields.Selection(REPORT_STATES, string="Estado", default="PENDING", required=True)
    admin_reply = fields.Text("Respuesta")
    replied_at = fields.Datetime("Respondido el")
    kora_legacy_id = fields.Integer("ID en Spring", copy=False, index=True, readonly=True)

    def kora_reply(self, reply):
        self.ensure_one()
        if not reply or not reply.strip():
            raise UserError(_("La respuesta no puede estar vacía"))
        self.write({"admin_reply": reply, "replied_at": fields.Datetime.now(), "status": "REPLIED"})
        self.env.ref("kora_api.mail_template_contact_reply").sudo().send_mail(self.id, force_send=True)
