from datetime import date

from app.helpers import authenticated, current_account, redirect_to, render, sign_in
from app.models import Account, Event


def new(request):
    if current_account(request):
        return redirect_to(request, '/')
    elif not Account.objects.exists():
        return redirect_to(request, '/accounts/new')

    return render_new(request)


def create(request):
    account = Account.authenticate_by(request.POST.get('email', ''), request.POST.get('password', ''))

    if account:
        sign_in(request, account)

        return redirect_to(request, '/')

    return render_new(request, status=422, alert='The email or password is incorrect.')


@authenticated
def destroy(request):
    request.session.flush()

    return redirect_to(request, '/session/new')


def render_new(request, **options):
    emails = [demo['email'] for demo in Account.DEMO_ACCOUNTS]
    emails = list(Account.objects.filter(email__in=emails).values_list('email', flat=True))
    demo_event = (
        Event.objects.filter(account__email__in=emails, docuseal_template__isnull=False, starts_on__gte=date.today())
        .order_by('starts_on').first()
    )
    context = {
        'demo_accounts': [demo for demo in Account.DEMO_ACCOUNTS if demo['email'] in emails],
        'demo_event': demo_event,
        'email': request.POST.get('email', request.GET.get('email')),
    }

    return render(request, 'sessions/new.html', context, **options)
