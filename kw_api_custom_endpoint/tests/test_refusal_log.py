import json

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestRefusalLog(HttpCase):
    """One request to the custom-endpoint controller writes one API log
    row, and a refused request fills that row with the code and response
    it answered, instead of leaving it blank and writing a second row.

    Fixture: API logging switched on, one partner, and one endpoint per
    permission shape - all on res.partner keyed by id, nothing requiring
    a key or a token unless the test is about that.
    """

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.kw_api_is_log_enabled', 'True')
        self.partner = self.env['res.partner'].create({
            'name': 'Refusal log target'})
        self.partner_model = self.env['ir.model'].search(
            [('model', '=', 'res.partner')], limit=1)

    # ---------- fixture ----------

    def _endpoint(self, api_name, **vals):
        return self.env['kw.api.custom.endpoint'].create(dict({
            'name': api_name,
            'api_name': api_name,
            'model_id': self.partner_model.id,
            'model_id_field': 'id',
            'is_api_key_required': False,
        }, **vals))

    # ---------- requests ----------

    def _url(self, endpoint, target_id=None):
        url = f'{self.base_url()}/kw_api/custom/{endpoint.api_name}'
        if target_id is None:
            return url
        return f'{url}/{target_id}'

    def _get(self, endpoint, target_id=None):
        return self.url_open(self._url(endpoint, target_id))

    def _post(self, endpoint, target_id=None):
        return self.url_open(
            self._url(endpoint, target_id),
            data=json.dumps({'name': 'refused'}).encode('utf-8'),
            headers={'Content-Type': 'application/json'})

    def _delete(self, endpoint, target_id=None):
        return self.opener.delete(self._url(endpoint, target_id), timeout=12)

    # ---------- assertions ----------

    def _last_log_id(self):
        row = self.env['kw.api.log'].sudo().search(
            [], order='id desc', limit=1)
        return row.id or 0

    def _assert_forbidden(self, response, message):
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['error']['message'], message)

    def _assert_one_log(self, endpoint, since_id, code):
        """One row for the request, carrying the answer it was given.

        kw.api.log.code is a Char, so the integer the controller passes
        is stored as its text. A blank response is a row that was
        created and then never answered through.
        """
        rows = self.env['kw.api.log'].sudo().search([('id', '>', since_id)])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.code, code)
        self.assertTrue(rows.response)
        self.assertIn(endpoint.api_name, rows.name)

    # ---------- refusals ----------

    def test_api_key_required_and_absent(self):
        endpoint = self._endpoint('refusal_key', is_api_key_required=True)
        since_id = self._last_log_id()
        self._assert_forbidden(
            self._get(endpoint, self.partner.id), '403: Wrong API key')
        self._assert_one_log(endpoint, since_id, '403')

    def test_token_required_and_absent(self):
        endpoint = self._endpoint('refusal_token', is_token_required=True)
        since_id = self._last_log_id()
        self._assert_forbidden(
            self._get(endpoint, self.partner.id), '403: Missed true token')
        self._assert_one_log(endpoint, since_id, '403')

    def test_update_disabled_post_with_id(self):
        endpoint = self._endpoint('refusal_update', is_update_enabled=False)
        since_id = self._last_log_id()
        self._assert_forbidden(
            self._post(endpoint, self.partner.id), '403: Update forbidden')
        self._assert_one_log(endpoint, since_id, '403')

    def test_create_disabled_post_without_id(self):
        endpoint = self._endpoint('refusal_create', is_create_enabled=False)
        since_id = self._last_log_id()
        self._assert_forbidden(
            self._post(endpoint), '403: Create forbidden')
        self._assert_one_log(endpoint, since_id, '403')

    def test_delete_disabled_with_id(self):
        endpoint = self._endpoint('refusal_delete', is_delete_enabled=False)
        since_id = self._last_log_id()
        self._assert_forbidden(
            self._delete(endpoint, self.partner.id), '403: Delete forbidden')
        self._assert_one_log(endpoint, since_id, '403')
        self.assertTrue(self.partner.exists())

    def test_delete_disabled_without_id(self):
        endpoint = self._endpoint(
            'refusal_delete_all', is_delete_enabled=False)
        since_id = self._last_log_id()
        self._assert_forbidden(
            self._delete(endpoint), '403: Delete forbidden')
        self._assert_one_log(endpoint, since_id, '403')
        self.assertTrue(self.partner.exists())

    def test_get_disabled_with_id(self):
        endpoint = self._endpoint('refusal_get', is_get_enabled=False)
        since_id = self._last_log_id()
        self._assert_forbidden(
            self._get(endpoint, self.partner.id), '403: Get forbidden')
        self._assert_one_log(endpoint, since_id, '403')

    def test_list_disabled_without_id(self):
        endpoint = self._endpoint('refusal_list', is_list_enabled=False)
        since_id = self._last_log_id()
        self._assert_forbidden(
            self._get(endpoint), '403: List forbidden')
        self._assert_one_log(endpoint, since_id, '403')

    # ---------- control ----------

    def test_allowed_get_with_id(self):
        """The path that always answered through the request's instance.

        It must still write exactly one row, which is what makes the
        count above evidence about the refusals rather than about the
        counting.
        """
        endpoint = self._endpoint('refusal_control')
        since_id = self._last_log_id()
        response = self._get(endpoint, self.partner.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['content']['id'], self.partner.id)
        self._assert_one_log(endpoint, since_id, '200')
