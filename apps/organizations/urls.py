from django.urls import path

from .views import (
    BranchDetailView,
    BranchListCreateView,
    BrandDetailView,
    BrandListCreateView,
    OrganizationDetailView,
    OrganizationListCreateView,
    SectionDetailView,
    SectionListCreateView,
    TimeZoneDetectView,
    TimeZoneListView,
)

urlpatterns = [
    path('', OrganizationListCreateView.as_view(), name='organization-list'),
    path('<int:pk>/', OrganizationDetailView.as_view(), name='organization-detail'),
    path('<int:organization_id>/brands/', BrandListCreateView.as_view(), name='brand-list'),
    path('<int:organization_id>/brands/<uuid:uuid>/', BrandDetailView.as_view(), name='brand-detail'),
    path('<int:organization_id>/branches/', BranchListCreateView.as_view(), name='branch-list'),
    path('<int:organization_id>/branches/<uuid:uuid>/', BranchDetailView.as_view(), name='branch-detail'),
    path('<int:organization_id>/sections/', SectionListCreateView.as_view(), name='section-list'),
    path('<int:organization_id>/sections/<uuid:uuid>/', SectionDetailView.as_view(), name='section-detail'),
    path('<int:organization_id>/time-zone/', TimeZoneListView.as_view(), name='time-zone-list'),
    path('<int:organization_id>/time-zone/detect/', TimeZoneDetectView.as_view(), name='time-zone-detect'),
]
