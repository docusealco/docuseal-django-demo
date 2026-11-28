import json

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect
from django.views import View
from django.views.generic import DetailView, FormView, ListView
from django.views.generic.detail import SingleObjectMixin

from esignature import docuseal_service
from esignature.forms import TemplateUploadForm
from esignature.views.mixins import ArchiveFilterMixin
from esignature.views.pagination import PER_PAGE


class TemplateMixin(LoginRequiredMixin):
    context_object_name = 'template'

    def get_queryset(self):
        return self.request.user.docuseal_templates.active()


class TemplateListView(LoginRequiredMixin, ArchiveFilterMixin, ListView):
    paginate_by = PER_PAGE

    def get_queryset(self):
        templates = self.request.user.docuseal_templates.reusable()

        return (templates.archived() if self.archived else templates.active()).order_by('-created_at')

    def get_context_data(self, **kwargs):
        counts = self.request.user.docuseal_templates.reusable().archive_counts()

        return super().get_context_data(counts=counts, **kwargs)


class TemplateCreateView(LoginRequiredMixin, FormView):
    form_class = TemplateUploadForm
    template_name = 'esignature/docusealtemplate_form.html'

    def form_valid(self, form):
        template = docuseal_service.create_template_from_files(self.request.user, **form.cleaned_data)

        return redirect('templates:edit', template.pk)


class TemplateDetailView(TemplateMixin, DetailView):
    def get_context_data(self, **kwargs):
        builder_token = docuseal_service.builder_token(self.request.user, self.object)

        return super().get_context_data(builder_token=builder_token, **kwargs)


class TemplateEditView(TemplateDetailView):
    template_name_suffix = '_edit'


class TemplatePreviewView(TemplateMixin, DetailView):
    template_name_suffix = '_preview'

    def get_context_data(self, **kwargs):
        template = self.object
        role = self.request.GET.get('role')
        role = role if role in template.roles else next(iter(template.roles), None)
        context = {
            'role': role,
            'form_url': docuseal_service.template_form_url(template),
            'form_token': docuseal_service.template_preview_token(template, role),
        }

        return super().get_context_data(**context, **kwargs)


class TemplateSyncView(TemplateMixin, SingleObjectMixin, View):
    def post(self, request, *args, **kwargs):
        template = self.get_object()

        try:
            data = json.loads(request.body)
            name, roles = data['name'], data['roles']
        except (ValueError, TypeError, KeyError):
            return HttpResponseBadRequest()

        if not isinstance(name, str) or not isinstance(roles, list):
            return HttpResponseBadRequest()

        template.name = name or template.name
        template.roles = [str(role) for role in roles]
        template.save()

        return HttpResponse(status=204)


class TemplateArchiveView(TemplateMixin, SingleObjectMixin, View):
    def post(self, request, *args, **kwargs):
        docuseal_service.archive_template(self.get_object())

        messages.success(request, 'The template has been archived.')

        return redirect('templates:index')
