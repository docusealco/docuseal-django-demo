from app import docuseal_utils
from app.helpers import RecordNotFound, permitted, redirect_to, render
from app.models import Attendee, Document, Event, normalize_email


def show(request, slug):
    event, registered = load_event(request, slug)

    return render(request, 'join/show.html', {'event': event, 'registered': registered, 'attendee': Attendee(name=None, email=None)})


def update(request, slug):
    event, registered = load_event(request, slug)

    if not event.registration_open:
        return redirect_to(request, f'/join/{event.slug}')

    params = permitted(request, 'attendee', ['name', 'email'])
    attendee = Attendee(event=event, account=event.account, name=params.get('name'), email=params.get('email'))
    context = {'event': event, 'registered': registered, 'attendee': attendee}

    if not attendee.validate():
        return render(request, 'join/show.html', context, status=422)

    try:
        docuseal_submission = docuseal_utils.create_submission(
            event.docuseal_template,
            [{'name': attendee.name, 'email': normalize_email(attendee.email), 'values': {'Full Name': attendee.name}}],
        )
    except docuseal_utils.ApiError:
        attendee.errors.append('Registration is unavailable right now. Please contact the organizer.')

        return render(request, 'join/show.html', context, status=422)

    attendee.docuseal_submitter = docuseal_submission.submitters[0]
    attendee.save()
    Document(account=event.account, docuseal_template=event.docuseal_template,
             docuseal_submission=docuseal_submission, attendee=attendee).save()

    request.session['registrations'] = {**request.session.get('registrations', {}), str(event.id): attendee.slug}

    return redirect_to(request, f'/sign/{attendee.slug}')


def load_event(request, slug):
    event = Event.objects.active().select_related('account', 'docuseal_template').filter(slug=slug).first()

    if event is None:
        raise RecordNotFound

    registered_slug = request.session.get('registrations', {}).get(str(event.id))
    registered = None

    if registered_slug:
        registered = (
            event.attendees.select_related('docuseal_submitter').filter(docuseal_submitter__slug=registered_slug).first()
        )

    return event, registered
