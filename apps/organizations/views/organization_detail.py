from django.db.models import ProtectedError
from drf_spectacular.utils import extend_schema
from rest_framework.generics import RetrieveUpdateDestroyAPIView

from apps.organizations.helpers.authorization import filter_by_organization
from apps.organizations.serializers import OrganizationSerializer
from core.exceptions import Conflict
from core.permissions import SIGNED_IN, HasPermission

from .organization_list_create import ORGANIZATIONS


@extend_schema(tags=['Organizations'])
class OrganizationDetailView(RetrieveUpdateDestroyAPIView):
    """GET your organization (platform admins: any), PATCH it, or DELETE it (platform admin only,
    and only when it has no users, brands or branches)."""

    permission_classes = [
        HasPermission.per_method(GET=SIGNED_IN, PATCH='organization::Update', DELETE='organization::Delete'),
    ]
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']
    serializer_class = OrganizationSerializer

    def get_queryset(self):
        # Another organization is simply not found (404).
        return filter_by_organization(ORGANIZATIONS.all(), self.request.user, field='id')

    def perform_destroy(self, organization):
        try:
            organization.delete()
        except ProtectedError:
            raise Conflict('This organization still has users, brands or branches. Remove them first.')
