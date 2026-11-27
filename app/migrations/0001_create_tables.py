from django.db import migrations, models

from app.models import BigSerialField, JSONTextField, TimestampField, base58, reference, reference_index, unique_index


# Django adds foreign keys as DEFERRABLE INITIALLY DEFERRED at the end of the migration. They are created here
# instead and made immediate, like the foreign keys Rails creates.
def make_foreign_keys_immediate(apps, schema_editor):
    for sql in schema_editor.deferred_sql:
        schema_editor.execute(sql)

    schema_editor.deferred_sql.clear()

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT conrelid::regclass, conname FROM pg_constraint WHERE contype = 'f' AND condeferrable")

        for table, name in cursor.fetchall():
            schema_editor.execute(f'ALTER TABLE {table} ALTER CONSTRAINT "{name}" NOT DEFERRABLE')


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='Account',
            fields=[
                ('id', BigSerialField(primary_key=True, serialize=False)),
                ('name', models.CharField()),
                ('email', models.CharField()),
                ('password_digest', models.CharField()),
                ('created_at', TimestampField()),
                ('updated_at', TimestampField()),
            ],
            options={
                'db_table': 'accounts',
                'constraints': [unique_index('accounts', 'email')],
            },
        ),
        migrations.CreateModel(
            name='DocusealTemplate',
            fields=[
                ('id', BigSerialField(primary_key=True, serialize=False)),
                ('account', reference('app.account', related_name='docuseal_templates')),
                ('name', models.CharField()),
                ('docuseal_id', models.IntegerField()),
                ('slug', models.CharField()),
                ('external_id', models.CharField(default=base58)),
                ('reusable', models.BooleanField(default=True, db_default=True)),
                ('roles', JSONTextField(default=list, db_default=[])),
                ('archived_at', TimestampField(null=True)),
                ('created_at', TimestampField()),
                ('updated_at', TimestampField()),
            ],
            options={
                'db_table': 'docuseal_templates',
                'indexes': [reference_index('docuseal_templates', 'account_id')],
                'constraints': [
                    unique_index('docuseal_templates', 'docuseal_id'),
                    unique_index('docuseal_templates', 'external_id'),
                    unique_index('docuseal_templates', 'slug'),
                ],
            },
        ),
        migrations.CreateModel(
            name='DocusealSubmission',
            fields=[
                ('id', BigSerialField(primary_key=True, serialize=False)),
                ('account', reference('app.account', related_name='docuseal_submissions')),
                ('docuseal_template', reference('app.docusealtemplate', related_name='docuseal_submissions')),
                ('docuseal_id', models.IntegerField()),
                ('completed_at', TimestampField(null=True)),
                ('expired_at', TimestampField(null=True)),
                ('created_at', TimestampField()),
                ('updated_at', TimestampField()),
            ],
            options={
                'db_table': 'docuseal_submissions',
                'indexes': [
                    reference_index('docuseal_submissions', 'account_id'),
                    reference_index('docuseal_submissions', 'docuseal_template_id'),
                ],
                'constraints': [unique_index('docuseal_submissions', 'docuseal_id')],
            },
        ),
        migrations.CreateModel(
            name='DocusealSubmitter',
            fields=[
                ('id', BigSerialField(primary_key=True, serialize=False)),
                ('docuseal_submission', reference('app.docusealsubmission', related_name='docuseal_submitters')),
                ('docuseal_id', models.IntegerField()),
                ('slug', models.CharField()),
                ('external_id', models.CharField(default=base58)),
                ('name', models.CharField()),
                ('email', models.CharField(null=True)),
                ('role', models.CharField(null=True)),
                ('opened_at', TimestampField(null=True)),
                ('started_at', TimestampField(null=True)),
                ('declined_at', TimestampField(null=True)),
                ('completed_at', TimestampField(null=True)),
                ('created_at', TimestampField()),
                ('updated_at', TimestampField()),
            ],
            options={
                'db_table': 'docuseal_submitters',
                'indexes': [reference_index('docuseal_submitters', 'docuseal_submission_id')],
                'constraints': [
                    unique_index('docuseal_submitters', 'docuseal_id'),
                    unique_index('docuseal_submitters', 'external_id'),
                    unique_index('docuseal_submitters', 'slug'),
                ],
            },
        ),
        migrations.CreateModel(
            name='Event',
            fields=[
                ('id', BigSerialField(primary_key=True, serialize=False)),
                ('account', reference('app.account', related_name='events')),
                ('docuseal_template', reference('app.docusealtemplate', null=True, related_name='events')),
                ('slug', models.CharField(default=base58)),
                ('name', models.CharField()),
                ('kind', models.CharField()),
                ('starts_on', models.DateField()),
                ('description', models.TextField(null=True)),
                ('archived_at', TimestampField(null=True)),
                ('created_at', TimestampField()),
                ('updated_at', TimestampField()),
            ],
            options={
                'db_table': 'events',
                'indexes': [
                    reference_index('events', 'account_id'),
                    reference_index('events', 'docuseal_template_id'),
                ],
                'constraints': [unique_index('events', 'slug')],
            },
        ),
        migrations.CreateModel(
            name='Attendee',
            fields=[
                ('id', BigSerialField(primary_key=True, serialize=False)),
                ('account', reference('app.account', related_name='attendees')),
                ('event', reference('app.event', related_name='attendees')),
                ('docuseal_submitter', reference('app.docusealsubmitter', related_name='attendees')),
                ('name', models.CharField()),
                ('email', models.CharField()),
                ('created_at', TimestampField()),
                ('updated_at', TimestampField()),
            ],
            options={
                'db_table': 'attendees',
                'indexes': [
                    reference_index('attendees', 'account_id'),
                    reference_index('attendees', 'event_id'),
                ],
                'constraints': [unique_index('attendees', 'docuseal_submitter_id')],
            },
        ),
        migrations.CreateModel(
            name='Document',
            fields=[
                ('id', BigSerialField(primary_key=True, serialize=False)),
                ('account', reference('app.account', related_name='documents')),
                ('docuseal_template', reference('app.docusealtemplate', related_name='documents')),
                ('docuseal_submission', reference('app.docusealsubmission', null=True, related_name='documents')),
                ('attendee', reference('app.attendee', null=True, related_name='documents')),
                ('archived_at', TimestampField(null=True)),
                ('created_at', TimestampField()),
                ('updated_at', TimestampField()),
            ],
            options={
                'db_table': 'documents',
                'indexes': [
                    reference_index('documents', 'account_id'),
                    reference_index('documents', 'docuseal_template_id'),
                ],
                'constraints': [
                    unique_index('documents', 'attendee_id'),
                    unique_index('documents', 'docuseal_submission_id'),
                ],
            },
        ),
        migrations.RunPython(make_foreign_keys_immediate, migrations.RunPython.noop),
    ]
