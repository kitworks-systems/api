"""
Note: log_process_time is stored as integer seconds (process_time -
create_date). Because values are rounded to seconds and create_date
comes from the START of the DB transaction (PostgreSQL) while
process_time is set at the end of the request (a different 'clock'),
an approx. ±1s error is possible. In tests, assert a range (with
tolerance) instead of exact equality.
"""

import json
import time
from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestKwApiLogProcessTime(HttpCase):

    def setUp(self):
        super().setUp()
        # Enable kw_api logging
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.kw_api_is_log_enabled', '1'
        )

    # ---------- helpers ----------
    def _post_json(self, url, payload):
        return self.url_open(
            url,
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
        )

    def _post_broken_json(self, url, broken):
        return self.url_open(
            url,
            data=broken.encode('utf-8'),
            headers={'Content-Type': 'application/json'},
        )

    def _last_log_id(self):
        """Return last kw.api.log id or 0 if none."""
        rec = self.env['kw.api.log'].sudo().search(
            [], order='id desc', limit=1
        )
        return rec.id or 0

    def _wait_new_log(self, min_id, timeout=8.0, interval=0.1):
        """Poll for a new kw.api.log with id > min_id."""
        Log = self.env['kw.api.log'].sudo()
        end = time.time() + timeout
        while time.time() < end:
            rec = Log.search([('id', '>', min_id)], order='id desc', limit=1)
            if rec:
                return rec
            time.sleep(interval)
        return Log.search([('id', '>', min_id)], order='id desc', limit=1)

    # ---------- tests ----------

    def test_success_delay_sets_expected_range(self):
        """Successful call should log 1..2 seconds (inclusive)."""
        prev_max_log_id = self._last_log_id()

        response = self._post_json(
            '/kw_api/test/log_time', {}
        )
        self.assertEqual(response.status_code, 200)

        log_record = self._wait_new_log(prev_max_log_id)
        self.assertTrue(log_record, 'kw.api.log was not created')

        raw_value = (
            log_record
            .read(['log_process_time'])[0]
            .get('log_process_time')
        )
        self.assertIsInstance(raw_value, int, 'log_process_time must be int')

        logged_seconds = raw_value
        self.assertGreaterEqual(
            logged_seconds, 1, f'expected ≥1s, got {logged_seconds}'
        )
        self.assertLessEqual(
            logged_seconds, 2, f'expected ≤2s, got {logged_seconds}'
        )

    def test_broken_json_results_in_zero(self):
        """Broken JSON should produce log with zero process time."""
        prev_max_log_id = self._last_log_id()

        response = self._post_broken_json(
            '/kw_api/auth/token', '{"login":"x","password":"y'
        )
        self.assertEqual(response.status_code, 400)

        log_record = self._wait_new_log(prev_max_log_id)
        self.assertTrue(log_record, 'kw.api.log was not created')

        raw_value = (
            log_record
            .read(['log_process_time'])[0]
            .get('log_process_time')
        )
        self.assertIsInstance(raw_value, int, 'log_process_time must be int')
        self.assertEqual(raw_value, 0, 'log_process_time must be 0')
