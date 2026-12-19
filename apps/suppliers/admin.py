import uuid
from django.contrib import admin
from apps.suppliers.models import Supplier, SupplierPurchaseHistory, SupplierQuote


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "contact_person", "phone", "email", "category", "is_active")
    list_filter = ("is_active", "category")
    search_fields = ("name", "contact_person", "phone", "email", "category")
    ordering = ("name",)
    list_per_page = 50
    readonly_fields = ("id", "created_at")

    def save_model(self, request, obj, form, change):
        if not obj.id:
            obj.id = f"sup-{uuid.uuid4().hex[:10]}"
        super().save_model(request, obj, form, change)


@admin.register(SupplierQuote)
class SupplierQuoteAdmin(admin.ModelAdmin):
    list_display = ("item_name", "supplier", "quoted_price", "last_purchase_price", "unit", "effective_date")
    list_filter = ("effective_date", "supplier")
    search_fields = ("item_name", "supplier__name")
    date_hierarchy = "effective_date"
    ordering = ("item_name", "quoted_price")
    list_select_related = ("supplier",)
    list_per_page = 50
    readonly_fields = ("id",)

    def save_model(self, request, obj, form, change):
        if not obj.id:
            obj.id = f"sq-{uuid.uuid4().hex[:10]}"
        super().save_model(request, obj, form, change)


@admin.register(SupplierPurchaseHistory)
class SupplierPurchaseHistoryAdmin(admin.ModelAdmin):
    list_display = ("item_name", "supplier", "purchase_price", "quantity", "unit", "purchase_date", "reference_number")
    list_filter = ("purchase_date", "supplier")
    search_fields = ("item_name", "supplier__name", "reference_number")
    date_hierarchy = "purchase_date"
    ordering = ("-purchase_date",)
    list_select_related = ("supplier",)
    list_per_page = 50
