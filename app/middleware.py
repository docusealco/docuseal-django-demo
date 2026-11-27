import logging

from app.docuseal_utils import ApiError
from app.helpers import RecordNotFound, redirect_back_or_to, render

logger = logging.getLogger(__name__)


class RescueMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if len(request.path_info) > 1:
            request.path_info = request.path_info.rstrip('/')

        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, RecordNotFound):
            return render(request, 'not_found/show.html', status=404)

        if isinstance(exception, ApiError):
            logger.error('DocuSeal request failed: %s', exception)

            return redirect_back_or_to(request, '/', alert='We could not reach the document service. Please try again.')
