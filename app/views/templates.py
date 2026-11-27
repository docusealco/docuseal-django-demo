import json

from django.core.exceptions import BadRequest
from django.http import HttpResponse

from app import docuseal_utils
from app.helpers import archive_tabs, authenticated, current_account, find, paginate, query_param, redirect_to, \
    render, uploaded_files


@authenticated
def index(request):
    templates = current_account(request).docuseal_templates.reusable()
    counts = {'active': templates.active().count(), 'archived': templates.archived().count()}
    archived = query_param(request, 'archived') is not None
    templates = templates.archived() if archived else templates.active()
    templates, pagination = paginate(request, templates.order_by('-created_at'))

    context = {
        'tabs': archive_tabs(request, '/templates', counts),
        'archived': archived,
        'templates': templates,
        'pagination': pagination,
    }

    return render(request, 'templates/index.html', context)


@authenticated
def show(request, id):
    account = current_account(request)
    template = find(account.docuseal_templates.active(), id)
    builder_token = docuseal_utils.builder_token(account, template)

    return render(request, 'templates/show.html', {'template': template, 'builder_token': builder_token})


@authenticated
def new(request):
    return render(request, 'templates/new.html')


@authenticated
def edit(request, id):
    account = current_account(request)
    template = find(account.docuseal_templates.active(), id)
    builder_token = docuseal_utils.builder_token(account, template)

    return render(request, 'templates/edit.html', {'template': template, 'builder_token': builder_token})


@authenticated
def create(request):
    files = uploaded_files(request)

    if not files:
        return redirect_to(request, '/templates/new', alert='Please upload at least one PDF.')

    template = docuseal_utils.create_template_from_files(current_account(request), files, name=request.POST.get('name'))

    return redirect_to(request, f'/templates/{template.id}/edit')


@authenticated
def update(request, id):
    template = find(current_account(request).docuseal_templates.active(), id)

    try:
        params = json.loads(request.body)
    except ValueError:
        raise BadRequest

    roles = params.get('roles') or []

    template.name = params.get('name') or template.name
    template.roles = [str(role) for role in (roles if isinstance(roles, list) else [roles])]
    template.save()

    return HttpResponse(status=204)


@authenticated
def destroy(request, id):
    docuseal_utils.archive_template(find(current_account(request).docuseal_templates.active(), id))

    return redirect_to(request, '/templates', notice='The template has been archived.')
