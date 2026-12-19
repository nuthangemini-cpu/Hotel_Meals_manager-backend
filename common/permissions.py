from rest_framework.permissions import BasePermission


class IsAuthenticatedBusinessUser(BasePermission):
    """Allows access only to authenticated active users with a valid business role."""

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "role", None) in ("owner", "staff")
        )


class IsBusinessOwner(BasePermission):
    """Restricts access strictly to authenticated Business Owner users."""

    message = "Only the Business Owner is authorized to perform this action."

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "role", None) == "owner"
        )


class IsBillingStaff(BasePermission):
    """Allows access to Billing Staff or Business Owner."""

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "role", None) in ("owner", "staff")
        )
