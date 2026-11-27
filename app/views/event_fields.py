from app import docuseal_utils
from app.helpers import authenticated, current_account, find, path_with_query, query_param, redirect_to, render


@authenticated
def show(request, event_id):
    account = current_account(request)
    event = find(account.events.active().select_related('docuseal_template'), event_id)
    setup = query_param(request, 'setup')

    if not event.docuseal_template:
        return redirect_to(request, path_with_query(f'/events/{event.id}/documents', setup=setup))

    shared_with = event.docuseal_template.events.active().exclude(id=event.id).order_by('starts_on')
    context = {
        'event': event,
        'setup': setup,
        'builder_token': docuseal_utils.builder_token(account, event.docuseal_template),
        'shared_with': list(shared_with.values_list('name', flat=True)),
    }

    return render(request, 'event_fields/show.html', context)
