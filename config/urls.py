import mimetypes
import os
from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, Http404
from django.urls import include, path
from django.utils._os import safe_join
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.decorators import api_view, permission_classes
from common.health import health_check, readiness_check
from common.permissions import IsAuthenticatedBusinessUser

admin.site.site_header = "Hotel Meals Manager Administration"
admin.site.site_title = "Hotel Meals Manager Admin"
admin.site.index_title = "Cedar Leaf Hotel & Bistro — Operations & Database Admin"


@api_view(["GET"])
@permission_classes([IsAuthenticatedBusinessUser])
def protected_media_view(request, file_path: str):
    """Serves uploaded invoice media only to authenticated business users."""
    try:
        full_path = safe_join(str(settings.MEDIA_ROOT), file_path)
    except ValueError as exc:
        raise Http404("Invalid media path.") from exc

    if not os.path.isfile(full_path):
        raise Http404("Media file not found.")

    content_type, _ = mimetypes.guess_type(full_path)
    return FileResponse(open(full_path, "rb"), content_type=content_type or "application/octet-stream")


urlpatterns = [
    path("health/", health_check, name="health-check"),
    path("health/ready/", readiness_check, name="readiness-check"),
    path("admin/", admin.site.urls),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/hotel/", include("apps.hotels.urls")),
    path("api/v1/settings/", include("apps.hotels.settings_urls")),
    path("api/v1/menu/", include("apps.hotels.menu_urls")),
    path("api/v1/dining/", include("apps.billing.dining_urls")),
    path("api/v1/billing/", include("apps.billing.urls")),
    path("api/v1/expenses/", include("apps.expenses.urls")),
    path("api/v1/invoices/", include("apps.invoices.urls")),
    path("api/v1/staff/", include("apps.staff.urls")),
    path("api/v1/suppliers/", include("apps.suppliers.urls")),
    path("api/v1/analytics/", include("apps.analytics.urls")),
    path("api/v1/reports/", include("apps.analytics.reports_urls")),
    path("api/v1/forecast/", include("apps.analytics.forecast_urls")),
    path("api/v1/audit-logs/", include("apps.audit.urls")),
    path("api/v1/backups/", include("apps.backups.urls")),
    path("media/<path:file_path>", protected_media_view, name="protected-media"),
]
