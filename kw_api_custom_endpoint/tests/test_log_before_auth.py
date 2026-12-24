import json

from odoo.tests.common import HttpCase, tagged

from odoo.addons.kw_api.core.context import BODY_NOT_STORED


@tagged('-at_install', 'post_install')
class TestLogBeforeAuth(HttpCase):
    """Custom endpoints: the per-ip rate limit runs before the credential
    checks (also for unknown endpoints), and the request body is logged
    only once the request passed authentication."""
    def setUp(self):
        super().setUp()
        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        name_field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'res.partner'), ('name', '=', 'name')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Log before auth', 'api_name': 'test_log_before_auth',
            'model_id': model.id, 'is_api_key_required': False,
            'is_create_enabled': True, 'is_log_enabled': True,
            'field_ids': [(0, 0, {'model_field_id': name_field.id})],
        })
        self.source = self.endpoint.kw_http_request_log_source_id
        token = self.env['kw.api.token'].sudo().create(
            {'user_id': self.env.ref('base.user_admin').id})
        self.token = token.update_token(both=True)['name']
        self.url = '/kw_api/custom/test_log_before_auth'

    def _post(self, token='wrong', name='Logged partner'):  # nosec B107
        return self.url_open(
            self.url, data=json.dumps({'name': name}),
            headers={'Content-Type': 'application/json',
                     'Authorization': 'Bearer %s' % token})

    def _last_log(self):
        return self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=', self.source.id)],
            order='id DESC', limit=1)

    def test_anonymous_requests_rate_limited(self):
        self.source.sudo().rate_limit_per_minute = 2
        statuses = [self._post().status_code for dummy in range(4)]
        self.assertEqual(statuses[0], 401)
        self.assertEqual(statuses[-1], 429)

    def test_unknown_endpoint_rate_limited(self):
        self.env.ref('kw_api.log_source_api').sudo().write({
            'is_log_enabled': True, 'rate_limit_per_minute': 2})
        statuses = [
            self.url_open('/kw_api/custom/test_no_such_endpoint').status_code
            for dummy in range(4)]
        self.assertEqual(statuses[0], 404)
        self.assertEqual(statuses[-1], 429)

    def test_unknown_endpoint_with_nul_rate_limited(self):
        source = self.env.ref('kw_api.log_source_api').sudo()
        source.write({'is_log_enabled': True, 'rate_limit_per_minute': 2})
        logs = self.env['kw.http.request.log'].sudo()
        domain = [('log_source_id', '=', source.id)]
        for name in ('%00', 'a%00b', 'a%00b/1'):
            with self.subTest(name=name):
                logs.search(domain).unlink()
                statuses = [
                    self.url_open('/kw_api/custom/' + name).status_code
                    for dummy in range(4)]
                self.assertEqual(statuses[0], 404)
                self.assertEqual(statuses[-1], 429)
                self.assertEqual(
                    logs.search(domain, order='id').mapped('code'),
                    [str(status) for status in statuses])

    def test_body_not_stored_when_auth_fails(self):
        resp = self._post()
        self.assertEqual(resp.status_code, 401, resp.text)
        log = self._last_log()
        self.assertEqual(log.code, '401')
        self.assertEqual(log.request_body, BODY_NOT_STORED)

    def test_body_stored_after_auth(self):
        resp = self._post(token=self.token, name='Authenticated partner')
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertIn('Authenticated partner', self._last_log().request_body)
