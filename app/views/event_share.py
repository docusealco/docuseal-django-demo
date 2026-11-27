from app.helpers import authenticated, current_account, find, redirect_to, render


@authenticated
def show(request, event_id):
    event = find(current_account(request).events.active().select_related('docuseal_template'), event_id)

    if not event.docuseal_template:
        return redirect_to(request, f'/events/{event.id}/documents?setup=true')

    return render(request, 'event_share/show.html', {'event': event})
