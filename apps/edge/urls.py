from django.urls import path

from .views import (
    EdgeBoxDetailView,
    EdgeBoxListCreateView,
    EdgeBoxRotateTokenView,
    EdgeCameraListView,
    EdgeCameraStatusView,
    EdgeConfigView,
    EdgeMeView,
)

urlpatterns = [
    # Managed by users
    path('organizations/<int:organization_id>/edge-boxes/', EdgeBoxListCreateView.as_view(), name='edge-box-list'),
    path(
        'organizations/<int:organization_id>/edge-boxes/<uuid:uuid>/',
        EdgeBoxDetailView.as_view(),
        name='edge-box-detail',
    ),
    path(
        'organizations/<int:organization_id>/edge-boxes/<uuid:uuid>/rotate-token/',
        EdgeBoxRotateTokenView.as_view(),
        name='edge-box-rotate-token',
    ),
    # Called by the AI box with its token
    path('edge/me/', EdgeMeView.as_view(), name='edge-me'),
    path('edge/config/', EdgeConfigView.as_view(), name='edge-config'),
    path('edge/cameras/', EdgeCameraListView.as_view(), name='edge-camera-list'),
    path('edge/cameras/<uuid:uuid>/status/', EdgeCameraStatusView.as_view(), name='edge-camera-status'),
]
