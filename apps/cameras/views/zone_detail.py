from drf_spectacular.utils import extend_schema
from rest_framework.generics import RetrieveUpdateDestroyAPIView

from core.permissions import HasPermission

from .zone_base import CameraZoneMixin


@extend_schema(tags=['Zones'])
class ZoneDetailView(CameraZoneMixin, RetrieveUpdateDestroyAPIView):
    """GET one zone, PATCH it (e.g. new points), or DELETE it."""

    permission_classes = [
        HasPermission.per_method(GET='camera::Read', PATCH='camera::Update', DELETE='camera::Update'),
    ]
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']
