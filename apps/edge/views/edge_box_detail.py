from drf_spectacular.utils import extend_schema
from rest_framework.generics import RetrieveUpdateDestroyAPIView

from apps.edge.models import EdgeBox
from apps.edge.serializers import EdgeBoxSerializer
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from core.permissions import HasPermission


@extend_schema(tags=['AI boxes'])
class EdgeBoxDetailView(OrganizationScopedMixin, RetrieveUpdateDestroyAPIView):
    """GET one AI box, PATCH it (e.g. is_active: false blocks its token), or DELETE it."""

    permission_classes = [HasPermission.per_method(GET='site::Read', PATCH='site::Update', DELETE='site::Update')]
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']
    organization_lookup = 'branch__organization'
    serializer_class = EdgeBoxSerializer
    queryset = EdgeBox.objects.select_related('branch')
