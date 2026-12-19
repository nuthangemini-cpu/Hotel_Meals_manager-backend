from django.contrib.auth import login, logout
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from common.validators import validate_pin_format
from apps.accounts.models import LoginAttempt, User, UserProfile, UserSession
from apps.audit.services import record_audit


def _get_or_create_role_user(role: str) -> User:
    user = User.objects.filter(role=role, is_active=True).order_by("id").first()
    if not user:
        user = User.objects.create_user(
            username=role,
            role=role,
            display_name="Business Owner" if role == "owner" else "Billing Staff",
        )
        UserProfile.objects.get_or_create(user=user)
    return user


def _client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


@transaction.atomic
def create_or_update_pin_user(
    *,
    username: str,
    role: str,
    pin: str | None = None,
    display_name: str = "",
    is_active: bool = True,
    instance: User | None = None,
) -> User:
    """Centralized user creation/update service for PIN-based accounts."""
    clean_role = role if role in ("owner", "staff") else "staff"
    if pin is not None and pin != "":
        validate_pin_format(pin)

    if instance is None:
        user = User(
            username=username.strip(),
            role=clean_role,
            display_name=display_name.strip(),
            is_active=is_active,
        )
        user.set_unusable_password()
        if pin:
            user.set_pin(pin)
        user.save()
    else:
        user = instance
        user.username = username.strip()
        user.role = clean_role
        user.display_name = display_name.strip()
        user.is_active = is_active
        if pin:
            user.set_pin(pin)
        user.save()

    UserProfile.objects.get_or_create(user=user)
    return user


def authenticate_with_pin(request, role: str, pin: str, username: str = "") -> User:
    """
    Authenticates an active user with the given role whose hashed PIN matches.
    If username is provided, authenticates that specific user; otherwise checks
    all active configured users for that role.
    """
    ip = _client_ip(request)
    ua = request.META.get("HTTP_USER_AGENT", "")[:250]
    failure_msg = None
    matched_user = None
    clean_username = (username or "").strip()

    with transaction.atomic():
        if clean_username:
            user_by_name = (
                User.objects.select_for_update()
                .filter(username__iexact=clean_username)
                .first()
            )
            if not user_by_name:
                LoginAttempt.objects.create(
                    role=role,
                    user=None,
                    ip_address=ip,
                    user_agent=ua,
                    succeeded=False,
                    failure_reason=f"Unknown username: {clean_username}",
                )
                failure_msg = "Invalid username, role, or 4-digit PIN."
            elif user_by_name.role != role:
                LoginAttempt.objects.create(
                    role=role,
                    user=user_by_name,
                    ip_address=ip,
                    user_agent=ua,
                    succeeded=False,
                    failure_reason="Role mismatch for username",
                )
                failure_msg = "Selected role does not match this account."
            elif not user_by_name.is_active:
                LoginAttempt.objects.create(
                    role=role,
                    user=user_by_name,
                    ip_address=ip,
                    user_agent=ua,
                    succeeded=False,
                    failure_reason="Inactive account",
                )
                failure_msg = "This account is inactive. Contact the Business Owner."
            elif not user_by_name.pin_configured:
                LoginAttempt.objects.create(
                    role=role,
                    user=user_by_name,
                    ip_address=ip,
                    user_agent=ua,
                    succeeded=False,
                    failure_reason="PIN not configured",
                )
                failure_msg = "PIN is not configured for this account."
            elif user_by_name.is_locked_out():
                LoginAttempt.objects.create(
                    role=role,
                    user=user_by_name,
                    ip_address=ip,
                    user_agent=ua,
                    succeeded=False,
                    failure_reason="Account temporarily locked due to failed attempts",
                )
                failure_msg = "Too many failed PIN attempts. Please try again later."
            elif not user_by_name.check_pin(pin):
                user_by_name.record_failed_attempt()
                LoginAttempt.objects.create(
                    role=role,
                    user=user_by_name,
                    ip_address=ip,
                    user_agent=ua,
                    succeeded=False,
                    failure_reason="Incorrect PIN",
                )
                failure_msg = "Incorrect 4-digit PIN."
            else:
                matched_user = user_by_name
        else:
            candidates = list(
                User.objects.select_for_update()
                .filter(role=role, is_active=True, pin_configured=True)
                .order_by("id")
            )

            if not candidates:
                LoginAttempt.objects.create(
                    role=role,
                    user=None,
                    ip_address=ip,
                    user_agent=ua,
                    succeeded=False,
                    failure_reason="PIN not configured for role",
                )
                failure_msg = "PIN is not configured for this role. Please set up PINs first."
            else:
                for candidate in candidates:
                    if candidate.check_pin(pin):
                        matched_user = candidate
                        break

                if matched_user is not None:
                    if matched_user.is_locked_out():
                        LoginAttempt.objects.create(
                            role=role,
                            user=matched_user,
                            ip_address=ip,
                            user_agent=ua,
                            succeeded=False,
                            failure_reason="Account temporarily locked due to failed attempts",
                        )
                        failure_msg = "Too many failed PIN attempts. Please try again later."
                else:
                    if all(c.is_locked_out() for c in candidates):
                        LoginAttempt.objects.create(
                            role=role,
                            user=candidates[0],
                            ip_address=ip,
                            user_agent=ua,
                            succeeded=False,
                            failure_reason="All role accounts temporarily locked due to failed attempts",
                        )
                        failure_msg = "Too many failed PIN attempts. Please try again later."
                    else:
                        for c in candidates:
                            if not c.is_locked_out():
                                c.record_failed_attempt()
                        LoginAttempt.objects.create(
                            role=role,
                            user=candidates[0],
                            ip_address=ip,
                            user_agent=ua,
                            succeeded=False,
                            failure_reason="Incorrect PIN",
                        )
                        failure_msg = "Incorrect 4-digit PIN."

    if failure_msg is not None:
        raise AuthenticationFailed(failure_msg)

    with transaction.atomic():
        matched_user.reset_failed_attempts()
        login(request, matched_user)
        request.session["last_activity_ts"] = timezone.now().timestamp()
        request.session["is_locked"] = False

        if request.session.session_key:
            UserSession.objects.create(
                user=matched_user,
                session_key=request.session.session_key,
                is_locked=False,
            )

        LoginAttempt.objects.create(
            role=role,
            user=matched_user,
            ip_address=ip,
            user_agent=ua,
            succeeded=True,
        )

        record_audit(
            actor=matched_user,
            actor_role=matched_user.role,
            module="auth",
            action="USER_SIGNED_IN",
            entity_type="Session",
            entity_id=matched_user.username,
            summary=f"{matched_user.display_name or matched_user.username} ({matched_user.role}) authenticated via PIN",
            request=request,
        )
    return matched_user


@transaction.atomic
def setup_initial_pins(request, owner_pin: str, staff_pin: str) -> None:
    owner = _get_or_create_role_user("owner")
    staff = _get_or_create_role_user("staff")

    if owner.pin_configured and (not request.user.is_authenticated or request.user.role != "owner"):
        raise PermissionDenied("PINs are already configured. Sign in as Business Owner to change them.")

    owner.set_pin(owner_pin)
    owner.save(update_fields=["pin_hash", "pin_configured", "failed_pin_attempts", "locked_until", "updated_at"])

    staff.set_pin(staff_pin)
    staff.save(update_fields=["pin_hash", "pin_configured", "failed_pin_attempts", "locked_until", "updated_at"])

    from apps.hotels.models import HotelSettings

    hs = HotelSettings.objects.first()
    if hs:
        hs.pin_configured = True
        hs.save(update_fields=["pin_configured", "updated_at"])

    record_audit(
        actor=request.user if request.user.is_authenticated else owner,
        actor_role="owner",
        module="auth",
        action="INITIAL_PIN_CONFIGURED",
        entity_type="HotelSettings",
        entity_id="1",
        summary="Configured 4-digit PIN credentials for Business Owner and Billing Staff",
        request=request,
    )


@transaction.atomic
def change_role_pin(request, target_role: str, new_pin: str) -> None:
    if request.user.is_authenticated and request.user.role == target_role:
        target_user = request.user
    else:
        target_user = _get_or_create_role_user(target_role)

    other_role = "staff" if target_role == "owner" else "owner"
    for other_user in User.objects.filter(role=other_role, is_active=True, pin_configured=True):
        if other_user.check_pin(new_pin):
            raise ValidationError("Owner and Billing Staff PINs cannot be identical.")

    target_user.set_pin(new_pin)
    target_user.save(
        update_fields=["pin_hash", "pin_configured", "failed_pin_attempts", "locked_until", "updated_at"]
    )

    record_audit(
        actor=request.user,
        actor_role=request.user.role,
        module="settings",
        action="PIN_CHANGED",
        entity_type="User",
        entity_id=target_user.username,
        summary=f"Updated 4-digit access PIN for {target_user.username} ({target_role})",
        request=request,
    )


def lock_current_session(request, reason: str = "manual") -> None:
    if request.user.is_authenticated:
        request.session["is_locked"] = True
        UserSession.objects.filter(
            user=request.user,
            session_key=request.session.session_key or "",
            ended_at__isnull=True,
        ).update(is_locked=True)
        record_audit(
            actor=request.user,
            actor_role=request.user.role,
            module="auth",
            action="SESSION_EXPIRED" if reason == "timeout" else "SESSION_LOCKED",
            entity_type="Session",
            entity_id=request.user.username,
            summary=(
                "Session locked automatically due to inactivity"
                if reason == "timeout"
                else f"{request.user.display_name or request.user.username} locked session"
            ),
            request=request,
        )


def unlock_current_session(request, pin: str) -> User:
    user = request.user
    if not user.is_authenticated:
        raise AuthenticationFailed("No active session to unlock.")
    if user.is_locked_out():
        raise AuthenticationFailed("Account temporarily locked due to failed attempts.")
    if not user.check_pin(pin):
        user.record_failed_attempt()
        raise AuthenticationFailed("Invalid PIN for current session.")
    user.reset_failed_attempts()
    request.session["is_locked"] = False
    request.session["last_activity_ts"] = timezone.now().timestamp()
    UserSession.objects.filter(
        user=user,
        session_key=request.session.session_key or "",
        ended_at__isnull=True,
    ).update(is_locked=False)
    record_audit(
        actor=user,
        actor_role=user.role,
        module="auth",
        action="SESSION_UNLOCKED",
        entity_type="Session",
        entity_id=user.username,
        summary=f"{user.display_name or user.username} unlocked session",
        request=request,
    )
    return user


def logout_current_user(request, reason: str = "manual") -> None:
    if request.user.is_authenticated:
        user = request.user
        UserSession.objects.filter(
            user=user,
            session_key=request.session.session_key or "",
            ended_at__isnull=True,
        ).update(ended_at=timezone.now())
        record_audit(
            actor=user,
            actor_role=user.role,
            module="auth",
            action="SESSION_EXPIRED" if reason == "timeout" else "USER_SIGNED_OUT",
            entity_type="Session",
            entity_id=user.username,
            summary=f"{user.display_name or user.username} signed out",
            request=request,
        )
    logout(request)
