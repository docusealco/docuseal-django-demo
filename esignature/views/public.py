from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import DetailView, FormView
from django.views.generic.detail import SingleObjectMixin
from docuseal import ApiError

from esignature import docuseal_service
from esignature.forms import AttendeeForm
from esignature.models import Attendee, Document, DocusealSubmitter, Event


def register(event, attendee):
    submitter = {
        'name': attendee.name,
        'email': attendee.email,
        'values': {'Full Name': attendee.name},
        'metadata': {'event_id': event.id},
    }
    docuseal_submission = docuseal_service.create_submission(event.docuseal_template, [submitter])

    with transaction.atomic():
        attendee.docuseal_submitter = docuseal_submission.docuseal_submitters.get()
        attendee.save()

        Document.objects.create(
            account=event.account,
            docuseal_template=event.docuseal_template,
            docuseal_submission=docuseal_submission,
            attendee=attendee,
        )

    return attendee


class JoinView(FormView):
    form_class = AttendeeForm
    template_name = 'esignature/attendee_form.html'

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)

        events = Event.objects.active().select_related('account', 'docuseal_template')
        self.event = get_object_or_404(events, slug=kwargs['slug'])

    def post(self, request, *args, **kwargs):
        if not self.event.is_registration_open:
            return redirect('join', self.event.slug)

        return super().post(request, *args, **kwargs)

    def get_form_kwargs(self):
        attendee = Attendee(event=self.event, account=self.event.account)

        return {**super().get_form_kwargs(), 'instance': attendee}

    def form_valid(self, form):
        try:
            attendee = register(self.event, form.save(commit=False))
        except ApiError:
            form.add_error(None, 'Registration is unavailable right now. Please contact the organizer.')

            return self.form_invalid(form)

        registrations = self.request.session.get('registrations', {})
        self.request.session['registrations'] = {**registrations, str(self.event.pk): attendee.slug}

        return redirect('sign', attendee.slug)

    def get_context_data(self, **kwargs):
        return super().get_context_data(event=self.event, registered=self.get_registered_attendee(), **kwargs)

    def get_registered_attendee(self):
        slug = self.request.session.get('registrations', {}).get(str(self.event.pk))

        if slug:
            attendees = self.event.attendees.select_related('docuseal_submitter')

            return attendees.filter(docuseal_submitter__slug=slug).first()


class SignView(DetailView):
    context_object_name = 'submitter'
    queryset = DocusealSubmitter.objects.select_related(
        'docuseal_submission__account', 'docuseal_submission__docuseal_template'
    )

    @property
    def completed(self):
        return self.object.is_completed or 'completed' in self.request.GET

    def get_template_names(self):
        return ['esignature/sign_completed.html' if self.completed else 'esignature/sign_form.html']

    def get_context_data(self, **kwargs):
        submitter = self.object
        attendee = getattr(submitter, 'attendee', None)
        event = attendee.event if attendee else None
        context = {
            'name': event.name if event else submitter.docuseal_submission.docuseal_template.name,
            'submission': submitter.docuseal_submission,
            'event': event,
        }

        if not self.completed:
            completed_url = f'{reverse("sign", args=[submitter.slug])}?completed=true'

            context['form_url'] = docuseal_service.form_url(submitter)
            context['completed_url'] = self.request.build_absolute_uri(completed_url)

        return super().get_context_data(**context, **kwargs)


class SignDownloadView(SingleObjectMixin, View):
    queryset = DocusealSubmitter.objects.select_related('docuseal_submission')

    def get(self, request, *args, **kwargs):
        return JsonResponse({'url': docuseal_service.signed_document_url(self.get_object().docuseal_submission)})
