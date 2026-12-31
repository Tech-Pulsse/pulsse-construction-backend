from django.conf import settings
from rest_framework import serializers

from apps.edge.models import EdgeBox
from apps.organizations.models import Branch
from apps.organizations.serializers.common import validate_unique_name


def box_env(box, raw_token, request=None):
    """The values to put in the box's .env file."""
    base_url = settings.PUBLIC_API_BASE_URL or (request.build_absolute_uri('/').rstrip('/') if request else '')
    return {
        'API_BASE_URL': base_url,
        'ORGANIZATION_ID': str(box.branch.organization_id),
        'LOCATION_ID': str(box.branch.uuid),
        'API_TOKEN': raw_token,
    }


class EdgeBoxSerializer(serializers.ModelSerializer):
    """An AI box. `branch` is the branch's uuid (the box's LOCATION_ID). The token is never listed."""

    branch = serializers.SlugRelatedField(slug_field='uuid', queryset=Branch.objects.none())
    branch_name = serializers.CharField(source='branch.name', read_only=True)

    class Meta:
        model = EdgeBox
        fields = [
            'uuid', 'name', 'branch', 'branch_name', 'is_active', 'token_prefix', 'token_rotated_at',
            'last_seen_at', 'created_by', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'uuid', 'branch_name', 'token_prefix', 'token_rotated_at', 'last_seen_at', 'created_by',
            'created_at', 'updated_at',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')
        if organization is not None:
            # Another organization's branch reads as "does not exist".
            self.fields['branch'].queryset = Branch.objects.filter(organization=organization)

    def validate(self, data):
        if 'name' in data or 'branch' in data:
            branch = data.get('branch', getattr(self.instance, 'branch', None))
            name = data.get('name', getattr(self.instance, 'name', ''))
            try:
                data['name'] = validate_unique_name(self, EdgeBox, name, branch=branch)
            except serializers.ValidationError as error:
                raise serializers.ValidationError({'name': error.detail})
        return data


class BoxEnvSerializer(serializers.Serializer):
    API_BASE_URL = serializers.CharField()
    ORGANIZATION_ID = serializers.CharField()
    LOCATION_ID = serializers.CharField()
    API_TOKEN = serializers.CharField()


class EdgeBoxWithTokenSerializer(EdgeBoxSerializer):
    """Shape of the create and rotate answers, for the API docs: the box, plus its token once."""

    token = serializers.CharField(read_only=True)
    box_env = BoxEnvSerializer(read_only=True)

    class Meta(EdgeBoxSerializer.Meta):
        fields = EdgeBoxSerializer.Meta.fields + ['token', 'box_env']
