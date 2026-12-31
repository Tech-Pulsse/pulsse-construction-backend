from django.contrib import admin

from .models import Camera, Zone


class ZoneInline(admin.TabularInline):
    model = Zone
    extra = 0
    fields = ['name', 'zone_type', 'points', 'in_side', 'services', 'is_outdoor', 'is_active', 'crane_name']


@admin.register(Camera)
class CameraAdmin(admin.ModelAdmin):
    list_display = ['name', 'branch', 'section', 'stream_status', 'is_main_entrance', 'is_active', 'created_at']
    list_filter = ['is_active', 'is_main_entrance', 'stream_status']
    search_fields = ['name', 'branch__name']
    list_select_related = ['branch', 'section']
    readonly_fields = [
        'uuid', 'added_by', 'stream_id', 'stream_status_at', 'stream_token_version', 'stream_token_rotated_at',
    ]
    inlines = [ZoneInline]


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ['name', 'zone_type', 'camera', 'is_active']
    list_filter = ['zone_type', 'is_active']
    search_fields = ['name', 'camera__name']
    list_select_related = ['camera']
    readonly_fields = ['uuid', 'lift_changed_at', 'lift_changed_by']
