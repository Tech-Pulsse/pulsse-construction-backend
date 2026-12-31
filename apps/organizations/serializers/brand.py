from rest_framework import serializers

from apps.organizations.models import Brand

from .common import validate_unique_name


class BrandSerializer(serializers.ModelSerializer):
    """A brand (franchise). `uuid` is its id in URLs. `branch_count` is read-only."""

    branch_count = serializers.IntegerField(read_only=True, default=0)  # 0 on create: no branches yet

    class Meta:
        model = Brand
        fields = [
            'uuid', 'name', 'code', 'description', 'is_active',
            'contact_name', 'contact_email', 'contact_phone', 'territory',
            'contract_start_date', 'contract_end_date', 'royalty_percentage',
            'branch_count', 'created_at', 'updated_at',
        ]
        read_only_fields = ['uuid', 'branch_count', 'created_at', 'updated_at']

    def validate_name(self, name):
        return validate_unique_name(self, Brand, name)

    def validate(self, data):
        start = data.get('contract_start_date', getattr(self.instance, 'contract_start_date', None))
        end = data.get('contract_end_date', getattr(self.instance, 'contract_end_date', None))
        if start and end and end < start:
            raise serializers.ValidationError({'contract_end_date': 'Must be on or after the contract start date.'})
        return data
