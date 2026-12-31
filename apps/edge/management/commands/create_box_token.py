"""
Add an AI box to a branch and print the values for its .env file.

    python manage.py create_box_token <branch_uuid> --name "AI box 1"

The token is printed once and never stored in readable form. Lost it? Rotate it
through the API (POST .../edge-boxes/<uuid>/rotate-token/).
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.edge.models import EdgeBox
from apps.edge.serializers import box_env
from apps.organizations.models import Branch


class Command(BaseCommand):
    help = 'Add an AI box to a branch and print its token and .env values (shown once).'

    def add_arguments(self, parser):
        parser.add_argument('branch_uuid', help="The branch's uuid (the box's LOCATION_ID)")
        parser.add_argument('--name', default='AI box 1', help='Box name, unique in the branch')

    @transaction.atomic
    def handle(self, branch_uuid, name, **options):
        try:
            branch = Branch.objects.select_related('organization').get(uuid=branch_uuid)
        except (Branch.DoesNotExist, ValueError):
            raise CommandError(f'No branch with uuid {branch_uuid}.')
        if EdgeBox.objects.filter(branch=branch, name__iexact=name).exists():
            raise CommandError(f'Branch "{branch}" already has a box named "{name}". Use --name.')

        box = EdgeBox(branch=branch, name=name)
        raw_token = box.set_new_token()
        box.save()

        self.stdout.write(self.style.SUCCESS(f'Added AI box "{name}" to {branch} ({branch.organization}).'))
        self.stdout.write('Put these in the box\'s .env. The token is shown only now:\n')
        for key, value in box_env(box, raw_token).items():
            self.stdout.write(f'{key}={value}')
