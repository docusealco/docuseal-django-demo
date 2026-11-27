from app import docuseal_utils
from app.helpers import authenticated, current_account, find, paginate, path_with_query, query_param, redirect_to, \
    render, uploaded_files


@authenticated
def show(request, event_id):
    account = current_account(request)
    event = find(account.events.active().select_related('docuseal_template'), event_id)
    templates = account.docuseal_templates.active().reusable().order_by('-created_at')
    templates, pagination = paginate(request, templates)
    context = {
        'event': event,
        'templates': templates,
        'pagination': pagination,
        'setup': query_param(request, 'setup'),
        'attendees_count': event.attendees.count(),
    }

    return render(request, 'event_documents/show.html', context)


@authenticated
def update(request, event_id):
    account = current_account(request)
    event = find(account.events.active(), event_id)
    files = uploaded_files(request)
    setup = query_param(request, 'setup')

    if files:
        event.docuseal_template = docuseal_utils.create_template_from_files(account, files, name=request.POST.get('name'))
        event.save()

        return redirect_to(request, path_with_query(f'/events/{event.id}/fields', setup=setup))
    elif request.POST.get('template_id'):
        event.docuseal_template = find(account.docuseal_templates.active().reusable(), request.POST['template_id'])
        event.save()

        return redirect_to(request, f'/events/{event.id}/share' if setup is not None else f'/events/{event.id}')
    else:
        return redirect_to(request, path_with_query(f'/events/{event.id}/documents', setup=setup),
                           alert='Please upload a PDF or choose one of your templates.')
