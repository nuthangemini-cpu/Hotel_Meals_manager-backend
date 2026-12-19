from django.contrib import admin
from apps.backups.models import BackupHistory


@admin.register(BackupHistory)
class BackupHistoryAdmin(admin.ModelAdmin):
    list_display = ("operation", "performed_by_role", "performed_by", "created_at", "notes")
    list_filter = ("operation", "performed_by_role", "created_at")
    search_fields = ("notes", "performed_by__username")
    ordering = ("-created_at",)
    list_select_related = ("performed_by",)
    list_per_page = 50
    readonly_fields = ("operation", "performed_by", "performed_by_role", "record_counts", "notes", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
