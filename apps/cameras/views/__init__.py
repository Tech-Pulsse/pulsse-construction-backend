"""
Camera and zone endpoints, all inside one organization.

    GET, POST           /api/organizations/<id>/cameras/                          (camera::List, camera::Create)
    POST                /api/organizations/<id>/cameras/bulk-delete/              (camera::Delete)
    GET, PATCH, DELETE  /api/organizations/<id>/cameras/<uuid>/                   (camera::Read, Update, Delete)
    POST                /api/organizations/<id>/cameras/<uuid>/stream-token/      (camera::Read)
    POST                /api/organizations/<id>/cameras/<uuid>/rotate-stream-token/  (camera::Update)
    GET, POST           /api/organizations/<id>/cameras/<camera_uuid>/zones/          (camera::Read, camera::Update)
    POST                /api/organizations/<id>/cameras/<camera_uuid>/zones/bulk-save/  (camera::Update)
    GET, PATCH, DELETE  /api/organizations/<id>/cameras/<camera_uuid>/zones/<uuid>/   (camera::Read, Update, Update)
    POST                /api/organizations/<id>/cameras/<camera_uuid>/zones/<uuid>/lift/  (crane::Switch)
    GET                 /api/organizations/<id>/zones/                            (camera::List) every zone
    GET                 /api/organizations/<id>/cranes/                           (camera::List) crane zones and lifts
    GET                 /api/organizations/<id>/map/                              (site::List and camera::List)

Cameras take ?branch=, ?section= (uuids), ?is_active=, ?stream_status=, ?search=, ?ordering=.
Deleting a camera deletes its zones. The AI box reads cameras and reports stream status
through /api/edge/cameras/ (apps/edge).
"""

from .camera_bulk_delete import CameraBulkDeleteView
from .camera_detail import CameraDetailView
from .camera_list_create import CameraListCreateView
from .camera_stream_token import CameraRotateStreamTokenView, CameraStreamTokenView
from .crane_list import CraneListView
from .organization_map import OrganizationMapView
from .zone_bulk_save import ZoneBulkSaveView
from .zone_detail import ZoneDetailView
from .zone_lift import ZoneLiftSwitchView
from .zone_list_create import ZoneListCreateView
from .zone_organization_list import ZoneOrganizationListView

__all__ = [
    'CameraBulkDeleteView', 'CameraDetailView', 'CameraListCreateView', 'CameraRotateStreamTokenView',
    'CameraStreamTokenView', 'CraneListView', 'OrganizationMapView', 'ZoneBulkSaveView', 'ZoneDetailView',
    'ZoneLiftSwitchView', 'ZoneListCreateView', 'ZoneOrganizationListView',
]
