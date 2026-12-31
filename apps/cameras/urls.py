from django.urls import path

from .views import (
    CameraBulkDeleteView,
    CameraDetailView,
    CameraListCreateView,
    CameraRotateStreamTokenView,
    CameraStreamTokenView,
    CraneListView,
    OrganizationMapView,
    ZoneBulkSaveView,
    ZoneDetailView,
    ZoneLiftSwitchView,
    ZoneListCreateView,
    ZoneOrganizationListView,
)

urlpatterns = [
    path('<int:organization_id>/map/', OrganizationMapView.as_view(), name='organization-map'),
    path('<int:organization_id>/cameras/', CameraListCreateView.as_view(), name='camera-list'),
    path('<int:organization_id>/cameras/bulk-delete/', CameraBulkDeleteView.as_view(), name='camera-bulk-delete'),
    path('<int:organization_id>/cameras/<uuid:uuid>/', CameraDetailView.as_view(), name='camera-detail'),
    path(
        '<int:organization_id>/cameras/<uuid:uuid>/stream-token/',
        CameraStreamTokenView.as_view(),
        name='camera-stream-token',
    ),
    path(
        '<int:organization_id>/cameras/<uuid:uuid>/rotate-stream-token/',
        CameraRotateStreamTokenView.as_view(),
        name='camera-rotate-stream-token',
    ),
    path('<int:organization_id>/cameras/<uuid:camera_uuid>/zones/', ZoneListCreateView.as_view(), name='zone-list'),
    path(
        '<int:organization_id>/cameras/<uuid:camera_uuid>/zones/bulk-save/',
        ZoneBulkSaveView.as_view(),
        name='zone-bulk-save',
    ),
    path('<int:organization_id>/cranes/', CraneListView.as_view(), name='crane-list'),
    path('<int:organization_id>/zones/', ZoneOrganizationListView.as_view(), name='organization-zone-list'),
    path(
        '<int:organization_id>/cameras/<uuid:camera_uuid>/zones/<uuid:uuid>/',
        ZoneDetailView.as_view(),
        name='zone-detail',
    ),
    path(
        '<int:organization_id>/cameras/<uuid:camera_uuid>/zones/<uuid:uuid>/lift/',
        ZoneLiftSwitchView.as_view(),
        name='zone-lift',
    ),
]
