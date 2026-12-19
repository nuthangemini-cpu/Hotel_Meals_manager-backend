from rest_framework import serializers
from apps.audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = [
            "id",
            "timestamp",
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
        ]
        read_only_fields = fields
