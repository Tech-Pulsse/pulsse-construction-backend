"""
The config an AI box pulls from GET /api/edge/config/: everything it needs to run its site.

Built from the box's own branch only (found from its token). Points are 0 to 1, times are
site-local where they are about work hours, UTC elsewhere.
"""

from zoneinfo import ZoneInfo

from django.db.models import Prefetch
from rest_framework.fields import DateTimeField

from apps.cameras.models import Camera, Zone
from apps.organizations.serializers.schedule import resolve_opening_hours
from core.enums import ZoneType

_utc = DateTimeField()  # same "2026-12-26T08:15:00Z" format as the rest of the API


def _time(value):
    return _utc.to_representation(value) if value else None


def _zone(zone):
    data = {
        'zone_id': str(zone.uuid),
        'name': zone.name,
        'zone_type': zone.zone_type,
        'points': zone.points,
        'services': zone.services,
        'is_outdoor': zone.is_outdoor,
    }
    if zone.zone_type == ZoneType.COUNT_LINE:
        data['in_side'] = zone.in_side
    if zone.zone_type == ZoneType.CRANE:
        changed_by = zone.lift_changed_by
        data['crane'] = {
            'name': zone.crane_name or zone.name,
            'lift_on': zone.lift_on,
            'changed_at': _time(zone.lift_changed_at),
            'changed_by': changed_by.role.key if changed_by and changed_by.role_id else None,
        }
    return data


def _camera(camera):
    return {
        'camera_id': str(camera.uuid),
        'name': camera.name,
        'section': camera.section.name if camera.section_id else None,
        'stream_url': camera.stream_url,
        'is_active': camera.is_active,
        'is_main_entrance': camera.is_main_entrance,
        'zones': [_zone(zone) for zone in camera.config_zones],
    }


def build_config(box):
    branch = box.branch
    organization = branch.organization
    time_zone = branch.time_zone or organization.time_zone
    cameras = (
        Camera.objects.filter(branch=branch)
        .select_related('section')
        .prefetch_related(Prefetch(
            'zones',
            Zone.objects.filter(is_active=True).select_related('lift_changed_by__role').order_by('name'),
            to_attr='config_zones',
        ))
        .order_by('name')
    )
    hours_source, opening_hours = resolve_opening_hours(branch)
    return {
        'changed': True,
        'version': branch.config_version,
        'updated_at': _time(branch.config_updated_at or branch.created_at),
        'box': {
            'box_uuid': str(box.uuid),
            'box_name': box.name,
            'organization_id': str(organization.pk),
            'location_id': str(branch.uuid),
            'location_name': branch.name,
        },
        'shadow_mode': {
            'enabled': branch.shadow_mode,
            'until': branch.shadow_until.astimezone(ZoneInfo(time_zone)).isoformat() if branch.shadow_until else None,
        },
        'work_hours': {
            'time_zone': time_zone,
            'source': hours_source,
            'opening_hours': opening_hours,
            'holidays': branch.holiday_schedule,
            'special_hours': branch.special_hours,
        },
        'cameras': [_camera(camera) for camera in cameras],
    }
