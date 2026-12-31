from django.contrib import admin
from django.db.models import Count

from .models import Branch, Brand, Organization, Section


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'user_count', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name']

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_user_count=Count('users'))

    @admin.display(description='Users', ordering='_user_count')
    def user_count(self, organization):
        return organization._user_count


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ['name', 'organization', 'is_active', 'created_at']
    list_filter = ['is_active', 'organization']
    search_fields = ['name']
    list_select_related = ['organization']
    readonly_fields = ['uuid']


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'brand', 'organization', 'city', 'is_active']
    list_filter = ['is_active', 'organization']
    search_fields = ['name', 'code', 'city']
    list_select_related = ['organization', 'brand']
    readonly_fields = ['uuid', 'config_version', 'config_updated_at']


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'branch', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name', 'code', 'branch__name']
    list_select_related = ['branch']
    readonly_fields = ['uuid']
