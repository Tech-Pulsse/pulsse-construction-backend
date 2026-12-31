from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cameras.models import Camera, Zone
from apps.cameras.serializers import OrganizationMapSerializer
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from apps.organizations.models import Branch, Section
from core.permissions import HasPermission


def _branches(organization):
    cameras = Camera.objects.order_by('name').prefetch_related(
        Prefetch('zones', Zone.objects.order_by('name'), to_attr='map_zones'),
    )
    sections = Section.objects.order_by('name').prefetch_related(
        Prefetch('cameras', cameras, to_attr='map_cameras'),
    )
    return (
        Branch.objects.filter(organization=organization)
        .select_related('brand')
        .prefetch_related(
            Prefetch('sections', sections, to_attr='map_sections'),
            Prefetch('cameras', cameras.filter(section=None), to_attr='cameras_without_section'),
        )
        .order_by('name')
    )


class OrganizationMapView(OrganizationScopedMixin, APIView):
    permission_classes = [HasPermission.require('site::List'), HasPermission.require('camera::List')]

    @extend_schema(
        tags=['Organizations'],
        summary='Organization map',
        description='Branches with their brand, sections, cameras and zones, in one tree.',
        responses=OrganizationMapSerializer,
    )
    def get(self, request, organization_id):
        organization = self.get_organization()
        data = {'organization': organization, 'branches': _branches(organization)}
        return Response(OrganizationMapSerializer(data).data)
