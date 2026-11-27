import base64
import calendar
import time
from datetime import datetime, timezone
from pathlib import PurePath

import jwt
from django.conf import settings
from django.db import transaction
from django.utils import timezone as django_timezone
from docuseal import docuseal
from docuseal._http import ApiError

from app.models import DocusealSubmission, DocusealSubmitter, DocusealTemplate

API_KEY = settings.DOCUSEAL_API_KEY
USER_EMAIL = settings.DOCUSEAL_USER_EMAIL
WEBHOOK_SECRET = settings.DOCUSEAL_WEBHOOK_SECRET
IS_CONFIGURED = bool(API_KEY and USER_EMAIL)

HOST = settings.DOCUSEAL_HOST
IS_CLOUD = HOST in ['docuseal.com', 'docuseal.eu']
API_URL = f'https://api.{HOST}' if IS_CLOUD else f'https://{HOST}/api'
EMBED_HOST = f'cdn.{HOST}' if IS_CLOUD else HOST
BUILDER_SCRIPT_URL = f'https://{EMBED_HOST}/js/builder.js'
FORM_SCRIPT_URL = f'https://{EMBED_HOST}/js/form.js'
FORM_URL = f'https://{HOST}/s'
TEMPLATE_FORM_URL = f'https://{HOST}/d'
BUILDER_CSS = (settings.BASE_DIR / 'app/assets/docuseal/builder.css').read_text()
FORM_CSS = (settings.BASE_DIR / 'app/assets/docuseal/form.css').read_text()

TOKEN_TTL = 5 * 60 * 60

docuseal.key = API_KEY
docuseal.url = API_URL


def one_month_from_now():
    now = datetime.now(timezone.utc)
    year, month = (now.year + 1, 1) if now.month == 12 else (now.year, now.month + 1)

    return now.replace(year=year, month=month, day=min(now.day, calendar.monthrange(year, month)[1]))


def builder_token(account, docuseal_template):
    payload = {
        'user_email': USER_EMAIL,
        'integration_email': account.email,
        'template_id': docuseal_template.docuseal_id,
        'exp': int(time.time()) + TOKEN_TTL,
    }

    return jwt.encode(payload, API_KEY, 'HS256')


def form_token(docuseal_submitter):
    payload = {'slug': docuseal_submitter.slug, 'preview': True, 'exp': int(time.time()) + TOKEN_TTL}

    return jwt.encode(payload, API_KEY, 'HS256')


def signed_document_url(docuseal_submission):
    documents = docuseal.get_submission_documents(docuseal_submission.docuseal_id, {'merge': True})['documents']

    return documents[0]['url'] if documents else None


def audit_log_url(docuseal_submission):
    return docuseal.get_submission(docuseal_submission.docuseal_id)['audit_log_url']


def template_roles(docuseal_template):
    return [submitter['name'] for submitter in docuseal.get_template(docuseal_template.docuseal_id)['submitters']]


def create_template_from_files(account, files, name=None, reusable=True):
    docuseal_template = DocusealTemplate(
        account=account,
        name=name if name and name.strip() else PurePath(files[0].name).stem,
        reusable=reusable,
    )

    template = docuseal.create_template_from_pdf({
        'name': docuseal_template.name,
        'folder_name': account.name,
        'external_id': docuseal_template.external_id,
        'shared_link': False,
        'documents': [{'name': file.name, 'file': base64.b64encode(file.read()).decode()} for file in files],
    })

    docuseal_template.docuseal_id = template['id']
    docuseal_template.slug = template['slug']
    docuseal_template.roles = [submitter['name'] for submitter in template['submitters']]
    docuseal_template.save()

    return docuseal_template


def archive_template(docuseal_template):
    docuseal.archive_template(docuseal_template.docuseal_id)

    for event in docuseal_template.events.all():
        event.docuseal_template = None
        event.save()

    docuseal_template.archived_at = django_timezone.now()
    docuseal_template.save()


def archive_submission(docuseal_submission):
    docuseal.archive_submission(docuseal_submission.docuseal_id)


def create_submission(docuseal_template, submitters, send_email=False, message=None):
    docuseal_submission = DocusealSubmission(account=docuseal_template.account, docuseal_template=docuseal_template)
    docuseal_submitters = [
        DocusealSubmitter(name=attrs.get('name'), email=attrs.get('email'), role=attrs.get('role'))
        for attrs in submitters
    ]
    params = {
        'template_id': docuseal_template.docuseal_id,
        'send_email': send_email,
        'message': message,
        'submitters': [
            {**attrs, 'external_id': docuseal_submitter.external_id}
            for attrs, docuseal_submitter in zip(submitters, docuseal_submitters)
        ],
        'expire_at': one_month_from_now().strftime('%Y-%m-%d %H:%M:%S UTC'),
    }

    submission = docuseal.create_submission({key: value for key, value in params.items() if value is not None})

    with transaction.atomic():
        docuseal_submission.docuseal_id = submission['id']
        docuseal_submission.save()

        for docuseal_submitter in docuseal_submitters:
            submitter = next(
                item for item in submission['submitters'] if item['external_id'] == docuseal_submitter.external_id
            )

            docuseal_submitter.docuseal_submission = docuseal_submission
            docuseal_submitter.docuseal_id = submitter['id']
            docuseal_submitter.slug = submitter['slug']
            docuseal_submitter.save()

    return docuseal_submission
