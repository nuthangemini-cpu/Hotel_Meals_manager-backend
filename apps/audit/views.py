from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics
from common.permissions import IsBusinessOwner
from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer


class AuditLogListView(generics.ListAPIView):
    """Immutable audit log endpoint. Restricted strictly to Business Owner."""

    permission_classes = [IsBusinessOwner]
    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.all().order_by("-timestamp")
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["module", "actor_role", "action", "entity_type"]
    search_fields = ["summary", "details", "entity_id", "action"]
    ordering_fields = ["timestamp", "module", "action"]
