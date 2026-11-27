import json
import re
import secrets
from datetime import date

import bcrypt
from django.db import models
from django.db.models import F
from django.utils import timezone

EMAIL_FORMAT = re.compile(r'\A[^@\s]+@[^@\s]+\.[^@\s]+\Z', re.ASCII)
BASE58_ALPHABET = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def base58():
    return ''.join(secrets.choice(BASE58_ALPHABET) for _ in range(14))


def blank(value):
    return value is None or not str(value).strip()


def normalize_email(email):
    return email.strip().lower()


class BigSerialField(models.BigAutoField):
    def db_type(self, connection):
        return 'bigserial'

    def db_type_suffix(self, connection):
        return None


class TimestampField(models.DateTimeField):
    def db_type(self, connection):
        return 'timestamp(6) without time zone'


class JSONTextField(models.TextField):
    def from_db_value(self, value, expression, connection):
        return value if value is None else json.loads(value)

    def get_prep_value(self, value):
        return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


# Django limits index names to 30 characters for databases this app does not use.
class Index(models.Index):
    max_name_length = 63


def unique_index(table, column):
    return models.UniqueConstraint(F(column), name=f'index_{table}_on_{column}')


def reference_index(table, column):
    return Index(fields=[column], name=f'index_{table}_on_{column}')


def reference(model, **options):
    return models.ForeignKey(model, on_delete=models.DO_NOTHING, db_index=False, **options)


class Model(models.Model):
    id = BigSerialField(primary_key=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.updated_at = timezone.now()
        self.created_at = self.created_at or self.updated_at

        super().save(*args, **kwargs)


class ActiveQuerySet(models.QuerySet):
    def active(self):
        return self.filter(archived_at__isnull=True)

    def archived(self):
        return self.filter(archived_at__isnull=False)

    def reusable(self):
        return self.filter(reusable=True)

    def draft(self):
        return self.filter(docuseal_submission__isnull=True)


class Account(Model):
    DEMO_PASSWORD = 'password'
    DEMO_ACCOUNTS = [
        {'name': 'Northside Tech Meetups', 'email': 'northside@example.com'},
        {'name': 'Lakeshore Running Club', 'email': 'lakeshore@example.com'},
        {'name': 'Summit Events Co', 'email': 'summit@example.com'},
    ]

    name = models.CharField()
    email = models.CharField()
    password_digest = models.CharField()
    created_at = TimestampField()
    updated_at = TimestampField()

    password = None

    class Meta:
        db_table = 'accounts'
        constraints = [unique_index('accounts', 'email')]

    @classmethod
    def authenticate_by(cls, email, password):
        account = cls.objects.filter(email=normalize_email(email)).first()

        # Rails writes $2a$ bcrypt digests, which the default Django hashers do not read.
        if account and bcrypt.checkpw(password.encode()[:72], account.password_digest.encode()):
            return account

    def set_password(self, password):
        self.password = password

        if password and len(password.encode()) <= 72:
            self.password_digest = bcrypt.hashpw(password.encode(), bcrypt.gensalt(prefix=b'2a')).decode()

    def validate(self):
        email = normalize_email(self.email or '')
        self.errors = []

        if not self.password:
            self.errors.append("Password can't be blank")
        elif len(self.password.encode()) > 72:
            self.errors.append('Password is too long')
        if blank(self.name):
            self.errors.append("Name can't be blank")
        if blank(email):
            self.errors.append("Email can't be blank")
        if Account.objects.filter(email=email).exists():
            self.errors.append('Email has already been taken')
        if not EMAIL_FORMAT.search(email):
            self.errors.append('Email is invalid')
        if self.password and len(self.password) < 6:
            self.errors.append('Password is too short (minimum is 6 characters)')

        return not self.errors

    def save(self, *args, **kwargs):
        self.email = normalize_email(self.email)

        super().save(*args, **kwargs)


class DocusealTemplate(Model):
    account = reference(Account, related_name='docuseal_templates')
    name = models.CharField()
    docuseal_id = models.IntegerField()
    slug = models.CharField()
    external_id = models.CharField(default=base58)
    reusable = models.BooleanField(default=True, db_default=True)
    roles = JSONTextField(default=list, db_default=[])
    archived_at = TimestampField(null=True)
    created_at = TimestampField()
    updated_at = TimestampField()

    objects = ActiveQuerySet.as_manager()

    class Meta:
        db_table = 'docuseal_templates'
        indexes = [reference_index('docuseal_templates', 'account_id')]
        constraints = [
            unique_index('docuseal_templates', 'docuseal_id'),
            unique_index('docuseal_templates', 'external_id'),
            unique_index('docuseal_templates', 'slug'),
        ]


class DocusealSubmission(Model):
    STATUSES = ['declined', 'awaiting', 'opened', 'started', 'completed']

    account = reference(Account, related_name='docuseal_submissions')
    docuseal_template = reference(DocusealTemplate, related_name='docuseal_submissions')
    docuseal_id = models.IntegerField()
    completed_at = TimestampField(null=True)
    expired_at = TimestampField(null=True)
    created_at = TimestampField()
    updated_at = TimestampField()

    class Meta:
        db_table = 'docuseal_submissions'
        indexes = [
            reference_index('docuseal_submissions', 'account_id'),
            reference_index('docuseal_submissions', 'docuseal_template_id'),
        ]
        constraints = [unique_index('docuseal_submissions', 'docuseal_id')]

    @property
    def submitters(self):
        return sorted(self.docuseal_submitters.all(), key=lambda submitter: submitter.id)

    @property
    def completed(self):
        return self.completed_at is not None

    @property
    def expired(self):
        return self.expired_at is not None and not self.completed

    @property
    def status(self):
        if self.expired:
            return 'expired'

        return min((submitter.status for submitter in self.submitters), key=self.STATUSES.index, default=None)


class DocusealSubmitter(Model):
    docuseal_submission = reference(DocusealSubmission, related_name='docuseal_submitters')
    docuseal_id = models.IntegerField()
    slug = models.CharField()
    external_id = models.CharField(default=base58)
    name = models.CharField()
    email = models.CharField(null=True)
    role = models.CharField(null=True)
    opened_at = TimestampField(null=True)
    started_at = TimestampField(null=True)
    declined_at = TimestampField(null=True)
    completed_at = TimestampField(null=True)
    created_at = TimestampField()
    updated_at = TimestampField()

    class Meta:
        db_table = 'docuseal_submitters'
        indexes = [reference_index('docuseal_submitters', 'docuseal_submission_id')]
        constraints = [
            unique_index('docuseal_submitters', 'docuseal_id'),
            unique_index('docuseal_submitters', 'external_id'),
            unique_index('docuseal_submitters', 'slug'),
        ]

    @property
    def attendee(self):
        return self.attendees.first()

    @property
    def completed(self):
        return self.completed_at is not None

    @property
    def status(self):
        if self.completed_at:
            return 'completed'
        elif self.declined_at:
            return 'declined'
        elif self.started_at:
            return 'started'
        elif self.opened_at:
            return 'opened'
        else:
            return 'awaiting'


class Event(Model):
    KINDS = {'meeting': 'Meeting', 'conference': 'Conference', 'sport': 'Sports event'}

    account = reference(Account, related_name='events')
    docuseal_template = reference(DocusealTemplate, null=True, related_name='events')
    slug = models.CharField(default=base58)
    name = models.CharField()
    kind = models.CharField()
    starts_on = models.DateField()
    description = models.TextField(null=True)
    archived_at = TimestampField(null=True)
    created_at = TimestampField()
    updated_at = TimestampField()

    objects = ActiveQuerySet.as_manager()

    starts_on_was = None

    class Meta:
        db_table = 'events'
        indexes = [
            reference_index('events', 'account_id'),
            reference_index('events', 'docuseal_template_id'),
        ]
        constraints = [unique_index('events', 'slug')]

    @classmethod
    def from_db(cls, *args):
        event = super().from_db(*args)
        event.starts_on_was = event.starts_on

        return event

    @property
    def kind_label(self):
        return self.KINDS.get(self.kind)

    @property
    def registration_open(self):
        return self.docuseal_template_id is not None and self.starts_on >= date.today()

    @property
    def past(self):
        return self.starts_on < date.today()

    @property
    def min_starts_on(self):
        return min(filter(None, [date.today(), self.starts_on_was]))

    def validate(self):
        self.errors = []

        if blank(self.name):
            self.errors.append("Name can't be blank")
        if self.starts_on is None:
            self.errors.append("Date can't be blank")
        if self.kind not in self.KINDS:
            self.errors.append('Kind is not included in the list')
        if self.starts_on != self.starts_on_was and (self.starts_on is None or self.starts_on < date.today()):
            self.errors.append("Date can't be in the past")

        return not self.errors


class Attendee(Model):
    account = reference(Account, related_name='attendees')
    event = reference(Event, related_name='attendees')
    docuseal_submitter = reference(DocusealSubmitter, related_name='attendees')
    name = models.CharField()
    email = models.CharField()
    created_at = TimestampField()
    updated_at = TimestampField()

    class Meta:
        db_table = 'attendees'
        indexes = [
            reference_index('attendees', 'account_id'),
            reference_index('attendees', 'event_id'),
        ]
        constraints = [unique_index('attendees', 'docuseal_submitter_id')]

    @property
    def document(self):
        return next(iter(self.documents.all()), None)

    @property
    def slug(self):
        return self.docuseal_submitter.slug

    @property
    def completed(self):
        return self.docuseal_submitter.completed

    @property
    def completed_at(self):
        return self.docuseal_submitter.completed_at

    def validate(self):
        email = normalize_email(self.email or '')
        self.errors = []

        if blank(self.name):
            self.errors.append("Name can't be blank")
        if blank(email):
            self.errors.append("Email can't be blank")
        if not EMAIL_FORMAT.search(email):
            self.errors.append('Email is invalid')
        if Attendee.objects.filter(event=self.event, email=email).exists():
            self.errors.append('Email is already registered for this event')

        return not self.errors

    def save(self, *args, **kwargs):
        self.email = normalize_email(self.email)

        super().save(*args, **kwargs)


class Document(Model):
    account = reference(Account, related_name='documents')
    docuseal_template = reference(DocusealTemplate, related_name='documents')
    docuseal_submission = reference(DocusealSubmission, null=True, related_name='documents')
    attendee = reference(Attendee, null=True, related_name='documents')
    archived_at = TimestampField(null=True)
    created_at = TimestampField()
    updated_at = TimestampField()

    objects = ActiveQuerySet.as_manager()

    class Meta:
        db_table = 'documents'
        indexes = [
            reference_index('documents', 'account_id'),
            reference_index('documents', 'docuseal_template_id'),
        ]
        constraints = [
            unique_index('documents', 'attendee_id'),
            unique_index('documents', 'docuseal_submission_id'),
        ]

    @property
    def path(self):
        return f'/documents/{self.id}/edit' if self.draft else f'/documents/{self.id}'

    @property
    def viewable(self):
        return self.archived_at is None or self.completed

    @property
    def download_path(self):
        return f'/documents/{self.id}/download'

    @property
    def audit_log_path(self):
        return f'/documents/{self.id}/audit_log'

    @property
    def draft(self):
        return self.docuseal_submission_id is None

    @property
    def status(self):
        return 'draft' if self.draft else self.docuseal_submission.status

    @property
    def docuseal_submitters(self):
        return [] if self.draft else self.docuseal_submission.submitters

    @property
    def completed(self):
        return not self.draft and self.docuseal_submission.completed

    @property
    def expired(self):
        return not self.draft and self.docuseal_submission.expired

    @property
    def completed_at(self):
        return None if self.draft else self.docuseal_submission.completed_at
