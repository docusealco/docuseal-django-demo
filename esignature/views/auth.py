from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView

from esignature.forms import LoginForm, SignupForm
from esignature.middleware import redirect_back
from esignature.models import Account, Event


class LoginView(auth_views.LoginView):
    authentication_form = LoginForm

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(self.get_success_url())
        elif not Account.objects.exists():
            return redirect('signup')

        return super().get(request, *args, **kwargs)

    def get_initial(self):
        return {'username': self.request.GET.get('email', '')}

    def get_context_data(self, **kwargs):
        demo_event = (
            Event.objects.active()
            .filter(
                account__in=Account.objects.demo(),
                docuseal_template__isnull=False,
                starts_on__gte=timezone.localdate(),
            )
            .order_by('starts_on')
            .first()
        )

        return super().get_context_data(demo_event=demo_event, **kwargs)


class SignupView(CreateView):
    form_class = SignupForm
    template_name = 'registration/signup.html'
    success_url = reverse_lazy('events:index')

    def form_valid(self, form):
        response = super().form_valid(form)

        login(self.request, self.object)
        messages.success(self.request, f'Welcome, {self.object.name}! Your account is ready.')

        return response

    def get_context_data(self, **kwargs):
        return super().get_context_data(accounts_exist=Account.objects.exists(), **kwargs)


def csrf_failure(request, reason=''):
    messages.error(request, 'This page has expired. Please try again.')

    return redirect_back(request, 'login')
