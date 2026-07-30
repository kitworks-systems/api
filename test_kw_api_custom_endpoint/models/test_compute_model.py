from odoo import models, fields, api


class KwApiTestComputeModel(models.Model):
    _name = 'kw.api.test.compute'
    _description = 'KW API Test Compute Model'

    name = fields.Char(required=True)
    base_value = fields.Integer(default=0)
    currency_id = fields.Many2one(
        'res.currency',
        default=lambda self: self.env.company.currency_id.id,
    )
    partner_id = fields.Many2one('res.partner')

    computed_int = fields.Integer(
        compute='_compute_non_stored', store=False)
    computed_float = fields.Float(
        compute='_compute_non_stored', store=False)
    computed_char = fields.Char(
        compute='_compute_non_stored', store=False)
    computed_monetary = fields.Monetary(
        compute='_compute_non_stored', store=False,
        currency_field='currency_id')

    stored_int = fields.Integer(
        compute='_compute_stored', store=True)

    computed_from_partner = fields.Char(
        compute='_compute_from_partner', store=False)

    @api.depends('base_value')
    def _compute_non_stored(self):
        for rec in self:
            rec.computed_int = (rec.base_value or 0) * 10 + 7
            rec.computed_float = (rec.base_value or 0) * 1.5 + 0.25
            rec.computed_char = f'computed-{rec.base_value or 0}'
            rec.computed_monetary = (rec.base_value or 0) * 12.5 + 3.75

    @api.depends('base_value')
    def _compute_stored(self):
        for rec in self:
            rec.stored_int = (rec.base_value or 0) * 100 + 1

    @api.depends('partner_id', 'partner_id.name')
    def _compute_from_partner(self):
        for rec in self:
            rec.computed_from_partner = (
                rec.partner_id.name or 'no-partner'
            )

    def api_read_system_params(self, **kw):
        return self.env['ir.config_parameter'].search([], limit=1)
