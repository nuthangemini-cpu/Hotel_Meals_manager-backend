from decimal import Decimal
from rest_framework import serializers
from apps.invoices.models import SupplierInvoice, SupplierInvoiceItem


class SupplierInvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierInvoiceItem
        fields = ["id", "invoice_id", "item_name", "quantity", "unit", "unit_price", "line_total"]
        read_only_fields = ["id", "invoice_id", "line_total"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["quantity"] = float(instance.quantity)
        data["unit_price"] = float(instance.unit_price)
        data["line_total"] = float(instance.line_total)
        return data


class SupplierInvoiceSerializer(serializers.ModelSerializer):
    items = SupplierInvoiceItemSerializer(many=True, read_only=True)
    attachment_url = serializers.SerializerMethodField()

    class Meta:
        model = SupplierInvoice
        fields = [
            "id",
            "invoice_number",
            "invoice_date",
            "supplier_id",
            "supplier_name",
            "items",
            "subtotal",
            "tax_amount",
            "total_amount",
            "capture_method",
            "attachment_url",
            "ocr_status",
            "notes",
            "created_by_role",
            "created_at",
        ]

    def get_attachment_url(self, instance):
        att = getattr(instance, "attachment", None)
        if not att or not att.file:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(att.file.url) if request else att.file.url

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["subtotal"] = float(instance.subtotal)
        data["tax_amount"] = float(instance.tax_amount)
        data["total_amount"] = float(instance.total_amount)
        data["invoice_date"] = instance.invoice_date.isoformat()
        return data


class InvoiceCreateItemInputSerializer(serializers.Serializer):
    item_name = serializers.CharField(max_length=120)
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    unit = serializers.CharField(max_length=24)
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)


class InvoiceCreateInputSerializer(serializers.Serializer):
    supplier_id = serializers.CharField(max_length=50)
    invoice_number = serializers.CharField(max_length=60)
    invoice_date = serializers.DateField()
    tax_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, default=0)
    capture_method = serializers.ChoiceField(choices=["manual", "upload", "camera"], default="manual")
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    items = InvoiceCreateItemInputSerializer(many=True)
