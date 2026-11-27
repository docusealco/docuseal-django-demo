import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / '.env')

SECRET_KEY = os.environ['SECRET_KEY']
DEBUG = os.environ.get('DEBUG', '').lower() == 'true'
ALLOWED_HOSTS = ['*']
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

INSTALLED_APPS = ['app']

MIDDLEWARE = [
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'app.middleware.RescueMiddleware',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'
APPEND_SLASH = False

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'APP_DIRS': True,
        'OPTIONS': {
            'builtins': ['django.templatetags.static', 'app.templatetags.app_tags'],
            'context_processors': ['django.template.context_processors.request'],
        },
    },
]

DATABASE_URL = urlparse(os.environ.get('DATABASE_URL') or 'postgresql:///esignature_django_demo')

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': unquote(DATABASE_URL.path.removeprefix('/')),
        'USER': unquote(DATABASE_URL.username or ''),
        'PASSWORD': unquote(DATABASE_URL.password or ''),
        'HOST': DATABASE_URL.hostname or '',
        'PORT': DATABASE_URL.port or '',
    },
}

# Timestamps are stored as UTC in columns without a time zone, as Rails does.
USE_TZ = False
TIME_ZONE = 'UTC'
USE_I18N = False

SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

CSRF_USE_SESSIONS = True
CSRF_HEADER_NAME = 'HTTP_X_CSRF_TOKEN'
CSRF_FAILURE_VIEW = 'app.helpers.csrf_failure'

STATIC_URL = '/assets/'
WHITENOISE_ROOT = BASE_DIR / 'public'
WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = DEBUG

DOCUSEAL_API_KEY = os.environ.get('DOCUSEAL_API_KEY') or None
DOCUSEAL_USER_EMAIL = os.environ.get('DOCUSEAL_USER_EMAIL') or None
DOCUSEAL_HOST = os.environ.get('DOCUSEAL_HOST') or 'docuseal.com'
DOCUSEAL_WEBHOOK_SECRET = os.environ.get('DOCUSEAL_WEBHOOK_SECRET', '')
