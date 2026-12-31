"""Request and response bodies of the camera actions (bulk delete, stream token, AI box status)."""

from rest_framework import serializers

from apps.cameras.helpers.stream_token import MAX_MINUTES, MIN_MINUTES
from core.enums import StreamStatus

MAX_BULK_DELETE = 100


class BulkDeleteSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.UUIDField(), min_length=1, max_length=MAX_BULK_DELETE,
        help_text=f'Camera uuids, at most {MAX_BULK_DELETE}.',
    )


class BulkDeleteResultSerializer(serializers.Serializer):
    deleted_count = serializers.IntegerField()
    deleted_ids = serializers.ListField(child=serializers.UUIDField())
    not_found_ids = serializers.ListField(child=serializers.UUIDField(), help_text='Not in this organization.')


class StreamTokenRequestSerializer(serializers.Serializer):
    expires_in_minutes = serializers.IntegerField(
        required=False, min_value=MIN_MINUTES, max_value=MAX_MINUTES,
        help_text='Default: STREAM_TOKEN_MINUTES (60).',
    )


class StreamTokenSerializer(serializers.Serializer):
    stream_id = serializers.UUIDField()
    access_token = serializers.CharField()
    expires_in = serializers.IntegerField(help_text='Seconds')
    token_version = serializers.IntegerField()
    playback_url = serializers.CharField(allow_null=True, help_text='Null when the server has no player address set.')


class StreamTokenRotatedSerializer(serializers.Serializer):
    stream_token_version = serializers.IntegerField()
    stream_token_rotated_at = serializers.DateTimeField()


class StreamStatusSerializer(serializers.Serializer):
    stream_status = serializers.ChoiceField(choices=StreamStatus.choices)
