"""Every cameras serializer, so callers import from `apps.cameras.serializers`."""

from .actions import (
    BulkDeleteResultSerializer,
    BulkDeleteSerializer,
    StreamStatusSerializer,
    StreamTokenRequestSerializer,
    StreamTokenRotatedSerializer,
    StreamTokenSerializer,
)
from .camera import CameraSerializer
from .crane import CraneFilterSerializer, CraneListSerializer, crane_status
from .edge import EdgeCameraSerializer
from .organization_map import OrganizationMapSerializer
from .zone import (
    LiftSwitchSerializer,
    ZoneBulkSaveResultSerializer,
    ZoneBulkSaveSerializer,
    ZoneSerializer,
    ZoneWithCameraSerializer,
)

__all__ = [
    'CraneFilterSerializer', 'CraneListSerializer', 'crane_status',
    'LiftSwitchSerializer',
    'BulkDeleteResultSerializer', 'BulkDeleteSerializer', 'CameraSerializer', 'EdgeCameraSerializer',
    'OrganizationMapSerializer',
    'StreamStatusSerializer', 'StreamTokenRequestSerializer', 'StreamTokenRotatedSerializer',
    'StreamTokenSerializer', 'ZoneBulkSaveResultSerializer', 'ZoneBulkSaveSerializer', 'ZoneSerializer',
    'ZoneWithCameraSerializer',
]
