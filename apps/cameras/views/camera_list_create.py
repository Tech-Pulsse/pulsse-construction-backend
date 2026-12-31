from django.db.models import Count
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.generics import ListCreateAPIView

from apps.cameras.models import Camera
from apps.cameras.serializers import CameraSerializer
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from core.enums import CameraState, StreamStatus
from core.permissions import HasPermission


def filter_by_state(queryset, state):
    """Keep cameras in this CameraState (same rule as Camera.state). Unknown or empty: no filter."""
    if state == CameraState.OFF:
        return queryset.filter(is_active=False)
    if state == CameraState.ACTIVE:
        return queryset.filter(is_active=True, stream_status=StreamStatus.ACTIVE)
    if state == CameraState.INACTIVE:
        return queryset.filter(is_active=True).exclude(stream_status=StreamStatus.ACTIVE)
    return queryset


@extend_schema(tags=['Cameras'])
@extend_schema_view(get=extend_schema(parameters=[
    OpenApiParameter('branch', OpenApiTypes.UUID, description="Only this branch's cameras"),
    OpenApiParameter('section', OpenApiTypes.UUID, description="Only this section's cameras"),
    OpenApiParameter('is_active', OpenApiTypes.BOOL),
    OpenApiParameter('status', OpenApiTypes.STR, enum=CameraState.values,
                     description='active: on and video running. inactive: on, not running. off: turned off'),
    OpenApiParameter('stream_status', OpenApiTypes.STR, enum=StreamStatus.values),
]))
class CameraListCreateView(OrganizationScopedMixin, ListCreateAPIView):
    """GET: the organization's cameras. POST: add a camera to a branch."""

    permission_classes = [HasPermission.per_method(GET='camera::List', POST='camera::Create')]
    organization_lookup = 'branch__organization'
    serializer_class = CameraSerializer
    queryset = Camera.objects.select_related('branch', 'section', 'added_by').annotate(zone_count=Count('zones'))
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'branch__name', 'section__name', 'added_by__email']
    ordering_fields = ['name', 'created_at', 'stream_status']
    ordering = ['name']

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        if params.get('branch'):
            queryset = queryset.filter(branch__uuid=params['branch'])
        if params.get('section'):
            queryset = queryset.filter(section__uuid=params['section'])
        if params.get('is_active') in ('true', 'false'):
            queryset = queryset.filter(is_active=params['is_active'] == 'true')
        queryset = filter_by_state(queryset, params.get('status'))
        if params.get('stream_status') in StreamStatus.values:
            queryset = queryset.filter(stream_status=params['stream_status'])
        return queryset

    def perform_create(self, serializer):
        user = self.request.user
        serializer.save(added_by=user if getattr(user, 'pk', None) else None)
