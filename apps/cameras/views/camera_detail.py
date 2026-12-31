from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework.generics import RetrieveUpdateDestroyAPIView

from apps.cameras.models import Camera
from apps.cameras.serializers import CameraSerializer
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from core.permissions import HasPermission


@extend_schema(tags=['Cameras'])
class CameraDetailView(OrganizationScopedMixin, RetrieveUpdateDestroyAPIView):
    """GET one camera, PATCH it, or DELETE it with its zones."""

    permission_classes = [
        HasPermission.per_method(GET='camera::Read', PATCH='camera::Update', DELETE='camera::Delete'),
    ]
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']
    organization_lookup = 'branch__organization'
    serializer_class = CameraSerializer
    queryset = Camera.objects.select_related('branch', 'section', 'added_by').annotate(zone_count=Count('zones'))
