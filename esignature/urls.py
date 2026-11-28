from django.contrib.auth.views import LogoutView
from django.urls import include, path
from django.views.generic import TemplateView

from esignature.views import auth, documents, events, public, templates, webhooks

event_patterns = [
    path('', events.EventListView.as_view(), name='index'),
    path('events/new/', events.EventCreateView.as_view(), name='create'),
    path('events/<int:pk>/', events.EventDetailView.as_view(), name='detail'),
    path('events/<int:pk>/edit/', events.EventUpdateView.as_view(), name='update'),
    path('events/<int:pk>/archive/', events.EventArchiveView.as_view(), name='archive'),
    path('events/<int:pk>/documents/', events.EventDocumentsView.as_view(), name='documents'),
    path('events/<int:pk>/fields/', events.EventFieldsView.as_view(), name='fields'),
    path('events/<int:pk>/share/', events.EventShareView.as_view(), name='share'),
    path('events/<int:pk>/setup/documents/', events.EventDocumentsView.as_view(in_setup=True), name='setup_documents'),
    path('events/<int:pk>/setup/fields/', events.EventFieldsView.as_view(in_setup=True), name='setup_fields'),
]

template_patterns = [
    path('templates/', templates.TemplateListView.as_view(), name='index'),
    path('templates/new/', templates.TemplateCreateView.as_view(), name='create'),
    path('templates/<int:pk>/', templates.TemplateDetailView.as_view(), name='detail'),
    path('templates/<int:pk>/edit/', templates.TemplateEditView.as_view(), name='edit'),
    path('templates/<int:pk>/preview/', templates.TemplatePreviewView.as_view(), name='preview'),
    path('templates/<int:pk>/sync/', templates.TemplateSyncView.as_view(), name='sync'),
    path('templates/<int:pk>/archive/', templates.TemplateArchiveView.as_view(), name='archive'),
]

document_patterns = [
    path('documents/', documents.DocumentListView.as_view(), name='index'),
    path('documents/new/', documents.DocumentCreateView.as_view(), name='create'),
    path(
        'documents/new/<int:template_pk>/',
        documents.DocumentCreateFromTemplateView.as_view(),
        name='create_from_template',
    ),
    path('documents/<int:pk>/', documents.DocumentDetailView.as_view(), name='detail'),
    path('documents/<int:pk>/fields/', documents.DocumentFieldsView.as_view(), name='fields'),
    path('documents/<int:pk>/signers/', documents.DocumentSignersView.as_view(), name='signers'),
    path('documents/<int:pk>/archive/', documents.DocumentArchiveView.as_view(), name='archive'),
    path('documents/<int:pk>/download/', documents.DocumentDownloadView.as_view(), name='download'),
    path('documents/<int:pk>/audit_log/', documents.DocumentAuditLogView.as_view(), name='audit_log'),
]

urlpatterns = [
    path('', include((event_patterns, 'events'))),
    path('', include((template_patterns, 'templates'))),
    path('', include((document_patterns, 'documents'))),
    path('login/', auth.LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('signup/', auth.SignupView.as_view(), name='signup'),
    path('join/<str:slug>/', public.JoinView.as_view(), name='join'),
    path('sign/<str:slug>/', public.SignView.as_view(), name='sign'),
    path('sign/<str:slug>/download/', public.SignDownloadView.as_view(), name='sign_download'),
    path('webhooks/docuseal/', webhooks.DocusealWebhookView.as_view(), name='docuseal_webhook'),
    path('robots.txt', TemplateView.as_view(template_name='robots.txt', content_type='text/plain')),
]
