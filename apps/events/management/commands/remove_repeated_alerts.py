from django.core.management.base import BaseCommand
from django.db import transaction

from apps.events.helpers.repeats import saved_repeats
from apps.events.models import Alert


class Command(BaseCommand):
    help = 'List repeated alerts, or delete them with their photos when --apply is given.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Delete the repeated alerts and their photos')

    def handle(self, *args, **options):
        with transaction.atomic():
            repeats = saved_repeats()
            for alert in repeats:
                when = f'{alert.occurred_at:%Y-%m-%d %H:%M:%S}'
                self.stdout.write(f'{alert}  {alert.camera_name}  {alert.detail}  {when}')
            if options['apply']:
                Alert.objects.filter(pk__in=[alert.pk for alert in repeats]).delete()
        action = 'Deleted' if options['apply'] else 'Found'
        self.stdout.write(f'{action} {len(repeats)} repeated alerts. {Alert.objects.count()} alerts saved now.')
