from django.urls import path
from apps.accounts.views import (
    ChangePinView,
    CsrfCookieView,
    LockSessionView,
    LogoutView,
    MeView,
    PinLoginView,
    SetupPinView,
    UnlockSessionView,
)

urlpatterns = [
    path("csrf/", CsrfCookieView.as_view(), name="auth-csrf"),
    path("login/", PinLoginView.as_view(), name="auth-login"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("setup-pin/", SetupPinView.as_view(), name="auth-setup-pin"),
    path("change-pin/", ChangePinView.as_view(), name="auth-change-pin"),
    path("lock-session/", LockSessionView.as_view(), name="auth-lock-session"),
    path("unlock-session/", UnlockSessionView.as_view(), name="auth-unlock-session"),
]
