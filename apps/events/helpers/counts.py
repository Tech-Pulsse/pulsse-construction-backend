"""
People count rules (In / Out page):

- A day is 00:00 to 24:00 in the branch time zone.
- A row counts on the day of its period_end (a minute ending at 00:00 belongs to the new day).
- In / out = SUM of the rows; inside now = in - out, never below 0, back to 0 every midnight.
"""

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Max, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.events.models import PeopleCount
from apps.organizations.models import Branch
from core.dates import parse_date

STALE_AFTER = timedelta(minutes=3)
BUCKETS = {'15m': timedelta(minutes=15), 'hour': timedelta(hours=1)}
MAX_DAYS = 366


def branch_from(params, organization):
    if not params.get('branch'):
        raise ValidationError({'branch': 'Choose a branch: ?branch=<uuid>.'})
    return get_object_or_404(Branch.objects.select_related('organization'), uuid=params['branch'],
                             organization=organization)


def branches_from(params, organization):
    """The ?branch given, or every branch of the organization (in / out page "all sites")."""
    if params.get('branch'):
        return [branch_from(params, organization)]
    return list(Branch.objects.filter(organization=organization).select_related('organization').order_by('name'))


def branch_zone(branch):
    return ZoneInfo(branch.time_zone or branch.organization.time_zone)


def today(branch):
    return timezone.now().astimezone(branch_zone(branch)).date()


def parse_day(value, name, default):
    if not value:
        return default
    day = parse_date(value)
    if day is None:
        raise ValidationError({name: 'Use a date like 2026-12-26.'})
    return day


def day_range(branch, day: date):
    zone = branch_zone(branch)
    start = datetime.combine(day, time.min, tzinfo=zone)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone)
    return start, end


def rows_for_day(branch, day):
    start, end = day_range(branch, day)
    return PeopleCount.objects.filter(branch=branch, period_end__gte=start, period_end__lt=end)


def rows_for_days(branches_and_days):
    branch_ids = defaultdict(list)
    for branch, day in branches_and_days:
        branch_ids[day_range(branch, day)].append(branch.pk)
    condition = Q(pk__in=[])
    for (start, end), ids in branch_ids.items():
        condition |= Q(branch__in=ids, period_end__gte=start, period_end__lt=end)
    return PeopleCount.objects.filter(condition)


def totals_by_branch(branches_and_days):
    rows = rows_for_days(branches_and_days).values('branch_id').annotate(
        i=Sum('in_count'), o=Sum('out_count'), last=Max('period_end')).order_by()
    return {row['branch_id']: row for row in rows}


def fresh_branch_ids(branches):
    since = timezone.now() - STALE_AFTER
    return set(
        PeopleCount.objects.filter(branch__in=branches, period_end__gte=since)
        .order_by().values_list('branch_id', flat=True).distinct()
    )
