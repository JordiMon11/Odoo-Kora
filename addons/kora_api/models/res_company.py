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
