import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import get_random_string


def random_id():
    return get_random_string(14)


def random_uuid():
    return str(uuid.uuid4())


def normalize_email(email):
    return email.strip().lower()


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Status(models.TextChoices):
    DRAFT = 'draft', 'Draft'
    EXPIRED = 'expired', 'Expired'
    DECLINED = 'declined', 'Declined'
    AWAITING = 'awaiting', 'Awaiting signature'
    OPENED = 'opened', 'Opened'
    STARTED = 'started', 'Started'
    COMPLETED = 'completed', 'Signed'


PROGRESS = [Status.DECLINED, Status.AWAITING, Status.OPENED, Status.STARTED, Status.COMPLETED]


class ArchivableQuerySet(models.QuerySet):
    def active(self):
        return self.filter(archived_at__isnull=True)

    def archived(self):
        return self.filter(archived_at__isnull=False)

    def archive_counts(self):
        return self.aggregate(
            active=Count('pk', filter=Q(archived_at__isnull=True)),
            archived=Count('pk', filter=Q(archived_at__isnull=False)),
        )


class ArchivableModel(models.Model):
    archived_at = models.DateTimeField(null=True, blank=True)

    objects = ArchivableQuerySet.as_manager()

    class Meta:
        abstract = True

    def archive(self):
        self.archived_at = timezone.now()
        self.save(update_fields=['archived_at', 'updated_at'])


class AccountManager(BaseUserManager):
    def get_by_natural_key(self, email):
        return self.get(email=normalize_email(email))

    def create_user(self, email, password, **fields):
        account = self.model(email=normalize_email(email), **fields)
        account.set_password(password)
        account.save()

        return account

    def demo(self):
        return self.filter(email__in=self.model.DEMO_ACCOUNTS).order_by('pk')


class Account(AbstractBaseUser, TimestampedModel):
    DEMO_ACCOUNTS = {
        'northside@example.com': 'Northside Tech Meetups',
        'lakeshore@example.com': 'Lakeshore Running Club',
        'summit@example.com': 'Summit Events Co',
    }
    DEMO_PASSWORD = 'password'

    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True, error_messages={'unique': 'This email has already been taken.'})

    objects = AccountManager()

    USERNAME_FIELD = 'email'

    def __str__(self):
        return self.name


class DocusealTemplateQuerySet(ArchivableQuerySet):
    def reusable(self):
        return self.filter(reusable=True)


class DocusealTemplate(ArchivableModel, TimestampedModel):
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='docuseal_templates')
    name = models.CharField(max_length=255)
    docuseal_id = models.IntegerField(unique=True)
    slug = models.CharField(max_length=255, unique=True)
    external_id = models.CharField(max_length=255, unique=True, default=random_uuid)
    reusable = models.BooleanField(default=True)
    roles = models.JSONField(default=list)

    objects = DocusealTemplateQuerySet.as_manager()

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('templates:detail', args=[self.pk])


class DocusealSubmission(TimestampedModel):
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='docuseal_submissions')
    docuseal_template = models.ForeignKey(
        DocusealTemplate, on_delete=models.PROTECT, related_name='docuseal_submissions'
    )
    docuseal_id = models.IntegerField(unique=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    expired_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f'Submission {self.docuseal_id}'

    @property
    def is_completed(self):
        return self.completed_at is not None

    @property
    def is_expired(self):
        return self.expired_at is not None and not self.is_completed

    @property
    def status(self):
        if self.is_expired:
            return Status.EXPIRED

        statuses = (submitter.status for submitter in self.docuseal_submitters.all())

        return min(statuses, key=PROGRESS.index, default=Status.AWAITING)


class DocusealSubmitter(TimestampedModel):
    docuseal_submission = models.ForeignKey(
        DocusealSubmission, on_delete=models.PROTECT, related_name='docuseal_submitters'
    )
    docuseal_id = models.IntegerField(unique=True)
    slug = models.CharField(max_length=255, unique=True)
    external_id = models.CharField(max_length=255, unique=True, default=random_uuid)
    name = models.CharField(max_length=255)
    email = models.EmailField(blank=True)
    role = models.CharField(max_length=255, blank=True)
    opened_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    declined_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['pk']

    def __str__(self):
        return self.name

    @property
    def is_completed(self):
        return self.completed_at is not None

    @property
    def status(self):
        if self.completed_at:
            return Status.COMPLETED
        elif self.declined_at:
            return Status.DECLINED
        elif self.started_at:
            return Status.STARTED
        elif self.opened_at:
            return Status.OPENED
        else:
            return Status.AWAITING


class Event(ArchivableModel, TimestampedModel):
    class Kind(models.TextChoices):
        MEETING = 'meeting', 'Meeting'
        CONFERENCE = 'conference', 'Conference'
        SPORT = 'sport', 'Sports event'

    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='events')
    docuseal_template = models.ForeignKey(
        DocusealTemplate, on_delete=models.PROTECT, null=True, blank=True, related_name='events'
    )
    slug = models.CharField(max_length=255, unique=True, default=random_id)
    name = models.CharField(max_length=255)
    kind = models.CharField(max_length=255, choices=Kind, default=Kind.CONFERENCE)
    starts_on = models.DateField()
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('events:detail', args=[self.pk])

    @property
    def is_past(self):
        return self.starts_on < timezone.localdate()

    @property
    def is_registration_open(self):
        return self.docuseal_template_id is not None and not self.is_past


class Attendee(TimestampedModel):
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='attendees')
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name='attendees')
    docuseal_submitter = models.OneToOneField(DocusealSubmitter, on_delete=models.PROTECT, related_name='attendee')
    name = models.CharField(max_length=255)
    email = models.EmailField()

    def __str__(self):
        return self.name

    @property
    def slug(self):
        return self.docuseal_submitter.slug

    @property
    def is_completed(self):
        return self.docuseal_submitter.is_completed

    @property
    def completed_at(self):
        return self.docuseal_submitter.completed_at


class DocumentQuerySet(ArchivableQuerySet):
    def draft(self):
        return self.filter(docuseal_submission__isnull=True)

    def sent(self):
        return self.filter(docuseal_submission__isnull=False)


class Document(ArchivableModel, TimestampedModel):
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='documents')
    docuseal_template = models.ForeignKey(DocusealTemplate, on_delete=models.PROTECT, related_name='documents')
    docuseal_submission = models.OneToOneField(
        DocusealSubmission, on_delete=models.PROTECT, null=True, blank=True, related_name='document'
    )
    attendee = models.OneToOneField(Attendee, on_delete=models.PROTECT, null=True, blank=True, related_name='document')

    objects = DocumentQuerySet.as_manager()

    def __str__(self):
        return f'Document {self.pk}'

    def get_absolute_url(self):
        return reverse('documents:fields' if self.is_draft else 'documents:detail', args=[self.pk])

    @property
    def is_draft(self):
        return self.docuseal_submission_id is None

    @property
    def is_viewable(self):
        return self.archived_at is None or self.is_completed

    @property
    def status(self):
        return Status.DRAFT if self.is_draft else self.docuseal_submission.status

    @property
    def submitters(self):
        return [] if self.is_draft else self.docuseal_submission.docuseal_submitters.all()

    @property
    def is_completed(self):
        return not self.is_draft and self.docuseal_submission.is_completed

    @property
    def is_expired(self):
        return not self.is_draft and self.docuseal_submission.is_expired

    @property
    def completed_at(self):
        return None if self.is_draft else self.docuseal_submission.completed_at
