from rest_framework import serializers
from apps.suppliers.models import Supplier, SupplierQuote


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = [
            "id",
            "name",
            "contact_person",
            "phone",
            "email",
            "category",
            "address",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["created_at"] = instance.created_at.isoformat()
        return data


class SupplierQuoteSerializer(serializers.ModelSerializer):
    supplier_id = serializers.PrimaryKeyRelatedField(
        source="supplier", queryset=Supplier.objects.all()
    )

    class Meta:
        model = SupplierQuote
        fields = [
            "id",
            "supplier_id",
            "item_name",
            "unit",
            "quoted_price",
            "last_purchase_price",
            "effective_date",
            "notes",
        ]
        read_only_fields = ["id"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["quoted_price"] = float(instance.quoted_price)
        data["last_purchase_price"] = float(instance.last_purchase_price)
        data["effective_date"] = instance.effective_date.isoformat()
        return data
