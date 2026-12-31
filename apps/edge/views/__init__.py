"""
AI box endpoints.

Managed by users, inside one organization:

    GET, POST           /api/organizations/<id>/edge-boxes/                     (site::List, site::Update)
    GET, PATCH, DELETE  /api/organizations/<id>/edge-boxes/<uuid>/              (site::Read, site::Update)
    POST                /api/organizations/<id>/edge-boxes/<uuid>/rotate-token/ (site::Update)

POST and rotate-token answer the raw token once, with the values for the box's .env.

Called by the AI box itself, with `Authorization: Bearer <API_TOKEN>`:

    GET  /api/edge/me/                     which box, organization and site the token belongs to
    GET  /api/edge/config/?version=        the site's full config, or {"changed": false}
    GET  /api/edge/cameras/                the site's active cameras, with stream address and zones
    POST /api/edge/cameras/<uuid>/status/  report a camera's stream state
"""

from .edge_box_detail import EdgeBoxDetailView
from .edge_box_list_create import EdgeBoxListCreateView
from .edge_box_rotate_token import EdgeBoxRotateTokenView
from .edge_camera_list import EdgeCameraListView
from .edge_camera_status import EdgeCameraStatusView
from .edge_config import EdgeConfigView
from .edge_me import EdgeMeView

__all__ = [
    'EdgeBoxDetailView', 'EdgeBoxListCreateView', 'EdgeBoxRotateTokenView', 'EdgeCameraListView',
    'EdgeCameraStatusView', 'EdgeConfigView', 'EdgeMeView',
]
