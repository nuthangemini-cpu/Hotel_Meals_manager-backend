from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from apps.accounts.forms import PinUserChangeForm, PinUserCreationForm
from apps.accounts.models import LoginAttempt, User, UserProfile, UserSession


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = PinUserChangeForm
    add_form = PinUserCreationForm

    list_display = (
        "username",
        "display_name",
        "role",
        "pin_configured",
        "is_active",
        "is_staff",
        "failed_pin_attempts",
        "locked_until",
    )
    list_filter = ("role", "is_active", "is_staff", "pin_configured")
    search_fields = ("username", "display_name")
    ordering = ("role", "username")
    list_per_page = 25
    readonly_fields = (
        "pin_configured",
        "failed_pin_attempts",
        "locked_until",
        "last_login",
        "created_at",
        "updated_at",
    )
    inlines = [UserProfileInline]

    def get_inline_instances(self, request, obj=None):
        if obj is None:
            return []
        return super().get_inline_instances(request, obj)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        UserProfile.objects.get_or_create(user=obj)

    # Never expose pin_hash, password hashes, or raw PINs in Django Admin
    exclude = ("pin_hash", "password")

    fieldsets = (
        ("Account", {"fields": ("username", "display_name", "role")}),
        (
            "Change 4-Digit PIN",
            {
                "fields": ("new_pin", "confirm_new_pin"),
                "description": "Leave both PIN fields blank to keep the user's current PIN.",
            },
        ),
        ("PIN Security Status", {"fields": ("pin_configured", "failed_pin_attempts", "locked_until")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Timestamps", {"fields": ("last_login", "created_at", "updated_at")}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("username", "display_name", "role", "pin", "confirm_pin", "is_active"),
            },
        ),
    )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "phone", "email")
    search_fields = ("user__username", "phone", "email")
    list_select_related = ("user",)
    list_per_page = 25


@admin.register(LoginAttempt)
class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = ("role", "user", "succeeded", "ip_address", "failure_reason", "created_at")
    list_filter = ("role", "succeeded", "created_at")
    search_fields = ("user__username", "ip_address", "failure_reason")
    ordering = ("-created_at",)
    list_select_related = ("user",)
    list_per_page = 50
    readonly_fields = ("role", "user", "ip_address", "user_agent", "succeeded", "failure_reason", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(UserSession)
class UserSessionAdmin(admin.ModelAdmin):
    list_display = ("user", "session_key", "is_locked", "last_activity_at", "created_at", "ended_at")
    list_filter = ("is_locked", "created_at")
    search_fields = ("user__username", "session_key")
    ordering = ("-created_at",)
    list_select_related = ("user",)
    list_per_page = 50
    readonly_fields = ("user", "session_key", "is_locked", "last_activity_at", "created_at", "ended_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
