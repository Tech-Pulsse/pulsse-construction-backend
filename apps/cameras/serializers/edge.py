from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.cameras.models import Camera, Zone


class EdgeZoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Zone
        fields = ['uuid', 'name', 'zone_type', 'points', 'in_side', 'services', 'is_outdoor']


class EdgeCameraSerializer(serializers.ModelSerializer):
    """What an AI box needs to run a camera. Includes `stream_url`: only the box's own token sees it."""

    section = serializers.UUIDField(source='section.uuid', read_only=True, default=None)
    section_name = serializers.CharField(source='section.name', read_only=True, default=None)
    zones = serializers.SerializerMethodField()

    class Meta:
        model = Camera
        fields = [
            'uuid', 'name', 'stream_id', 'stream_url', 'is_main_entrance', 'section', 'section_name',
            'stream_status', 'zones', 'updated_at',
        ]

    @extend_schema_field(EdgeZoneSerializer(many=True))
    def get_zones(self, camera):
        # Prefetched as active_zones by the view.
        return EdgeZoneSerializer(camera.active_zones, many=True).data
