import base64
import logging

from odoo import http
from odoo.addons.web.controllers.binary import Binary
from odoo.http import request

from ..core.auth import KwApiAuth
from ..core.dispatcher import kw_api_route
from ..core.exceptions import KwApiError
from ..tools import str2bool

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
ATTACHMENT_PUBLIC_PARAM = 'kw_api.kw_api_attachment_public'


class AttachmentController(http.Controller):

    @kw_api_route(route=content_route, kw_get_json=False,
                  kw_log_source=ATTACHMENT_LOG_SOURCE,
                  kw_defer_log_body=True, )
    def content_image(self, ctx, model='ir.attachment', field='datas',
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
                  kw_get_json=False, kw_log_source=ATTACHMENT_LOG_SOURCE,
                  kw_defer_log_body=True, )
    def post_file(self, ctx, **kw):
        self.check_api_key(ctx, allow_public=False)
        file = ctx.get_param_by_name(kw, 'file')
        name = str(file.filename)
        file = base64.b64encode(file.read())
        attachment = request.env['ir.attachment'].sudo().create({
            'name': name, 'datas': file})
        file_url = request.httprequest.host_url[:-1] + attachment.local_url
        data = {'fileUrl': file_url, 'id': attachment.id,
                'originalFileName': name, 'sizeKb': attachment.file_size, }
        return ctx.response.ok(data)

    @kw_api_route(route='/kw_api/attachment/<int:file_id>', methods=['GET'],
                  kw_get_json=False, kw_log_source=ATTACHMENT_LOG_SOURCE,
                  kw_defer_log_body=True, )
    def get_file(self, ctx, file_id, **kw):
        self.check_api_key(ctx)
        attachment = request.env['ir.attachment'].sudo().search(
            [('id', '=', file_id)], limit=1)
        if not attachment.id:
            raise KwApiError(
                'file_error', 'File with FileID is missing from the system')
        file_url = request.httprequest.host_url[:-1] + attachment.local_url
        return ctx.response.ok(
            {'fileUrl': file_url, 'fileData': str(attachment.datas)})

    @staticmethod
    def check_api_key(ctx, allow_public=True):
        """Require a valid API key unless public read access is enabled.

        Public access (``kw_api.kw_api_attachment_public``) only opens the
        read routes; uploads always require an API key.

        The routes check the key here, after the dispatcher, so the rate
        limit of the key is enforced here too, and the request body may be
        logged only from here on (kw_defer_log_body).
        """
        if allow_public and str2bool(
                request.env['ir.config_parameter'].sudo().get_param(
                    key=ATTACHMENT_PUBLIC_PARAM)):
            ctx.allow_log_body()
            return
        ctx.routing['kw_api_key'] = True
        ctx.auth = KwApiAuth.resolve(request, ctx.routing)
        ctx.logger.update({'login': ctx.auth.login})
        ctx.require_api_key()
        ctx.enforce_rate_limit()
        ctx.allow_log_body()
