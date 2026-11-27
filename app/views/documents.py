import re

from django.core.exceptions import BadRequest
from django.utils import timezone

from app import docuseal_utils
from app.helpers import authenticated, current_account, find, paginate, path_with_query, redirect_back_or_to, \
    redirect_to, render, uploaded_files
from app.models import Document, blank


@authenticated
def index(request):
    documents = current_account(request).documents
    active = documents.active()
    tab = request.GET.get('tab') or None
    tabs = [
        (None, 'All', active.count()),
        ('attendees', 'Event registrations', active.filter(attendee__isnull=False).count()),
        ('sent', 'One-off', active.filter(attendee__isnull=True).count()),
        ('archived', 'Archived', documents.archived().count()),
    ]
    tabs = [
        {'label': label, 'count': count, 'current': tab == value, 'path': path_with_query('/documents', tab=value)}
        for value, label, count in tabs if value != 'archived' or count or tab == value
    ]

    if tab == 'archived':
        documents = documents.archived()
    elif tab == 'attendees':
        documents = active.filter(attendee__isnull=False)
    elif tab == 'sent':
        documents = active.filter(attendee__isnull=True)
    else:
        documents = active

    documents = (
        documents.select_related('docuseal_template', 'attendee__event', 'docuseal_submission')
        .prefetch_related('docuseal_submission__docuseal_submitters')
        .order_by('-created_at')
    )
    documents, pagination = paginate(request, documents)
    context = {'tabs': tabs, 'documents': documents, 'pagination': pagination, 'tab': tab}

    return render(request, 'documents/index.html', context)


@authenticated
def show(request, id):
    document = find(current_account(request).documents, id)

    if document.draft:
        return redirect_to(request, f'/documents/{document.id}/edit')

    form_token = docuseal_utils.form_token(document.docuseal_submitters[0])

    context = {
        'document': document,
        'form_token': form_token,
        'names': [submitter.name for submitter in document.docuseal_submitters],
    }

    return render(request, 'documents/show.html', context)


@authenticated
def new(request):
    account = current_account(request)
    templates = account.docuseal_templates.active().reusable().order_by('-created_at')
    templates, pagination = paginate(request, templates)
    template_id = request.GET.get('template_id', '')
    template = account.docuseal_templates.active().filter(id=template_id).first() if template_id.isdecimal() else None
    context = {'templates': templates, 'pagination': pagination, 'template': template}

    if template:
        context['roles'] = template.roles or docuseal_utils.template_roles(template)
        context['message'] = default_message(account, template)

    return render(request, 'documents/new.html', context)


@authenticated
def edit(request, id):
    account = current_account(request)
    document = find(account.documents.active().draft(), id)
    template = document.docuseal_template
    context = {'document': document, 'template': template, 'step': request.GET.get('step')}

    if context['step'] == 'signers':
        context['roles'] = template.roles or docuseal_utils.template_roles(template)
        context['message'] = default_message(account, template)
    else:
        context['builder_token'] = docuseal_utils.builder_token(account, template)

    return render(request, 'documents/edit.html', context)


@authenticated
def create(request):
    account = current_account(request)
    files = uploaded_files(request)

    if files:
        template = docuseal_utils.create_template_from_files(account, files, reusable=False)
        document = Document(account=account, docuseal_template=template)
        document.save()

        return redirect_to(request, f'/documents/{document.id}/edit')

    template = find(account.docuseal_templates.active(), request.POST.get('template_id'))

    return send_document(request, Document(account=account, docuseal_template=template))


@authenticated
def update(request, id):
    document = find(current_account(request).documents.active().draft(), id)

    try:
        return send_document(request, document)
    except docuseal_utils.ApiError as e:
        if 'does not contain fields' not in str(e):
            raise

        return redirect_to(request, f'/documents/{document.id}/edit',
                           alert='Please add at least one field before inviting signers.')


@authenticated
def destroy(request, id):
    document = find(current_account(request).documents.active(), id)

    if not document.draft:
        docuseal_utils.archive_submission(document.docuseal_submission)

    document.archived_at = timezone.now()
    document.save()

    return redirect_to(request, '/documents', notice='The document has been archived.')


def send_document(request, document):
    submitters = {}

    for key, value in request.POST.items():
        if match := re.fullmatch(r'submitters\[([^\]]*)\]\[([^\]]*)\]', key):
            submitter = submitters.setdefault(match[1], {})

            if match[2] in ['name', 'email', 'role'] and not blank(value):
                submitter[match[2]] = value

    if not submitters:
        raise BadRequest

    if any('name' not in submitter for submitter in submitters.values()):
        return redirect_back_or_to(request, '/documents', alert='Please enter a name for every signer.')

    message = {key: request.POST.get(f'message[{key}]') for key in ['subject', 'body']}
    message = {key: value for key, value in message.items() if not blank(value)}
    send_email = request.POST.get('send_email') == 'true'

    document.docuseal_submission = docuseal_utils.create_submission(
        document.docuseal_template, list(submitters.values()), send_email=send_email, message=message or None
    )
    document.save()

    if send_email:
        notice = 'The document has been sent to its signers.'
    else:
        notice = 'The document has been created. Copy the signing links to share it.'

    return redirect_to(request, '/documents', notice=notice)


def default_message(account, template):
    return {
        'subject': f'Please sign {template.name}',
        'body': (
            'Hi there,\n\n'
            f'{account.name} invites you to sign "{template.name}".\n\n'
            '[Review and sign]({{submitter.link}})\n\n'
            'Please reply to this email if you did not expect this.\n\n'
            'Thanks,\n'
            f'{account.name}\n'
        ),
    }
