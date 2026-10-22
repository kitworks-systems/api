from odoo import fields, models
from odoo.tools import SQL


class ApiKeyReveal(models.Model):
    _name = 'kw.api.key.reveal'
    _description = 'Reveal API key'
    # no table: the plaintext key must never be persisted
    _auto = False
    _table_sql = SQL('(0)')

    # the field 'id' is necessary for the onchange that returns the key
    id = fields.Id()
    key_plain = fields.Char(string='API key', readonly=True)
