import re
from functools import wraps
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.core.exceptions import BadRequest
from django.http import Http404, HttpResponse, HttpResponseRedirect, JsonResponse
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

from app import docuseal_utils
from app.models import Account

PER_PAGE = 10
OVERRIDE_METHODS = ['GET', 'HEAD', 'PUT', 'POST', 'DELETE', 'OPTIONS', 'PATCH', 'LINK', 'UNLINK']
NAV = {'Events': 'event', 'Documents': 'document', 'Templates': 'template'}


class RecordNotFound(Exception):
    pass


# Dispatches by HTTP method, which HTML forms override with a _method field as in Rails.
def route(**handlers):
    def view(request, **kwargs):
        method = request.method

        if method == 'POST' and request.POST.get('_method', '').upper() in OVERRIDE_METHODS:
            method = request.POST['_method'].upper()

        handler = handlers.get('get' if method == 'HEAD' else method.lower())

        if handler is None:
            raise Http404

        request.controller_name = handler.__module__.rpartition('.')[2]

        return handler(request, **kwargs)

    return view


def current_account(request):
    if not hasattr(request, '_current_account'):
        account_id = request.session.get('account_id')

        request._current_account = Account.objects.filter(id=account_id).first() if account_id else None

    return request._current_account


def authenticated(handler):
    @wraps(handler)
    def wrapper(request, **kwargs):
        if not current_account(request):
            return redirect_to(request, '/session/new')

        return handler(request, **kwargs)

    return wrapper


def sign_in(request, account):
    request.session.flush()

    request.session['account_id'] = account.id
    request._current_account = account


# The page is rendered before the layout, so it can set the layout variants with `provide` and `content_for`.
def render(request, template, context=None, status=200, alert=None):
    flash = request.session.pop('flash', {})
    account = current_account(request)
    context = {
        **(context or {}),
        'current_account': account,
        'base_url': f'{request.scheme}://{request.get_host()}',
        'docuseal': docuseal_utils,
        'demo_password': Account.DEMO_PASSWORD,
        'layout': {},
    }
    content = render_to_string(template, context, request)
    other_accounts = []

    if account and not context['layout'].get('public'):
        emails = [demo['email'] for demo in Account.DEMO_ACCOUNTS]
        emails = Account.objects.filter(email__in=emails).exclude(id=account.id).values_list('email', flat=True)
        other_accounts = [demo for demo in Account.DEMO_ACCOUNTS if demo['email'] in emails]

    controller_name = getattr(request, 'controller_name', '')
    context |= {
        'content': mark_safe(content),
        'alert': alert or flash.get('alert'),
        'notice': flash.get('notice'),
        'other_accounts': other_accounts,
        'nav': {label: controller_name.startswith(prefix) for label, prefix in NAV.items()},
    }

    return HttpResponse(render_to_string('layouts/application.html', context, request), status=status)


def render_json(data):
    return JsonResponse(data, content_type='application/json; charset=utf-8')


def redirect_to(request, path, notice=None, alert=None):
    if notice or alert:
        request.session['flash'] = {'notice': notice} if notice else {'alert': alert}

    return HttpResponseRedirect(request.build_absolute_uri(path))


def redirect_back_or_to(request, fallback, **flash):
    referer = request.headers.get('Referer')

    if referer and urlsplit(referer).hostname == urlsplit(f'//{request.get_host()}').hostname:
        return redirect_to(request, referer, **flash)

    return redirect_to(request, fallback, **flash)


def csrf_failure(request, reason=''):
    return redirect_back_or_to(request, '/session/new', alert='This page has expired. Please try again.')


# Query keys are sorted and None values dropped, as Rails url helpers do.
def path_with_query(path, **params):
    query = urlencode(sorted((key, value) for key, value in params.items() if value is not None))

    return f'{path}?{query}' if query else path


# Rack gives a query key without "=" a nil value, so `?archived` is not a flag while `?archived=` is.
def query_param(request, name):
    if name not in request.META['QUERY_STRING'].split('&'):
        return request.GET.get(name)


def archive_tabs(request, path, counts):
    archived = query_param(request, 'archived') or None

    return [
        {'label': label, 'count': count, 'current': archived == value, 'path': path_with_query(path, archived=value)}
        for label, count, value in [('Active', counts['active'], None), ('Archived', counts['archived'], 'true')]
    ]


def to_i(value):
    match = re.match(r'\s*[-+]?\d+', value or '')

    return int(match.group()) if match else 0


def paginate(request, scope):
    page = max(to_i(request.GET.get('page')), 1)
    records = list(scope[(page - 1) * PER_PAGE:page * PER_PAGE + 1])

    return records[:PER_PAGE], {'page': page, 'next': len(records) > PER_PAGE}


def find(scope, id):
    record = scope.filter(id=id).first() if re.fullmatch(r'\d{1,18}', id or '') else None

    if record is None:
        raise RecordNotFound

    return record


# Values of the listed keys of a required nested parameter, like params.require(key).permit(keys).
def permitted(request, key, keys):
    if not any(name.startswith(f'{key}[') for name in request.POST):
        raise BadRequest

    return {name: request.POST[f'{key}[{name}]'] for name in keys if f'{key}[{name}]' in request.POST}


def uploaded_files(request):
    return request.FILES.getlist('files[]') + request.FILES.getlist('files')


def static_page(status):
    def view(request, exception=None):
        return HttpResponse((settings.WHITENOISE_ROOT / f'{status}.html').read_bytes(), status=status)

    return view
