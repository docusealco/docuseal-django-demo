import base64
import hashlib
import hmac
import time
from datetime import timedelta
from pathlib import PurePath

import jwt
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from docuseal import docuseal

from esignature.models import DocusealSubmission, DocusealSubmitter, DocusealTemplate

TOKEN_TTL = timedelta(hours=5)
SUBMISSION_TTL = timedelta(days=30)
WEBHOOK_SIGNATURE_TOLERANCE = timedelta(minutes=5)


def builder_token(account, docuseal_template):
    return sign_token(
        {
            'user_email': settings.DOCUSEAL_USER_EMAIL,
            'integration_email': account.email,
            'template_id': docuseal_template.docuseal_id,
        }
    )


def form_token(docuseal_submitter):
    return sign_token({'slug': docuseal_submitter.slug, 'preview': True})


def template_preview_token(docuseal_template, role=None):
    payload = {'slug': docuseal_template.slug, 'dry_run': True}

    if role:
        payload['role'] = role

    return sign_token(payload)


def sign_token(payload):
    expires_at = int(time.time() + TOKEN_TTL.total_seconds())

    return jwt.encode({**payload, 'exp': expires_at}, settings.DOCUSEAL_API_KEY, 'HS256')


def valid_webhook_signature(header, body):
    timestamp, _, signature = (header or '').partition('.')

    if not timestamp.isdigit() or not signature:
        return False

    if abs(time.time() - int(timestamp)) > WEBHOOK_SIGNATURE_TOLERANCE.total_seconds():
        return False

    expected = hmac.new(
        settings.DOCUSEAL_WEBHOOK_HMAC_SECRET.encode(), f'{timestamp}.'.encode() + body, hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected.encode(), signature.encode())


def form_url(docuseal_submitter):
    return f'https://{settings.DOCUSEAL_HOST}/s/{docuseal_submitter.slug}'


def template_form_url(docuseal_template):
    return f'https://{settings.DOCUSEAL_HOST}/d/{docuseal_template.slug}'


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
        name=name.strip() if name and name.strip() else PurePath(files[0].name).stem,
        reusable=reusable,
    )

    template = docuseal.create_template_from_pdf(
        {
            'name': docuseal_template.name,
            'folder_name': account.name,
            'external_id': docuseal_template.external_id,
            'shared_link': False,
            'documents': [{'name': file.name, 'file': base64.b64encode(file.read()).decode()} for file in files],
        }
    )

    docuseal_template.docuseal_id = template['id']
    docuseal_template.slug = template['slug']
    docuseal_template.roles = [submitter['name'] for submitter in template['submitters']]
    docuseal_template.save()

    return docuseal_template


def archive_template(docuseal_template):
    docuseal.archive_template(docuseal_template.docuseal_id)

    with transaction.atomic():
        docuseal_template.events.update(docuseal_template=None, updated_at=timezone.now())
        docuseal_template.archive()


def archive_submission(docuseal_submission):
    docuseal.archive_submission(docuseal_submission.docuseal_id)


def create_submission(docuseal_template, submitters, send_email=False, message=None):
    docuseal_submitters = [
        DocusealSubmitter(name=attrs['name'], email=attrs.get('email', ''), role=attrs.get('role', ''))
        for attrs in submitters
    ]
    params = {
        'template_id': docuseal_template.docuseal_id,
        'send_email': send_email,
        'submitters': [
            {**attrs, 'external_id': docuseal_submitter.external_id}
            for attrs, docuseal_submitter in zip(submitters, docuseal_submitters, strict=True)
        ],
        'expire_at': (timezone.now() + SUBMISSION_TTL).strftime('%Y-%m-%d %H:%M:%S UTC'),
    }

    if message:
        params['message'] = message

    submission = docuseal.create_submission(params)
    created = {item['external_id']: item for item in submission['submitters']}

    with transaction.atomic():
        docuseal_submission = DocusealSubmission.objects.create(
            account=docuseal_template.account, docuseal_template=docuseal_template, docuseal_id=submission['id']
        )

        for docuseal_submitter in docuseal_submitters:
            docuseal_submitter.docuseal_submission = docuseal_submission
            docuseal_submitter.docuseal_id = created[docuseal_submitter.external_id]['id']
            docuseal_submitter.slug = created[docuseal_submitter.external_id]['slug']
            docuseal_submitter.save()

    return docuseal_submission
