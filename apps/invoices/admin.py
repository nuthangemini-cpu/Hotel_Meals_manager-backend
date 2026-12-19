import uuid
from decimal import Decimal
from django.contrib import admin
from common.money import round2, to_decimal
from apps.invoices.models import InvoiceAttachment, SupplierInvoice, SupplierInvoiceItem


class SupplierInvoiceItemInline(admin.TabularInline):
    model = SupplierInvoiceItem
    extra = 0
    readonly_fields = ("id", "line_total")


class InvoiceAttachmentInline(admin.StackedInline):
    model = InvoiceAttachment
    extra = 0
    readonly_fields = ("original_filename", "content_type", "file_size", "uploaded_at")


@admin.register(SupplierInvoice)
class SupplierInvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "invoice_date", "supplier_name", "total_amount", "capture_method", "ocr_status")
    list_filter = ("capture_method", "ocr_status", "invoice_date")
    search_fields = ("invoice_number", "supplier_name", "notes")
    date_hierarchy = "invoice_date"
    ordering = ("-invoice_date", "-created_at")
    list_select_related = ("supplier", "created_by")
    list_per_page = 50
    readonly_fields = ("id", "subtotal", "total_amount", "created_by", "created_by_role", "created_at")
    inlines = [SupplierInvoiceItemInline, InvoiceAttachmentInline]

    def save_model(self, request, obj, form, change):
        if not obj.id:
            obj.id = f"inv-{uuid.uuid4().hex[:10]}"
        if not change:
            obj.created_by = request.user
            obj.created_by_role = getattr(request.user, "role", "owner")
            obj.subtotal = obj.subtotal or Decimal("0.00")
            obj.total_amount = round2(obj.subtotal + to_decimal(obj.tax_amount))
        if obj.supplier and not obj.supplier_name:
            obj.supplier_name = obj.supplier.name
        super().save_model(request, obj, form, change)

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for inst in instances:
            if isinstance(inst, SupplierInvoiceItem):
                if not inst.id:
                    inst.id = f"{inst.invoice_id}-line-{uuid.uuid4().hex[:6]}"
                inst.line_total = round2(to_decimal(inst.quantity) * to_decimal(inst.unit_price))
            elif isinstance(inst, InvoiceAttachment) and inst.file:
                inst.original_filename = inst.file.name
                inst.file_size = inst.file.size
            inst.save()
        for obj in formset.deleted_objects:
            obj.delete()
        formset.save_m2m()

        inv = form.instance
        if inv and inv.pk:
            subtotal = round2(sum((i.line_total for i in inv.items.all()), Decimal("0.00")))
            inv.subtotal = subtotal
            inv.total_amount = round2(subtotal + to_decimal(inv.tax_amount))
            inv.save(update_fields=["subtotal", "total_amount"])


@admin.register(SupplierInvoiceItem)
class SupplierInvoiceItemAdmin(admin.ModelAdmin):
    list_display = ("invoice", "item_name", "quantity", "unit", "unit_price", "line_total")
    search_fields = ("invoice__invoice_number", "item_name")
    list_select_related = ("invoice",)
    list_per_page = 50
    readonly_fields = ("id", "line_total")


@admin.register(InvoiceAttachment)
class InvoiceAttachmentAdmin(admin.ModelAdmin):
    list_display = ("invoice", "original_filename", "content_type", "file_size", "uploaded_at")
    search_fields = ("invoice__invoice_number", "original_filename")
    list_select_related = ("invoice",)
    readonly_fields = ("file_size", "content_type", "uploaded_at")
