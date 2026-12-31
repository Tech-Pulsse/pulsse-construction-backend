from django.db.models import ProtectedError
from drf_spectacular.utils import extend_schema
from rest_framework.generics import RetrieveUpdateDestroyAPIView

from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from apps.organizations.models import Branch
from apps.organizations.serializers import BranchSerializer
from core.exceptions import Conflict
from core.permissions import HasPermission


@extend_schema(tags=['Branches'])
class BranchDetailView(OrganizationScopedMixin, RetrieveUpdateDestroyAPIView):
    """GET one branch (site), PATCH it, or DELETE it (only when it has no cameras or AI boxes)."""

    permission_classes = [HasPermission.per_method(GET='site::Read', PATCH='site::Update', DELETE='site::Delete')]
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']
    serializer_class = BranchSerializer
    queryset = Branch.objects.select_related('brand', 'manager', 'organization')

    def perform_destroy(self, branch):
        try:
            branch.delete()
        except ProtectedError:
            raise Conflict('This branch still has cameras, AI boxes, alerts or counts. It cannot be deleted.')
