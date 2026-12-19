from django.db import models
from django.utils import timezone


class Supplier(models.Model):
    id = models.CharField(max_length=50, primary_key=True)
    name = models.CharField(max_length=120)
    contact_person = models.CharField(max_length=100)
    phone = models.CharField(max_length=24)
    email = models.EmailField(blank=True, default="")
    category = models.CharField(max_length=80)
    address = models.CharField(max_length=240, blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateField(default=timezone.localdate)

    class Meta:
        db_table = "suppliers"
        ordering = ["name"]

    def __str__(self):
        return self.name


class SupplierQuote(models.Model):
    id = models.CharField(max_length=50, primary_key=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="quotes")
    item_name = models.CharField(max_length=100, db_index=True)
    unit = models.CharField(max_length=24)
    quoted_price = models.DecimalField(max_digits=12, decimal_places=2)
    last_purchase_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    effective_date = models.DateField(default=timezone.localdate)
    notes = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        db_table = "supplier_quotes"
        unique_together = [("supplier", "item_name")]
        ordering = ["item_name", "quoted_price"]


class SupplierPurchaseHistory(models.Model):
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="purchase_history")
    item_name = models.CharField(max_length=100, db_index=True)
    unit = models.CharField(max_length=24)
    purchase_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    purchase_date = models.DateField(default=timezone.localdate)
    reference_number = models.CharField(max_length=60, blank=True, default="")

    class Meta:
        db_table = "supplier_purchase_history"
        ordering = ["-purchase_date"]
