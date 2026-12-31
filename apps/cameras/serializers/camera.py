from urllib.parse import urlsplit

from django.core.validators import URLValidator
from rest_framework import serializers

from apps.cameras.models import Camera
from apps.organizations.models import Branch, Section
from apps.organizations.serializers.common import validate_unique_name
from core.enums import CameraState

STREAM_SCHEMES = ['rtsp', 'rtsps']  # all the AI box can open
MAX_META_SIZE = 5000


class CameraSerializer(serializers.ModelSerializer):
    """A camera. `branch` and `section` are uuids; the section must be in the branch.

    `stream_url` is write-only (it may hold a password); `has_stream_url` says if one is set
    and `stream_address` gives its host and port only.
    """

    branch = serializers.SlugRelatedField(slug_field='uuid', queryset=Branch.objects.none())
    branch_name = serializers.CharField(source='branch.name', read_only=True)
    section = serializers.SlugRelatedField(
        slug_field='uuid', queryset=Section.objects.none(), allow_null=True, required=False,
    )
    section_name = serializers.CharField(source='section.name', read_only=True, default=None)
    stream_url = serializers.CharField(write_only=True, required=False, allow_blank=True, max_length=1000)
    has_stream_url = serializers.SerializerMethodField()
    stream_address = serializers.SerializerMethodField(help_text='Host and port only, e.g. 10.0.0.21:554')
    zone_count = serializers.IntegerField(read_only=True, default=0)  # 0 on create: no zones yet
    added_by_name = serializers.SerializerMethodField()
    status = serializers.ChoiceField(
        source='state', choices=CameraState.choices, read_only=True,
        help_text='active: on and video running. inactive: on, video not running. off: turned off.',
    )

    class Meta:
        model = Camera
        fields = [
            'uuid', 'name', 'branch', 'branch_name', 'section', 'section_name', 'stream_url', 'has_stream_url',
            'stream_address',
            'is_main_entrance', 'is_active', 'status', 'meta', 'zone_count',
            'stream_id', 'stream_status', 'stream_status_at', 'stream_token_version', 'stream_token_rotated_at',
            'added_by', 'added_by_name', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'uuid', 'branch_name', 'section_name', 'zone_count',
            'stream_id', 'stream_status', 'stream_status_at', 'stream_token_version', 'stream_token_rotated_at',
            'added_by', 'created_at', 'updated_at',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')
        if organization is not None:
            # Another organization's branch or section reads as "does not exist".
            self.fields['branch'].queryset = Branch.objects.filter(organization=organization)
            self.fields['section'].queryset = Section.objects.filter(branch__organization=organization)

    def get_has_stream_url(self, camera) -> bool:
        return bool(camera.stream_url)

    def get_stream_address(self, camera) -> str | None:
        try:
            url = urlsplit(camera.stream_url)
            host, port = url.hostname, url.port
        except ValueError:
            return None
        if not host or '@' in f'{url.path}{url.query}{url.fragment}':
            return None
        host = f'[{host}]' if ':' in host else host
        return f'{host}:{port}' if port else host

    def get_added_by_name(self, camera) -> str | None:
        user = camera.added_by
        if user is None:
            return None
        return user.get_full_name() or user.email

    def validate_meta(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError('Must be an object, like {"model": "...", "ip": "..."}.')
        if len(str(value)) > MAX_META_SIZE:
            raise serializers.ValidationError(f'Too large: keep it under {MAX_META_SIZE} characters.')
        return value

    def validate_stream_url(self, value):
        value = value.strip()
        if value:
            message = 'Enter a stream address that starts with rtsp:// or rtsps://.'
            URLValidator(schemes=STREAM_SCHEMES, message=message)(value)
        return value

    def validate(self, data):
        branch = data.get('branch', getattr(self.instance, 'branch', None))
        section = data.get('section', getattr(self.instance, 'section', None))
        if section is not None and section.branch_id != branch.id:
            field = 'section' if 'section' in data else 'branch'
            raise serializers.ValidationError({field: 'The section must belong to the camera\'s branch.'})
        if 'name' in data or 'branch' in data:
            name = data.get('name', getattr(self.instance, 'name', ''))
            try:
                data['name'] = validate_unique_name(self, Camera, name, branch=branch)
            except serializers.ValidationError as error:
                raise serializers.ValidationError({'name': error.detail})
        return data
