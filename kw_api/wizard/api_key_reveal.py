from odoo import fields, models


class ApiKeyReveal(models.AbstractModel):
    _name = 'kw.api.key.reveal'
    _description = 'Reveal API key'

    id = fields.Id()
    key_plain = fields.Char(string='API key', readonly=True)
