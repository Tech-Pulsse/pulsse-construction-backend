from django.db.models import Count
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.generics import ListCreateAPIView

from apps.organizations.helpers.authorization import filter_by_organization
from apps.organizations.models import Organization
from apps.organizations.serializers import OrganizationCreateSerializer, OrganizationSerializer
from core.permissions import SIGNED_IN, HasPermission

ORGANIZATIONS = Organization.objects.annotate(
    user_count=Count('users', distinct=True), branch_count=Count('branches', distinct=True),
)


@extend_schema(tags=['Organizations'])
@extend_schema_view(
    post=extend_schema(request=OrganizationCreateSerializer, responses={201: OrganizationCreateSerializer}),
)
class OrganizationListCreateView(ListCreateAPIView):
    """GET: platform admins see every organization, everyone else only their own.
    POST: add an organization (platform admin only), optionally with its first user."""

    permission_classes = [HasPermission.per_method(GET=SIGNED_IN, POST='organization::Create')]
    serializer_class = OrganizationSerializer
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'country']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']

    def get_serializer_class(self):
        return OrganizationCreateSerializer if self.request.method == 'POST' else OrganizationSerializer

    def get_queryset(self):
        return filter_by_organization(ORGANIZATIONS.all(), self.request.user, field='id')
