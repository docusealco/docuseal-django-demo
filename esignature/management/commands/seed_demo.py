from django.core.management.base import BaseCommand

from esignature.models import Account


class Command(BaseCommand):
    help = 'Creates the demo accounts the sign-in page offers. Accounts that already exist are left as they are.'

    def handle(self, *args, **options):
        existing = set(Account.objects.demo().values_list('email', flat=True))

        for email, name in Account.DEMO_ACCOUNTS.items():
            if email in existing:
                self.stdout.write(f'{email} already exists')
            else:
                Account.objects.create_user(email, Account.DEMO_PASSWORD, name=name)
                self.stdout.write(self.style.SUCCESS(f'Created {email}'))
