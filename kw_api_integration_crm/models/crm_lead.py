import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Lead(models.Model):
    _name = 'crm.lead'
    _inherit = ['kw.api.model.mixin', 'crm.lead']

    def kw_api_get_record_value(self):
        self.ensure_one()
        return {
            'id': self.id,
            'name': self.name,
            'partner_id': self.partner_id.kw_api_get_short_value(),
            'active': self.active,
            'date_action_last': self.date_action_last,
            'email_from': self.email_from,
            'website': self.website,
            'team_id': self.team_id.kw_api_get_short_value(),
            'kanban_state': self.kanban_state,
            'description': self.description,
            'contact_name': self.contact_name,
            'partner_name': self.partner_name,
            'type': self.type,
            'priority': self.priority,
            'date_closed': self.date_closed,
            'stage_id': self.stage_id.kw_api_get_short_value(),
            'user_id': self.user_id.kw_api_get_short_value(),
            'referred': self.referred,
            'date_open': self.date_open,
            'day_open': self.day_open,
            'day_close': self.day_close,
            'date_last_stage_update': self.date_last_stage_update,
            'date_conversion': self.date_conversion,
            'probability': self.probability,
            'automated_probability': self.automated_probability,
            'is_automated_probability': self.is_automated_probability,
            'phone_state': self.phone_state,
            'email_state': self.email_state,
            'prorated_revenue': self.prorated_revenue,
            'expected_revenue': self.expected_revenue,
            'date_deadline': self.date_deadline,
            'color': self.color,
            'partner_is_blacklisted': self.partner_is_blacklisted,
            'company_currency': self.company_currency.kw_api_get_short_value(),
            'user_email': self.user_email,
            'user_login': self.user_login,
            'street': self.street,
            'street2': self.street2,
            'zip': self.zip,
            'city': self.city,
            'state_id': self.state_id.id,
            'country_id': self.country_id.kw_api_get_short_value(),
            'lang_id': self.lang_id.kw_api_get_short_value(),
            'phone': self.phone,
            'mobile': self.mobile,
            'function': self.function,
            'company_id': self.company_id.kw_api_get_short_value(),
            'meeting_count': self.meeting_count,
        }
