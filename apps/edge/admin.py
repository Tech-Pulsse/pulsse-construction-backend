from django.contrib import admin

from .models import EdgeBox


@admin.register(EdgeBox)
class EdgeBoxAdmin(admin.ModelAdmin):
    """Tokens are made and rotated through the API or `manage.py create_box_token`, never shown here."""

    list_display = ['name', 'branch', 'token_prefix', 'is_active', 'last_seen_at']
    list_filter = ['is_active']
    search_fields = ['name', 'branch__name', 'token_prefix']
    list_select_related = ['branch']
    readonly_fields = ['uuid', 'token_prefix', 'last_seen_at', 'token_rotated_at', 'created_by']

    def has_add_permission(self, request):
        return False  # a box made here would have no token
