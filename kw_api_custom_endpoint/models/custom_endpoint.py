# pylint: disable=too-many-lines

import base64
import json
import logging
import math
import re

from psycopg2.errors import ForeignKeyViolation
from html2text import html2text

from odoo import models, fields, api, _, SUPERUSER_ID
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.osv.expression import AND
from odoo.service.model import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY
from odoo.tools import format_datetime

from odoo.tools.safe_eval import safe_eval
from odoo.tools.safe_eval import time as safe_eval_time
from odoo.tools.safe_eval import datetime as safe_eval_datetime
from odoo.tools.safe_eval import dateutil as safe_eval_dateutil
from odoo.tools.safe_eval import pytz as safe_eval_pytz
from odoo.tools.safe_eval import json as safe_eval_json

from odoo.addons.base.models.res_partner import _tz_get
from odoo.addons.kw_api.core.exceptions import KwApiError
from odoo.addons.kw_api.core.schema import validate_schema

_logger = logging.getLogger(__name__)

# (database name, endpoint id) pairs already warned about superuser
# execution: one process can serve several databases
_SUPERUSER_WARNED_ENDPOINT_IDS = set()

OPERATOR_MAP = {
    'eq': '=',
    'not_eq': '!=',
    'gt': '>',
    'gte': '>=',
    'lt': '<',
    'lte': '<=',
    'like': 'like',
    'ilike': 'ilike',
    'not_like': 'not like',
    'not_ilike': 'not ilike',
}

SPECIAL_OPERATOR_MAP = {
    'empty': ('in', ['', False]),
    'not_empty': ('not in', ['', False]),
}

TEXT_TTYPES = ('char', 'selection', 'text', 'html')
RELATION_TTYPES = ('many2one', 'many2many', 'one2many')
INT_TTYPES = ('integer', 'many2one_reference', 'monetary')

INBOUND_CONTROL_KEYS = ('id', '_delete', '_unlink')
MAX_INBOUND_DEPTH = 5

ROUTE_PATH_RE = re.compile(r'^/[a-zA-Z0-9_\-]+(?:/[a-zA-Z0-9_\-]+)*$')

FORBIDDEN_ROUTE_PREFIXES = (
    '/web', '/odoo', '/kw_api', '/website', '/my', '/mail', '/payment',
    '/report', '/jsonrpc', '/xmlrpc', '/websocket', '/longpolling',
    '/static', '/base_static',
)

_KW_IMPORT_OMIT = object()


def _kw_has_meaningful_value(value):
    return bool(value) and bool(str(value).strip())


def _kw_is_private_method(name):
    return bool(name) and str(name).strip().startswith('_')


class CustomEndpoint(models.Model):
    _name = 'kw.api.custom.endpoint'
    _inherit = ['kw.http.request.log.source.mixin', ]
    _description = 'API custom endpoint'

    name = fields.Char(
        required=True, )
    active = fields.Boolean(
        default=True, )
    api_name = fields.Char(
        required=True, )
    kind = fields.Selection(
        default='fields', selection=[
            ('fields', 'Fields'), ('function', 'Function'),
            ('code', 'Code')])
    code_snippet = fields.Text(
        groups='base.group_system',
        help='Python code executed with safe_eval for "Code" endpoints. '
             'Available: env, model, endpoint, ctx, data, params, obj_id, '
             'request_method, json, time, datetime, dateutil, pytz, '
             'KwApiError, UserError. Assign a dict to the "result" '
             'variable: {"payload": ..., "status_code": 200}.')
    is_paginated = fields.Boolean(
        default=True, )
    model_id = fields.Many2one(
        comodel_name='ir.model', required=True, ondelete='cascade',
        domain=[('transient', '=', False), ])
    model_id_field = fields.Char(
        string='Model ID Field',
        default='id')
    field_ids = fields.One2many(
        comodel_name='kw.api.custom.endpoint.field',
        inverse_name='endpoint_id', )
    url = fields.Char(
        compute='_compute_url', )
    route_path = fields.Char(
        help='Optional custom URL path served by this endpoint in '
             'addition to /kw_api/custom/<api_name>, e.g. '
             '/api/v1/partners. Applied to all workers without restart.')
    is_list_enabled = fields.Boolean(
        default=True, )
    is_get_enabled = fields.Boolean(
        default=True, )
    is_create_enabled = fields.Boolean()

    is_update_enabled = fields.Boolean()

    is_delete_enabled = fields.Boolean()

    is_token_required = fields.Boolean(
        default=True, )
    is_api_key_required = fields.Boolean(
        default=True, )
    is_json_required = fields.Boolean(
        default=True, )
    is_cors_required = fields.Boolean()

    respect_acl = fields.Boolean(
        default=True,
        groups='base.group_system',
        help='If enabled, requests are executed with the access rights of '
             'the token user (or the public user). If disabled, requests '
             'run with elevated rights as in earlier versions. Only '
             'System administrators can change this.')
    # kw: run_as_user_id gated on group_system only, add per-user check
    run_as_user_id = fields.Many2one(
        comodel_name='res.users',
        groups='base.group_system',
        domain=lambda self: [
            ('share', '=', False),
            ('id', '!=', self.env.ref('base.user_root').id)],
        help='Technical user used to execute requests when no '
             'authenticated user applies. Takes precedence over the '
             'legacy superuser fallback of disabled "Respect ACL". Only '
             'System administrators can change this.')
    request_schema = fields.Text(
        help='Optional JSON Schema subset (type, required, properties, '
             'items, enum) validated against the request body of create '
             'and update operations. Invalid requests get 422.')

    _sql_constraints = [
        ('api_name_uniq', 'UNIQUE(api_name)',
         'API name must be unique: it defines the '
         '/kw_api/custom/<api_name> route.'),
        ('route_path_uniq', 'UNIQUE(route_path)',
         'Route path must be unique'), ]

    @api.constrains('route_path')
    def _check_route_path(self):
        for obj in self:
            path = obj.route_path
            if not path:
                continue
            if not ROUTE_PATH_RE.match(path):
                raise ValidationError(
                    _('Route path must start with "/" and contain only '
                      'letters, digits, "_" and "-" in each '
                      '"/"-separated segment (no dynamic converters, no '
                      'trailing or repeated slashes)'))
            if any(path == p or path.startswith(p + '/')
                   for p in FORBIDDEN_ROUTE_PREFIXES):
                raise ValidationError(
                    _('Route path must not start with %s')
                    % ', '.join(FORBIDDEN_ROUTE_PREFIXES))

    def _kw_api_invalidate_routing(self):
        self.env.registry.clear_cache('routing')

    def _kw_check_security_field_access(self, vals_list):
        if self.env.user.has_group('base.group_system'):
            return
        for vals in vals_list:
            if _kw_has_meaningful_value(vals.get('code_snippet')):
                raise AccessError(_(
                    'Only System administrators can set the code '
                    'snippet of a custom endpoint.'))
            if 'respect_acl' in vals or 'run_as_user_id' in vals:
                raise AccessError(_(
                    'Only System administrators can change the '
                    'security settings (Respect ACL / Run as user) of '
                    'a custom endpoint.'))

    def _kw_check_created_security_fields(self):
        """Check the values the records were really created with: Odoo
        takes missing values from default_* context keys, which are not
        in the create() vals."""
        if self.env.is_superuser():
            return
        vals_list = []
        for rec in self.sudo():
            vals = {'code_snippet': rec.code_snippet}
            if rec._kw_is_privileged():
                vals['respect_acl'] = rec.respect_acl
            vals_list.append(vals)
        self._kw_check_security_field_access(vals_list)

    def _kw_is_privileged(self):
        """True when the endpoint runs with elevated rights: as superuser
        (respect_acl disabled) or as a run-as user."""
        self.ensure_one()
        rec = self.sudo()
        return not rec.respect_acl or bool(rec.run_as_user_id)

    def _kw_is_privileged_or_used(self):
        """True when the endpoint is privileged, or a privileged one
        reaches it through the data endpoints of its fields: a data
        endpoint is read with the rights of the endpoint that uses it.
        The links may form cycles, so every endpoint is visited once."""
        self.ensure_one()
        field_model = self.env['kw.api.custom.endpoint.field'].sudo()
        seen = self.sudo().browse()
        todo = self.sudo()
        while todo:
            if any(rec._kw_is_privileged() for rec in todo):
                return True
            seen |= todo
            todo = field_model.search(
                [('data_endpoint_id', 'in', todo.ids)]).endpoint_id - seen
        return False

    def _kw_is_locked_for_user(self):
        self.ensure_one()
        if self.env.is_superuser() \
                or self.env.user.has_group('base.group_system'):
            return False
        return self._kw_is_privileged_or_used()

    def _kw_check_privileged_access(self):
        """Only System administrators may change or delete an endpoint
        that runs with elevated rights, or is used by such an endpoint as
        a data endpoint: otherwise an API admin could point it to any
        model or method, or change the data it returns, and use those
        rights."""
        if any(rec._kw_is_locked_for_user() for rec in self):
            raise AccessError(_(
                'Only System administrators can change or delete a custom '
                'endpoint that runs with elevated rights (Respect ACL '
                'disabled or Run as user set) or is used by such an '
                'endpoint as a data endpoint.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._kw_check_security_field_access(vals_list)
        records = super().create(vals_list)
        records._kw_check_created_security_fields()
        if any(v.get('route_path') for v in vals_list):
            self._kw_api_invalidate_routing()
        return records

    def write(self, vals):
        self._kw_check_security_field_access([vals])
        self._kw_check_privileged_access()
        had_routes = any(self.mapped('route_path'))
        res = super().write(vals)
        routing_touched = 'route_path' in vals or (
            had_routes and ('active' in vals or 'api_name' in vals))
        if routing_touched:
            self._kw_api_invalidate_routing()
        return res

    def unlink(self):
        self._kw_check_privileged_access()
        had_routes = any(self.mapped('route_path'))
        res = super().unlink()
        if had_routes:
            self._kw_api_invalidate_routing()
        return res

    @api.constrains('response_function')
    def _check_response_function(self):
        for obj in self:
            if _kw_is_private_method(obj.response_function):
                raise ValidationError(_(
                    'Response function must be a public method: names '
                    'starting with "_" are not allowed.'))

    @api.constrains('request_schema')
    def _check_request_schema(self):
        for obj in self:
            if not obj.request_schema:
                continue
            try:
                schema = json.loads(obj.request_schema)
            except ValueError as e:
                raise ValidationError(
                    _('Request schema is not valid JSON: %s') % e) from e
            if not isinstance(schema, dict):
                raise ValidationError(
                    _('Request schema must be a JSON object'))

    @api.private
    def validate_request_body(self, ctx):
        self.ensure_one()
        if not self.request_schema:
            return
        errors = validate_schema(
            ctx.data, json.loads(self.request_schema))
        if errors:
            raise KwApiError(
                'validation_error', '; '.join(errors), http_status=422)

    domain = fields.Char()

    model_model = fields.Char(
        related='model_id.model', )
    response_function = fields.Char()

    force_response_tz = fields.Selection(
        selection=_tz_get, )

    logs_count = fields.Integer(string='Logs count',
                                compute='_compute_logs_count')

    def _compute_logs_count(self):
        for rec in self:
            rec.logs_count = self.env['kw.http.request.log'].sudo(
            ).search_count([
                ('log_source_id', '=',
                 rec.kw_http_request_log_source_id.id)])

    def action_view_logs(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Logs',
            'res_model': 'kw.http.request.log',
            'domain': [('log_source_id', '=',
                        self.kw_http_request_log_source_id.id)],
            'view_mode': 'list,form',
            'target': 'current',
        }

    KW_EXPORT_SCALAR_FIELDS = (
        'api_name', 'name', 'kind', 'model_id_field', 'is_paginated',
        'is_list_enabled', 'is_get_enabled', 'is_create_enabled',
        'is_update_enabled', 'is_delete_enabled', 'is_token_required',
        'is_api_key_required', 'is_json_required', 'is_cors_required',
        'respect_acl', 'request_schema', 'domain', 'response_function',
        'force_response_tz', 'route_path', 'active',
        'is_log_enabled', 'log_retention_period', 'body_text_log_limit',
        'type', 'alert_on_error', 'alert_min_code', 'rate_limit_per_minute',
    )

    # written to the log source of the endpoint, which only System
    # administrators may change ("active" is copied there by the mixin)
    KW_IMPORT_SYSTEM_FIELDS = (
        'active', 'is_log_enabled', 'log_retention_period',
        'body_text_log_limit', 'type', 'alert_on_error', 'alert_min_code',
        'rate_limit_per_minute',
    )

    def _kw_export_dict(self):
        self.ensure_one()
        rec_sudo = self.sudo()
        data = {f: rec_sudo[f] for f in self.KW_EXPORT_SCALAR_FIELDS}
        data['model'] = rec_sudo.model_id.model
        is_system = self.env.user.has_group('base.group_system')
        if is_system:
            data['code_snippet'] = rec_sudo.code_snippet or False
            data['run_as_login'] = self.run_as_user_id.login or False
            data['alert_logins'] = rec_sudo.alert_user_ids.mapped(
                'login')
        data['fields'] = [
            self._kw_export_field_dict(f, is_system)
            for f in self.field_ids]
        return data

    @staticmethod
    def _kw_export_field_dict(f, is_system):
        f_sudo = f.sudo()
        data = {
            'model_field': f_sudo.model_field_id.name,
            'outbound_api_name': f.outbound_api_name or False,
            'inbound_api_name': f.inbound_api_name or False,
            'is_changeable': f.is_changeable,
            'is_searchable': f.is_searchable,
            'kind': f.kind,
            'relation_display': f.relation_display,
            'relation_display_field':
                f_sudo.relation_display_field_id.name or False,
            'data_endpoint': f.data_endpoint_id.api_name or False,
        }
        if is_system:
            data['eval_source'] = f_sudo.eval_source or False
        return data

    def action_export_json(self):
        payload = json.dumps(
            [rec._kw_export_dict() for rec in self], indent=2)
        # kw: export attachment never purged, add cron if audit flags it
        # kw: attachment created via sudo, revisit if export runs outside UI
        attachment = self.env['ir.attachment'].sudo().create({
            'name': 'kw_api_endpoints_export.json',
            'type': 'binary',
            'datas': base64.b64encode(payload.encode('utf-8')),
            'mimetype': 'application/json',
            'res_model': self._name,
            'res_id': self[0].id,
        })
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }

    @api.model
    def _kw_import_endpoints(self, entries, mode='upsert'):
        """Create/update endpoints from exported dicts. Two passes:
        first the endpoints themselves, then the field data_endpoint links
        (which may reference endpoints created in the same batch).

        Restricted values (code_snippet, run_as_login, respect_acl,
        eval_source) are silently dropped with a log warning when the
        importer is not a System administrator, instead of failing the
        whole import. Restricted endpoint keys absent from the entry (e.g.
        exports produced by a non-System administrator) are left untouched
        on update instead of wiping the existing value; field lines are
        always recreated from the entry, so an absent eval_source ends up
        empty. The log settings and "active" (KW_IMPORT_SYSTEM_FIELDS,
        alert_logins) are dropped the same way: an existing endpoint keeps
        its values, a new one gets the defaults.

        Entries the importer may not import (_kw_import_skip_reason) are
        skipped with a reason in result['skipped']; the rest is
        imported."""
        result = {'created': 0, 'updated': 0, 'skipped': []}
        is_system = self.env.user.has_group('base.group_system')
        by_api_name = {}
        for entry in entries:
            api_name = entry.get('api_name')
            model = self.env['ir.model'].sudo().search(
                [('model', '=', entry.get('model'))], limit=1)
            if not api_name or not model:
                result['skipped'].append(
                    '%s (unknown model %r)' % (api_name, entry.get('model')))
                continue
            existing = self.with_context(active_test=False).search(
                [('api_name', '=', api_name)], limit=1).with_env(self.env)
            skip_reason = not is_system and self._kw_import_skip_reason(
                entry, existing, mode)
            if skip_reason:
                result['skipped'].append(skip_reason)
                continue
            vals = {f: entry[f] for f in self.KW_EXPORT_SCALAR_FIELDS
                    if f in entry}
            vals['model_id'] = model.id
            code_snippet = self._kw_import_restricted_value(
                entry, 'code_snippet', is_system, api_name, 'code_snippet')
            if is_system and code_snippet is not _KW_IMPORT_OMIT:
                vals['code_snippet'] = code_snippet
            if is_system and 'run_as_login' in entry:
                vals['run_as_user_id'] = self._kw_user_by_login(
                    entry.get('run_as_login'))
            elif entry.get('run_as_login'):
                _logger.warning(
                    'Import of endpoint %s: run_as_login was dropped, '
                    'only System administrators can import a run-as '
                    'user.', api_name)
            if not is_system:
                vals.pop('respect_acl', None)
                self._kw_import_drop_system_fields(entry, vals, api_name)
            elif 'alert_logins' in entry:
                vals['alert_user_ids'] = [(6, 0, self._kw_users_by_logins(
                    entry.get('alert_logins') or []))]
            vals['field_ids'] = [
                (0, 0, v) for v in self._kw_import_field_vals(
                    model.model, entry.get('fields') or [], is_system,
                    api_name)]
            if existing and mode == 'upsert':
                existing.field_ids.unlink()
                existing.write(vals)
                endpoint = existing
                result['updated'] += 1
            else:
                endpoint = self.create(vals)
                result['created'] += 1
            by_api_name[api_name] = endpoint
        self._kw_link_data_endpoints(entries, by_api_name)
        return result

    @api.model
    def _kw_import_skip_reason(self, entry, existing, mode):
        """Return why an importer who is not a System administrator may
        not import the entry, or False. ``existing`` is the endpoint with
        the same api_name, active or archived."""
        api_name = entry.get('api_name')
        if not existing:
            if entry.get('active', True):
                return False
            # "active" is dropped, the endpoint would be created active
            return _(
                '%(api_name)s (only a System administrator can import a '
                'new inactive endpoint)', api_name=api_name)
        if existing._kw_is_locked_for_user():
            return _(
                '%(api_name)s (only a System administrator can change '
                'this endpoint)', api_name=api_name)
        # sudo: eval_source is readable by System administrators only; it
        # is only tested here, its text is not shown to the importer
        if mode == 'upsert' and any(
                _kw_has_meaningful_value(line.eval_source)
                for line in existing.sudo().field_ids):
            # the lines are recreated, which would lose the expressions
            return _(
                '%(api_name)s (only a System administrator can update an '
                'endpoint with eval expressions in its fields)',
                api_name=api_name)
        return False

    def _kw_import_drop_system_fields(self, entry, vals, api_name):
        for name in self.KW_IMPORT_SYSTEM_FIELDS:
            vals.pop(name, None)
        dropped = [name for name in (
            *self.KW_IMPORT_SYSTEM_FIELDS, 'alert_logins') if name in entry]
        if dropped:
            _logger.warning(
                'Import of endpoint %s: %s were dropped, only System '
                'administrators can import them.',
                api_name, ', '.join(dropped))

    @staticmethod
    def _kw_import_restricted_value(entry, key, is_system, api_name, label):
        if key not in entry:
            return _KW_IMPORT_OMIT
        value = entry.get(key) or False
        if _kw_has_meaningful_value(value) and not is_system:
            _logger.warning(
                'Import of endpoint %s: %s was dropped, only System '
                'administrators can import it.', api_name, label)
            return False
        return value

    def _kw_import_field_vals(
            self, model_name, field_entries, is_system, api_name):
        vals_list = []
        for fe in field_entries:
            mf = self.env['ir.model.fields'].sudo().search(
                [('model', '=', model_name),
                 ('name', '=', fe.get('model_field'))], limit=1)
            if not mf:
                continue
            rel_display_field_id = False
            rel_display_field = fe.get('relation_display_field')
            if rel_display_field and mf.relation:
                rdf = self.env['ir.model.fields'].sudo().search(
                    [('model', '=', mf.relation),
                     ('name', '=', rel_display_field)], limit=1)
                rel_display_field_id = rdf.id or False
            field_vals = {
                'model_field_id': mf.id,
                'outbound_api_name': fe.get('outbound_api_name') or False,
                'inbound_api_name': fe.get('inbound_api_name') or False,
                'is_changeable': fe.get('is_changeable', True),
                'is_searchable': fe.get('is_searchable', False),
                'kind': fe.get('kind') or 'field',
                'relation_display':
                    fe.get('relation_display') or 'data_endpoint',
                'relation_display_field_id': rel_display_field_id,
            }
            eval_source = self._kw_import_restricted_value(
                fe, 'eval_source', is_system, api_name,
                'eval_source (field %s)' % fe.get('model_field'))
            if eval_source is not _KW_IMPORT_OMIT:
                field_vals['eval_source'] = eval_source
            vals_list.append(field_vals)
        return vals_list

    def _kw_link_data_endpoints(self, entries, by_api_name):
        for entry in entries:
            endpoint = by_api_name.get(entry.get('api_name'))
            if not endpoint:
                continue
            field_entries = entry.get('fields') or []
            for field, fe in zip(endpoint.field_ids, field_entries):
                target = fe.get('data_endpoint')
                if not target:
                    continue
                linked = by_api_name.get(target) or self.search(
                    [('api_name', '=', target)], limit=1)
                if linked:
                    field.data_endpoint_id = linked.id

    def _kw_user_by_login(self, login):
        if not login:
            return False
        user = self.env['res.users'].search(
            [('login', '=', login)], limit=1)
        return user.id or False

    def _kw_users_by_logins(self, logins):
        if not logins:
            return []
        return self.env['res.users'].search(
            [('login', 'in', logins)]).ids

    @api.private
    def routing_params(self):
        self.ensure_one()
        return {
            'kw_token': self.is_token_required,
            'kw_api_key': self.is_api_key_required,
            'kw_paginate': self.is_paginated,
            'kw_get_json': self.is_json_required,
        }

    @api.private
    def api_user_id(self, ctx):
        self.ensure_one()
        if self.respect_acl and ctx.auth.user:
            return ctx.auth.user.id
        if self.run_as_user_id:
            return self.run_as_user_id.id
        if not self.respect_acl:
            self._kw_warn_superuser_execution()
            return SUPERUSER_ID
        return self.env.ref('base.public_user').id

    def _kw_warn_superuser_execution(self):
        """Warn, once per database, endpoint and process, that the
        endpoint runs with superuser rights (respect_acl disabled, no
        run-as user)."""
        self.ensure_one()
        key = (self.env.cr.dbname, self.id)
        if key in _SUPERUSER_WARNED_ENDPOINT_IDS:
            return
        _SUPERUSER_WARNED_ENDPOINT_IDS.add(key)
        _logger.warning(
            'Custom endpoint %r runs requests as superuser (respect_acl is '
            'disabled and no run-as user is set); enable respect_acl or set '
            'a run-as user', self.api_name)

    @api.onchange('model_id')
    def onchange_model_id(self):
        for obj in self:
            if obj.model_id:
                obj.name = obj.model_id.name
                obj.api_name = obj.model_id.model

    @api.onchange('model_id_field')
    def check_model_id_field(self):
        for rec in self:
            if rec.model_id and rec.model_id_field:
                model_id_field_rec = self.env['ir.model.fields'].search(
                    [('model', '=', rec.model_id.model),
                     ('name', '=', rec.model_id_field)], limit=1)
                if not model_id_field_rec:
                    raise UserError(_('Model ID Field not found in Model'))
                if model_id_field_rec.ttype not in ['integer', 'char']:
                    raise UserError(
                        _('Model ID Field must be integer or char'))

    def _compute_url(self):
        burl = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        for obj in self:
            obj.url = f'{burl}/kw_api/custom/{obj.api_name}'

    @api.private
    def api_get_outbound_field_pairs(self, rec, **kw):
        return [{'field_name': f.name, 'api_name': f.outbound_api_name}
                for f in self.field_ids]

    @api.private
    def api_get_inbound_field_pairs(self, rec, **kw):
        return [(f.name, f.inbound_api_name or f.name)
                for f in self.field_ids.filtered_domain(
                [('is_changeable', '=', True)], )]

    @api.private
    def api_get_data(self, rec, **kw):
        if self.domain:
            domain = self.get_own_domain()
            domain.append(["id", "in", rec.ids])
            rec = rec.search(domain)
        return [self.api_get_record_value(obj, **kw) for obj in rec]

    @api.private
    def get_own_domain(self):
        self.ensure_one()
        if not self.domain:
            return []
        try:
            return safe_eval(self.domain)
        except Exception as e:
            _logger.warning(
                'Endpoint %s: invalid domain %r: %s',
                self.api_name, self.domain, e)
            raise KwApiError(
                'endpoint_error', 'Endpoint domain is invalid', str(e))

    @staticmethod
    def _api_get_single_field_value(rec, field_name):
        if not field_name or not hasattr(rec, field_name):
            return False
        value = getattr(rec, field_name)
        if isinstance(value, models.BaseModel):
            return value.display_name if value else False
        return value

    @api.private
    def api_get_record_value(self, rec, **kw):
        if not rec:
            return False
        rec.ensure_one()
        rd = kw.get('relation_display', False)
        if rd == 'pure_id':
            return rec.id
        if rd == 'single_field':
            return self._api_get_single_field_value(
                rec, kw.get('relation_display_field'))
        res = {'id': rec.id, }
        if rd == 'id_only':
            return res
        if rd in ['id_date', 'id_name_date', False] and \
                hasattr(rec, 'write_date'):
            if self.force_response_tz:
                tz = self.force_response_tz
            elif kw.get('tz'):
                tz = kw.get('tz')
            else:
                tz = 'UTC'
            res['write_date'] = format_datetime(
                rec.env, rec.write_date, tz=tz, dt_format=False, )
        if rd in ['id_name', 'id_name_date'] and hasattr(rec, 'name'):
            res['name'] = rec.name
        if rd not in ['data_endpoint', False]:
            return res
        for f in self.field_ids:
            res.update(f.api_get_field_value(rec, **kw))
        return res

    @api.private
    def api_get_field_value(self, rec, field_name, api_name='', **kw):
        field = rec._fields[field_name]
        api_name = api_name or field_name
        if field.type in ['many2one', 'many2many', 'one2many']:
            f = self.field_ids.filtered(lambda x: x.name == field_name)

            if f and f.data_endpoint_id:
                if field.type == 'many2one':
                    return {api_name: f.data_endpoint_id.api_get_record_value(
                        getattr(rec, field_name))}

                return {api_name: f.data_endpoint_id.api_get_data(
                    getattr(rec, field_name))}
        return self.env['kw.api.alien'].api_get_field_value(
            rec, field_name, api_name, **kw)

    @api.private
    def data_response(self, ctx, data=False, paginate=None,
                      total_elements=None, **kw):
        self.ensure_one()
        if paginate is None:
            paginate = self.is_paginated
        already_limited = total_elements is not None
        if total_elements is None:
            total_elements = len(data)

        if paginate and not already_limited:
            offset = ctx.page_size * ctx.page_index
            data = data[offset:offset + ctx.page_size]

        if hasattr(data, 'search'):
            data = self.api_get_data(data)
            if not paginate and len(data) == 1:
                data = data[0]

        if paginate:
            number_of_elements = len(data)
            total_pages = math.ceil(total_elements / ctx.page_size) \
                if ctx.page_size else 0
            data = {
                'content': data,
                'code': '200',
                'totalElements': total_elements,
                'totalPages': total_pages,
                'numberOfElements': number_of_elements,
                'number': ctx.page_index,
                'last': ctx.page_index >= total_pages - 1, }
        else:
            data = {'content': data, 'code': '200'}

        return ctx.response.ok(data)

    def _exec_code_snippet(self, ctx, obj_id=False, **kw):
        self.ensure_one()
        snippet = self.sudo().code_snippet
        if not snippet:
            raise KwApiError(
                'endpoint_error', 'Wrong Settings', 'empty code snippet')
        model = self.env[self.model_id.model].with_user(
            self.api_user_id(ctx))
        eval_context = {
            'env': model.env,
            'model': model,
            'endpoint': self.sudo(),
            'ctx': ctx,
            'data': ctx.data,
            'params': kw,
            'obj_id': obj_id,
            'request_method': kw.get('request_method'),
            'json': safe_eval_json,
            'time': safe_eval_time,
            'datetime': safe_eval_datetime,
            'dateutil': safe_eval_dateutil,
            'pytz': safe_eval_pytz,
            'KwApiError': KwApiError,
            'UserError': UserError,
            'result': {},
        }
        try:
            safe_eval(snippet, eval_context, mode='exec', nocopy=True)
        except KwApiError:
            raise
        except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
            # left to Odoo's request retry, which reruns the whole request
            raise
        except Exception as e:
            cause = e.__context__
            if isinstance(cause, KwApiError):
                raise cause
            raise KwApiError('endpoint_error', 'Wrong Settings', str(e))
        result = eval_context.get('result') or {}
        if not isinstance(result, dict):
            raise KwApiError(
                'endpoint_error', 'Wrong Settings',
                'code snippet result must be a dict')
        return ctx.response.ok(
            result.get('payload'), status=result.get('status_code', 200))

    @api.private
    def get_missing_required_fields(self, kw):
        missing_fields = []

        for field in self.field_ids.filtered('is_required'):
            value = kw.get(field.name)

            if value is None:
                missing_fields.append(field.name)
            elif isinstance(value, str) and not value.strip():
                missing_fields.append(field.name)

        return missing_fields

    def _kw_assert_required_params(self, kw):
        self.ensure_one()
        missing_fields = self.get_missing_required_fields(kw)

        if missing_fields:
            raise KwApiError(
                'endpoint_error',
                f'Required parameters are missing: {missing_fields}',
            )

    def _kw_resolve_by_id(self, model, obj_id):
        """Return the record a by-id request targets, as found by the
        by-id condition and the endpoint domain together, or an empty
        recordset when the two admit nothing.

        Raises KwApiError('endpoint_error') when the endpoint domain
        cannot be turned into a query.
        """
        self.ensure_one()
        self_domain = self.get_own_domain()
        try:
            return model.search(
                [(self.model_id_field, '=', obj_id)] + self_domain, limit=1)
        except (ValueError, TypeError) as e:
            _logger.warning(
                'Endpoint %s: cannot resolve id %s: %s',
                self.api_name, obj_id, e)
            raise KwApiError(
                'endpoint_error', 'Endpoint domain is invalid', str(e))

    @api.private
    def response(self, ctx, obj_id=False, **kw):
        self.ensure_one()
        self._kw_assert_required_params(kw)
        if self.kind == 'code':
            return self._exec_code_snippet(ctx, obj_id=obj_id, **kw)
        if self.kind == 'function':
            if _kw_is_private_method(self.response_function):
                _logger.warning(
                    'Custom endpoint "%s" refused: response function "%s" '
                    'is private', self.api_name, self.response_function)
                raise KwApiError('endpoint_error', 'Wrong Settings')
            try:
                return self.data_response(
                    ctx,
                    getattr(self.env[self.model_id.model].with_user(
                        self.api_user_id(ctx)),
                        self.response_function)(
                        **dict(kw, obj_id=obj_id, param_data=ctx.data)))
            except KwApiError:
                raise
            except Exception as e:
                raise KwApiError('endpoint_error', 'Wrong Settings', str(e))
        api_user = self.api_user_id(ctx)
        if not obj_id:
            domain = self.get_requested_domain(ctx, **kw)
            self_domain = self.get_own_domain()
            if not domain:
                domain = self_domain
            elif self_domain:
                domain = AND([domain, self_domain])

            alien = self.env['kw.api.alien']
            model_name = self.model_id.model
            # kw_api_search hooks own their search semantics and may
            # ignore limit/offset, so DB-side pagination is skipped and
            # the pre-existing full fetch + Python slice is kept for them
            # kw: hook models stay O(N), add DB pagination if a hook needs it
            uses_search_hook = hasattr(
                self.env[model_name], 'kw_api_search')
            search_kw = dict(kw, user=api_user)
            total_elements = None
            if self.is_paginated and not uses_search_hook:
                obj_ids = alien.api_search(
                    model_name=model_name, domain=domain,
                    limit=ctx.page_size,
                    offset=ctx.page_index * ctx.page_size, **search_kw)
                total_elements = alien.api_search_count(
                    model_name=model_name, domain=domain, **search_kw)
            else:
                obj_ids = alien.api_search(
                    model_name=model_name, domain=domain, **search_kw)

            return self.data_response(
                ctx, obj_ids, total_elements=total_elements, **kw)

        obj_id = self._kw_resolve_by_id(
            self.env[self.model_id.model].with_user(api_user), obj_id)
        if not obj_id:
            raise KwApiError('data_error', 'Wrong ID')

        return self.data_response(ctx, obj_id, paginate=False)

    @api.private
    def get_search_field_map(self):
        """Allowed search keys -> (technical domain path, ttype).

        Flat searchable fields map their outbound name to the technical
        field. Relational (m2o/m2m) fields are searchable by id only,
        unless a data endpoint is configured for them: then the searchable
        fields of that endpoint become the allowed sub-paths. This keeps
        related-model search under the admin's explicit control instead of
        accepting any client-supplied sub-field.
        """
        self.ensure_one()
        result = {}
        for f in self.field_ids.filtered(lambda x: x.is_searchable):
            ttype = f.model_field_id.ttype
            result[f.outbound_name] = (f.name, ttype)
            if ttype in RELATION_TTYPES and f.data_endpoint_id:
                for sub in f.data_endpoint_id.field_ids.filtered(
                        lambda x: x.is_searchable):
                    sub_key = '{}__{}'.format(
                        f.outbound_name, sub.outbound_name)
                    result[sub_key] = (
                        '{}.{}'.format(f.name, sub.name),
                        sub.model_field_id.ttype)
        return result

    @staticmethod
    def _coerce_search_value(value, ttype):
        if ttype in INT_TTYPES or ttype in RELATION_TTYPES:
            try:
                return int(value)
            except (TypeError, ValueError):
                return value
        if ttype == 'float':
            try:
                return float(value)
            except (TypeError, ValueError):
                return value
        return value

    @api.private
    def get_requested_domain(self, ctx, **kw):
        domain = []
        field_map = self.get_search_field_map()
        for key, value in kw.items():
            if value in (None, '', False):
                continue
            parts = key.split('__')
            operator = None
            if parts[-1] in OPERATOR_MAP or parts[-1] in SPECIAL_OPERATOR_MAP:
                operator = parts[-1]
                field_key = '__'.join(parts[:-1])
            else:
                field_key = key
            if field_key not in field_map:
                continue
            path, ttype = field_map[field_key]
            value = self._coerce_search_value(value, ttype)
            if operator in SPECIAL_OPERATOR_MAP:
                op, val = SPECIAL_OPERATOR_MAP[operator]
                domain.append((path, op, val))
            elif operator in OPERATOR_MAP:
                domain.append((path, OPERATOR_MAP[operator], value))
            elif ttype in TEXT_TTYPES:
                domain.append((path, 'ilike', value))
            else:
                domain.append((path, '=', value))
        return domain

    @api.private
    def delete(self, ctx, obj_id=False, **kw):
        self.ensure_one()
        self._kw_assert_required_params(kw)
        if self.kind == 'code':
            return self._exec_code_snippet(ctx, obj_id=obj_id, **kw)
        if not obj_id:
            raise KwApiError('data_error', 'Wrong ID')
        if self.kind == 'function':
            return self.response(ctx, obj_id, **kw)
        m = self.env[self.model_id.model].with_user(self.api_user_id(ctx))
        try:
            obj_id = self._kw_resolve_by_id(m, obj_id)
            if not obj_id:
                raise KwApiError('data_error', 'Wrong ID')
            obj_id.unlink()
        except ForeignKeyViolation as e:
            self._cr.rollback()
            raise KwApiError(
                'data_error', 'ID is used from another model.', str(e))
        except KwApiError:
            raise
        except Exception as e:
            self._cr.rollback()
            raise KwApiError('data_error', 'Wrong ID', str(e))
        return ctx.response.ok(
            {'message': f'Object {obj_id} was deleted'})


class CustomEndpointField(models.Model):
    _name = 'kw.api.custom.endpoint.field'
    _description = 'API custom endpoint field'

    name = fields.Char(
        related='model_field_id.name', )
    outbound_api_name = fields.Char()

    outbound_name = fields.Char(
        compute='_compute_outbound_name', inverse='_inverse_outbound_name', )
    inbound_api_name = fields.Char()

    inbound_name = fields.Char(
        compute='_compute_inbound_name', inverse='_inverse_inbound_name', )
    is_changeable = fields.Boolean(
        default=True, )
    is_searchable = fields.Boolean(
        default=False, )
    endpoint_id = fields.Many2one(
        comodel_name='kw.api.custom.endpoint', )
    kind = fields.Selection(
        default='field', selection=[('field', 'Field'), ('eval', 'Eval')])
    model_id = fields.Many2one(
        comodel_name='ir.model', related='endpoint_id.model_id', )
    model_field_id = fields.Many2one(
        comodel_name='ir.model.fields',
        domain="[('model_id', '=', model_id)]", )
    ttype = fields.Selection(
        string='Field Type', related='model_field_id.ttype', )
    relation = fields.Char(
        comodel_name='ir.model', related='model_field_id.relation', )
    data_endpoint_id = fields.Many2one(
        comodel_name='kw.api.custom.endpoint',
        domain="[('model_id.model', '=', relation)]")
    inbound_relation_mode = fields.Selection(
        default='link_update', selection=[
            ('link_update', 'Link / Update'),
            ('link', 'Link only'),
            ('create', 'Create'),
            ('find_or_create', 'Find or Create'),
            ('find_update_or_create', 'Find & Update or Create'),
            ('sync', 'Sync')],
        help='Inbound write behaviour for relational fields. '
             '"Link / Update" links existing (m2m replace, o2m add/update). '
             '"Link only" never creates. "Create" allows inline creation. '
             '"Find or Create" matches by the match field then links or '
             'creates. "Find & Update or Create" matches by the match field '
             'then updates the existing record with the payload (or creates '
             'it). "Sync" (o2m) also removes lines absent from the payload.')
    match_field = fields.Char(
        help='Comodel field used to match inbound relational values for '
             '"Find or Create" / external-key resolution. Defaults to the '
             "data endpoint's Model ID Field, or \"id\".")
    eval_source = fields.Text(
        default='\n\n\n\n\n\n\n',
        groups='base.group_system', )
    relation_display = fields.Selection(
        default='data_endpoint',
        selection=[('pure_id', 'Pure ID'), ('id_only', 'Only ID'),
                   ('id_name', 'ID & name'), ('id_date', 'ID & write_date'),
                   ('id_name_date', 'ID, name & write_date'),
                   ('single_field', 'Single field value'),
                   ('data_endpoint', 'Data endpoint'), ], )
    relation_display_field_id = fields.Many2one(
        comodel_name='ir.model.fields',
        domain="[('model_id.model', '=', relation)]",
        help='Comodel field whose value is returned for "Single field value". '
             'For many2one the value is returned directly; for x2many a list '
             'of values is returned.')

    is_required = fields.Boolean(
        default=False,
        help='If active this field is required for incoming request.'

    )
    is_set_default_value = fields.Boolean(
        default=False,
        help='If active this field is set default value for incoming request '
             'if necessary parameter is empty.'
    )

    default_value_char = fields.Char(string='Default Value (text)')
    default_value_integer = fields.Integer(string='Default Value (integer)')
    default_value_float = fields.Float(string='Default Value (float)')
    default_value_boolean = fields.Boolean(string='Default Value (boolean)')
    default_value_date = fields.Date(string='Default Value (date)')
    default_value_datetime = fields.Datetime(string='Default Value (datetime)')
    default_value_selection_id = fields.Many2one(
        comodel_name='ir.model.fields.selection',
        string='Default Value',
        domain="[('field_id', '=', model_field_id)]",
    )
    default_value_many2one_id = fields.Many2oneReference(
        string='Default Value (record)',
        model_field='relation',
        help='Select a record; the model is determined automatically '
             'from the chosen field.',
    )
    default_value_m2m_ids = fields.One2many(
        comodel_name='kw.api.custom.endpoint.field.default.m2m',
        inverse_name='field_id',
        string='Default Value',
    )
    relation_model_id = fields.Many2one(
        comodel_name='ir.model',
        compute='_compute_relation_model_id', store=True,
    )

    @api.depends('model_field_id.relation')
    def _compute_relation_model_id(self):
        for rec in self:
            rec.relation_model_id = self.env['ir.model'].sudo().search([
                ('model', '=', rec.model_field_id.relation),
            ], limit=1) if rec.model_field_id.relation else False

    # pylint: disable=too-many-return-statements
    @api.private
    def get_default_value(self):
        """Returns the value for vals[create], based on the ttype field.."""
        self.ensure_one()
        ttype = self.model_field_id.ttype

        if ttype in ('char', 'text', 'html'):
            return self.default_value_char or False
        if ttype == 'integer':
            return self.default_value_integer
        if ttype == 'float':
            return self.default_value_float
        if ttype == 'boolean':
            return self.default_value_boolean
        if ttype == 'date':
            return self.default_value_date or False
        if ttype == 'selection':
            return self.default_value_selection_id.value \
                if self.default_value_selection_id else False
        if ttype == 'many2one':
            return self.default_value_many2one_id or False
        if ttype == 'many2many':
            return [(6, 0, [ref.id for ref in
                            self.default_value_m2m_ids.mapped('value_ref')
                            if ref])]
        if ttype == 'one2many':
            return [(4, ref.id) for ref in
                    self.default_value_m2m_ids.mapped('value_ref') if ref]
        return False

    @staticmethod
    def _parse_id_list(value):
        if not value:
            return []
        return [int(x.strip()) for x in value.split(',') if
                x.strip().isdigit()]

    @api.onchange(
        'is_set_default_value', 'model_field_id',
        'default_value_selection_id', 'default_value_many2one_id',
        'default_value_m2m_ids',
    )
    def _onchange_model_field(self):
        self._validate_model_field()

    @api.constrains(
        'is_set_default_value', 'model_field_id',
        'default_value_selection_id', 'default_value_many2one_id',
        'default_value_m2m_ids',
    )
    def _check_model_field(self):
        self._validate_model_field()

    def _validate_model_field(self):
        for rec in self:
            if not rec.is_set_default_value or not rec.model_field_id:
                continue
            ttype = rec.model_field_id.ttype

            if ttype == 'selection' and rec.default_value_selection_id:
                if (rec.default_value_selection_id.field_id !=
                        rec.model_field_id):
                    raise ValidationError(_(
                        "The selected value does not belong to field %s."
                    ) % rec.model_field_id.name)

            if ttype == 'many2one' and rec.default_value_many2one_id:
                comodel = rec.model_field_id.relation
                if comodel and not self.env[comodel].browse(
                        rec.default_value_many2one_id
                ).exists():
                    raise ValidationError(_(
                        "The record with ID %(record_id)s does "
                        "not exist in model %(model)s."
                    ) % {
                        'record_id': rec.default_value_many2one_id,
                        'model': comodel,
                        })

    def _kw_check_eval_source_access(self, vals_list):
        if self.env.user.has_group('base.group_system'):
            return
        for vals in vals_list:
            if _kw_has_meaningful_value(vals.get('eval_source')):
                raise AccessError(_(
                    'Only System administrators can set the eval '
                    'source of a custom endpoint field.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._kw_check_eval_source_access(vals_list)
        records = super().create(vals_list)
        # kw: checked on the created records, because endpoint_id and
        # eval_source may come from default_* context keys, not from vals
        if not self.env.is_superuser():
            records._kw_check_eval_source_access(
                [{'eval_source': rec.eval_source} for rec in records.sudo()])
        records.endpoint_id._kw_check_privileged_access()
        return records

    def write(self, vals):
        self._kw_check_eval_source_access([vals])
        endpoints = self.endpoint_id
        if vals.get('endpoint_id'):
            endpoints |= endpoints.browse(vals['endpoint_id'])
        endpoints._kw_check_privileged_access()
        return super().write(vals)

    def unlink(self):
        self.endpoint_id._kw_check_privileged_access()
        return super().unlink()

    @api.private
    def kw_match_field(self):
        self.ensure_one()
        if self.match_field:
            return self.match_field
        if self.data_endpoint_id and self.data_endpoint_id.model_id_field:
            return self.data_endpoint_id.model_id_field
        return 'id'

    def _compute_outbound_name(self):
        for obj in self:
            obj.outbound_name = \
                obj.outbound_api_name or obj.model_field_id.name

    def _inverse_outbound_name(self):
        for obj in self:
            obj.outbound_api_name = obj.outbound_name

    def _compute_inbound_name(self):
        for obj in self:
            obj.inbound_name = \
                obj.inbound_api_name or obj.model_field_id.name

    def _inverse_inbound_name(self):
        for obj in self:
            obj.inbound_api_name = obj.inbound_name

    @api.private
    def api_get_field_value(self, rec, **kw):
        self.ensure_one()
        api_name = self.outbound_name
        if self.endpoint_id.force_response_tz:
            tz = self.endpoint_id.force_response_tz
        elif kw.get('tz'):
            tz = kw.get('tz')
        else:
            tz = 'UTC'
        if self.kind == 'field':
            if self.ttype in ['datetime', ]:
                return {api_name: format_datetime(
                    env=self.env, value=getattr(rec, self.name),
                    tz=tz, dt_format=False, )}
            if self.ttype not in ['many2one', 'many2many', 'one2many']:
                return self.env['kw.api.alien'].api_get_field_value(
                    rec, self.name, api_name, **kw)
            if self.ttype == 'many2one':
                return {api_name: self.data_endpoint_id.api_get_record_value(
                    rec=getattr(rec, self.name), tz=tz,
                    relation_display=self.relation_display,
                    relation_display_field=(
                        self.relation_display_field_id.name))}
            return {api_name: self.data_endpoint_id.api_get_data(
                rec=getattr(rec, self.name), tz=tz,
                relation_display=self.relation_display,
                relation_display_field=(
                    self.relation_display_field_id.name))}
        if self.kind == 'eval':
            return {api_name: safe_eval(
                self.sudo().eval_source, {
                    'env': self.env,
                    'model': self.env[self.endpoint_id.model_id.model],
                    'record': rec,
                    'time': safe_eval_time,
                    'datetime': safe_eval_datetime,
                    'dateutil': safe_eval_dateutil,
                    'pytz': safe_eval_pytz,
                    'json': safe_eval_json,
                    'float_compare': fields.Float.compare,
                    'round': fields.Float.round,
                    'is_zero': fields.Float.is_zero,
                    'html2text': html2text,
                })}
        return {api_name: False}


class CustomEndpointFieldDefaultM2M(models.Model):
    _name = 'kw.api.custom.endpoint.field.default.m2m'
    _description = 'Default value item for many2many/one2many field'
    _order = 'sequence, id'

    field_id = fields.Many2one(
        comodel_name='kw.api.custom.endpoint.field',
        required=True, ondelete='cascade',
    )
    sequence = fields.Integer(default=10)
    relation_model_id = fields.Many2one(
        comodel_name='ir.model',
        related='field_id.relation_model_id', store=True,
    )
    value_ref = fields.Reference(
        selection='_selection_reference_models',
    )

    @api.model
    def _selection_reference_models(self):
        models_data = self.env['ir.model'].sudo().search([])
        return [(m.model, m.name) for m in models_data]

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        # kw: field_id may come from the default_field_id context key
        records.field_id.endpoint_id._kw_check_privileged_access()
        return records

    def write(self, vals):
        fields_ = self.field_id
        if vals.get('field_id'):
            fields_ |= fields_.browse(vals['field_id'])
        fields_.endpoint_id._kw_check_privileged_access()
        return super().write(vals)

    def unlink(self):
        self.field_id.endpoint_id._kw_check_privileged_access()
        return super().unlink()
