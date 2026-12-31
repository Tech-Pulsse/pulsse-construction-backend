from django.urls import path

from .views.edge_events import EdgeEventsView
from .views.edge_photo import EdgeAlertPhotoView

urlpatterns = [
    path('edge/events/', EdgeEventsView.as_view(), name='edge-events'),
    path('edge/events/<uuid:event_id>/photo/', EdgeAlertPhotoView.as_view(), name='edge-alert-photo'),
]
