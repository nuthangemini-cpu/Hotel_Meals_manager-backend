from django.contrib import admin
from apps.audit.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Immutable audit log in Django Admin: strictly read-only."""

    list_display = ("actor_label", "actor_role", "action", "module", "entity_type", "entity_id", "timestamp")
    list_filter = ("module", "actor_role", "action", "timestamp")
    search_fields = ("summary", "details", "entity_id", "action", "actor_label")
    ordering = ("-timestamp",)
    list_select_related = ("actor",)
    list_per_page = 50
    readonly_fields = (
        "id",
        "timestamp",
        "actor",
        "actor_role",
        "actor_label",
        "module",
        "action",
        "entity_type",
        "entity_id",
        "summary",
        "details",
        "previous_values",
        "new_values",
        "ip_address",
        "user_agent",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
