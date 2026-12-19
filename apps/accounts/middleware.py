from datetime import timedelta
from django.contrib.auth import logout
from django.utils import timezone


class SessionIdleTimeoutMiddleware:
    """
    Enforces server-side idle session expiration based on HotelSettings.session_timeout_minutes.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            last_activity_ts = request.session.get("last_activity_ts")
            now_ts = timezone.now().timestamp()
            timeout_minutes = self._get_timeout_minutes()
            if last_activity_ts is not None:
                idle_seconds = now_ts - float(last_activity_ts)
                if idle_seconds > timeout_minutes * 60:
                    logout(request)
                else:
                    request.session["last_activity_ts"] = now_ts
            else:
                request.session["last_activity_ts"] = now_ts
        return self.get_response(request)

    @staticmethod
    def _get_timeout_minutes() -> int:
        try:
            from apps.hotels.models import HotelSettings

            hs = HotelSettings.objects.first()
            if hs and hs.session_timeout_minutes >= 5:
                return hs.session_timeout_minutes
        except Exception:
            pass
        return 30
