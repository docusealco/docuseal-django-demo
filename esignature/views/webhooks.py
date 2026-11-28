import hmac
import json
from datetime import UTC, datetime

from django.conf import settings
from django.http import HttpResponse, HttpResponseBadRequest
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from esignature.models import DocusealSubmission, DocusealSubmitter

SUBMITTER_EVENTS = {
    'form.viewed': 'opened_at',
    'form.started': 'started_at',
    'form.declined': 'declined_at',
    'form.completed': 'completed_at',
}


@method_decorator(csrf_exempt, name='dispatch')
class DocusealWebhookView(View):
    def post(self, request, *args, **kwargs):
        secret = settings.DOCUSEAL_WEBHOOK_SECRET
        header = request.headers.get('X-Webhook-Secret', '')

        if not secret.strip() or not hmac.compare_digest(header.encode(), secret.encode()):
            return HttpResponse(status=401)

        try:
            payload = json.loads(request.body)
            event_type, data = payload['event_type'], payload['data']
        except (ValueError, TypeError, KeyError):
            return HttpResponseBadRequest()

        if not isinstance(event_type, str) or not isinstance(data, dict):
            return HttpResponseBadRequest()

        if event_type == 'submission.expired':
            expire_submission(data)
        elif event_type in SUBMITTER_EVENTS:
            update_submitter(data, SUBMITTER_EVENTS[event_type])

        return HttpResponse()


def expire_submission(data):
    submission = find_by_docuseal_id(DocusealSubmission, data.get('id'))

    if submission:
        submission.expired_at = parse_timestamp(data.get('expire_at'))
        submission.save()


def update_submitter(data, column):
    submitter = find_by_docuseal_id(DocusealSubmitter, data.get('id'))

    if not submitter or getattr(submitter, column) is not None:
        return

    setattr(submitter, column, parse_timestamp(data.get(column)))
    submitter.save()

    submission = submitter.docuseal_submission

    if all(item.is_completed for item in submission.docuseal_submitters.all()):
        submission.completed_at = submitter.completed_at
        submission.save()


def find_by_docuseal_id(model, docuseal_id):
    if isinstance(docuseal_id, int) and not isinstance(docuseal_id, bool):
        return model.objects.filter(docuseal_id=docuseal_id).first()


def parse_timestamp(value):
    try:
        timestamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return timezone.now()

    return timestamp if timezone.is_aware(timestamp) else timezone.make_aware(timestamp, UTC)
