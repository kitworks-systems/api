from odoo import models, fields


class ApiKey(models.Model):
    _inherit = 'kw.api.key'

    custom_endpoint_ids = fields.Many2many(
        comodel_name='kw.api.custom.endpoint',
        string='Allowed endpoints',
        help='If set, the key is accepted only on the listed custom '
             'endpoints. Empty means the key is accepted everywhere.')
