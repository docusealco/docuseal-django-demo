from app.helpers import permitted, redirect_to, render, sign_in
from app.models import Account


def new(request):
    return render(request, 'accounts/new.html', {'account': Account(name=None, email=None), 'accounts_exist': Account.objects.exists()})


def create(request):
    params = permitted(request, 'account', ['name', 'email', 'password'])
    account = Account(name=params.get('name'), email=params.get('email'))
    account.set_password(params.get('password'))

    if account.validate():
        account.save()
        sign_in(request, account)

        return redirect_to(request, '/', notice=f'Welcome, {account.name}! Your account is ready.')

    context = {'account': account, 'accounts_exist': Account.objects.exists()}

    return render(request, 'accounts/new.html', context, status=422)
