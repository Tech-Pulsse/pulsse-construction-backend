from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cameras.models import Zone
from apps.cameras.serializers import CraneFilterSerializer, CraneListSerializer, crane_status
from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from apps.organizations.models import Branch
from core.enums import CraneStatus, ZoneType
from core.permissions import HasPermission


class CraneListView(OrganizationScopedMixin, APIView):
    permission_classes = [HasPermission.require('camera::List')]

    @extend_schema(
        tags=['Zones'],
        summary='Crane zones with their lift switch and status',
        description='The totals follow ?branch only. ?lift_on and ?status filter the cranes list.',
        parameters=[CraneFilterSerializer],
        responses=CraneListSerializer,
    )
    def get(self, request, organization_id):
        organization = self.get_organization()
        given = {name: value for name, value in request.query_params.items() if value}
        filters = CraneFilterSerializer(data=given)
        filters.is_valid(raise_exception=True)
        filters = filters.validated_data

        zones = Zone.objects.filter(zone_type=ZoneType.CRANE, camera__branch__organization=organization)
        if 'branch' in filters:
            branch = get_object_or_404(Branch, uuid=filters['branch'], organization=organization)
            zones = zones.filter(camera__branch=branch)
        cranes = list(
            zones.select_related('camera__branch', 'camera__section', 'lift_changed_by')
            .order_by('camera__branch__name', 'camera__name', 'name')
        )
        lifting = sum(zone.lift_on for zone in cranes)
        return Response(CraneListSerializer({
            'total': len(cranes),
            'lift_on': lifting,
            'lift_off': len(cranes) - lifting,
            'unprotected': sum(crane_status(zone) == CraneStatus.UNPROTECTED for zone in cranes),
            'cranes': [
                zone for zone in cranes
                if filters.get('lift_on', zone.lift_on) == zone.lift_on
                and filters.get('status', crane_status(zone)) == crane_status(zone)
            ],
        }).data)
