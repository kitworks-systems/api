from odoo import models, fields


class KwApiTestPaginate(models.Model):
    _name = 'kw.api.test.paginate'
    _description = 'KW API Test Paginate Model (non-unique _order)'
    _order = 'rank'

    name = fields.Char(required=True)
    rank = fields.Integer(default=0)


class KwApiTestHookSearch(models.Model):
    _name = 'kw.api.test.hooksearch'
    _description = 'KW API Test Hook Search Model (legacy kw_api_search hook)'

    name = fields.Char(required=True)

    def kw_api_search(self, limit=None, offset=None, order=None, **kw):
        domain = kw.get('domain') or []
        return self.search(domain)


class KwApiTestHookCount(models.Model):
    _name = 'kw.api.test.hookcount'
    _description = 'KW API Test Hook Count Model (dedicated count hook)'

    name = fields.Char(required=True)

    def kw_api_search(self, limit=None, offset=None, order=None, **kw):
        domain = kw.get('domain') or []
        return self.search(domain)

    def kw_api_search_count(self, **kw):
        return 999
