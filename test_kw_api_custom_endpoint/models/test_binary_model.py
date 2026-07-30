from odoo import fields, models


class KwApiTestBinary(models.Model):
    _name = 'kw.api.test.binary'
    _description = 'KW API Test Binary Model (inbound binary field handling)'

    name = fields.Char()
    file_data = fields.Binary(attachment=False)
    category_id = fields.Many2one('kw.api.test.category')
