from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.text import get_text_list
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView
from django.views.generic.detail import SingleObjectMixin

from esignature import docuseal_service
from esignature.forms import EventForm, TemplateChoiceForm, TemplateUploadForm
from esignature.models import Event
from esignature.views.mixins import ArchiveFilterMixin
from esignature.views.pagination import PER_PAGE, paginate

DEFAULT_LEAD_TIME = timedelta(days=30)


class EventMixin(LoginRequiredMixin):
    def get_queryset(self):
        return self.request.user.events.active().select_related('docuseal_template')


class EventStepMixin(EventMixin):
    in_setup = False

    def step_url(self, step, event):
        return reverse(f'events:setup_{step}' if self.in_setup else f'events:{step}', args=[event.pk])

    def get_context_data(self, **kwargs):
        return super().get_context_data(setup=self.in_setup, **kwargs)


class EventListView(LoginRequiredMixin, ArchiveFilterMixin, ListView):
    paginate_by = PER_PAGE

    def get_queryset(self):
        events = self.request.user.events

        return (
            (events.archived() if self.archived else events.active())
            .select_related('docuseal_template')
            .annotate(
                registered_count=Count('attendees'),
                signed_count=Count('attendees', filter=Q(attendees__docuseal_submitter__completed_at__isnull=False)),
            )
            .order_by('starts_on')
        )

    def get_context_data(self, **kwargs):
        counts = self.request.user.events.archive_counts()

        return super().get_context_data(counts=counts, **kwargs)


class EventDetailView(LoginRequiredMixin, ListView):
    template_name = 'esignature/event_detail.html'
    paginate_by = PER_PAGE

    def get_queryset(self):
        events = self.request.user.events.select_related('docuseal_template')
        self.event = get_object_or_404(events, pk=self.kwargs['pk'])

        return (
            self.event.attendees.select_related('docuseal_submitter', 'document__docuseal_submission')
            .prefetch_related('document__docuseal_submission__docuseal_submitters')
            .order_by('-created_at')
        )

    def get_context_data(self, **kwargs):
        return super().get_context_data(event=self.event, **kwargs)


class EventCreateView(LoginRequiredMixin, CreateView):
    model = Event
    form_class = EventForm

    def get_form_kwargs(self):
        event = Event(account=self.request.user, starts_on=timezone.localdate() + DEFAULT_LEAD_TIME)

        return {**super().get_form_kwargs(), 'instance': event}

    def get_success_url(self):
        return reverse('events:setup_documents', args=[self.object.pk])


class EventUpdateView(EventMixin, SuccessMessageMixin, UpdateView):
    form_class = EventForm
    success_message = 'The event has been updated.'


class EventArchiveView(EventMixin, SingleObjectMixin, View):
    def post(self, request, *args, **kwargs):
        self.get_object().archive()

        messages.success(request, 'The event has been archived.')

        return redirect('events:index')


class EventDocumentsView(EventStepMixin, DetailView):
    template_name_suffix = '_documents'

    def get_templates(self):
        return self.request.user.docuseal_templates.active().reusable().order_by('-created_at')

    def get_context_data(self, **kwargs):
        templates = self.get_templates()
        context = {
            'upload_form': TemplateUploadForm(),
            'choice_form': TemplateChoiceForm(templates=templates),
            'page_obj': paginate(self.request, templates),
            'attendees_count': self.object.attendees.count(),
        }

        return super().get_context_data(**{**context, **kwargs})

    def post(self, request, *args, **kwargs):
        self.object = event = self.get_object()

        if 'template' in request.POST:
            form = TemplateChoiceForm(request.POST, templates=self.get_templates())

            if not form.is_valid():
                return self.render_to_response(self.get_context_data(choice_form=form))

            event.docuseal_template = form.cleaned_data['template']
            event.save()

            return redirect('events:share' if self.in_setup else 'events:detail', event.pk)

        form = TemplateUploadForm(request.POST, request.FILES)

        if not form.is_valid():
            return self.render_to_response(self.get_context_data(upload_form=form))

        event.docuseal_template = docuseal_service.create_template_from_files(request.user, **form.cleaned_data)
        event.save()

        return redirect(self.step_url('fields', event))


class EventFieldsView(EventStepMixin, DetailView):
    template_name_suffix = '_fields'

    def get(self, request, *args, **kwargs):
        self.object = event = self.get_object()

        if not event.docuseal_template:
            return redirect(self.step_url('documents', event))

        return self.render_to_response(self.get_context_data())

    def get_context_data(self, **kwargs):
        template = self.object.docuseal_template
        shared_with = template.events.active().exclude(pk=self.object.pk).order_by('starts_on')
        context = {
            'template': template,
            'builder_token': docuseal_service.builder_token(self.request.user, template),
            'shared_with': get_text_list(list(shared_with.values_list('name', flat=True)), 'and'),
        }

        return super().get_context_data(**context, **kwargs)


class EventShareView(EventMixin, DetailView):
    template_name_suffix = '_share'

    def get(self, request, *args, **kwargs):
        self.object = event = self.get_object()

        if not event.docuseal_template:
            return redirect('events:setup_documents', event.pk)

        return self.render_to_response(self.get_context_data())
