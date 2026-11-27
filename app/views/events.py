from datetime import date

from django.db.models import Count
from django.utils import timezone

from app.docuseal_utils import one_month_from_now
from app.helpers import archive_tabs, authenticated, current_account, find, paginate, permitted, query_param, \
    redirect_to, render
from app.models import Event


@authenticated
def index(request):
    account = current_account(request)
    counts = {'active': account.events.active().count(), 'archived': account.events.archived().count()}
    archived = query_param(request, 'archived') is not None
    events = account.events.archived() if archived else account.events.active()
    events, pagination = paginate(request, events.select_related('docuseal_template').order_by('starts_on'))
    registered_counts = dict(account.attendees.values_list('event_id').annotate(Count('id')))
    signed_counts = dict(
        account.attendees.filter(docuseal_submitter__completed_at__isnull=False)
        .values_list('event_id').annotate(Count('id'))
    )

    for event in events:
        event.registered_count = registered_counts.get(event.id, 0)
        event.signed_count = signed_counts.get(event.id, 0)

    context = {
        'tabs': archive_tabs(request, '/', counts),
        'archived': archived,
        'events': events,
        'pagination': pagination,
    }

    return render(request, 'events/index.html', context)


@authenticated
def show(request, id):
    event = find(current_account(request).events.select_related('docuseal_template'), id)
    attendees = (
        event.attendees.select_related('docuseal_submitter')
        .prefetch_related('documents__docuseal_submission__docuseal_submitters')
        .order_by('-created_at')
    )
    attendees, pagination = paginate(request, attendees)

    context = {
        'event': event,
        'attendees': attendees,
        'attendees_count': event.attendees.count(),
        'pagination': pagination,
    }

    return render(request, 'events/show.html', context)


@authenticated
def new(request):
    event = Event(account=current_account(request), name=None, kind='conference',
                  starts_on=one_month_from_now().date())

    return render(request, 'events/new.html', {'event': event})


@authenticated
def edit(request, id):
    return render(request, 'events/edit.html', {'event': find(current_account(request).events.active(), id)})


@authenticated
def create(request):
    event = Event(account=current_account(request), name=None, kind=None)
    assign(event, event_params(request))

    if event.validate():
        event.save()

        return redirect_to(request, f'/events/{event.id}/documents?setup=true')

    return render(request, 'events/new.html', {'event': event}, status=422)


@authenticated
def update(request, id):
    event = find(current_account(request).events.active(), id)
    assign(event, event_params(request))

    if event.validate():
        event.save()

        return redirect_to(request, f'/events/{event.id}', notice='The event has been updated.')

    return render(request, 'events/edit.html', {'event': event}, status=422)


@authenticated
def destroy(request, id):
    event = find(current_account(request).events.active(), id)
    event.archived_at = timezone.now()
    event.save()

    return redirect_to(request, '/events', notice='The event has been archived.')


def event_params(request):
    params = permitted(request, 'event', ['name', 'kind', 'starts_on', 'description'])

    if 'starts_on' in params:
        try:
            params['starts_on'] = date.fromisoformat(params['starts_on'])
        except ValueError:
            params['starts_on'] = None

    return params


def assign(event, params):
    for name, value in params.items():
        setattr(event, name, value)
