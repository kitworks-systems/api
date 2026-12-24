from odoo.tests import tagged
from odoo.tests.common import HttpCase

LIB_PATH = '/kw_api_swagger/static/lib/swagger-ui/'


@tagged('post_install', '-at_install')
class TestSwaggerTemplate(HttpCase):
    """The Swagger page is its own template built on web.report_layout,
    not an extension of it, and Swagger UI is served from the module, not
    from a CDN. What the reports and the template render is checked in
    test_report_layout.py.
    """
    def test_swagger_template_is_primary(self):
        view = self.env.ref('kw_api_swagger.swagger_ui_template')
        self.assertEqual(view.mode, 'primary')

    def test_swagger_page_uses_bundled_assets(self):
        self.authenticate('admin', 'admin')
        resp = self.url_open('/kw_api/swagger/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(LIB_PATH + 'swagger-ui-bundle.js', resp.text)
        self.assertNotIn('cdn.jsdelivr.net', resp.text)

    def test_bundled_assets_served(self):
        for name in ('swagger-ui-bundle.js',
                     'swagger-ui-standalone-preset.js', 'swagger-ui.css'):
            resp = self.url_open(LIB_PATH + name)
            self.assertEqual(resp.status_code, 200, name)
