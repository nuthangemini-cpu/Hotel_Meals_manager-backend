import uuid
from django.contrib import admin
from apps.billing.models import (
    ActiveOrder,
    ActiveOrderItem,
    Bill,
    BillCancellation,
    BillItem,
    BillRefund,
)


class ActiveOrderItemInline(admin.TabularInline):
    model = ActiveOrderItem
    extra = 0


@admin.register(ActiveOrder)
class ActiveOrderAdmin(admin.ModelAdmin):
    list_display = ("location_code", "service_type", "guest_name", "guest_count", "meal_period", "updated_at")
    list_filter = ("service_type", "meal_period")
    search_fields = ("location_code", "guest_name")
    ordering = ("-updated_at",)
    list_select_related = ("location",)
    readonly_fields = ("id", "opened_at", "updated_at")
    inlines = [ActiveOrderItemInline]

    def save_model(self, request, obj, form, change):
        if not obj.id:
            obj.id = f"ord-{uuid.uuid4().hex[:10]}"
        if obj.location:
            if not obj.location_code:
                obj.location_code = obj.location.code
            if not obj.service_type:
                obj.service_type = obj.location.service_type
        super().save_model(request, obj, form, change)


@admin.register(ActiveOrderItem)
class ActiveOrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "name", "unit_price", "quantity")
    search_fields = ("name", "order__location_code")
    list_select_related = ("order", "menu_item")


class BillItemInline(admin.TabularInline):
    model = BillItem
    extra = 0
    can_delete = False
    readonly_fields = ("id", "menu_item_id", "item_name", "unit_price", "quantity", "line_total")


class BillRefundInline(admin.TabularInline):
    model = BillRefund
    extra = 0
    can_delete = False
    readonly_fields = ("id", "amount", "reason", "refund_method", "processed_by_role", "created_at")


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = (
        "bill_number",
        "created_at",
        "payment_method",
        "subtotal",
        "gst_amount",
        "total_amount",
        "net_amount",
        "status",
    )
    list_filter = ("status", "payment_method", "service_type", "meal_period", "created_at")
    search_fields = ("bill_number", "location_code", "guest_name")
    ordering = ("-created_at",)
    list_select_related = ("created_by",)
    list_per_page = 50
    inlines = [BillItemInline, BillRefundInline]
    readonly_fields = (
        "id",
        "bill_number",
        "idempotency_key",
        "subtotal",
        "discount_type",
        "discount_value",
        "discount_amount",
        "taxable_amount",
        "gst_rate_pct",
        "cgst_amount",
        "sgst_amount",
        "gst_amount",
        "total_amount",
        "refunded_amount",
        "net_amount",
        "payment_method",
        "status",
        "created_by",
        "created_by_role",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BillItem)
class BillItemAdmin(admin.ModelAdmin):
    list_display = ("bill", "item_name", "unit_price", "quantity", "line_total")
    search_fields = ("bill__bill_number", "item_name")
    list_select_related = ("bill",)
    list_per_page = 50
    readonly_fields = ("id", "bill", "menu_item_id", "item_name", "unit_price", "quantity", "line_total")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BillRefund)
class BillRefundAdmin(admin.ModelAdmin):
    list_display = ("id", "bill", "amount", "refund_method", "processed_by_role", "created_at")
    list_filter = ("refund_method", "processed_by_role", "created_at")
    search_fields = ("bill__bill_number", "reason")
    ordering = ("-created_at",)
    list_select_related = ("bill", "processed_by")
    readonly_fields = ("id", "bill", "amount", "reason", "refund_method", "processed_by", "processed_by_role", "created_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BillCancellation)
class BillCancellationAdmin(admin.ModelAdmin):
    list_display = ("bill", "cancelled_by_role", "reason", "created_at")
    list_filter = ("cancelled_by_role", "created_at")
    search_fields = ("bill__bill_number", "reason")
    list_select_related = ("bill", "cancelled_by")
    readonly_fields = ("bill", "reason", "cancelled_by", "cancelled_by_role", "created_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
