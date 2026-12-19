from rest_framework import serializers
from apps.expenses.models import Expense


class ExpenseSerializer(serializers.ModelSerializer):
    supplier_id = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    class Meta:
        model = Expense
        fields = [
            "id",
            "date",
            "description",
            "quantity",
            "unit",
            "unit_rate",
            "total_amount",
            "category",
            "meal_association",
            "supplier_id",
            "supplier_name",
            "invoice_number",
            "notes",
            "created_by_role",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "total_amount", "created_by_role", "created_at", "updated_at"]

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Quantity must be greater than 0.")
        return value

    def validate_unit_rate(self, value):
        if value < 0:
            raise serializers.ValidationError("Unit rate cannot be negative.")
        return value

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["quantity"] = float(instance.quantity)
        data["unit_rate"] = float(instance.unit_rate)
        data["total_amount"] = float(instance.total_amount)
        data["supplier_id"] = instance.supplier_id
        data["date"] = instance.date.isoformat()
        return data
