import uuid
from django.contrib import admin
from apps.hotels.models import (
    BillingSettings,
    DiningLocation,
    Hotel,
    HotelSettings,
    MenuCategory,
    MenuItem,
)


@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    list_display = ("name", "gstin", "phone", "email", "updated_at")
    search_fields = ("name", "gstin", "phone", "email")
    readonly_fields = ("created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(HotelSettings)
class HotelSettingsAdmin(admin.ModelAdmin):
    list_display = ("hotel", "session_timeout_minutes", "pin_configured", "updated_at")
    list_select_related = ("hotel",)
    readonly_fields = ("pin_configured", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BillingSettings)
class BillingSettingsAdmin(admin.ModelAdmin):
    list_display = ("hotel", "bill_prefix", "gst_rate_pct", "table_count", "room_count", "upi_id", "updated_at")
    list_select_related = ("hotel",)
    readonly_fields = ("updated_at",)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DiningLocation)
class DiningLocationAdmin(admin.ModelAdmin):
    list_display = ("code", "label", "service_type", "capacity", "guest_name", "hotel")
    list_filter = ("service_type", "capacity")
    search_fields = ("code", "label", "guest_name")
    ordering = ("service_type", "code")
    list_select_related = ("hotel",)
    list_per_page = 50
    readonly_fields = ("id",)

    def save_model(self, request, obj, form, change):
        if not obj.id:
            obj.id = f"loc-{obj.code}"
        super().save_model(request, obj, form, change)


@admin.register(MenuCategory)
class MenuCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "sort_order", "id")
    ordering = ("sort_order", "name")
    search_fields = ("name",)
    readonly_fields = ("id",)

    def save_model(self, request, obj, form, change):
        if not obj.id:
            obj.id = f"cat-{uuid.uuid4().hex[:8]}"
        super().save_model(request, obj, form, change)


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "dietary_type", "is_available")
    list_filter = ("category", "dietary_type", "is_available")
    search_fields = ("name", "description")
    ordering = ("category__sort_order", "name")
    list_select_related = ("category",)
    list_per_page = 50
    readonly_fields = ("id",)

    def save_model(self, request, obj, form, change):
        if not obj.id:
            obj.id = f"menu-{uuid.uuid4().hex[:8]}"
        super().save_model(request, obj, form, change)
