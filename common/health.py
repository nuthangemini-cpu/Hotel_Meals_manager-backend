from django.db import connections
from django.http import JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def health_check(request):
    """Lightweight liveness check for Railway."""
    return JsonResponse({"status": "ok"})


@require_GET
def readiness_check(request):
    """Database connectivity readiness check without exposing credentials or tracebacks."""
    try:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return JsonResponse({"status": "ready", "database": "connected"})
    except Exception:
        return JsonResponse({"status": "unavailable", "database": "error"}, status=503)
