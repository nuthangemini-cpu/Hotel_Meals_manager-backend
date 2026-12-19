from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.hotels.models import DiningLocation, MenuItem


class ActiveOrder(models.Model):
    SERVICE_TYPE_CHOICES = (
        ("table", "Table"),
        ("room_service", "Room Service"),
    )
    MEAL_PERIOD_CHOICES = (
        ("Breakfast", "Breakfast"),
        ("Lunch", "Lunch"),
        ("Dinner", "Dinner"),
        ("General", "General"),
    )
    DISCOUNT_TYPE_CHOICES = (
        ("percent", "Percent"),
        ("flat", "Flat"),
    )

    id = models.CharField(max_length=50, primary_key=True)
    location = models.OneToOneField(DiningLocation, on_delete=models.CASCADE, related_name="active_order")
    location_code = models.CharField(max_length=20)
    service_type = models.CharField(max_length=20, choices=SERVICE_TYPE_CHOICES)
    guest_name = models.CharField(max_length=100, blank=True, default="")
    guest_count = models.PositiveIntegerField(default=1)
    meal_period = models.CharField(max_length=20, choices=MEAL_PERIOD_CHOICES, default="Lunch")
    discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPE_CHOICES, default="percent")
    discount_value = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    opened_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "active_orders"
        ordering = ["-updated_at"]


class ActiveOrderItem(models.Model):
    order = models.ForeignKey(ActiveOrder, on_delete=models.CASCADE, related_name="items")
    menu_item = models.ForeignKey(MenuItem, null=True, blank=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=120)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    notes = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        db_table = "active_order_items"


class Bill(models.Model):
    STATUS_CHOICES = (
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
        ("partially_refunded", "Partially Refunded"),
        ("refunded", "Refunded"),
    )
    PAYMENT_CHOICES = (
        ("Cash", "Cash"),
        ("UPI", "UPI"),
        ("Card", "Card"),
    )

    id = models.CharField(max_length=50, primary_key=True)
    bill_number = models.CharField(max_length=40, unique=True)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    service_type = models.CharField(max_length=20, choices=ActiveOrder.SERVICE_TYPE_CHOICES, db_index=True)
    location_code = models.CharField(max_length=20)
    guest_name = models.CharField(max_length=100)
    guest_count = models.PositiveIntegerField(default=1)
    meal_period = models.CharField(max_length=20, choices=ActiveOrder.MEAL_PERIOD_CHOICES, db_index=True)

    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    discount_type = models.CharField(max_length=10, choices=ActiveOrder.DISCOUNT_TYPE_CHOICES, default="percent")
    discount_value = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    taxable_amount = models.DecimalField(max_digits=12, decimal_places=2)
    gst_rate_pct = models.DecimalField(max_digits=5, decimal_places=2)
    cgst_amount = models.DecimalField(max_digits=12, decimal_places=2)
    sgst_amount = models.DecimalField(max_digits=12, decimal_places=2)
    gst_amount = models.DecimalField(max_digits=12, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    refunded_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    net_amount = models.DecimalField(max_digits=12, decimal_places=2)

    payment_method = models.CharField(max_length=16, choices=PAYMENT_CHOICES, default="Cash")
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="completed", db_index=True)
    cancellation_reason = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="bills"
    )
    created_by_role = models.CharField(max_length=16, default="staff")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "bills"
        ordering = ["-created_at"]

    def __str__(self):
        return self.bill_number


class BillItem(models.Model):
    id = models.CharField(max_length=64, primary_key=True)
    bill = models.ForeignKey(Bill, on_delete=models.CASCADE, related_name="items")
    menu_item_id = models.CharField(max_length=50)
    item_name = models.CharField(max_length=120)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "bill_items"


class BillRefund(models.Model):
    id = models.CharField(max_length=50, primary_key=True)
    bill = models.ForeignKey(Bill, on_delete=models.CASCADE, related_name="refunds")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=255)
    refund_method = models.CharField(max_length=16, choices=Bill.PAYMENT_CHOICES)
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="bill_refunds"
    )
    processed_by_role = models.CharField(max_length=16, default="staff")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "bill_refunds"
        ordering = ["-created_at"]


class BillCancellation(models.Model):
    bill = models.OneToOneField(Bill, on_delete=models.CASCADE, related_name="cancellation")
    reason = models.CharField(max_length=255)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="bill_cancellations"
    )
    cancelled_by_role = models.CharField(max_length=16, default="staff")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "bill_cancellations"
