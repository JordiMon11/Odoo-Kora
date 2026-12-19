import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class ResCompany(models.Model):
    _inherit = "res.company"

    @api.model
    def _kora_setup_currency(self):
        """Usa EUR en las tarifas y, si no hay movimientos contables, en la compañía principal."""
        eur = self.env.ref("base.EUR")
        company = self.env.ref("base.main_company")
        eur.active = True
        self.env["product.pricelist"].sudo().with_context(active_test=False).search([
            ("company_id", "in", [company.id, False]), ("currency_id", "!=", eur.id),
        ]).currency_id = eur
        if company.currency_id == eur:
            return
        if "account.move.line" in self.env and self.env["account.move.line"].sudo().search_count(
            [("company_id", "=", company.id)], limit=1
        ):
            _logger.warning("La compañía ya tiene movimientos contables: no se cambia la moneda a EUR")
            return
        company.currency_id = eur

    @api.model
    def _kora_setup_invoicing(self):
        """Prepara la facturación: nombre y país de la compañía, y facturas numeradas FAC/2026/00001.

        Los datos fiscales (NIF, domicilio...) se ponen en Odoo: Kora > Configuración > Ajustes > Facturación.
        """
        company = self.env.ref("base.main_company")
        if company.name in ("My Company", "YourCompany"):
            company.name = "KORA Fashion Store"
        if not company.country_id:
            company.country_id = self.env.ref("base.es")
        # Sin diseño de documento elegido, Odoo abre un asistente antes de imprimir la factura
        if not company.external_report_layout_id:
            company.external_report_layout_id = self.env.ref("web.external_layout_standard")
        if not company.vat:
            _logger.warning("Kora: la compañía no tiene NIF. Ponlo en Kora > Configuración > Ajustes > Facturación: "
                            "es obligatorio en las facturas")
        journal = self.env["account.journal"].sudo().search(
            [("type", "=", "sale"), ("company_id", "=", company.id)], limit=1)
        if not journal or journal.code == "FAC":
            return
        if self.env["account.move"].sudo().search_count(
            [("journal_id", "=", journal.id), ("state", "=", "posted")], limit=1
        ):
            _logger.info("El diario de ventas ya tiene facturas publicadas: se mantiene el prefijo %s", journal.code)
            return
        journal.code = "FAC"
