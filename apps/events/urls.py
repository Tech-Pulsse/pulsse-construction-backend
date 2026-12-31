from django.urls import path

from .views.alerts import (
    AlertDecideView,
    AlertDetailView,
    AlertListView,
    AlertMarkReadView,
    AlertMarkUnreadView,
    AlertPhotoView,
    AlertResolveView,
    AlertSummaryView,
)
from .views.people_count import (
    PeopleCountDailyView,
    PeopleCountGatesView,
    PeopleCountSummaryView,
    PeopleCountTimelineView,
)

urlpatterns = [
    path('<int:organization_id>/alerts/', AlertListView.as_view(), name='alert-list'),
    path('<int:organization_id>/alerts/summary/', AlertSummaryView.as_view(), name='alert-summary'),
    path('<int:organization_id>/alerts/mark-read/', AlertMarkReadView.as_view(), name='alert-mark-read'),
    path('<int:organization_id>/alerts/<uuid:uuid>/', AlertDetailView.as_view(), name='alert-detail'),
    path('<int:organization_id>/alerts/<uuid:uuid>/photo/', AlertPhotoView.as_view(), name='alert-photo'),
    path('<int:organization_id>/alerts/<uuid:uuid>/resolve/', AlertResolveView.as_view(), name='alert-resolve'),
    path('<int:organization_id>/alerts/<uuid:uuid>/decide/', AlertDecideView.as_view(), name='alert-decide'),
    path('<int:organization_id>/alerts/<uuid:uuid>/mark-unread/', AlertMarkUnreadView.as_view(),
         name='alert-mark-unread'),
    path('<int:organization_id>/people-count/gates/', PeopleCountGatesView.as_view(), name='people-count-gates'),
    path('<int:organization_id>/people-count/summary/', PeopleCountSummaryView.as_view(),
         name='people-count-summary'),
    path('<int:organization_id>/people-count/timeline/', PeopleCountTimelineView.as_view(),
         name='people-count-timeline'),
    path('<int:organization_id>/people-count/daily/', PeopleCountDailyView.as_view(), name='people-count-daily'),
]
