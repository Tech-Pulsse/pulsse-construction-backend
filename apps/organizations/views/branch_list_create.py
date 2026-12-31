from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.generics import ListCreateAPIView

from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from apps.organizations.models import Branch
from apps.organizations.serializers import BranchSerializer
from core.permissions import HasPermission


@extend_schema(tags=['Branches'])
@extend_schema_view(get=extend_schema(parameters=[
    OpenApiParameter('brand', OpenApiTypes.UUID, description="Only this brand's branches"),
    OpenApiParameter('is_active', OpenApiTypes.BOOL),
]))
class BranchListCreateView(OrganizationScopedMixin, ListCreateAPIView):
    """GET: the organization's branches (sites). POST: add a branch."""

    permission_classes = [HasPermission.per_method(GET='site::List', POST='site::Create')]
    serializer_class = BranchSerializer
    queryset = Branch.objects.select_related('brand', 'manager', 'organization')
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'code', 'city']
    ordering_fields = ['name', 'city', 'created_at']
    ordering = ['name']

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        if params.get('brand'):
            queryset = queryset.filter(brand__uuid=params['brand'])
        if params.get('is_active') in ('true', 'false'):
            queryset = queryset.filter(is_active=params['is_active'] == 'true')
        return queryset
