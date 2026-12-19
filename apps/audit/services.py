import uuid
from typing import Any, Optional
from apps.audit.models import AuditLog


def _client_ip(request) -> Optional[str]:
    if not request:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record_audit(
    *,
    actor=None,
    actor_role: str = "staff",
    module: str,
    action: str,
    entity_type: str,
    entity_id: str,
    summary: str,
    details: str = "",
    previous_values: Optional[dict[str, Any]] = None,
    new_values: Optional[dict[str, Any]] = None,
    request=None,
) -> AuditLog:
    role = getattr(actor, "role", None) or actor_role or "staff"
    label = "Business Owner" if role == "owner" else "Billing Staff"
    ua = (request.META.get("HTTP_USER_AGENT", "")[:250]) if request else ""
    return AuditLog.objects.create(
        id=f"aud-{uuid.uuid4().hex[:12]}",
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        actor_role=role,
        actor_label=label,
        module=module,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        summary=summary[:255],
        details=details,
        previous_values=previous_values,
        new_values=new_values,
        ip_address=_client_ip(request),
        user_agent=ua,
    )
