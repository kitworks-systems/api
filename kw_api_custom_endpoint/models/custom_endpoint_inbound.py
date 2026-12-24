import re

import psycopg2
from psycopg2.errors import NotNullViolation

from odoo import api, models
from odoo.exceptions import ValidationError

from odoo.addons.kw_api.core.exceptions import KwApiError

from .custom_endpoint import (
    INBOUND_CONTROL_KEYS, MAX_INBOUND_DEPTH, RELATION_TTYPES)


# Matches a full "data:" URI: data:[<mediatype>][;base64],<data>
DATA_URI_RE = re.compile(r'^data:([^,]*),(.*)$', re.IGNORECASE | re.DOTALL)
HTTP_URL_RE = re.compile(r'^https?://', re.IGNORECASE)


def _kw_data_uri_base64_payload(value):
    """Return the base64 payload of a ``data:`` URI, or ``None`` when
    ``value`` is not a base64-encoded ``data:`` URI.

    ``None`` is returned both when ``value`` is not a ``data:`` URI at
    all and when it is a ``data:`` URI without an explicit ``;base64``
    marker (e.g. a plain-text data URI). The latter case is treated the
    same as any other opaque string and left untouched by the caller:
    guessing a non-base64 encoding is out of scope, and downstream
    write() still rejects invalid binary content the same way it
    already does for arbitrary bad strings.
    """
    match = DATA_URI_RE.match(value)
    if not match:
        return None
    meta, payload = match.groups()
    parts = meta.split(';')
    if parts[-1].strip().lower() != 'base64':
        return None
    return payload


class CustomEndpoint(models.Model):
    _inherit = 'kw.api.custom.endpoint'

    def _kw_inbound_field_by_name(self):
        self.ensure_one()
        return {f.name: f for f in self.field_ids}

    def _kw_missing_required(self, comodel, vals, skip=()):
        required = []
        for name, f in comodel._fields.items():
            if name in skip or name in vals:
                continue
            if not getattr(f, 'required', False):
                continue
            if getattr(f, 'related', None) or getattr(f, 'compute', None):
                continue
            required.append(name)
        if not required:
            return []
        defaults = comodel.default_get(required)
        return [n for n in required if not defaults.get(n)]

    def _kw_assert_required(self, comodel, vals, skip=()):
        missing = self._kw_missing_required(comodel, vals, skip=skip)
        if missing:
            raise KwApiError(
                'validation_error',
                'Missing required fields: %s' % ', '.join(sorted(missing)),
                http_status=422)

    def _kw_prepare_inbound_binary(self, value):
        if not isinstance(value, str):
            return value
        payload = _kw_data_uri_base64_payload(value)
        if payload is not None:
            return payload
        if HTTP_URL_RE.match(value):
            raise KwApiError(
                'validation_error',
                'Fetching binary data from a URL is not supported for '
                'security reasons; send a "data:" URI '
                '(data:<mediatype>;base64,<payload>) or a raw base64 '
                'string instead',
                http_status=422)
        return value

    def _kw_map_inbound_vals(self, ep_field, comodel, raw, depth,
                             owner=None):
        data_ep = ep_field.data_endpoint_id if ep_field else False
        if not data_ep:
            match_field = ep_field.kw_match_field() if ep_field else 'id'
            allowed_keys = set(INBOUND_CONTROL_KEYS) | {match_field}
            extra_keys = set(raw) - allowed_keys
            if extra_keys:
                raise KwApiError(
                    'validation_error',
                    'Fields %s on %s are not writable without a data '
                    'endpoint config' % (
                        ', '.join(sorted(extra_keys)), comodel._name),
                    http_status=422)
            if match_field in raw \
                    and match_field not in INBOUND_CONTROL_KEYS:
                return {match_field: raw[match_field]}
            return {}
        vals = {}
        for tech, inbound in data_ep.api_get_inbound_field_pairs(comodel):
            if inbound in raw:
                vals[tech] = raw[inbound]
        return data_ep._kw_prepare_inbound_data(
            comodel, vals, depth=depth + 1, owner=owner)

    def _kw_resolve_one(self, comodel, ep_field, mode, match_value, vals,
                        search_map):
        find_modes = ('find_or_create', 'find_update_or_create', 'link')
        if mode in find_modes and match_value is not None:
            found_id = search_map.get(match_value)
            if found_id:
                if mode == 'find_update_or_create' and vals:
                    comodel.browse(found_id).write(vals)
                return found_id
        if mode in ('create', 'find_or_create', 'find_update_or_create'):
            self._kw_assert_can_create(ep_field, comodel)
            self._kw_assert_required(comodel, vals)
            return comodel.create(vals).id
        raise KwApiError(
            'validation_error',
            'Cannot resolve %s reference (mode=%s)' % (comodel._name, mode),
            http_status=422)

    def _kw_assert_can_create(self, ep_field, comodel):
        if not (ep_field and ep_field.data_endpoint_id):
            raise KwApiError(
                'validation_error',
                'Inline create of %s requires a data endpoint config'
                % comodel._name,
                http_status=422)

    @staticmethod
    def _kw_match_value(line, match_field, vals):
        if match_field in line:
            return line[match_field]
        return vals.get(match_field)

    @staticmethod
    def _kw_search_map(comodel, match_field, values):
        keys = [v for v in values if v is not None]
        if not keys:
            return {}
        result = {}
        for rec in comodel.search([(match_field, 'in', keys)]):
            result.setdefault(rec[match_field], rec.id)
        return result

    def _kw_resolve_m2o(self, comodel, ep_field, value, depth):
        mode = ep_field.inbound_relation_mode if ep_field else 'link_update'
        match_field = ep_field.kw_match_field() if ep_field else 'id'
        if value in (None, False, ''):
            return False
        if isinstance(value, int):
            return value
        if isinstance(value, dict):
            if value.get('id'):
                return value['id']
            vals = self._kw_map_inbound_vals(ep_field, comodel, value, depth)
            match_value = self._kw_match_value(value, match_field, vals)
        else:
            vals = {match_field: value}
            match_value = value
        search_map = self._kw_search_map(comodel, match_field, [match_value])
        return self._kw_resolve_one(
            comodel, ep_field, mode, match_value, vals, search_map)

    def _kw_resolve_lines(self, comodel, ep_field, mode, match_field, value,
                          depth):
        prepared = []
        for line in value:
            if isinstance(line, int):
                prepared.append((line, None, None))
                continue
            if not isinstance(line, dict):
                continue
            if line.get('id'):
                prepared.append((line['id'], None, None))
                continue
            vals = self._kw_map_inbound_vals(ep_field, comodel, line, depth)
            match_value = self._kw_match_value(line, match_field, vals)
            prepared.append((None, match_value, vals))
        search_map = self._kw_search_map(
            comodel, match_field,
            [mv for rec_id, mv, _ in prepared if rec_id is None])
        ids = []
        for rec_id, match_value, vals in prepared:
            if rec_id is not None:
                ids.append(rec_id)
            else:
                ids.append(self._kw_resolve_one(
                    comodel, ep_field, mode, match_value, vals, search_map))
        return ids

    def _kw_resolve_m2m(self, comodel, ep_field, value, depth):
        if not isinstance(value, list):
            return value
        mode = ep_field.inbound_relation_mode if ep_field else 'link_update'
        match_field = ep_field.kw_match_field() if ep_field else 'id'
        if all(isinstance(v, int) for v in value):
            return [(6, 0, value)]
        resolve_mode = 'find_or_create' if mode == 'sync' else mode
        ids = self._kw_resolve_lines(
            comodel, ep_field, resolve_mode, match_field, value, depth)
        if mode == 'sync':
            return [(6, 0, ids)]
        return [(4, i) for i in ids]

    def _kw_o2m_sync_drops(self, comodel, odoo_field, target, seen):
        inverse_field = comodel._fields.get(odoo_field.inverse_name)
        drop_op = 2 if inverse_field is not None and getattr(
            inverse_field, 'required', False) else 3
        return [(drop_op, rec.id) for rec in target[odoo_field.name]
                if rec.id not in seen]

    def _kw_resolve_o2m(self, comodel, odoo_field, ep_field, value, depth,
                        target, owner=None):
        """Turn one2many lines into commands.

        ``target`` is the record the request writes. ``owner`` is the
        parent line of nested lines when it was given by id: it only
        tells which line ids may be used, so matching by the match field
        and the sync mode do not touch the other lines of that parent.
        """
        if not isinstance(value, list):
            return value
        mode = ep_field.inbound_relation_mode if ep_field else 'link_update'
        existing = target[odoo_field.name] if target else comodel.browse()
        own_lines = owner[odoo_field.name] if owner else existing
        commands = []
        for line in value:
            if not isinstance(line, dict):
                continue
            line_id = line.get('id')
            if line_id:
                self._kw_assert_own_line(comodel, own_lines, line_id)
            if line.get('_delete') and line_id:
                commands.append((2, line_id))
                continue
            if line.get('_unlink') and line_id:
                commands.append((3, line_id))
                continue
            commands.append(self._kw_o2m_write_command(
                comodel, odoo_field, ep_field, line, depth, existing, mode))
        if mode == 'sync' and target:
            commands += self._kw_o2m_sync_drops(
                comodel, odoo_field, target,
                [command[1] for command in commands if command[0] == 1])
        return commands

    def _kw_o2m_write_command(self, comodel, odoo_field, ep_field, line,
                              depth, existing, mode):
        """Return the update or create command of a one2many line.

        The line id, if any, must be already checked by the caller.
        """
        match_field = ep_field.kw_match_field() if ep_field else 'id'
        line_id = line.get('id')
        vals = self._kw_map_inbound_vals(
            ep_field, comodel, line, depth,
            owner=comodel.browse(line_id) if line_id else None)
        rec_id = line_id or self._kw_o2m_find(
            existing, mode, match_field, line, vals)
        if rec_id:
            return (1, rec_id, vals)
        self._kw_assert_can_create(ep_field, comodel)
        self._kw_assert_required(
            comodel, vals, skip={odoo_field.inverse_name})
        return (0, 0, vals)

    @staticmethod
    def _kw_assert_own_line(comodel, existing, rec_id):
        """Refuse a one2many line id that does not belong to the record.

        Odoo applies update, delete and unlink commands to any id of the
        comodel, so the check must happen before a command is built.
        """
        if rec_id not in existing.ids:
            raise KwApiError(
                'validation_error',
                'Related %s id %s is not part of this record'
                % (comodel._name, rec_id),
                http_status=422)

    def _kw_o2m_find(self, existing, mode, match_field, line, vals):
        if mode not in ('find_or_create', 'find_update_or_create', 'sync'):
            return False
        match_value = self._kw_match_value(line, match_field, vals)
        if match_value is None:
            return False
        return existing.filtered_domain(
            [(match_field, '=', match_value)])[:1].id

    def _kw_prepare_inbound_data(self, model, data, depth=0, target=None,
                                 owner=None):
        if depth > MAX_INBOUND_DEPTH:
            raise KwApiError(
                'validation_error', 'Inbound relation nesting too deep',
                http_status=422)
        ep_fields = self._kw_inbound_field_by_name()
        for key in list(data.keys()):
            odoo_field = model._fields.get(key)
            if not odoo_field:
                continue
            if odoo_field.type == 'binary':
                data[key] = self._kw_prepare_inbound_binary(data[key])
                continue
            if odoo_field.type not in RELATION_TTYPES:
                continue
            ep_field = ep_fields.get(key)
            comodel = model.env[odoo_field.comodel_name]
            if odoo_field.type == 'many2one':
                data[key] = self._kw_resolve_m2o(
                    comodel, ep_field, data[key], depth)
            elif odoo_field.type == 'many2many':
                data[key] = self._kw_resolve_m2m(
                    comodel, ep_field, data[key], depth)
            else:
                data[key] = self._kw_resolve_o2m(
                    comodel, odoo_field, ep_field, data[key], depth, target,
                    owner=owner)
        for field in self.field_ids:
            if field.is_set_default_value and field.name not in data:
                data[field.name] = field.get_default_value()
        return data

    @api.private
    def change(self, ctx, obj_id=False, **kw):
        self.ensure_one()
        self._kw_assert_required_params(kw)
        if self.kind == 'code':
            self.validate_request_body(ctx)
            return self._exec_code_snippet(ctx, obj_id=obj_id, **kw)
        if self.kind == 'function':
            return self.response(ctx, obj_id, **kw)
        self.validate_request_body(ctx)
        m = self.env[self.model_id.model].with_user(self.api_user_id(ctx))
        data = ctx.get_data_fields_by_name(
            self.api_get_inbound_field_pairs(m))
        try:
            if obj_id:
                obj_id = self._kw_resolve_by_id(m, obj_id)
                if not obj_id:
                    raise KwApiError('data_error', 'Wrong ID')
                data = self._kw_prepare_inbound_data(m, data, target=obj_id)
                obj_id.write(data)
            else:
                data = self._kw_prepare_inbound_data(m, data)
                self._kw_assert_required(m, data)
                obj_id = m.create(data)
        except KwApiError:
            raise
        except ValidationError as e:
            self._cr.rollback()
            raise KwApiError(
                'validation_error', str(e), http_status=422) from e
        except NotNullViolation as e:
            self._cr.rollback()
            col = getattr(getattr(e, 'diag', None), 'column_name', None)
            msg = 'Missing required field: %s' % col if col else str(e)
            raise KwApiError(
                'validation_error', msg, str(e), http_status=422) from e
        except psycopg2.IntegrityError as e:
            self._cr.rollback()
            raise KwApiError('data_error', 'Data integrity error', str(e))
        except Exception as e:
            self._cr.rollback()
            raise KwApiError(
                'data_error', 'Unexpected error while saving data', str(e))
        return self.data_response(ctx, obj_id, paginate=False)
