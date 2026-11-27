import os

from django.core.management.commands.runserver import Command as Runserver


class Command(Runserver):
    default_port = os.environ.get('PORT') or '8000'
