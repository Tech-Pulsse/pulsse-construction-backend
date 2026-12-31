from rest_framework import serializers

from apps.cameras.models import Camera, Zone
from apps.organizations.models import Branch, Brand, Organization, Section
from core.enums import CameraState


class MapZoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Zone
        fields = ['id', 'uuid', 'name', 'zone_type', 'points', 'in_side', 'services', 'is_outdoor', 'is_active']


class MapCameraSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(source='state', choices=CameraState.choices, read_only=True)
    zones = MapZoneSerializer(source='map_zones', many=True, read_only=True)

    class Meta:
        model = Camera
        fields = ['id', 'uuid', 'name', 'status', 'is_active', 'is_main_entrance', 'zones']


class MapSectionSerializer(serializers.ModelSerializer):
    cameras = MapCameraSerializer(source='map_cameras', many=True, read_only=True)

    class Meta:
        model = Section
        fields = ['id', 'uuid', 'name', 'code', 'is_active', 'cameras']


class MapBrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ['id', 'uuid', 'name']


class MapBranchSerializer(serializers.ModelSerializer):
    brand = MapBrandSerializer(read_only=True, allow_null=True)
    sections = MapSectionSerializer(source='map_sections', many=True, read_only=True)
    cameras_without_section = MapCameraSerializer(many=True, read_only=True)

    class Meta:
        model = Branch
        fields = ['id', 'uuid', 'name', 'code', 'is_active', 'brand', 'sections', 'cameras_without_section']


class MapOrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ['id', 'name']


class OrganizationMapSerializer(serializers.Serializer):
    organization = MapOrganizationSerializer()
    branches = MapBranchSerializer(many=True)
