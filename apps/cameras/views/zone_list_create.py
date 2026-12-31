from drf_spectacular.utils import extend_schema
from rest_framework.generics import ListCreateAPIView

from core.permissions import HasPermission

from .zone_base import CameraZoneMixin


@extend_schema(tags=['Zones'])
class ZoneListCreateView(CameraZoneMixin, ListCreateAPIView):
    """GET: the camera's zones (not paged: a camera has few). POST: draw a zone."""

    permission_classes = [HasPermission.per_method(GET='camera::Read', POST='camera::Update')]
    pagination_class = None
