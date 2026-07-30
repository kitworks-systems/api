import json
import math
import re

from lxml import etree

from odoo.http import Response
from odoo.tools import json as json_tools

from ..tools import str2bool

XML_TAG_RE = re.compile(r'[^a-zA-Z0-9_.-]')


def xml_tag(key):
    tag = XML_TAG_RE.sub('_', str(key))
    if not tag or not (tag[0].isalpha() or tag[0] == '_'):
        tag = 'item_%s' % tag
    return tag


def append_xml_value(node, value):
    if isinstance(value, dict):
        for key, item in value.items():
            child = etree.SubElement(node, xml_tag(key))
            append_xml_value(child, item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            child = etree.SubElement(node, 'item')
            append_xml_value(child, item)
    elif value is None or value is False:
        node.text = ''
    else:
        node.text = str(value)


class KwApiResponse:

    def __init__(self, env, fmt='json'):
        self.env = env
        self.fmt = fmt if fmt in ('json', 'xml') else 'json'

    def _param(self, key):
        return self.env['ir.config_parameter'].sudo().get_param(key)

    def _build(self, payload, status):
        if self.fmt == 'xml':
            root = etree.Element('response')
            append_xml_value(root, payload)
            body = etree.tostring(
                root, xml_declaration=True, encoding='UTF-8')
            return Response(
                body, status=status,
                content_type='application/xml; charset=utf-8')
        body = json.dumps(
            payload, default=json_tools.json_default,
            ensure_ascii=str2bool(self._param('kw_api.kw_api_ensure_ascii')))
        return Response(
            body, status=status,
            content_type='application/json; charset=utf-8')

    def ok(self, data, status=200):
        if str2bool(self._param('kw_api.kw_api_user_result_wrapper')):
            data = {'result': data}
        return self._build(data, status)

    def error(self, code, message, status=400):
        if status == 401:
            return self._build({'code': code, 'message': message}, status)
        response = self._build(
            {'error': {'code': code, 'message': message}}, status)
        if status == 429:
            response.headers['Retry-After'] = '60'
        return response

    def from_kw_error(self, exc):
        return self.error(exc.code, exc.user_message, exc.http_status)

    def paginated(self, records, page_index, page_size, domain=None,
                  serializer=None):
        if domain is None:
            domain = [('id', 'in', records.ids)]
        total = records.search_count(domain)
        page = records.search(
            domain, offset=page_index * page_size, limit=page_size)
        if serializer:
            content = serializer(page)
        else:
            content = [{'id': rec.id} for rec in page]
        total_pages = math.ceil(total / page_size) if page_size else 0
        return self.ok({
            'content': content,
            'totalElements': total,
            'totalPages': total_pages,
            'numberOfElements': len(content),
            'number': page_index,
            'last': page_index >= total_pages - 1, })
