"""
The site's config version: the AI box reloads its config only when this number changes.

Raised by apps/edge/signals.py on every change the box must see. Always raised with an
SQL `+ 1`, never written from a loaded copy, so two changes at once both count.
"""

from django.db.models import F
from django.utils import timezone

from apps.organizations.models import Branch


def bump_config_version(*branch_ids):
    ids = {branch_id for branch_id in branch_ids if branch_id}
    if ids:
        Branch.objects.filter(pk__in=ids).update(
            config_version=F('config_version') + 1, config_updated_at=timezone.now(),
        )
