import base64

from odoo.tests.common import HttpCase, tagged

PUBLIC_PARAM = 'kw_api.kw_api_attachment_public'


@tagged('-at_install', 'post_install')
class TestAttachmentAuth(HttpCase):
    """Attachment routes require an API key unless public read access is
    enabled; uploads always require an API key."""
    def setUp(self):
        super().setUp()
        self.icp = self.env['ir.config_parameter'].sudo()
        self.icp.search([('key', '=', PUBLIC_PARAM)]).unlink()
        self.attachment = self.env['ir.attachment'].sudo().create({
            'name': 'secret.txt',
            'datas': base64.b64encode(b'secret content')})
        self.key = self.env['kw.api.key'].sudo().create({
            'name': 'attachment key', 'code': 'attachment_key',
            'is_ip_required': False})
        self.key_headers = {
            'Authorization': 'Bearer %s' % self.key._generate_api_key()}
        self.wrong_headers = {'Authorization': 'Bearer wrong'}

    def _get_file(self, headers=None):
        return self.url_open(
            '/kw_api/attachment/%s' % self.attachment.id, headers=headers)

    def _get_image(self, headers=None):
        return self.url_open(
            '/kw_api/image/%s' % self.attachment.id, headers=headers)

    def _post_file(self, headers=None):
        return self.url_open(
            '/kw_api/attachment', headers=headers,
            files={'file': ('new.txt', b'new content')})

    def test_get_without_key_rejected_by_default(self):
        self.assertEqual(self._get_file().status_code, 401)

    def test_image_without_key_rejected_by_default(self):
        self.assertEqual(self._get_image().status_code, 401)

    def test_image_with_wrong_key_rejected(self):
        resp = self._get_image(headers=self.wrong_headers)
        self.assertEqual(resp.status_code, 401)
        self.assertNotIn(b'secret content', resp.content)

    def test_image_with_key_returns_content(self):
        resp = self._get_image(headers=self.key_headers)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.content, b'secret content')

    def test_get_with_key_allowed(self):
        self.assertEqual(
            self._get_file(headers=self.key_headers).status_code, 200)

    def test_get_without_key_allowed_when_public(self):
        self.icp.set_param(PUBLIC_PARAM, 'True')
        self.assertEqual(self._get_file().status_code, 200)

    def test_post_without_key_rejected(self):
        self.assertEqual(self._post_file().status_code, 401)

    def test_post_without_key_rejected_when_public(self):
        self.icp.set_param(PUBLIC_PARAM, 'True')
        self.assertEqual(self._post_file().status_code, 401)

    def test_post_with_key_allowed(self):
        self.assertEqual(
            self._post_file(headers=self.key_headers).status_code, 200)

    def _limit_key(self):
        self.env.ref('kw_api.log_source_attachment').sudo().write({
            'is_log_enabled': True, 'rate_limit_per_minute': 0})
        self.key.rate_limit_per_minute = 2

    def test_key_rate_limit_enforced(self):
        self._limit_key()
        for send in (self._get_file, self._get_image, self._post_file):
            with self.subTest(route=send.__name__):
                self.env['kw.http.request.log'].sudo().search([
                    ('login', '=', self.key.name)]).unlink()
                statuses = [
                    send(headers=self.key_headers).status_code
                    for dummy in range(3)]
                self.assertEqual(statuses, [200, 200, 429])

    def test_key_rate_limit_not_applied_to_public_read(self):
        self._limit_key()
        self.icp.set_param(PUBLIC_PARAM, 'True')
        statuses = [
            self._get_file(headers=self.key_headers).status_code
            for dummy in range(4)]
        self.assertEqual(statuses, [200] * 4)
