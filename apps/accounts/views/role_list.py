from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework.generics import ListAPIView

from apps.accounts.models import Role
from apps.accounts.serializers import RoleSerializer
from core.permissions import HasPermission


@extend_schema(tags=['Roles'])
class RoleListView(ListAPIView):
    """GET /api/roles/: every role with its permission codes."""

    permission_classes = [HasPermission.require('role::List')]
    serializer_class = RoleSerializer
    pagination_class = None
    # order_by is required: Django drops Meta.ordering on queries with an aggregate.
    queryset = Role.objects.prefetch_related('permissions').annotate(user_count=Count('users')).order_by('name')
