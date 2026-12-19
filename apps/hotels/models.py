from decimal import Decimal
from django.db import models


class Hotel(models.Model):
    name = models.CharField(max_length=120, default="The Cedar Leaf Hotel & Bistro")
    tagline = models.CharField(max_length=160, blank=True, default="")
    address = models.CharField(max_length=240, blank=True, default="")
    gstin = models.CharField(max_length=24, blank=True, default="")
    phone = models.CharField(max_length=24, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hotels"

    def __str__(self):
        return self.name


class HotelSettings(models.Model):
    hotel = models.OneToOneField(Hotel, on_delete=models.CASCADE, related_name="hotel_settings")
    session_timeout_minutes = models.PositiveIntegerField(default=30)
    pin_configured = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hotel_settings"


class BillingSettings(models.Model):
    hotel = models.OneToOneField(Hotel, on_delete=models.CASCADE, related_name="billing_settings")
    gst_rate_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5.00"))
    table_count = models.PositiveIntegerField(default=24)
    room_count = models.PositiveIntegerField(default=18)
    upi_id = models.CharField(max_length=100, blank=True, default="")
    bill_prefix = models.CharField(max_length=16, default="CLH")
    receipt_footer = models.CharField(max_length=240, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "billing_settings"


class DiningLocation(models.Model):
    SERVICE_TYPE_CHOICES = (
        ("table", "Table"),
        ("room_service", "Room Service"),
    )

    id = models.CharField(max_length=50, primary_key=True)
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="locations")
    code = models.CharField(max_length=20, unique=True)
    label = models.CharField(max_length=60)
    service_type = models.CharField(max_length=20, choices=SERVICE_TYPE_CHOICES, db_index=True)
    capacity = models.PositiveIntegerField(default=2)
    guest_name = models.CharField(max_length=100, blank=True, default="")

    class Meta:
        db_table = "dining_locations"
        ordering = ["service_type", "code"]

    def __str__(self):
        return f"{self.code} ({self.label})"


class MenuCategory(models.Model):
    id = models.CharField(max_length=50, primary_key=True)
    name = models.CharField(max_length=80)
    sort_order = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "menu_categories"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    DIETARY_CHOICES = (
        ("veg", "Vegetarian"),
        ("non_veg", "Non-Vegetarian"),
        ("beverage", "Beverage"),
    )

    id = models.CharField(max_length=50, primary_key=True)
    category = models.ForeignKey(MenuCategory, on_delete=models.PROTECT, related_name="items")
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=255, blank=True, default="")
    price = models.DecimalField(max_digits=10, decimal_places=2)
    dietary_type = models.CharField(max_length=20, choices=DIETARY_CHOICES, default="veg")
    meal_periods = models.JSONField(default=list)
    is_available = models.BooleanField(default=True, db_index=True)
    image_url = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "menu_items"
        ordering = ["category__sort_order", "name"]

    def __str__(self):
        return self.name
