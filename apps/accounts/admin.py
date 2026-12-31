from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Count

from .models import Permission, Role, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Django's UserAdmin, adjusted for an email login with no username, and roles.

    Access is decided by `role` (and the superuser flag). Django's own groups and
    per-user permissions are not used by the API, so they are left off the form.
    """

    ordering = ['email']
    list_display = [
        'email', 'first_name', 'last_name', 'organization', 'role', 'is_active', 'is_superuser', 'last_login',
    ]
    list_filter = ['organization', 'role', 'is_active', 'is_staff', 'is_superuser']
    list_select_related = ['role', 'organization']
    search_fields = ['email', 'first_name', 'last_name']
    autocomplete_fields = ['role', 'organization']

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name')}),
        ('Access', {'fields': ('organization', 'role', 'is_active', 'is_staff', 'is_superuser')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'organization', 'role', 'password1', 'password2'),
        }),
    )


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ['name', 'key', 'description', 'permission_count', 'user_count']
    search_fields = ['name', 'key']
    prepopulated_fields = {'key': ('name',)}
    filter_horizontal = ['permissions']

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _permission_count=Count('permissions', distinct=True),
            _user_count=Count('users', distinct=True),
        )

    @admin.display(description='Permissions', ordering='_permission_count')
    def permission_count(self, role):
        return role._permission_count

    @admin.display(description='Users', ordering='_user_count')
    def user_count(self, role):
        return role._user_count


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    """Read-only: the list comes from permission_catalog.py via `manage.py seed_roles`."""

    list_display = ['code', 'name', 'category', 'is_super_admin_only']
    list_filter = ['category', 'is_super_admin_only']
    search_fields = ['code', 'name']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
