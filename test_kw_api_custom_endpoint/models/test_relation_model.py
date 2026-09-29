from odoo import models, fields


class KwApiTestCategory(models.Model):
    _name = 'kw.api.test.category'
    _description = 'KW API Test Category'

    name = fields.Char(required=True)
    code = fields.Char()


class KwApiTestTag(models.Model):
    _name = 'kw.api.test.tag'
    _description = 'KW API Test Tag'

    name = fields.Char(required=True)
    code = fields.Char()


class KwApiTestLine(models.Model):
    _name = 'kw.api.test.line'
    _description = 'KW API Test Line'

    name = fields.Char(required=True)
    code = fields.Char()
    parent_id = fields.Many2one(
        'kw.api.test.parent', required=True, ondelete='cascade')


class KwApiTestParent(models.Model):
    _name = 'kw.api.test.parent'
    _description = 'KW API Test Parent'

    name = fields.Char(required=True)
    ref = fields.Char()
    state = fields.Selection(
        [('draft', 'Draft'), ('done', 'Done')], default='draft')
    category_id = fields.Many2one('kw.api.test.category')
    tag_ids = fields.Many2many('kw.api.test.tag')
    line_ids = fields.One2many('kw.api.test.line', 'parent_id')
