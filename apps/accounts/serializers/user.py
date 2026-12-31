"""The signed-in user, as login and /me/ return it."""

from rest_framework import serializers

from apps.accounts.models import User


class OrganizationSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class UserSerializer(serializers.ModelSerializer):
    """The signed-in user, as login and /me/ return it:

        {"id": 1, "email": "...", "name": "...", "role": "admin", "roleLabel": "Admin",
         "organization": {"id": 1, "name": "..."}, "permissions": ["alert::Read", ...]}

    `role` is the role's stable key (null when the user has none). A superuser with
    no role reports "superuser". `permissions` lists every code the user holds, so
    the frontend can show or hide actions; the backend still checks every request.
    """

    name = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()
    roleLabel = serializers.SerializerMethodField()
    roleDescription = serializers.CharField(source='role_description', read_only=True)
    organization = OrganizationSummarySerializer(read_only=True)
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'email', 'name', 'role', 'roleLabel', 'roleDescription', 'date_joined', 'organization', 'permissions',
        ]
        read_only_fields = fields

    def get_name(self, user) -> str:
        return user.get_full_name() or user.email

    def get_role(self, user) -> str | None:
        if user.role_id:
            return user.role.key
        return 'superuser' if user.is_superuser else None

    def get_roleLabel(self, user) -> str | None:
        return user.role_label

    def get_permissions(self, user) -> list[str]:
        return sorted(user.permission_codes)
