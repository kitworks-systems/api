import logging

from odoo import http
from odoo.addons.web.controllers.binary import Binary
from odoo.http import request

from ..core.auth import KwApiAuth
from ..core.dispatcher import kw_api_route
from ..core.exceptions import KwApiError

_logger = logging.getLogger(__name__)

content_route = [
    '/kw_api/image/<string:model>/<int:img_id>/<string:field>',
    '/kw_api/image/<string:model>/<int:img_id>/<string:field>/<string:unique>',
    '/kw_api/image/<int:img_id>',
    '/kw_api/image/<int:img_id>/<string:filename>',
    '/kw_api/image/<int:img_id>-<string:unique>',
    '/kw_api/image/<int:img_id>-<string:unique>/<string:filename>',
]

ATTACHMENT_LOG_SOURCE = 'kw_api.log_source_attachment'


class AttachmentController(http.Controller):

    @kw_api_route(route=content_route, kw_get_json=False,
                  kw_log_source=ATTACHMENT_LOG_SOURCE, )
    def content_image(self, ctx, model='ir.attachment', field='raw',
                      img_id=None, **kw):
        self.check_api_key(ctx)
        if model == 'ir.attachment':
            domain = [('id', '=', img_id)]
        else:
            domain = [('res_id', '=', img_id), ('res_model', '=', model),
                      ('res_field', '=', field), ]
        attachment = request.env['ir.attachment'].sudo().search(
            domain, limit=1, order='create_date DESC')
        if not attachment:
            raise KwApiError('file_error', 'No file with this id')
        res = Binary.content_common(
            request, id=attachment.id, filename=attachment.name,
            filename_field='name',
            access_token=attachment.generate_access_token()[0])
        res.headers['Content-Disposition'] = \
            'attachment; %s' % request.env['ir.http'].sudo()._slugify_one(
                attachment.name)
        return res

    @kw_api_route(route='/kw_api/attachment', methods=['POST'],
                  kw_get_json=False, kw_log_source=ATTACHMENT_LOG_SOURCE, )
    def post_file(self, ctx, **kw):
        self.check_api_key(ctx)
        file = ctx.get_param_by_name(kw, 'file')
        name = str(file.filename)
        attachment = request.env['ir.attachment'].sudo().create({
            'name': name, 'raw': file.read()})
        file_url = request.httprequest.host_url[:-1] + attachment.local_url
        data = {'fileUrl': file_url, 'id': attachment.id,
                'originalFileName': name, 'sizeKb': attachment.file_size, }
        return ctx.response.ok(data)

    @kw_api_route(route='/kw_api/attachment/<int:file_id>', methods=['GET'],
                  kw_get_json=False, kw_log_source=ATTACHMENT_LOG_SOURCE, )
    def get_file(self, ctx, file_id, **kw):
        self.check_api_key(ctx)
        attachment = request.env['ir.attachment'].sudo().search(
            [('id', '=', file_id)], limit=1)
        if not attachment.id:
            raise KwApiError(
                'file_error', 'File with FileID is missing from the system')
        file_url = request.httprequest.host_url[:-1] + attachment.local_url
        # kw: keeps the pre-20.0 wire format of fileData, which was
        # str() of the base64 bytes, i.e. "b'<base64>'"
        file_data = str(attachment.raw.to_base64().encode())
        return ctx.response.ok(
            {'fileUrl': file_url, 'fileData': file_data})

    @staticmethod
    def check_api_key(ctx):
        api_key_attachment_required = request.env[
            'ir.config_parameter'].sudo().get_bool(
                'kw_api.kw_api_key_attachment_required')
        if not api_key_attachment_required:
            return
        ctx.routing['kw_api_key'] = True
        ctx.auth = KwApiAuth.resolve(request, ctx.routing)
        ctx.logger.update({'login': ctx.auth.login})
        ctx.require_api_key()
