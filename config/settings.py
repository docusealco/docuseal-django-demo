import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / '.env')

SECRET_KEY = os.environ['SECRET_KEY']
DEBUG = os.environ.get('DEBUG', '').lower() == 'true'
ALLOWED_HOSTS = (os.environ.get('ALLOWED_HOSTS') or '*').split(',')
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

INSTALLED_APPS = [
    'whitenoise.runserver_nostatic',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'esignature',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'esignature.middleware.DocusealErrorMiddleware',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'esignature.context_processors.docuseal',
            ],
        },
    },
]

DATABASES = {
    'default': dj_database_url.parse(os.environ.get('DATABASE_URL') or 'postgresql:///esignature_django_demo'),
}

USE_TZ = True
TIME_ZONE = 'UTC'
USE_I18N = False

AUTH_USER_MODEL = 'esignature.Account'
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'events:index'
LOGOUT_REDIRECT_URL = 'login'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 6}},
]

SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

CSRF_FAILURE_VIEW = 'esignature.views.auth.csrf_failure'

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}
WHITENOISE_USE_FINDERS = DEBUG
WHITENOISE_AUTOREFRESH = DEBUG

DOCUSEAL_API_KEY = os.environ.get('DOCUSEAL_API_KEY') or None
DOCUSEAL_USER_EMAIL = os.environ.get('DOCUSEAL_USER_EMAIL') or None
DOCUSEAL_HOST = os.environ.get('DOCUSEAL_HOST') or 'docuseal.com'

if DOCUSEAL_HOST in ('docuseal.com', 'docuseal.eu'):
    DOCUSEAL_API_URL = f'https://api.{DOCUSEAL_HOST}'
    DOCUSEAL_EMBED_URL = f'https://cdn.{DOCUSEAL_HOST}'
else:
    DOCUSEAL_API_URL = f'https://{DOCUSEAL_HOST}/api'
    DOCUSEAL_EMBED_URL = f'https://{DOCUSEAL_HOST}'

DOCUSEAL_WEBHOOK_SECRET = os.environ.get('DOCUSEAL_WEBHOOK_SECRET', '').strip()
DOCUSEAL_WEBHOOK_HMAC_SECRET = os.environ.get('DOCUSEAL_WEBHOOK_HMAC_SECRET', '').strip()
