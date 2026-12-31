from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.generics import ListAPIView

from apps.cameras.models import Zone
from apps.cameras.serializers import ZoneWithCameraSerializer
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from core.enums import ZoneService, ZoneType
from core.permissions import HasPermission


@extend_schema(tags=['Zones'])
@extend_schema_view(get=extend_schema(parameters=[
    OpenApiParameter('branch', OpenApiTypes.UUID),
    OpenApiParameter('section', OpenApiTypes.UUID),
    OpenApiParameter('camera', OpenApiTypes.UUID),
    OpenApiParameter('zone_type', OpenApiTypes.STR, enum=ZoneType.values),
    OpenApiParameter('service', OpenApiTypes.STR, enum=ZoneService.values, description='Zones running this check'),
    OpenApiParameter('is_active', OpenApiTypes.BOOL),
]))
class ZoneOrganizationListView(OrganizationScopedMixin, ListAPIView):
    """GET: every zone in the organization, on every camera, with its camera, branch and section."""

    permission_classes = [HasPermission.require('camera::List')]
    organization_lookup = 'camera__branch__organization'
    serializer_class = ZoneWithCameraSerializer
    queryset = Zone.objects.select_related('camera__branch', 'camera__section')
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'camera__name']
    ordering_fields = ['name', 'created_at', 'zone_type']
    ordering = ['camera__name', 'name']

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        for param, field in [('branch', 'camera__branch__uuid'), ('section', 'camera__section__uuid'),
                             ('camera', 'camera__uuid')]:
            if params.get(param):
                queryset = queryset.filter(**{field: params[param]})
        if params.get('zone_type') in ZoneType.values:
            queryset = queryset.filter(zone_type=params['zone_type'])
        if params.get('service') in ZoneService.values:
            queryset = queryset.filter(services__contains=[params['service']])
        if params.get('is_active') in ('true', 'false'):
            queryset = queryset.filter(is_active=params['is_active'] == 'true')
        return queryset
