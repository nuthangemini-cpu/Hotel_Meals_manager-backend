from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.suppliers.models import Supplier


class SupplierInvoice(models.Model):
    CAPTURE_METHOD_CHOICES = (
        ("manual", "Manual"),
        ("upload", "Upload"),
        ("camera", "Camera"),
    )
    OCR_STATUS_CHOICES = (
        ("manual_verified", "Manual Verified"),
        ("pending_backend_ocr", "Pending Backend OCR"),
    )

    id = models.CharField(max_length=50, primary_key=True)
    invoice_number = models.CharField(max_length=60, db_index=True)
    invoice_date = models.DateField(db_index=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="invoices")
    supplier_name = models.CharField(max_length=120)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    capture_method = models.CharField(max_length=16, choices=CAPTURE_METHOD_CHOICES, default="manual")
    ocr_status = models.CharField(max_length=24, choices=OCR_STATUS_CHOICES, default="manual_verified")
    notes = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices"
    )
    created_by_role = models.CharField(max_length=16, default="staff")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "supplier_invoices"
        ordering = ["-invoice_date", "-created_at"]


class SupplierInvoiceItem(models.Model):
    id = models.CharField(max_length=64, primary_key=True)
    invoice = models.ForeignKey(SupplierInvoice, on_delete=models.CASCADE, related_name="items")
    item_name = models.CharField(max_length=120)
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=24)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "supplier_invoice_items"


class InvoiceAttachment(models.Model):
    invoice = models.OneToOneField(
        SupplierInvoice, on_delete=models.CASCADE, related_name="attachment"
    )
    file = models.FileField(upload_to="invoices/%Y/%m/")
    original_filename = models.CharField(max_length=255, blank=True, default="")
    content_type = models.CharField(max_length=80, blank=True, default="")
    file_size = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "invoice_attachments"
