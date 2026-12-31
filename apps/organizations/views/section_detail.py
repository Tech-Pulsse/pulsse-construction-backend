from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework.generics import RetrieveUpdateDestroyAPIView

from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from apps.organizations.models import Section
from apps.organizations.serializers import SectionSerializer
from core.permissions import HasPermission


@extend_schema(tags=['Sections'])
class SectionDetailView(OrganizationScopedMixin, RetrieveUpdateDestroyAPIView):
    """GET one section, PATCH it, or DELETE it (its cameras stay on the branch)."""

    permission_classes = [HasPermission.per_method(GET='site::Read', PATCH='site::Update', DELETE='site::Update')]
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']
    organization_lookup = 'branch__organization'
    serializer_class = SectionSerializer
    queryset = Section.objects.select_related('branch').annotate(camera_count=Count('cameras'))
