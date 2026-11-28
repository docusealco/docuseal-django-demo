import logging

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from docuseal import ApiError

logger = logging.getLogger(__name__)

MESSAGE = 'We could not reach the document service. Please try again.'


def redirect_back(request, fallback):
    referer = request.headers.get('Referer', '')

    if url_has_allowed_host_and_scheme(referer, allowed_hosts={request.get_host()}):
        return redirect(referer)

    return redirect(fallback)


class DocusealErrorMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if not isinstance(exception, ApiError):
            return None

        logger.error('DocuSeal request failed: %s', exception)

        if not request.accepts('text/html'):
            return JsonResponse({'error': MESSAGE}, status=502)

        messages.error(request, MESSAGE)

        return redirect_back(request, 'events:index')
