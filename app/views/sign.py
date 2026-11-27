from app.helpers import RecordNotFound, query_param, render
from app.models import DocusealSubmitter


def show(request, slug):
    submitter = (
        DocusealSubmitter.objects
        .select_related('docuseal_submission__account', 'docuseal_submission__docuseal_template')
        .filter(slug=slug).first()
    )

    if submitter is None:
        raise RecordNotFound

    attendee = submitter.attendee
    event = attendee.event if attendee else None
    context = {
        'name': event.name if event else submitter.docuseal_submission.docuseal_template.name,
        'brand_path': f'/join/{event.slug}' if event else f'/sign/{submitter.slug}',
        'submitter': submitter,
        'submission': submitter.docuseal_submission,
        'event': event,
        'completed': submitter.completed or query_param(request, 'completed') is not None,
    }

    return render(request, 'sign/show.html', context)
