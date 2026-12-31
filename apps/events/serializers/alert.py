from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.events.helpers.photo_link import photo_url
from apps.events.models import Alert
from apps.events.rules import RULE
from core.enums import AlertDecision, AlertStatus


class AlertSerializer(serializers.ModelSerializer):
    """One alert in the list. `created_at` is when it happened; `received_at` when it reached the backend."""

    type = serializers.CharField(source='alert_type')
    type_label = serializers.CharField(source='get_alert_type_display')
    rule = serializers.SerializerMethodField()
    is_read = serializers.BooleanField(default=False, help_text='False = new for the signed-in user')
    created_at = serializers.DateTimeField(source='occurred_at')
    camera_uuid = serializers.UUIDField(source='camera.uuid', default=None)
    zone_uuid = serializers.UUIDField(source='zone.uuid', default=None)
    zone_name = serializers.SerializerMethodField()
    zone_type = serializers.CharField(source='zone.zone_type', default=None)
    zone_points = serializers.JSONField(source='zone.points', default=None)
    branch_uuid = serializers.UUIDField(source='branch.uuid')
    branch_name = serializers.CharField(source='branch.name')
    section_name = serializers.CharField(source='camera.section.name', default=None)
    photo_url = serializers.SerializerMethodField()
    resolved_by_name = serializers.SerializerMethodField()
    resolved_by_role = serializers.CharField(source='resolved_by.role_label', default=None)
    decision = serializers.SerializerMethodField(help_text='Final decision. Null: not made yet')
    decided_by_name = serializers.SerializerMethodField()
    decided_by_role = serializers.CharField(source='decided_by.role_label', default=None)

    class Meta:
        model = Alert
        fields = [
            'uuid', 'number', 'type', 'type_label', 'rule', 'severity', 'status', 'is_read',
            'created_at', 'received_at',
            'camera_uuid', 'camera_name', 'zone_uuid', 'zone_name', 'zone_type', 'zone_points',
            'branch_uuid', 'branch_name', 'section_name', 'confidence', 'detail', 'photo_url', 'shadow', 'setup',
            'resolved_by', 'resolved_by_name', 'resolved_by_role', 'resolved_at', 'note',
            'decision', 'decision_note', 'decided_by', 'decided_by_name', 'decided_by_role', 'decided_at',
        ]
        read_only_fields = fields

    def get_rule(self, alert) -> str:
        return RULE.get(alert.alert_type, '')

    def get_zone_name(self, alert) -> str | None:
        return alert.zone_name or None

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_photo_url(self, alert):
        return photo_url(self.context.get('request'), alert)

    def get_decision(self, alert) -> AlertDecision | None:
        return alert.decision or None

    def get_resolved_by_name(self, alert) -> str | None:
        return self._name(alert.resolved_by)

    def get_decided_by_name(self, alert) -> str | None:
        return self._name(alert.decided_by)

    @staticmethod
    def _name(user):
        return (user.get_full_name() or user.email) if user else None


class AlertDetailSerializer(AlertSerializer):
    box_name = serializers.CharField(source='edge_box.name', default=None)

    class Meta(AlertSerializer.Meta):
        fields = AlertSerializer.Meta.fields + ['data', 'track_id', 'box_name']
        read_only_fields = fields


class AlertResolveSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[AlertStatus.RESOLVED, AlertStatus.FALSE_ALARM])
    note = serializers.CharField(required=False, allow_blank=True, max_length=2000, default='')


class AlertDecideSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=AlertDecision.choices)
    note = serializers.CharField(required=False, allow_blank=True, max_length=2000, default='')


class AlertMarkReadSerializer(serializers.Serializer):
    """Give `uuids` (some alerts) or `all: true` (every alert of the organization)."""

    uuids = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=500, allow_empty=False)
    all = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if bool(attrs.get('uuids')) == attrs['all']:
            raise serializers.ValidationError('Send either "uuids" or "all": true.')
        return attrs
