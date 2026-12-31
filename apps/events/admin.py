from django.contrib import admin

from .models import Alert, AlertRead, PeopleCount


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ['number', 'alert_type', 'severity', 'status', 'branch', 'camera_name', 'shadow', 'setup',
                    'occurred_at']
    list_filter = ['alert_type', 'severity', 'status', 'shadow', 'setup']
    search_fields = ['number', 'camera_name', 'zone_name', 'branch__name']
    list_select_related = ['branch']
    readonly_fields = ['uuid', 'organization', 'number', 'branch', 'camera', 'zone', 'edge_box', 'alert_type',
                       'severity', 'occurred_at', 'received_at', 'data', 'confidence', 'track_id', 'photo',
                       'photo_name', 'resolved_by', 'resolved_at', 'decision', 'decision_note', 'decided_by',
                       'decided_at']

    def has_add_permission(self, request):
        return False  # alerts come from AI boxes only


@admin.register(PeopleCount)
class PeopleCountAdmin(admin.ModelAdmin):
    list_display = ['gate_name', 'branch', 'period_end', 'in_count', 'out_count']
    list_filter = ['branch']
    list_select_related = ['branch']
    readonly_fields = [field.name for field in PeopleCount._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(AlertRead)
class AlertReadAdmin(admin.ModelAdmin):
    list_display = ['alert', 'user', 'read_at']
    list_select_related = ['alert', 'user']
    raw_id_fields = ['alert', 'user']
