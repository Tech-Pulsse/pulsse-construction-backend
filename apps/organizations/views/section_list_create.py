from django.db.models import Count
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.generics import ListCreateAPIView

from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from apps.organizations.models import Section
from apps.organizations.serializers import SectionSerializer
from core.permissions import HasPermission


@extend_schema(tags=['Sections'])
@extend_schema_view(get=extend_schema(parameters=[
    OpenApiParameter('branch', OpenApiTypes.UUID, description="Only this branch's sections"),
]))
class SectionListCreateView(OrganizationScopedMixin, ListCreateAPIView):
    """GET: the organization's sections. POST: add a section to a branch."""

    permission_classes = [HasPermission.per_method(GET='site::List', POST='site::Update')]
    organization_lookup = 'branch__organization'
    serializer_class = SectionSerializer
    queryset = Section.objects.select_related('branch').annotate(camera_count=Count('cameras'))
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'code']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.query_params.get('branch'):
            queryset = queryset.filter(branch__uuid=self.request.query_params['branch'])
        return queryset
