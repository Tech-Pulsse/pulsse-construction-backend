"""
Load the permission list and create the default roles.

    python manage.py seed_roles            # safe to re-run
    python manage.py seed_roles --reset    # also put default roles back to their default permissions

Permissions are always brought in line with permission_catalog.PERMISSIONS (added or
renamed, never deleted). A default role that does not exist yet is created with its
default permissions. One that exists only gets the permissions that are new in this run,
so changes made in the admin survive a re-run, unless --reset is given.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import Permission, Role
from apps.accounts.permission_catalog import DEFAULT_ROLES, PERMISSIONS


class Command(BaseCommand):
    help = 'Load permissions and create the default roles (owner, admin, manager, supervisor, safety officer, viewer).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Reset existing default roles to their default permissions.',
        )

    @transaction.atomic
    def handle(self, *args, reset=False, **options):
        new_codes = set()
        for code, name, category, description, super_admin_only in PERMISSIONS:
            _, created = Permission.objects.update_or_create(
                code=code,
                defaults={
                    'name': name,
                    'category': category,
                    'description': description,
                    'is_super_admin_only': super_admin_only,
                },
            )
            if created:
                new_codes.add(code)
                self.stdout.write(f'  + permission {code}')

        by_code = {p.code: p for p in Permission.objects.all()}
        for key, (label, description, codes) in DEFAULT_ROLES.items():
            role, created = Role.objects.get_or_create(
                key=key, defaults={'name': label, 'description': description},
            )
            if created or reset:
                if reset:
                    role.name, role.description = label, description
                    role.save(update_fields=['name', 'description', 'updated_at'])
                role.permissions.set([by_code[code] for code in codes])
                verb = 'created' if created else 'reset'
                self.stdout.write(f'  {verb} role {key} "{label}" ({len(codes)} permissions)')
            else:
                role.permissions.add(*(by_code[code] for code in codes if code in new_codes))
                self.stdout.write(f'  kept role {key} (already exists; --reset to restore defaults)')

        self.stdout.write(self.style.SUCCESS(
            f'{len(PERMISSIONS)} permissions, {len(DEFAULT_ROLES)} default roles.'
        ))
