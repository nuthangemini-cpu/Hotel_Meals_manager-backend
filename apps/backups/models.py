from django.conf import settings
from django.db import models
from django.utils import timezone


class BackupHistory(models.Model):
    OPERATION_CHOICES = (
        ("export", "Export"),
        ("restore", "Restore"),
    )

    operation = models.CharField(max_length=16, choices=OPERATION_CHOICES)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    performed_by_role = models.CharField(max_length=16)
    record_counts = models.JSONField(default=dict)
    notes = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "backup_history"
        ordering = ["-created_at"]
