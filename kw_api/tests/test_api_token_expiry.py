from datetime import timedelta

from odoo import fields
from odoo.tests.common import TransactionCase

from odoo.addons.kw_api.models.api_token import (
    DEFAULT_REFRESH_TOKEN_EXPIRE_HOURS,
    DEFAULT_TOKEN_EXPIRE_HOURS,
)

PARAM_TOKEN_EXPIRE_HOURS = \
    'kw_api.kw_api_token_expire_hours'  # nosec B105
PARAM_REFRESH_TOKEN_EXPIRE_HOURS = \
    'kw_api.kw_api_refresh_token_expire_hours'  # nosec B105


class TestApiTokenExpiry(TransactionCase):

    def setUp(self):
        super().setUp()
        self.icp = self.env['ir.config_parameter'].sudo()
        self.token_model = self.env['kw.api.token'].sudo()
        # make sure no leftover parameter from another test/install data
        # leaks into these cases: default_get() must be exercised against
        # a config where the parameter is genuinely unset.
        self.icp.search([
            ('key', 'in', [
                PARAM_TOKEN_EXPIRE_HOURS,
                PARAM_REFRESH_TOKEN_EXPIRE_HOURS])]).unlink()
        self.user = self.env['res.users'].create({
            'name': 'Token Expiry User',
            'login': 'token_expiry_user',
        })

    def test_default_get_without_config_param_expires_in_future(self):
        """Regression: default_get() used to read the config param with
        no fallback default, so int(False) == 0 and expire_date was set
        to "now", i.e. the token was born already expired."""
        now = fields.Datetime.now()
        res = self.token_model.default_get(
            ['name', 'expire_date', 'refresh_token',
             'refresh_token_expire_date'])
        self.assertGreater(
            res['expire_date'], now,
            'expire_date must lie in the future when no config '
            'parameter is set')
        expected_expire = now + timedelta(hours=DEFAULT_TOKEN_EXPIRE_HOURS)
        expected_refresh_expire = now + timedelta(
            hours=DEFAULT_REFRESH_TOKEN_EXPIRE_HOURS)
        self.assertAlmostEqual(
            res['expire_date'], expected_expire,
            delta=timedelta(seconds=10))
        self.assertAlmostEqual(
            res['refresh_token_expire_date'], expected_refresh_expire,
            delta=timedelta(seconds=10))

    def test_default_get_with_explicit_config_param_is_honored(self):
        self.icp.set_param(PARAM_TOKEN_EXPIRE_HOURS, '5')
        self.icp.set_param(PARAM_REFRESH_TOKEN_EXPIRE_HOURS, '10')
        now = fields.Datetime.now()
        res = self.token_model.default_get(
            ['name', 'expire_date', 'refresh_token',
             'refresh_token_expire_date'])
        self.assertAlmostEqual(
            res['expire_date'], now + timedelta(hours=5),
            delta=timedelta(seconds=10))
        self.assertAlmostEqual(
            res['refresh_token_expire_date'], now + timedelta(hours=10),
            delta=timedelta(seconds=10))

    def test_update_token_and_default_get_share_the_same_defaults(self):
        """update_token() and default_get() must derive expire_date from
        the same fallback constants, otherwise a fix to one call site can
        silently drift from the other again."""
        token = self.token_model.create({
            'user_id': self.user.id,
            'name': 'seed',
            'refresh_token': 'seed_refresh',  # nosec B105
            'expire_date': fields.Datetime.now(),
            'refresh_token_expire_date': fields.Datetime.now(),
        })
        now = fields.Datetime.now()
        token.update_token(both=True)
        default_res = self.token_model.default_get(
            ['name', 'expire_date', 'refresh_token',
             'refresh_token_expire_date'])
        self.assertAlmostEqual(
            token.expire_date, default_res['expire_date'],
            delta=timedelta(seconds=10))
        self.assertAlmostEqual(
            token.refresh_token_expire_date,
            default_res['refresh_token_expire_date'],
            delta=timedelta(seconds=10))
        self.assertGreater(token.expire_date, now)
        self.assertGreater(token.refresh_token_expire_date, now)
