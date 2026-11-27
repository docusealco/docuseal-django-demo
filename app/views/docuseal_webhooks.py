import hmac
import json
from datetime import datetime, timezone

from django.http import HttpResponse
from django.utils import timezone as django_timezone

from app import docuseal_utils
from app.models import DocusealSubmission, DocusealSubmitter

COLUMNS = {
    'form.viewed': 'opened_at',
    'form.started': 'started_at',
    'form.declined': 'declined_at',
    'form.completed': 'completed_at',
}


def create(request):
    secret = docuseal_utils.WEBHOOK_SECRET
    header = request.headers.get('X-Webhook-Secret', '')

    if not secret.strip() or not hmac.compare_digest(header.encode(), secret.encode()):
        return HttpResponse(status=401)

    try:
        params = json.loads(request.body)
    except ValueError:
        return HttpResponse(status=400)

    event_type = params.get('event_type') if isinstance(params, dict) else None
    data = params.get('data') if event_type else None
    data = data if isinstance(data, dict) else {}

    if event_type == 'submission.expired':
        expire_submission(data)
    elif isinstance(event_type, str) and event_type in COLUMNS:
        update_submitter(data, COLUMNS[event_type])

    return HttpResponse()


def expire_submission(data):
    submission = find_by_docuseal_id(DocusealSubmission, data.get('id'))

    if submission:
        submission.expired_at = time(data.get('expire_at'))
        submission.save()


def update_submitter(data, column):
    submitter = find_by_docuseal_id(DocusealSubmitter, data.get('id'))

    if not submitter or getattr(submitter, column) is not None:
        return

    setattr(submitter, column, time(data.get(column)))
    submitter.save()

    submission = submitter.docuseal_submission

    if all(item.completed for item in submission.submitters):
        submission.completed_at = submitter.completed_at
        submission.save()


def find_by_docuseal_id(model, id):
    if type(id) is int or (isinstance(id, str) and id.isdecimal() and len(id) < 10):
        return model.objects.filter(docuseal_id=id).first()


def time(value):
    if not value:
        return django_timezone.now()

    try:
        value = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None

    return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value
