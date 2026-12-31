from collections import defaultdict
from datetime import timedelta

from django.db.models import Max, Sum
from django.db.models.functions import TruncDate
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cameras.models import Zone
from apps.events.helpers import counts
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from core.enums import ZoneType
from core.permissions import HasPermission

_utc = serializers.DateTimeField()
BRANCH = OpenApiParameter('branch', OpenApiTypes.UUID, required=True)
BRANCH_OPTIONAL = OpenApiParameter('branch', OpenApiTypes.UUID, description='Leave out for all branches (all sites)')
DATE = OpenApiParameter('date', OpenApiTypes.DATE, description='Default: today in the branch time zone')


def _time(value):
    return _utc.to_representation(value) if value else None


def _latest(values):
    values = [value for value in values if value]
    return max(values) if values else None


class PeopleCountView(OrganizationScopedMixin, APIView):
    permission_classes = [HasPermission.require('count::List')]

    def branch_and_day(self):
        branch = counts.branch_from(self.request.query_params, self.get_organization())
        day = counts.parse_day(self.request.query_params.get('date'), 'date', counts.today(branch))
        return branch, day

    def branches_and_days(self):
        """[(branch, day)]: ?branch or all branches; each branch uses its own local "today"."""
        params = self.request.query_params
        branches = counts.branches_from(params, self.get_organization())
        return [(branch, counts.parse_day(params.get('date'), 'date', counts.today(branch))) for branch in branches]


def _summary(branch_totals):
    total_in = total_out = inside = 0
    viewed_today = []
    for branch, day, branch_in, branch_out in branch_totals:
        total_in += branch_in
        total_out += branch_out
        inside += max(0, branch_in - branch_out)
        if day == counts.today(branch):
            viewed_today.append(branch)
    fresh = counts.fresh_branch_ids(viewed_today)
    stale = any(branch.pk not in fresh for branch in viewed_today)
    return {'in': total_in, 'out': total_out, 'inside_now': inside, 'stale': stale}


def _sums_by_branch(pairs):
    sums = defaultdict(dict)
    rows = counts.rows_for_days(pairs).values('branch_id', 'gate_uuid').annotate(
        i=Sum('in_count'), o=Sum('out_count'), name=Max('gate_name'), last=Max('period_end')).order_by('gate_uuid')
    for row in rows:
        sums[row['branch_id']][row['gate_uuid']] = row
    return sums


def _lines_by_branch(pairs):
    lines = defaultdict(list)
    zones = Zone.objects.filter(
        camera__branch__in=[branch for branch, _ in pairs], zone_type=ZoneType.COUNT_LINE,
    ).select_related('camera__section').order_by('camera__name', 'name')
    for zone in zones:
        lines[zone.camera.branch_id].append(zone)
    return lines


def _gate_rows(branch, day, lines, sums):
    gates = []
    for zone in lines:
        row = sums.pop(zone.uuid, {})
        location = f'{branch.name} / {zone.camera.section.name}' if zone.camera.section_id else branch.name
        gates.append({'gate_uuid': zone.uuid, 'gate': zone.name, 'camera': zone.camera.name, 'location': location,
                      'in': row.get('i', 0), 'out': row.get('o', 0)})
    for gate_uuid, row in sums.items():  # gates deleted since: their counts still show
        gates.append({'gate_uuid': gate_uuid, 'gate': row['name'], 'camera': None, 'location': branch.name,
                      'in': row['i'], 'out': row['o']})
    for gate in gates:
        gate.update({'branch_uuid': branch.uuid, 'date': day, 'in_minus_out': gate['in'] - gate['out']})
    return gates


@extend_schema(tags=['People count'], parameters=[BRANCH_OPTIONAL, DATE], responses=OpenApiTypes.OBJECT)
class PeopleCountGatesView(PeopleCountView):
    """GET: one row per gate (count line), with that day's in / out, plus their `summary` (the page's cards).

    No ?branch = every branch.
    """

    def get(self, request, *args, **kwargs):
        gates, branch_totals = [], []
        pairs = self.branches_and_days()
        lines, sums = _lines_by_branch(pairs), _sums_by_branch(pairs)
        updated_at = _latest([row['last'] for gate_sums in sums.values() for row in gate_sums.values()])
        for branch, day in pairs:
            rows = _gate_rows(branch, day, lines[branch.pk], sums[branch.pk])
            gates += rows
            branch_totals.append((branch, day, sum(row['in'] for row in rows), sum(row['out'] for row in rows)))
        return Response({'updated_at': _time(updated_at), 'summary': _summary(branch_totals), 'gates': gates})


@extend_schema(
    tags=['People count'], parameters=[BRANCH_OPTIONAL, DATE],
    responses=inline_serializer('PeopleCountSummary', {
        'in': serializers.IntegerField(), 'out': serializers.IntegerField(), 'inside_now': serializers.IntegerField(),
        'updated_at': serializers.DateTimeField(allow_null=True), 'stale': serializers.BooleanField(),
    }),
)
class PeopleCountSummaryView(PeopleCountView):
    """GET: In today, Out today, Inside now (never below 0 per branch). No ?branch = every branch added up.

    `stale`: a branch viewed on its today has had no count for 3 minutes.
    """

    def get(self, request, *args, **kwargs):
        pairs = self.branches_and_days()
        totals = counts.totals_by_branch(pairs)
        branch_totals = [
            (branch, day, totals.get(branch.pk, {}).get('i', 0), totals.get(branch.pk, {}).get('o', 0))
            for branch, day in pairs
        ]
        updated_at = _latest([row['last'] for row in totals.values()])
        return Response({**_summary(branch_totals), 'updated_at': _time(updated_at)})


@extend_schema(
    tags=['People count'], responses=OpenApiTypes.OBJECT,
    parameters=[BRANCH, DATE, OpenApiParameter('bucket', OpenApiTypes.STR, enum=list(counts.BUCKETS)),
                OpenApiParameter('gate', OpenApiTypes.UUID, description='Only this gate')],
)
class PeopleCountTimelineView(PeopleCountView):
    """GET: in / out per hour (or 15 minutes) across the day, every bucket listed (zeros too)."""

    def get(self, request, *args, **kwargs):
        branch, day = self.branch_and_day()
        bucket_name = request.query_params.get('bucket', 'hour')
        if bucket_name not in counts.BUCKETS:
            raise ValidationError({'bucket': 'Use 15m or hour.'})
        step = counts.BUCKETS[bucket_name]
        start, end = counts.day_range(branch, day)
        buckets = []
        moment = start
        while moment < end:
            buckets.append({'start': _time(moment), 'in': 0, 'out': 0})
            moment += step
        rows = counts.rows_for_day(branch, day)
        if request.query_params.get('gate'):
            rows = rows.filter(gate_uuid=request.query_params['gate'])
        for period_end, in_count, out_count in rows.values_list('period_end', 'in_count', 'out_count'):
            row = buckets[min(int((period_end - start) / step), len(buckets) - 1)]
            row['in'] += in_count
            row['out'] += out_count
        return Response({'date': day, 'bucket': bucket_name, 'rows': buckets})


@extend_schema(
    tags=['People count'], responses=OpenApiTypes.OBJECT,
    parameters=[BRANCH, OpenApiParameter('from', OpenApiTypes.DATE, description='Default: 6 days before `to`'),
                OpenApiParameter('to', OpenApiTypes.DATE, description='Default: today')],
)
class PeopleCountDailyView(PeopleCountView):
    """GET: in / out per day (history), every day listed. At most 366 days."""

    def get(self, request, *args, **kwargs):
        branch = counts.branch_from(request.query_params, self.get_organization())
        last = counts.parse_day(request.query_params.get('to'), 'to', counts.today(branch))
        first = counts.parse_day(request.query_params.get('from'), 'from', last - timedelta(days=6))
        if first > last or (last - first).days >= counts.MAX_DAYS:
            raise ValidationError({'from': f'"from" must be on or before "to", at most {counts.MAX_DAYS} days.'})
        start, _ = counts.day_range(branch, first)
        _, end = counts.day_range(branch, last)
        sums = {
            row['day']: row
            for row in counts.PeopleCount.objects.filter(branch=branch, period_end__gte=start, period_end__lt=end)
            .annotate(day=TruncDate('period_end', tzinfo=counts.branch_zone(branch)))
            .values('day').annotate(i=Sum('in_count'), o=Sum('out_count')).order_by()
        }
        days = [first + timedelta(days=n) for n in range((last - first).days + 1)]
        return Response({'rows': [
            {'date': day, 'in': sums.get(day, {}).get('i', 0), 'out': sums.get(day, {}).get('o', 0)} for day in days
        ]})
