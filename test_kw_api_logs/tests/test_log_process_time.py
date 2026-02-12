"""
Tests for log_process_time:

- Unit: verify kw.api.log.mark_processed in isolation from HTTP.
- Integration: verify logging for invalid JSON via /kw_api/auth/token.
"""

import time

from odoo import api
from odoo.tests.common import TransactionCase, HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestKwApiLogProcessTimeUnit(TransactionCase):

    def test_mark_processed_sets_positive_delay(self):
        """mark_processed should set a positive log_process_time."""

        # Create log
        with self.registry.cursor() as cr1:
            env1 = api.Environment(cr1, self.env.uid, self.env.context)

            # Enable API logging
            env1['ir.config_parameter'].sudo().set_param(
                'kw_api.kw_api_is_log_enabled', '1'
            )

            log1 = env1['kw.api.log'].create({
                'method': 'POST',
                'ip': '127.0.0.1',
                'name': '/kw_api/test/log_time',
                'headers': '{}',
                'json': '{}',
            })
            log_id = log1.id
            cr1.commit()

        # Simulate request processing time
        time.sleep(2.0)

        # Mark log as processed in a new transaction
        with self.registry.cursor() as cr2:
            env2 = api.Environment(cr2, self.env.uid, self.env.context)
            log2 = env2['kw.api.log'].browse(log_id)
            log2.mark_processed()
            cr2.commit()

        # Reload log and check log_process_time
        self.env.invalidate_all()
        log = self.env['kw.api.log'].browse(log_id)

        self.assertIsInstance(
            log.log_process_time,
            int,
            'log_process_time must be an integer',
        )
        self.assertGreaterEqual(
            log.log_process_time,
            1,
            f'expected log_process_time >= 1, got {log.log_process_time}',
        )
        self.assertLessEqual(
            log.log_process_time,
            2,
            f'expected log_process_time <= 2, got {log.log_process_time}',
        )


@tagged('-at_install', 'post_install')
class TestKwApiLogProcessTimeHTTP(HttpCase):

    def setUp(self):
        super().setUp()
        # Enable kw_api logging
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.kw_api_is_log_enabled', '1'
        )

    # ---------- helpers ----------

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
