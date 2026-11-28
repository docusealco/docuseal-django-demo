from django.conf import settings


def docuseal(request):
    return {
        'docuseal': {
            'is_configured': bool(settings.DOCUSEAL_API_KEY and settings.DOCUSEAL_USER_EMAIL),
            'builder_script_url': f'{settings.DOCUSEAL_EMBED_URL}/js/builder.js',
            'form_script_url': f'{settings.DOCUSEAL_EMBED_URL}/js/form.js',
        },
    }
