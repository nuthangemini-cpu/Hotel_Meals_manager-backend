from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from common.permissions import IsAuthenticatedBusinessUser, IsBusinessOwner
from apps.accounts.serializers import (
    ChangePinSerializer,
    PinLoginSerializer,
    SetupPinSerializer,
    UnlockSessionSerializer,
    UserMeSerializer,
)
from apps.accounts.services import (
    authenticate_with_pin,
    change_role_pin,
    lock_current_session,
    logout_current_user,
    setup_initial_pins,
    unlock_current_session,
)
from apps.accounts.throttling import PinLoginRateThrottle


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfCookieView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"detail": "CSRF cookie set.", "csrfToken": get_token(request)})


class PinLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PinLoginRateThrottle]

    def post(self, request):
        serializer = PinLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate_with_pin(
            request,
            role=serializer.validated_data["role"],
            pin=serializer.validated_data["pin"],
            username=serializer.validated_data.get("username", ""),
        )
        return Response(
            {
                "user": UserMeSerializer(user).data,
                "is_locked": False,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        reason = request.data.get("reason", "manual")
        logout_current_user(request, reason=reason)
        return Response({"detail": "Logged out successfully."})


class MeView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]

    def get(self, request):
        return Response(
            {
                "user": UserMeSerializer(request.user).data,
                "is_locked": bool(request.session.get("is_locked", False)),
            }
        )


class SetupPinView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SetupPinSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        setup_initial_pins(
            request,
            owner_pin=serializer.validated_data["owner_pin"],
            staff_pin=serializer.validated_data["staff_pin"],
        )
        return Response({"detail": "PIN credentials configured successfully."})


class ChangePinView(APIView):
    permission_classes = [IsBusinessOwner]

    def post(self, request):
        serializer = ChangePinSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        change_role_pin(
            request,
            target_role=serializer.validated_data["target_role"],
            new_pin=serializer.validated_data["new_pin"],
        )
        return Response({"detail": "PIN updated successfully."})


class LockSessionView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]

    def post(self, request):
        reason = request.data.get("reason", "manual")
        lock_current_session(request, reason=reason)
        return Response({"is_locked": True})


class UnlockSessionView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]
    throttle_classes = [PinLoginRateThrottle]

    def post(self, request):
        serializer = UnlockSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = unlock_current_session(request, serializer.validated_data["pin"])
        return Response({"user": UserMeSerializer(user).data, "is_locked": False})
