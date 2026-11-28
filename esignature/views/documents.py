from functools import cached_property

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils.text import get_text_list
from django.views import View
from django.views.generic import DetailView, FormView, ListView, TemplateView
from django.views.generic.detail import SingleObjectMixin
from docuseal import ApiError

from esignature import docuseal_service
from esignature.forms import DocumentFilterForm, InviteForm, SignerFormSet, TemplateUploadForm
from esignature.models import Document
from esignature.views.pagination import PER_PAGE, paginate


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


class DocumentListView(LoginRequiredMixin, ListView):
    paginate_by = PER_PAGE

    @cached_property
    def scopes(self):
        documents = self.request.user.documents
        active = documents.active()

        return {
            None: active,
            'attendees': active.filter(attendee__isnull=False),
            'sent': active.filter(attendee__isnull=True),
            'archived': documents.archived(),
        }

    @cached_property
    def tab(self):
        form = DocumentFilterForm(self.request.GET)

        return (form.is_valid() and form.cleaned_data['tab']) or None

    def get_queryset(self):
        return (
            self.scopes[self.tab]
            .select_related('docuseal_template', 'attendee__event', 'docuseal_submission')
            .prefetch_related('docuseal_submission__docuseal_submitters')
            .order_by('-created_at')
        )

    def get_context_data(self, **kwargs):
        tabs = [
            {'value': value, 'label': label, 'count': self.scopes[value].count(), 'current': value == self.tab}
            for value, label in [(None, 'All'), *DocumentFilterForm.TABS]
        ]
        tabs = [tab for tab in tabs if tab['value'] != 'archived' or tab['count'] or tab['current']]

        return super().get_context_data(tabs=tabs, tab=self.tab, **kwargs)


class DocumentCreateView(LoginRequiredMixin, FormView):
    form_class = TemplateUploadForm
    template_name = 'esignature/document_form.html'

    def get_context_data(self, **kwargs):
        templates = self.request.user.docuseal_templates.active().reusable().order_by('-created_at')

        return super().get_context_data(page_obj=paginate(self.request, templates), **kwargs)

    def form_valid(self, form):
        account = self.request.user
        template = docuseal_service.create_template_from_files(account, form.cleaned_data['files'], reusable=False)
        document = Document.objects.create(account=account, docuseal_template=template)

        return redirect('documents:fields', document.pk)


class InviteSignersView(LoginRequiredMixin, TemplateView):
    def get_document(self):
        raise NotImplementedError

    def get_context_data(self, **kwargs):
        document = self.get_document()
        template = document.docuseal_template
        roles = template.roles or docuseal_service.template_roles(template)
        data = self.request.POST or None
        context = {
            'document': document,
            'template': template,
            'form': InviteForm(data, initial=default_message(self.request.user, template)),
            'formset': SignerFormSet(data, prefix='signers', initial=[{'role': role} for role in roles]),
        }

        return super().get_context_data(**context, **kwargs)

    def post(self, request, *args, **kwargs):
        context = self.get_context_data()
        document, form, formset = context['document'], context['form'], context['formset']

        if not form.is_valid() or not formset.is_valid():
            return self.render_to_response(context)

        send_email = form.cleaned_data['send_email']

        document.docuseal_submission = docuseal_service.create_submission(
            document.docuseal_template,
            [signer_form.submitter_attrs() for signer_form in formset],
            send_email=send_email,
            message=form.message(),
        )
        document.save()

        if send_email:
            messages.success(request, 'The document has been sent to its signers.')
        else:
            messages.success(request, 'The document has been created. Copy the signing links to share it.')

        return redirect('documents:index')


class DocumentCreateFromTemplateView(InviteSignersView):
    template_name = 'esignature/document_from_template.html'

    def get_document(self):
        account = self.request.user
        template = get_object_or_404(account.docuseal_templates.active(), pk=self.kwargs['template_pk'])

        return Document(account=account, docuseal_template=template)


class DocumentSignersView(InviteSignersView):
    template_name = 'esignature/document_signers.html'

    def get_document(self):
        return get_object_or_404(self.request.user.documents.active().draft(), pk=self.kwargs['pk'])

    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except ApiError as error:
            if 'does not contain fields' not in str(error):
                raise

            messages.error(request, 'Please add at least one field before inviting signers.')

            return redirect('documents:fields', self.kwargs['pk'])


class DocumentDetailView(LoginRequiredMixin, DetailView):
    def get_queryset(self):
        return self.request.user.documents.select_related('attendee__event')

    def get(self, request, *args, **kwargs):
        self.object = document = self.get_object()

        if document.is_draft:
            return redirect('documents:fields', document.pk)

        return self.render_to_response(self.get_context_data())

    def get_context_data(self, **kwargs):
        submitters = list(self.object.submitters)
        context = {
            'names': get_text_list([submitter.name for submitter in submitters], 'and'),
            'form_url': docuseal_service.form_url(submitters[0]),
            'form_token': docuseal_service.form_token(submitters[0]),
        }

        return super().get_context_data(**context, **kwargs)


class DocumentFieldsView(LoginRequiredMixin, DetailView):
    template_name_suffix = '_fields'

    def get_queryset(self):
        return self.request.user.documents.active().draft().select_related('docuseal_template')

    def get_context_data(self, **kwargs):
        template = self.object.docuseal_template
        builder_token = docuseal_service.builder_token(self.request.user, template)

        return super().get_context_data(template=template, builder_token=builder_token, **kwargs)


class DocumentArchiveView(LoginRequiredMixin, SingleObjectMixin, View):
    def get_queryset(self):
        return self.request.user.documents.active()

    def post(self, request, *args, **kwargs):
        document = self.get_object()

        if not document.is_draft:
            docuseal_service.archive_submission(document.docuseal_submission)

        document.archive()

        messages.success(request, 'The document has been archived.')

        return redirect('documents:index')


class DocumentDownloadView(LoginRequiredMixin, SingleObjectMixin, View):
    def get_queryset(self):
        return self.request.user.documents.sent().select_related('docuseal_submission')

    def get_url(self, docuseal_submission):
        return docuseal_service.signed_document_url(docuseal_submission)

    def get(self, request, *args, **kwargs):
        return JsonResponse({'url': self.get_url(self.get_object().docuseal_submission)})


class DocumentAuditLogView(DocumentDownloadView):
    def get_url(self, docuseal_submission):
        return docuseal_service.audit_log_url(docuseal_submission)
