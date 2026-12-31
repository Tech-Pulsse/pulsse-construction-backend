from drf_spectacular.utils import extend_schema
from rest_framework.generics import ListAPIView

from apps.accounts.models import Permission
from apps.accounts.serializers import PermissionSerializer
from core.permissions import HasPermission


@extend_schema(tags=['Roles'])
class PermissionListView(ListAPIView):
    """GET /api/roles/permissions/: every permission code, for building role screens."""

    permission_classes = [HasPermission.require('role::List')]
    serializer_class = PermissionSerializer
    pagination_class = None
    queryset = Permission.objects.all()
