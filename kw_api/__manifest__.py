{
    'name': 'Kitworks API',
    'version': '18.0.2.5.4',
    'license': 'LGPL-3',
    'category': 'KW API',

    'author': 'Kitworks Systems',
    'website': 'https://kitworks.systems/',

    'images': [
        'static/description/cover.png',
        'static/description/icon.png',
    ],

    'depends': [
        'base',
        'mail',
        'kw_mixin',
        'generic_mixin',
        'kw_http_request_log',
    ],

    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',

        'data/log_sources.xml',

        'views/api_main_menu_views.xml',

        'views/api_token_views.xml',
        'views/api_key_views.xml',
        'views/http_request_log_views.xml',
        'views/res_config_settings_views.xml',
        'views/res_users_views.xml',

        'wizard/api_key_reveal_views.xml',
    ],

    'installable': True,
}
