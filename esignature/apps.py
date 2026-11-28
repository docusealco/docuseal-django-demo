from django.apps import AppConfig
from django.conf import settings


class EsignatureConfig(AppConfig):
    name = 'esignature'
    default_auto_field = 'django.db.models.BigAutoField'

    def ready(self):
        from docuseal import docuseal

        docuseal.key = settings.DOCUSEAL_API_KEY
        docuseal.url = settings.DOCUSEAL_API_URL
