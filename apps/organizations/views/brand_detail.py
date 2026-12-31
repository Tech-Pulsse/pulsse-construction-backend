from django.db.models import Count, ProtectedError
from drf_spectacular.utils import extend_schema
from rest_framework.generics import RetrieveUpdateDestroyAPIView

from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from apps.organizations.models import Brand
from apps.organizations.serializers import BrandSerializer
from core.exceptions import Conflict
from core.permissions import HasPermission


@extend_schema(tags=['Brands'])
class BrandDetailView(OrganizationScopedMixin, RetrieveUpdateDestroyAPIView):
    """GET one brand, PATCH it, or DELETE it (only when it has no branches)."""

    permission_classes = [HasPermission.per_method(GET='brand::Read', PATCH='brand::Update', DELETE='brand::Delete')]
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']
    serializer_class = BrandSerializer
    queryset = Brand.objects.annotate(branch_count=Count('branches'))

    def perform_destroy(self, brand):
        try:
            brand.delete()
        except ProtectedError:
            raise Conflict('This brand still has branches. Move or delete them first.')
