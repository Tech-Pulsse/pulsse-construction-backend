from rest_framework import serializers

from apps.cameras.models import Zone
from core.enums import CameraState, CraneProblem, CraneStatus, StreamStatus


def crane_problem(zone):
    if not zone.is_active:
        return CraneProblem.ZONE_OFF
    if zone.camera.state == CameraState.OFF:
        return CraneProblem.CAMERA_OFF
    if zone.camera.state == CameraState.INACTIVE:
        return CraneProblem.CAMERA_NOT_WORKING
    return None


def crane_status(zone):
    if crane_problem(zone):
        return CraneStatus.UNPROTECTED if zone.lift_on else CraneStatus.OFFLINE
    return CraneStatus.LIFTING if zone.lift_on else CraneStatus.IDLE


class CraneFilterSerializer(serializers.Serializer):
    branch = serializers.UUIDField(required=False)
    lift_on = serializers.BooleanField(required=False)
    status = serializers.ChoiceField(choices=CraneStatus.choices, required=False)


class CraneSerializer(serializers.ModelSerializer):
    crane_name = serializers.SerializerMethodField(help_text='The zone name when no crane name is set')
    status = serializers.SerializerMethodField()
    problem = serializers.SerializerMethodField()
    problem_message = serializers.SerializerMethodField()
    lift_changed_by_name = serializers.SerializerMethodField()
    camera = serializers.UUIDField(source='camera.uuid', read_only=True)
    camera_name = serializers.CharField(source='camera.name', read_only=True)
    camera_status = serializers.ChoiceField(source='camera.state', choices=CameraState.choices, read_only=True)
    stream_status = serializers.ChoiceField(
        source='camera.stream_status', choices=StreamStatus.choices, read_only=True,
    )
    stream_status_at = serializers.DateTimeField(source='camera.stream_status_at', read_only=True)
    branch = serializers.UUIDField(source='camera.branch.uuid', read_only=True)
    branch_name = serializers.CharField(source='camera.branch.name', read_only=True)
    section = serializers.UUIDField(source='camera.section.uuid', read_only=True, default=None)
    section_name = serializers.CharField(source='camera.section.name', read_only=True, default=None)

    class Meta:
        model = Zone
        fields = [
            'uuid', 'name', 'crane_name', 'is_active', 'status', 'problem', 'problem_message',
            'lift_on', 'lift_changed_at', 'lift_changed_by', 'lift_changed_by_name',
            'camera', 'camera_name', 'camera_status', 'stream_status', 'stream_status_at',
            'branch', 'branch_name', 'section', 'section_name',
        ]
        read_only_fields = fields

    def get_crane_name(self, zone) -> str:
        return zone.crane_name or zone.name

    def get_status(self, zone) -> CraneStatus:
        return crane_status(zone).value

    def get_problem(self, zone) -> CraneProblem | None:
        problem = crane_problem(zone)
        return problem.value if problem else None

    def get_problem_message(self, zone) -> str | None:
        problem = crane_problem(zone)
        return problem.label if problem else None

    def get_lift_changed_by_name(self, zone) -> str | None:
        user = zone.lift_changed_by
        return (user.get_full_name() or user.email) if user else None


class CraneListSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    lift_on = serializers.IntegerField()
    lift_off = serializers.IntegerField()
    unprotected = serializers.IntegerField(help_text='Lift on, but the AI cannot watch the zone')
    cranes = CraneSerializer(many=True)
