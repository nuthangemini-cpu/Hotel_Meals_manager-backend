from rest_framework import serializers
from apps.hotels.models import (
    BillingSettings,
    DiningLocation,
    Hotel,
    HotelSettings,
    MenuCategory,
    MenuItem,
)


class HotelSettingsCombinedSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    hotel_name = serializers.CharField(max_length=120)
    tagline = serializers.CharField(max_length=160, required=False, allow_blank=True)
    address = serializers.CharField(max_length=240)
    gstin = serializers.CharField(max_length=24, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=24)
    email = serializers.EmailField()
    gst_rate_pct = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=28)
    table_count = serializers.IntegerField(min_value=1, max_value=60)
    room_count = serializers.IntegerField(min_value=1, max_value=100)
    upi_id = serializers.CharField(max_length=100, required=False, allow_blank=True)
    bill_prefix = serializers.CharField(min_length=2, max_length=10)
    receipt_footer = serializers.CharField(max_length=240, required=False, allow_blank=True)
    pin_configured = serializers.BooleanField(read_only=True)
    session_timeout_minutes = serializers.IntegerField(min_value=5, max_value=240)
    updated_at = serializers.DateTimeField(read_only=True)

    def to_representation(self, instance):
        hotel: Hotel = instance
        hs: HotelSettings = hotel.hotel_settings
        bs: BillingSettings = hotel.billing_settings
        return {
            "id": hotel.id,
            "hotel_name": hotel.name,
            "tagline": hotel.tagline,
            "address": hotel.address,
            "gstin": hotel.gstin,
            "phone": hotel.phone,
            "email": hotel.email,
            "gst_rate_pct": float(bs.gst_rate_pct),
            "table_count": bs.table_count,
            "room_count": bs.room_count,
            "upi_id": bs.upi_id,
            "bill_prefix": bs.bill_prefix,
            "receipt_footer": bs.receipt_footer,
            "pin_configured": hs.pin_configured,
            "session_timeout_minutes": hs.session_timeout_minutes,
            "updated_at": max(hotel.updated_at, hs.updated_at, bs.updated_at).isoformat(),
        }


class DiningLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = DiningLocation
        fields = ["id", "code", "label", "service_type", "capacity", "guest_name"]


class MenuCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuCategory
        fields = ["id", "name", "sort_order"]


class MenuItemSerializer(serializers.ModelSerializer):
    category_id = serializers.PrimaryKeyRelatedField(
        source="category", queryset=MenuCategory.objects.all()
    )

    class Meta:
        model = MenuItem
        fields = [
            "id",
            "category_id",
            "name",
            "description",
            "price",
            "dietary_type",
            "meal_periods",
            "is_available",
            "image_url",
        ]
        extra_kwargs = {
            "id": {"required": False},
        }

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["price"] = float(instance.price)
        return data
