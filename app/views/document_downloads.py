from app import docuseal_utils
from app.helpers import authenticated, current_account, find, render_json


@authenticated
def show(request, document_id):
    document = find(current_account(request).documents, document_id)

    return render_json({'url': docuseal_utils.signed_document_url(document.docuseal_submission)})
