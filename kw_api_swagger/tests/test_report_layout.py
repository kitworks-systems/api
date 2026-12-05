from odoo.tests import tagged
from odoo.tests.common import TransactionCase

SWAGGER_MARKERS = (
    'swagger-ui', 'cdn.jsdelivr.net', 'Swagger API Documentation')


@tagged('post_install', '-at_install')
class TestReportLayoutIsolation(TransactionCase):

    def _render_layout(self):
        html = self.env['ir.qweb']._render(
            'web.report_layout', {'title': 'Core Report'})
        return str(html)

    def test_core_report_layout_has_no_swagger_markup(self):
        html = self._render_layout()
        self.assertIn('Core Report', html)
        for marker in SWAGGER_MARKERS:
            self.assertNotIn(marker, html)

    def test_core_html_report_has_no_swagger_markup(self):
        modules = self.env['ir.module.module'].search(
            [('state', '=', 'installed')], limit=1)
        html, _report_type = self.env['ir.actions.report']._render_qweb_html(
            'base.report_irmodulereference', modules.ids)
        html = html.decode()
        self.assertIn('<main', html)
        for marker in SWAGGER_MARKERS:
            self.assertNotIn(marker, html)

    def test_swagger_template_renders_swagger_ui(self):
        html = str(self.env['ir.qweb']._render(
            'kw_api_swagger.swagger_ui_template', {}))
        self.assertIn('id="swagger-ui"', html)
        self.assertIn('Swagger API Documentation', html)
