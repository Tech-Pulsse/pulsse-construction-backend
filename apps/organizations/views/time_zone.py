from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.organizations.helpers.scoped_view import OrganizationScopedMixin
from apps.organizations.helpers.time_zones import describe, detect_time_zone, time_zone_names
from apps.organizations.serializers import LocationSerializer, TimeZoneSerializer
from core.permissions import HasPermission


class TimeZoneListView(OrganizationScopedMixin, APIView):
    permission_classes = [HasPermission.require('site::Read')]

    @extend_schema(
        tags=['Branches'],
        summary='Every time zone that can be set',
        responses=TimeZoneSerializer(many=True),
    )
    def get(self, request, organization_id):
        self.get_organization()
        return Response([describe(name) for name in time_zone_names()])


class TimeZoneDetectView(OrganizationScopedMixin, APIView):
    permission_classes = [HasPermission.require('site::Read')]

    @extend_schema(
        tags=['Branches'],
        summary='Find the time zone of a location',
        description='Only a suggestion: nothing is saved. Save it with PATCH on the branch or organization.',
        parameters=[LocationSerializer],
        responses=TimeZoneSerializer,
    )
    def get(self, request, organization_id):
        self.get_organization()
        location = LocationSerializer(data=request.query_params)
        location.is_valid(raise_exception=True)
        name = detect_time_zone(**location.validated_data)
        if name is None:
            raise ValidationError({
                'location': ['No time zone was found here. Check the location or choose a time zone yourself.'],
            })
        return Response(describe(name))
