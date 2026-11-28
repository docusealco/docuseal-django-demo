import hmac
import json
from datetime import UTC, datetime

from django.conf import settings
from django.http import HttpResponse, HttpResponseBadRequest
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from esignature import docuseal_service
from esignature.models import DocusealSubmitter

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
        hmac_secret = settings.DOCUSEAL_WEBHOOK_HMAC_SECRET

        if secret and not hmac.compare_digest(request.headers.get('X-Webhook-Secret', '').encode(), secret.encode()):
            return HttpResponse(status=401)

        if hmac_secret and not docuseal_service.valid_webhook_signature(
            request.headers.get('X-Docuseal-Signature'), request.body
        ):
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
    submitters = data.get('submitters')
    submitters = submitters if isinstance(submitters, list) else []
    external_ids = [
        item['external_id'] for item in submitters if isinstance(item, dict) and is_external_id(item.get('external_id'))
    ]

    submitter = (
        DocusealSubmitter.objects.filter(external_id__in=external_ids).select_related('docuseal_submission').first()
    )
    submission = submitter and submitter.docuseal_submission

    if not submission or str(submission.docuseal_id) != str(data.get('id')):
        return

    submission.expired_at = parse_timestamp(data.get('expire_at'))
    submission.save()


def update_submitter(data, column):
    external_id = data.get('external_id')
    docuseal_id = data.get('id')

    if not is_external_id(external_id) or not isinstance(docuseal_id, int) or isinstance(docuseal_id, bool):
        return

    submitter = DocusealSubmitter.objects.filter(external_id=external_id, docuseal_id=docuseal_id).first()

    if not submitter or getattr(submitter, column) is not None:
        return

    setattr(submitter, column, parse_timestamp(data.get(column)))
    submitter.save()

    submission = submitter.docuseal_submission

    if all(item.is_completed for item in submission.docuseal_submitters.all()):
        submission.completed_at = submitter.completed_at
        submission.save()


def is_external_id(value):
    return isinstance(value, str) and value != ''


def parse_timestamp(value):
    try:
        timestamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return timezone.now()

    return timestamp if timezone.is_aware(timestamp) else timezone.make_aware(timestamp, UTC)
