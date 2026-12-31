from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from apps.accounts.models import Role
from apps.accounts.permission_catalog import DEFAULT_ROLES
from apps.organizations.models import Organization

from . import schedule

User = get_user_model()
ROLE_CHOICES = [(key, label) for key, (label, _description, _codes) in DEFAULT_ROLES.items()]


class OrganizationSerializer(serializers.ModelSerializer):
    """An organization (customer company). `id` is used in every /api/organizations/<id>/ URL.

    Only a platform admin (superuser) may change `is_active`. Deactivating signs out
    all its users and blocks its AI boxes.
    """

    user_count = serializers.IntegerField(read_only=True, default=0)  # 0 on create
    branch_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Organization
        fields = [
            'id', 'name', 'address', 'phone', 'country', 'time_zone', 'opening_hours', 'is_active',
            'user_count', 'branch_count', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'user_count', 'branch_count', 'created_at', 'updated_at']

    def validate_name(self, name):
        name = name.strip()
        if not name:
            raise serializers.ValidationError('This field may not be blank.')
        rows = Organization.objects.filter(name__iexact=name)
        if self.instance is not None:
            rows = rows.exclude(pk=self.instance.pk)
        if rows.exists():
            raise serializers.ValidationError('An organization with this name already exists.')
        return name

    def validate_opening_hours(self, value):
        return schedule.validate_opening_hours(value)

    def validate_is_active(self, value):
        request = self.context.get('request')
        current = True if self.instance is None else self.instance.is_active  # a new organization starts active
        changing = value != current
        if changing and not (request and request.user.is_superuser):
            raise serializers.ValidationError('Only a platform admin can activate or deactivate an organization.')
        return value


class FirstUserSerializer(serializers.Serializer):
    """The organization's first user, created with it. `role` is one of the built-in roles."""

    id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})
    first_name = serializers.CharField(required=False, allow_blank=True, max_length=150, default='')
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=150, default='')
    role = serializers.ChoiceField(choices=ROLE_CHOICES, default='owner', source='role.key')
    role_label = serializers.CharField(source='role.name', read_only=True)

    def validate_email(self, email):
        email = email.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return email

    def validate(self, data):
        key = data.pop('role')['key']
        data['role'] = Role.objects.filter(key=key).first()
        if data['role'] is None:
            raise serializers.ValidationError({'role': 'This role is not set up yet. Run "manage.py seed_roles".'})
        try:
            validate_password(data['password'], user=User(email=data['email'], first_name=data['first_name']))
        except DjangoValidationError as error:
            raise serializers.ValidationError({'password': list(error.messages)})
        return data


class OrganizationCreateSerializer(OrganizationSerializer):
    """POST body: an organization, plus optionally its first user (saved together, or not at all)."""

    first_user = FirstUserSerializer(required=False)

    class Meta(OrganizationSerializer.Meta):
        fields = OrganizationSerializer.Meta.fields + ['first_user']

    def create(self, validated_data):
        first_user = validated_data.pop('first_user', None)
        with transaction.atomic():
            organization = super().create(validated_data)
            if first_user:
                password = first_user.pop('password')
                organization.first_user = User.objects.create_user(
                    password=password, organization=organization, **first_user,
                )
                organization.user_count = 1
        return organization
