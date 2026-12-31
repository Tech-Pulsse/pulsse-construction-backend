from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view, inline_serializer
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import GenericAPIView, ListAPIView, RetrieveAPIView
from rest_framework.response import Response

from apps.events.helpers.filters import DECISION_FILTERS, STATUS_FILTERS, filter_alerts
from apps.events.helpers.photo_link import token_matches
from apps.events.helpers.reads import filter_read, mark_read, with_read_state
from apps.events.helpers.visibility import visible_to
from apps.events.models import Alert, AlertRead
from apps.events.serializers import (
    AlertDecideSerializer,
    AlertDetailSerializer,
    AlertMarkReadSerializer,
    AlertResolveSerializer,
    AlertSerializer,
)
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from core.enums import AlertSeverity, AlertStatus, AlertType
from core.exceptions import Conflict
from core.permissions import HasPermission

ALERTS = Alert.objects.select_related(
    'branch', 'camera__section', 'zone', 'resolved_by__role', 'decided_by__role', 'edge_box',
)
FILTERS = [
    OpenApiParameter('status', OpenApiTypes.STR, enum=STATUS_FILTERS,
                     description='reviewed = resolved and false_alarm together'),
    OpenApiParameter('decision', OpenApiTypes.STR, enum=DECISION_FILTERS,
                     description='waiting = reviewed, but no final decision yet'),
    OpenApiParameter('type', OpenApiTypes.STR, enum=AlertType.values),
    OpenApiParameter('severity', OpenApiTypes.STR, enum=AlertSeverity.values),
    OpenApiParameter('branch', OpenApiTypes.UUID),
    OpenApiParameter('section', OpenApiTypes.UUID),
    OpenApiParameter('camera', OpenApiTypes.UUID),
    OpenApiParameter('zone', OpenApiTypes.UUID),
    OpenApiParameter('from', OpenApiTypes.STR, description='Time or date (UTC); on when it happened'),
    OpenApiParameter('to', OpenApiTypes.STR, description='Time or date (UTC), included'),
    OpenApiParameter('since', OpenApiTypes.DATETIME, description='Only alerts received after this time (live poll)'),
    OpenApiParameter('search', OpenApiTypes.STR, description='Number (1043 or ALR-1043), camera, zone, section'),
    OpenApiParameter('shadow', OpenApiTypes.STR, enum=['false', 'true', 'all'], description='Default false'),
    OpenApiParameter('setup', OpenApiTypes.STR, enum=['false', 'true', 'all'],
                     description='Default all. Only super admins ever get setup alerts'),
]
READ = OpenApiParameter('read', OpenApiTypes.STR, enum=['false', 'true'],
                        description='false = only new alerts (not yet opened by you)')


class AlertScopedMixin(OrganizationScopedMixin):
    queryset = ALERTS

    def get_queryset(self):
        return with_read_state(visible_to(super().get_queryset(), self.request.user), self.request.user)


@extend_schema(tags=['Alerts'])
@extend_schema_view(get=extend_schema(parameters=[*FILTERS, READ]))
class AlertListView(AlertScopedMixin, ListAPIView):
    """GET: the organization's alerts, newest first. Shadow-mode alerts are hidden unless ?shadow=true/all.

    `is_read: false` = new for you. `?read=false` lists only those.
    """

    permission_classes = [HasPermission.require('alert::List')]
    serializer_class = AlertSerializer

    def get_queryset(self):
        params = self.request.query_params
        alerts = filter_read(filter_alerts(super().get_queryset(), params), params.get('read'))
        return alerts.order_by('-occurred_at', '-id')


@extend_schema(
    tags=['Alerts'], parameters=[p for p in FILTERS if p.name not in ('status', 'decision', 'shadow')],
    responses=inline_serializer('AlertSummary', {
        'open': serializers.IntegerField(), 'critical_open': serializers.IntegerField(),
        'resolved': serializers.IntegerField(), 'false_alarm': serializers.IntegerField(),
        'reviewed': serializers.IntegerField(help_text='resolved + false_alarm'),
        'waiting_decision': serializers.IntegerField(help_text='Reviewed, but no final decision yet'),
        'unread': serializers.IntegerField(help_text='New for you (not opened yet), any status'),
        'by_type': serializers.DictField(child=serializers.IntegerField()),
    }),
)
class AlertSummaryView(AlertScopedMixin, GenericAPIView):
    """GET: the 4 cards of the Alerts page, plus `unread` (for the bell). Same filters as the list;
    shadow alerts never count."""

    permission_classes = [HasPermission.require('alert::List')]

    def get(self, request, *args, **kwargs):
        params = {**request.query_params.dict(), 'shadow': 'false'}
        alerts = visible_to(Alert.objects.filter(organization=self.get_organization()), request.user)
        alerts = with_read_state(alerts, request.user)
        alerts = filter_alerts(alerts, params, with_status=False)
        totals = alerts.aggregate(
            open=Count('id', filter=Q(status=AlertStatus.OPEN)),
            critical_open=Count('id', filter=Q(status=AlertStatus.OPEN, severity=AlertSeverity.CRITICAL)),
            resolved=Count('id', filter=Q(status=AlertStatus.RESOLVED)),
            false_alarm=Count('id', filter=Q(status=AlertStatus.FALSE_ALARM)),
            reviewed=Count('id', filter=~Q(status=AlertStatus.OPEN)),
            waiting_decision=Count('id', filter=~Q(status=AlertStatus.OPEN) & Q(decision='')),
            unread=Count('id', filter=Q(is_read=False)),
        )
        by_type = alerts.values('alert_type').annotate(n=Count('id')).order_by()
        return Response({**totals, 'by_type': {row['alert_type']: row['n'] for row in by_type}})


@extend_schema(tags=['Alerts'])
class AlertDetailView(AlertScopedMixin, RetrieveAPIView):
    """GET one alert, with its full box data. Opening it marks it read for you."""

    permission_classes = [HasPermission.require('alert::Read')]
    serializer_class = AlertDetailSerializer

    def get_object(self):
        alert = super().get_object()
        if not alert.is_read:
            mark_read(self.request.user, [alert.pk])
            alert.is_read = True
        return alert


@extend_schema(
    tags=['Alerts'], responses={(200, 'image/jpeg'): OpenApiTypes.BINARY},
    parameters=[OpenApiParameter('token', OpenApiTypes.STR, description='From photo_url; works 10 minutes')],
)
class AlertPhotoView(AlertScopedMixin, GenericAPIView):
    """GET the alert photo (JPEG). Works with the signed `token` from `photo_url` (for <img>), or a login
    with alert::Read in this organization."""

    permission_classes = [HasPermission.require('alert::Read')]

    def check_permissions(self, request):
        if 'token' not in request.query_params:  # a signed link is checked in get() instead
            super().check_permissions(request)

    def get(self, request, organization_id, uuid):
        token = request.query_params.get('token')
        if token is None:
            alert = self.get_object()
        elif token_matches(token, organization_id, uuid):
            alert = Alert.objects.filter(organization_id=organization_id, uuid=uuid).first()
        else:
            raise PermissionDenied('This photo link has expired. Load the alert again for a new one.')
        if alert is None or not alert.photo:
            raise Http404
        response = FileResponse(alert.photo.open('rb'), content_type='image/jpeg')
        response['Cache-Control'] = 'private, max-age=600'
        return response


@extend_schema(tags=['Alerts'], request=AlertResolveSerializer, responses=AlertDetailSerializer)
class AlertResolveView(AlertScopedMixin, GenericAPIView):
    """POST {"status": "resolved" | "false_alarm", "note": "..."}: close an open alert. 409 if already closed."""

    permission_classes = [HasPermission.require('alert::Resolve')]
    serializer_class = AlertResolveSerializer

    def post(self, request, *args, **kwargs):
        alert = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # Only from open, in one statement: two people pressing at once cannot both win.
        changed = Alert.objects.filter(pk=alert.pk, status=AlertStatus.OPEN).update(
            status=serializer.validated_data['status'], note=serializer.validated_data['note'],
            resolved_by=request.user, resolved_at=timezone.now(),
        )
        if not changed:
            raise Conflict('This alert is already closed.')
        alert = self.get_queryset().get(pk=alert.pk)
        return Response(AlertDetailSerializer(alert, context=self.get_serializer_context()).data)


@extend_schema(tags=['Alerts'], request=AlertDecideSerializer, responses=AlertDetailSerializer)
class AlertDecideView(AlertScopedMixin, GenericAPIView):
    """POST {"decision": "no_issue" | "problem", "note": "..."}: the final decision on a reviewed alert.

    409 while the alert is still open. Sending it again replaces the decision; the first mark is kept.
    """

    permission_classes = [HasPermission.require('alert::Decide')]
    serializer_class = AlertDecideSerializer

    def post(self, request, *args, **kwargs):
        alert = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if alert.status == AlertStatus.OPEN:
            raise Conflict('Mark this alert as fixed or false alarm first.')
        Alert.objects.filter(pk=alert.pk).update(
            decision=serializer.validated_data['decision'], decision_note=serializer.validated_data['note'],
            decided_by=request.user, decided_at=timezone.now(),
        )
        alert = self.get_queryset().get(pk=alert.pk)
        return Response(AlertDetailSerializer(alert, context=self.get_serializer_context()).data)


@extend_schema(
    tags=['Alerts'], request=AlertMarkReadSerializer,
    responses=inline_serializer('AlertMarkReadResult', {'marked': serializers.IntegerField()}),
)
class AlertMarkReadView(AlertScopedMixin, GenericAPIView):
    """POST {"uuids": [...]} or {"all": true}: mark alerts read for you. `marked` = how many were new."""

    permission_classes = [HasPermission.require('alert::List')]
    serializer_class = AlertMarkReadSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        alerts = self.get_queryset().filter(is_read=False)
        if not serializer.validated_data['all']:
            alerts = alerts.filter(uuid__in=serializer.validated_data['uuids'])
        return Response({'marked': mark_read(request.user, alerts.values_list('pk', flat=True))})


@extend_schema(tags=['Alerts'], request=None, responses=AlertSerializer)
class AlertMarkUnreadView(AlertScopedMixin, GenericAPIView):
    """POST: make one alert new (unread) again, for you only."""

    permission_classes = [HasPermission.require('alert::List')]

    def post(self, request, *args, **kwargs):
        alert = self.get_object()
        AlertRead.objects.filter(alert=alert, user=request.user).delete()
        alert.is_read = False
        return Response(AlertSerializer(alert, context=self.get_serializer_context()).data)
