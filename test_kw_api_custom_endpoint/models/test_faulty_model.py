from odoo import api, fields, models


class KwApiTestFaulty(models.Model):
    _name = 'kw.api.test.faulty'
    _description = 'KW API Test Faulty Model (error sanitization tests)'

    name = fields.Char(required=True)
    boom = fields.Boolean(default=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('boom'):
                raise RuntimeError(
                    'internal debug detail: table kw_api_test_faulty '
                    'column secret_column=42')
        return super().create(vals_list)
