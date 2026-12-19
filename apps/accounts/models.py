from datetime import timedelta
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, username, role="staff", password=None, pin=None, **extra_fields):
        if not username:
            raise ValueError("Username is required")
        user = self.model(username=username, role=role, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        if pin:
            user.set_pin(pin)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "owner")
        extra_fields.setdefault("display_name", "Business Owner")
        return self.create_user(username=username, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = (
        ("owner", "Business Owner"),
        ("staff", "Billing Staff"),
    )

    username = models.CharField(max_length=60, unique=True)
    role = models.CharField(max_length=16, choices=ROLE_CHOICES, default="staff", db_index=True)
    display_name = models.CharField(max_length=80, blank=True, default="")
    pin_hash = models.CharField(max_length=128, blank=True, default="")
    pin_configured = models.BooleanField(default=False)
    failed_pin_attempts = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "auth_users"

    def __str__(self):
        return f"{self.username} ({self.role})"

    def set_pin(self, raw_pin: str) -> None:
        self.pin_hash = make_password(raw_pin)
        self.pin_configured = True
        self.failed_pin_attempts = 0
        self.locked_until = None

    def check_pin(self, raw_pin: str) -> bool:
        if not self.pin_hash:
            return False
        return check_password(raw_pin, self.pin_hash)

    def is_locked_out(self) -> bool:
        if self.locked_until and self.locked_until > timezone.now():
            return True
        return False

    def record_failed_attempt(self) -> None:
        max_attempts = getattr(settings, "PIN_MAX_FAILED_ATTEMPTS", 5)
        lockout_minutes = getattr(settings, "PIN_LOCKOUT_MINUTES", 15)
        self.failed_pin_attempts += 1
        if self.failed_pin_attempts >= max_attempts:
            self.locked_until = timezone.now() + timedelta(minutes=lockout_minutes)
        self.save(update_fields=["failed_pin_attempts", "locked_until", "updated_at"])

    def reset_failed_attempts(self) -> None:
        if self.failed_pin_attempts > 0 or self.locked_until is not None:
            self.failed_pin_attempts = 0
            self.locked_until = None
            self.save(update_fields=["failed_pin_attempts", "locked_until", "updated_at"])


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    phone = models.CharField(max_length=24, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    notes = models.CharField(max_length=240, blank=True, default="")

    class Meta:
        db_table = "auth_user_profiles"


class LoginAttempt(models.Model):
    role = models.CharField(max_length=16, choices=User.ROLE_CHOICES)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="login_attempts")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True, default="")
    succeeded = models.BooleanField(default=False)
    failure_reason = models.CharField(max_length=120, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "auth_login_attempts"
        ordering = ["-created_at"]


class UserSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tracked_sessions")
    session_key = models.CharField(max_length=64, db_index=True)
    is_locked = models.BooleanField(default=False)
    last_activity_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "auth_user_sessions"
        ordering = ["-created_at"]
