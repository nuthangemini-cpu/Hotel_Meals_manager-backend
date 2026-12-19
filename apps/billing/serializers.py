from decimal import Decimal
from rest_framework import serializers
from apps.billing.models import ActiveOrder, ActiveOrderItem, Bill, BillItem, BillRefund


class ActiveOrderItemSerializer(serializers.ModelSerializer):
    menu_item_id = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = ActiveOrderItem
        fields = ["menu_item_id", "name", "unit_price", "quantity", "notes"]

    def to_representation(self, instance):
        return {
            "menu_item_id": instance.menu_item_id or "",
            "name": instance.name,
            "unit_price": float(instance.unit_price),
            "quantity": instance.quantity,
            "notes": instance.notes,
        }


class ActiveOrderSerializer(serializers.ModelSerializer):
    items = ActiveOrderItemSerializer(many=True)
    location_id = serializers.CharField()

    class Meta:
        model = ActiveOrder
        fields = [
            "id",
            "location_id",
            "location_code",
            "service_type",
            "guest_name",
            "guest_count",
            "meal_period",
            "items",
            "discount_type",
            "discount_value",
            "opened_at",
            "updated_at",
        ]
        read_only_fields = ["id", "opened_at", "updated_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["discount_value"] = float(instance.discount_value)
        return data


class BillItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillItem
        fields = ["id", "bill_id", "menu_item_id", "item_name", "unit_price", "quantity", "line_total"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["unit_price"] = float(instance.unit_price)
        data["line_total"] = float(instance.line_total)
        return data


class BillRefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillRefund
        fields = ["id", "bill_id", "amount", "reason", "refund_method", "processed_by_role", "created_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["amount"] = float(instance.amount)
        return data


class BillSerializer(serializers.ModelSerializer):
    items = BillItemSerializer(many=True, read_only=True)
    refunds = BillRefundSerializer(many=True, read_only=True)

    class Meta:
        model = Bill
        fields = [
            "id",
            "bill_number",
            "service_type",
            "location_code",
            "guest_name",
            "guest_count",
            "meal_period",
            "items",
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
            "cancellation_reason",
            "refunds",
            "created_by_role",
            "created_at",
            "updated_at",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        for f in (
            "subtotal",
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
        ):
            data[f] = float(getattr(instance, f))
        return data


class BillCreateInputSerializer(serializers.Serializer):
    location_id = serializers.CharField(required=False, allow_blank=True)
    service_type = serializers.ChoiceField(choices=["table", "room_service"])
    location_code = serializers.CharField(max_length=20)
    guest_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    guest_count = serializers.IntegerField(min_value=1, default=1)
    meal_period = serializers.ChoiceField(choices=["Breakfast", "Lunch", "Dinner", "General"])
    items = ActiveOrderItemSerializer(many=True)
    discount_type = serializers.ChoiceField(choices=["percent", "flat"], default="percent")
    discount_value = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0, default=0)
    payment_method = serializers.ChoiceField(choices=["Cash", "UPI", "Card"])
    idempotency_key = serializers.CharField(max_length=64, required=False, allow_blank=True)


class BillCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=4, max_length=255)


class BillRefundInputSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    reason = serializers.CharField(min_length=4, max_length=255)
    refund_method = serializers.ChoiceField(choices=["Cash", "UPI", "Card"])
