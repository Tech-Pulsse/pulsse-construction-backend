"""Query-string filters shared by the alert list and the alert summary."""

import re
from datetime import datetime, time, timezone

from django.db.models import Q
from rest_framework.exceptions import ValidationError

from core.dates import parse_date, parse_datetime
from core.enums import AlertDecision, AlertSeverity, AlertStatus, AlertType

REVIEWED = 'reviewed'
STATUS_FILTERS = [*AlertStatus.values, REVIEWED]
WAITING = 'waiting'
DECISION_FILTERS = [WAITING, *AlertDecision.values]
_NUMBER = re.compile(r'^(?:alr-?)?(\d+)$', re.IGNORECASE)


def parse_time(value, name, end_of_day=False):
    """An ISO time, or a date (its start, or its end with end_of_day), in UTC."""
    moment = parse_datetime(value)
    if moment is None:
        day = parse_date(value)
        if day is None:
            raise ValidationError({name: 'Use a time like 2026-12-26T10:15:00Z or a date like 2026-12-26.'})
        moment = datetime.combine(day, time.max if end_of_day else time.min)
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _choices(queryset, params):
    for param, field, values in [('status', 'status', STATUS_FILTERS), ('type', 'alert_type', AlertType.values),
                                 ('severity', 'severity', AlertSeverity.values)]:
        if params.get(param):
            if params[param] not in values:
                raise ValidationError({param: f'Use one of: {", ".join(values)}.'})
            if params[param] == REVIEWED:
                queryset = queryset.exclude(status=AlertStatus.OPEN)
            else:
                queryset = queryset.filter(**{field: params[param]})
    return queryset


def _decision(queryset, value):
    if not value:
        return queryset
    if value not in DECISION_FILTERS:
        raise ValidationError({'decision': f'Use one of: {", ".join(DECISION_FILTERS)}.'})
    if value == WAITING:
        return queryset.filter(decision='').exclude(status=AlertStatus.OPEN)
    return queryset.filter(decision=value)


def _links(queryset, params):
    for param, field in [('branch', 'branch__uuid'), ('section', 'camera__section__uuid'),
                         ('camera', 'camera__uuid'), ('zone', 'zone__uuid')]:
        if params.get(param):
            queryset = queryset.filter(**{field: params[param]})
    return queryset


def _times(queryset, params):
    if params.get('from'):
        queryset = queryset.filter(occurred_at__gte=parse_time(params['from'], 'from'))
    if params.get('to'):
        queryset = queryset.filter(occurred_at__lte=parse_time(params['to'], 'to', end_of_day=True))
    if params.get('since'):
        # On arrival time, not event time: a late batch has older event times and would be missed.
        queryset = queryset.filter(received_at__gt=parse_time(params['since'], 'since'))
    return queryset


def _search(queryset, text):
    text = text.strip()
    match = _NUMBER.match(text)
    query = Q(camera_name__icontains=text) | Q(zone_name__icontains=text) | Q(camera__section__name__icontains=text)
    if match:
        query |= Q(number=int(match.group(1)))
    return queryset.filter(query)


def filter_alerts(queryset, params, with_status=True):
    """Apply ?status ?decision ?type ?severity ?branch ?section ?camera ?zone ?from ?to ?since ?search
    ?shadow ?setup."""
    if with_status:
        queryset = _decision(_choices(queryset, params), params.get('decision'))
    else:
        queryset = _choices(queryset, {key: value for key, value in params.items() if key != 'status'})
    queryset = _times(_links(queryset, params), params)
    if params.get('search'):
        queryset = _search(queryset, params['search'])
    shadow = params.get('shadow', 'false')
    if shadow in ('true', 'false'):
        queryset = queryset.filter(shadow=shadow == 'true')
    elif shadow != 'all':
        raise ValidationError({'shadow': 'Use true, false or all.'})
    setup = params.get('setup', 'all')
    if setup in ('true', 'false'):
        queryset = queryset.filter(setup=setup == 'true')
    elif setup != 'all':
        raise ValidationError({'setup': 'Use true, false or all.'})
    return queryset
