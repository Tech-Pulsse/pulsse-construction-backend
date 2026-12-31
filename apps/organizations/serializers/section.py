from rest_framework import serializers

from apps.organizations.models import Branch, Section

from .common import validate_unique_name


class SectionSerializer(serializers.ModelSerializer):
    """A section of a branch. `branch` is the branch's uuid; it is set once, on create."""

    branch = serializers.SlugRelatedField(slug_field='uuid', queryset=Branch.objects.none())
    branch_name = serializers.CharField(source='branch.name', read_only=True)
    camera_count = serializers.IntegerField(read_only=True, default=0)  # 0 on create: no cameras yet

    class Meta:
        model = Section
        fields = [
            'uuid', 'name', 'code', 'description', 'is_active', 'branch', 'branch_name', 'camera_count',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['uuid', 'branch_name', 'camera_count', 'created_at', 'updated_at']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')
        if organization is not None:
            # Another organization's branch reads as "does not exist".
            self.fields['branch'].queryset = Branch.objects.filter(organization=organization)

    def validate(self, data):
        if self.instance is not None and data.get('branch', self.instance.branch) != self.instance.branch:
            raise serializers.ValidationError({'branch': 'A section cannot move to another branch.'})
        if 'name' in data:
            branch = data.get('branch') or self.instance.branch
            try:
                data['name'] = validate_unique_name(self, Section, data['name'], branch=branch)
            except serializers.ValidationError as error:
                raise serializers.ValidationError({'name': error.detail})
        return data
