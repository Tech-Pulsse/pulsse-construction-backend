from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from apps.edge.models import EdgeBox
from apps.edge.serializers import EdgeBoxSerializer, EdgeBoxWithTokenSerializer, box_env
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from core.permissions import HasPermission


@extend_schema(tags=['AI boxes'], request=None, responses=EdgeBoxWithTokenSerializer)
class EdgeBoxRotateTokenView(OrganizationScopedMixin, GenericAPIView):
    """POST: give the box a new token. The old one stops working at once. Shown only this once."""

    permission_classes = [HasPermission.require('site::Update')]
    organization_lookup = 'branch__organization'
    serializer_class = EdgeBoxSerializer
    queryset = EdgeBox.objects.select_related('branch')

    def post(self, request, *args, **kwargs):
        box = self.get_object()
        raw_token = box.set_new_token()
        box.token_rotated_at = timezone.now()
        box.save(update_fields=['token_hash', 'token_prefix', 'token_rotated_at', 'updated_at'])
        data = {**self.get_serializer(box).data, 'token': raw_token, 'box_env': box_env(box, raw_token, request)}
        return Response(data)
