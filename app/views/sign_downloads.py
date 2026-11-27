from app import docuseal_utils
from app.helpers import RecordNotFound, render_json
from app.models import DocusealSubmitter


def show(request, slug):
    submitter = DocusealSubmitter.objects.filter(slug=slug).first()

    if submitter is None:
        raise RecordNotFound

    return render_json({'url': docuseal_utils.signed_document_url(submitter.docuseal_submission)})
