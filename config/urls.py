from django.urls import path
from django.views.decorators.csrf import csrf_exempt

from app.helpers import route, static_page
from app.views import accounts, document_audit_logs, document_downloads, documents, docuseal_webhooks, event_documents, \
    event_fields, event_share, events, health, join, sessions, sign, sign_downloads, template_previews, templates

urlpatterns = [
    path('up', route(get=health.show)),

    path('', route(get=events.index)),

    path('session/new', route(get=sessions.new)),
    path('session', route(post=sessions.create, delete=sessions.destroy)),
    path('accounts/new', route(get=accounts.new)),
    path('accounts', route(post=accounts.create)),

    path('events', route(get=events.index, post=events.create)),
    path('events/new', route(get=events.new)),
    path('events/<id>/edit', route(get=events.edit)),
    path('events/<id>', route(get=events.show, patch=events.update, put=events.update, delete=events.destroy)),
    path('events/<event_id>/documents',
         route(get=event_documents.show, patch=event_documents.update, put=event_documents.update)),
    path('events/<event_id>/fields', route(get=event_fields.show)),
    path('events/<event_id>/share', route(get=event_share.show)),

    path('templates', route(get=templates.index, post=templates.create)),
    path('templates/new', route(get=templates.new)),
    path('templates/<id>/edit', route(get=templates.edit)),
    path('templates/<id>',
         route(get=templates.show, patch=templates.update, put=templates.update, delete=templates.destroy)),
    path('templates/<template_id>/preview', route(get=template_previews.show)),

    path('documents', route(get=documents.index, post=documents.create)),
    path('documents/new', route(get=documents.new)),
    path('documents/<id>/edit', route(get=documents.edit)),
    path('documents/<id>',
         route(get=documents.show, patch=documents.update, put=documents.update, delete=documents.destroy)),
    path('documents/<document_id>/download', route(get=document_downloads.show)),
    path('documents/<document_id>/audit_log', route(get=document_audit_logs.show)),

    path('join/<slug>', route(get=join.show, patch=join.update, put=join.update)),

    path('sign/<slug>', route(get=sign.show)),
    path('sign/<slug>/download', route(get=sign_downloads.show)),

    path('docuseal_webhooks', csrf_exempt(route(post=docuseal_webhooks.create))),
]

handler400 = static_page(400)
handler404 = static_page(404)
handler500 = static_page(500)
