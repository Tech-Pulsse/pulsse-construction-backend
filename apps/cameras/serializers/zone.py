from rest_framework import serializers

from apps.cameras.models import Zone
from apps.organizations.serializers.common import validate_unique_name
from core.enums import ZoneService, ZoneType

from . import geometry

AREAS = {ZoneType.DANGER, ZoneType.WORK, ZoneType.CRANE, ZoneType.MUSTER}

# Zone types each service may run in (the AI box's rule table).
SERVICE_ZONE_TYPES = {
    ZoneService.PPE: {ZoneType.DANGER, ZoneType.WORK, ZoneType.CRANE},
    ZoneService.INTRUSION: {ZoneType.DANGER},
    ZoneService.VEHICLE_PROXIMITY: {ZoneType.WORK, ZoneType.DANGER},
    ZoneService.PEOPLE_COUNT: {ZoneType.COUNT_LINE},
    ZoneService.OCCUPANCY: {ZoneType.WORK, ZoneType.DANGER, ZoneType.MUSTER},
    ZoneService.FIRE_SMOKE: AREAS,
    ZoneService.AFTER_HOURS: AREAS,
    ZoneService.MIDDAY_HEAT: AREAS,  # and only when is_outdoor
    ZoneService.DWELL_TIME: AREAS,
    ZoneService.FALL: AREAS,
}
LIFT_FIELDS = ['lift_on', 'lift_changed_at', 'lift_changed_by']


def allowed_services(zone_type, is_outdoor=False):
    """The ZoneService values a zone of this type may have."""
    return {
        service for service, types in SERVICE_ZONE_TYPES.items()
        if zone_type in types and (service != ZoneService.MIDDAY_HEAT or is_outdoor)
    }


def _why_not_allowed(service, zone_type):
    if service == ZoneService.MIDDAY_HEAT and zone_type in AREAS:
        return 'midday_heat needs is_outdoor: true'
    return f'{service} is not for {zone_type} zones'


class ZoneSerializer(serializers.ModelSerializer):
    """A zone on the camera in the URL. Shapes are described in serializers/geometry.py.

    - `services`: AI checks run in the zone; SERVICE_ZONE_TYPES says which zone types allow each.
    - `crane_name` is for crane zones only. The lift switch (`lift_*`) is read-only here:
      it changes only through the lift endpoint.
    """

    services = serializers.ListField(
        child=serializers.ChoiceField(choices=ZoneService.choices), required=False, max_length=len(ZoneService),
    )

    class Meta:
        model = Zone
        fields = [
            'uuid', 'name', 'zone_type', 'points', 'in_side', 'services', 'is_outdoor', 'is_active',
            'crane_name', *LIFT_FIELDS, 'created_at', 'updated_at',
        ]
        read_only_fields = ['uuid', *LIFT_FIELDS, 'created_at', 'updated_at']

    def validate_name(self, name):
        if self.context.get('skip_unique_name'):  # bulk save checks names across the whole batch itself
            name = name.strip()
            if not name:
                raise serializers.ValidationError('This field may not be blank.')
            return name
        return validate_unique_name(self, Zone, name, camera=self.context['camera'])

    def validate_services(self, value):
        return list(dict.fromkeys(value))  # drop repeats, keep order

    def validate_points(self, value):
        return geometry.clean_points(value)

    def _current(self, data, field, default):
        return data.get(field, getattr(self.instance, field, default))

    def validate(self, data):
        zone_type = self._current(data, 'zone_type', None)
        points = self._current(data, 'points', None)
        in_side = self._current(data, 'in_side', '')
        if zone_type is None or points is None:
            return data  # required-field errors are reported on their own

        if zone_type == ZoneType.COUNT_LINE:
            check, errors = geometry.validate_line, {}
            if not in_side:
                errors['in_side'] = 'A count line needs the side that counts as "in": left or right.'
        else:
            check, errors = geometry.validate_polygon, {}
            if data.get('in_side'):
                errors['in_side'] = 'Only count lines have an in side.'
            data['in_side'] = ''  # also clears it when a line becomes an area
        try:
            check(points)
        except serializers.ValidationError as error:
            errors['points'] = error.detail
        self._check_services(data, zone_type, errors)
        self._check_crane(data, zone_type, errors)
        if errors:
            raise serializers.ValidationError(errors)
        return data

    def _check_services(self, data, zone_type, errors):
        allowed = allowed_services(zone_type, self._current(data, 'is_outdoor', False))
        if 'services' in data:
            wrong = [service for service in data['services'] if service not in allowed]
            if wrong:
                errors['services'] = '; '.join(_why_not_allowed(service, zone_type) for service in wrong) + '.'
        elif self.instance is not None:
            # The type or is_outdoor changed without new services: quietly drop the ones that no longer fit.
            data['services'] = [service for service in self.instance.services if service in allowed]

    def _check_crane(self, data, zone_type, errors):
        if zone_type == ZoneType.CRANE:
            return
        if data.get('crane_name'):
            errors['crane_name'] = 'Only crane zones have a crane name.'
        # A zone that stops being a crane zone loses its crane details and its switch.
        data['crane_name'] = ''
        if self.instance is not None and self.instance.lift_on:
            data['lift_on'] = False


class ZoneWithCameraSerializer(ZoneSerializer):
    """A zone in the organization-wide list: also says which camera, branch and section it is on."""

    camera = serializers.UUIDField(source='camera.uuid', read_only=True)
    camera_name = serializers.CharField(source='camera.name', read_only=True)
    branch = serializers.UUIDField(source='camera.branch.uuid', read_only=True)
    branch_name = serializers.CharField(source='camera.branch.name', read_only=True)
    section = serializers.UUIDField(source='camera.section.uuid', read_only=True, default=None)
    section_name = serializers.CharField(source='camera.section.name', read_only=True, default=None)

    class Meta(ZoneSerializer.Meta):
        fields = ZoneSerializer.Meta.fields + [
            'camera', 'camera_name', 'branch', 'branch_name', 'section', 'section_name',
        ]
        read_only_fields = fields


class ZoneBulkItemSerializer(ZoneSerializer):
    """One zone in a bulk save. With `uuid`: that zone is updated. Without: a new zone is made."""

    uuid = serializers.UUIDField(required=False, help_text='Leave out for a new zone')

    class Meta(ZoneSerializer.Meta):
        read_only_fields = [*LIFT_FIELDS, 'created_at', 'updated_at']


class ZoneBulkSaveSerializer(serializers.Serializer):
    zones = ZoneBulkItemSerializer(many=True, help_text='Every zone the camera should have. Missing ones are deleted.')


class ZoneBulkSaveResultSerializer(serializers.Serializer):
    created = serializers.IntegerField()
    updated = serializers.IntegerField()
    deleted = serializers.IntegerField()
    zones = ZoneSerializer(many=True)


class LiftSwitchSerializer(serializers.Serializer):
    lift_on = serializers.BooleanField(help_text='true: anyone in the crane zone raises a crane alert after 1 s.')
