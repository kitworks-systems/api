import logging

from odoo import models, fields

_logger = logging.getLogger(__name__)


class ApiKey(models.Model):
    _name = 'kw.api.custom.endpoint'
    _description = 'API custom endpoint'

    name = fields.Char(
        required=True, )
    active = fields.Boolean(
        default=True, )
    api_name = fields.Char(
        required=True, )

    def response(self):
        return []