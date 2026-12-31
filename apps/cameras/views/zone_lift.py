from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from apps.cameras.serializers import LiftSwitchSerializer, ZoneSerializer
from core.enums import ZoneType
from core.exceptions import Conflict
from core.permissions import HasPermission

from .zone_base import CameraZoneMixin


@extend_schema(tags=['Zones'], request=LiftSwitchSerializer, responses=ZoneSerializer)
class ZoneLiftSwitchView(CameraZoneMixin, GenericAPIView):
    """POST {"lift_on": true}: the supervisor's crane lift switch, on a crane zone.

    Saving raises the site's config version, so the AI boxes get it within a few seconds.
    """

    permission_classes = [HasPermission.require('crane::Switch')]
    serializer_class = LiftSwitchSerializer

    def post(self, request, *args, **kwargs):
        zone = self.get_object()
        if zone.zone_type != ZoneType.CRANE:
            raise Conflict('Only crane zones have a lift switch.')
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        zone.lift_on = serializer.validated_data['lift_on']
        zone.lift_changed_at = timezone.now()
        zone.lift_changed_by = request.user
        zone.save(update_fields=['lift_on', 'lift_changed_at', 'lift_changed_by', 'updated_at'])
        return Response(ZoneSerializer(zone, context=self.get_serializer_context()).data)
