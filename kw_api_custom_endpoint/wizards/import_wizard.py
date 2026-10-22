import json

from odoo import models, fields
from odoo.exceptions import UserError


class ImportWizard(models.TransientModel):
    _name = 'kw.api.custom.endpoint.import.wizard'
    _description = 'Import API custom endpoints'

    file = fields.Binary(
        string='JSON file', required=True)
    filename = fields.Char()
    mode = fields.Selection(
        selection=[('upsert', 'Update existing by API name'),
                   ('create', 'Create new only')],
        default='upsert', required=True)
    result_summary = fields.Text(
        readonly=True)

    def action_import(self):
        self.ensure_one()
        try:
            raw = self.file.content
            entries = json.loads(raw.decode('utf-8'))
        except (ValueError, TypeError) as e:
            raise UserError(
                self.env._('Invalid JSON file: %s', e)) from e
        if isinstance(entries, dict):
            entries = [entries]
        if not isinstance(entries, list):
            raise UserError(self.env._('Expected a JSON array of endpoints'))
        result = self.env['kw.api.custom.endpoint']._kw_import_endpoints(
            entries, mode=self.mode)
        summary = self.env._(
            'Created: %(c)s, Updated: %(u)s',
            c=result['created'], u=result['updated'])
        if result['skipped']:
            summary += '\n' + self.env._('Skipped:') + '\n' + '\n'.join(
                result['skipped'])
        self.result_summary = summary
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }
