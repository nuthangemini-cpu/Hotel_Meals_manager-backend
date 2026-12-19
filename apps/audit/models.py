from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditLog(models.Model):
    MODULE_CHOICES = (
        ("auth", "Authentication"),
        ("billing", "Billing"),
        ("expenses", "Expenses"),
        ("invoices", "Invoices"),
        ("staff", "Staff"),
        ("salaries", "Salaries"),
        ("suppliers", "Suppliers"),
        ("settings", "Settings"),
        ("backup", "Backup"),
    )

    id = models.CharField(max_length=60, primary_key=True)
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_logs"
    )
    actor_role = models.CharField(max_length=16, db_index=True)
    actor_label = models.CharField(max_length=60)
    module = models.CharField(max_length=24, choices=MODULE_CHOICES, db_index=True)
    action = models.CharField(max_length=60, db_index=True)
    entity_type = models.CharField(max_length=60)
    entity_id = models.CharField(max_length=80)
    summary = models.CharField(max_length=255)
    details = models.TextField(blank=True, default="")
    previous_values = models.JSONField(null=True, blank=True)
    new_values = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "audit_logs"
        ordering = ["-timestamp"]
