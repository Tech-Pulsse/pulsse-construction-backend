from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from apps.cameras.models import Camera
from apps.cameras.serializers import BulkDeleteResultSerializer, BulkDeleteSerializer
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from core.permissions import HasPermission


@extend_schema(tags=['Cameras'], request=BulkDeleteSerializer, responses=BulkDeleteResultSerializer)
class CameraBulkDeleteView(OrganizationScopedMixin, GenericAPIView):
    """POST {"ids": [...]}: delete several cameras (and their zones) at once.

    Ids that are not this organization's cameras are listed in `not_found_ids`, not refused.
    """

    permission_classes = [HasPermission.require('camera::Delete')]
    organization_lookup = 'branch__organization'
    serializer_class = BulkDeleteSerializer
    queryset = Camera.objects.all()

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        wanted = list(dict.fromkeys(serializer.validated_data['ids']))  # drop repeats, keep order
        with transaction.atomic():
            cameras = self.get_queryset().filter(uuid__in=wanted)
            found = set(cameras.values_list('uuid', flat=True))
            cameras.delete()
        return Response({
            'deleted_count': len(found),
            'deleted_ids': [uuid for uuid in wanted if uuid in found],
            'not_found_ids': [uuid for uuid in wanted if uuid not in found],
        })
