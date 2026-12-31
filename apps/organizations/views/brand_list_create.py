from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.generics import ListCreateAPIView

from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from apps.organizations.models import Brand
from apps.organizations.serializers import BrandSerializer
from core.permissions import HasPermission


@extend_schema(tags=['Brands'])
class BrandListCreateView(OrganizationScopedMixin, ListCreateAPIView):
    """GET: the organization's brands. POST: add a brand."""

    permission_classes = [HasPermission.per_method(GET='brand::List', POST='brand::Create')]
    serializer_class = BrandSerializer
    queryset = Brand.objects.annotate(branch_count=Count('branches'))
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']
