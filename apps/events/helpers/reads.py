"""
Read / unread alerts, per user:

- An alert is new (unread) for a user until they open it (GET one alert) or mark it read.
- One user reading an alert does not change it for anyone else.
"""

from django.db.models import Exists, OuterRef
from rest_framework.exceptions import ValidationError

from apps.events.models import AlertRead

READ_CHOICES = ('true', 'false')


def with_read_state(queryset, user):
    """Add `is_read` (bool) to every alert of the queryset."""
    return queryset.annotate(is_read=Exists(AlertRead.objects.filter(alert=OuterRef('pk'), user=user)))


def filter_read(queryset, value):
    """?read=true / false on a queryset from with_read_state()."""
    if value is None:
        return queryset
    if value not in READ_CHOICES:
        raise ValidationError({'read': 'Use true or false.'})
    return queryset.filter(is_read=value == 'true')


def mark_read(user, alert_ids):
    """Mark these alerts read for the user; already-read ones are left as they are. Returns how many were new."""
    alert_ids = list(alert_ids)
    already = set(AlertRead.objects.filter(user=user, alert_id__in=alert_ids).values_list('alert_id', flat=True))
    rows = [AlertRead(alert_id=alert_id, user=user) for alert_id in alert_ids if alert_id not in already]
    AlertRead.objects.bulk_create(rows, ignore_conflicts=True, batch_size=1000)  # a second tab may race us
    return len(rows)
