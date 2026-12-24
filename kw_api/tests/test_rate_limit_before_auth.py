from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestRateLimitBeforeAuth(HttpCase):
    """The per-ip rate limit also applies to requests without valid
    credentials: they are counted and refused with 429 once over it."""
    def setUp(self):
        super().setUp()
        self.env.ref('kw_api.log_source_api').sudo().write({
            'is_log_enabled': True, 'rate_limit_per_minute': 2})

    def _statuses(self, count=4):
        return [
            self.opener.delete(
                self.base_url() + '/kw_api/auth/token',
                headers={'Authorization': 'Bearer wrong'},
                timeout=12).status_code
            for dummy in range(count)]

    def test_anonymous_requests_rate_limited(self):
        statuses = self._statuses()
        self.assertEqual(statuses[0], 401)
        self.assertEqual(statuses[-1], 429)

    def test_no_limit_when_disabled(self):
        self.env.ref('kw_api.log_source_api').sudo().write({
            'rate_limit_per_minute': 0})
        self.assertEqual(set(self._statuses()), {401})
