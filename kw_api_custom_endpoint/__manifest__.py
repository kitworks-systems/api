{
    'name': 'Custom API controller',
    'version': '19.0.2.15.0',
    'license': 'LGPL-3',
    'category': 'Extra Tools',

    'author': 'Kitworks Systems',
    'website': 'https://kitworks.systems/',

    'images': [
        'static/description/cover.png',
        'static/description/icon.png',
    ],

    'depends': [
        'kw_api',
    ],

    'external_dependencies': {
        'python': ['html2text', ],
    },

    'data': [
        'security/ir.model.access.csv',

        'views/api_key_views.xml',
        'views/custom_endpoint_views.xml',
        'wizards/import_wizard_views.xml',
    ],

    'installable': True,
}
