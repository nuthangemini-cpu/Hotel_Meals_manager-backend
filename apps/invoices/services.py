import uuid
from decimal import Decimal
from django.db import transaction
from rest_framework.exceptions import ValidationError
from common.money import round2, to_decimal
from common.validators import validate_invoice_upload
from apps.audit.services import record_audit
from apps.invoices.models import InvoiceAttachment, SupplierInvoice, SupplierInvoiceItem
from apps.suppliers.models import Supplier


@transaction.atomic
def create_invoice(payload: dict, actor, uploaded_file=None, request=None) -> SupplierInvoice:
    supplier = Supplier.objects.filter(id=payload["supplier_id"]).first()
    if not supplier:
        raise ValidationError({"supplier_id": "Supplier not found."})

    items_data = payload.get("items") or []
    if not items_data:
        raise ValidationError({"items": "Add at least one invoice line item."})

    if uploaded_file is not None:
        validate_invoice_upload(uploaded_file)

    invoice_id = f"inv-{uuid.uuid4().hex[:10]}"
    normalized_items = []
    subtotal = Decimal("0.00")

    for idx, item in enumerate(items_data, start=1):
        qty = to_decimal(item["quantity"])
        price = to_decimal(item["unit_price"])
        if qty <= 0 or price < 0:
            raise ValidationError({"items": "Item quantity must be > 0 and unit price >= 0."})
        line_total = round2(qty * price)
        subtotal += line_total
        normalized_items.append(
            {
                "id": f"{invoice_id}-line-{idx}",
                "item_name": item["item_name"].strip(),
                "quantity": qty,
                "unit": item["unit"].strip(),
                "unit_price": price,
                "line_total": line_total,
            }
        )

    subtotal = round2(subtotal)
    tax_amount = round2(max(Decimal("0.00"), to_decimal(payload.get("tax_amount", 0))))
    total_amount = round2(subtotal + tax_amount)
    capture_method = payload.get("capture_method", "manual")
    ocr_status = "manual_verified" if capture_method == "manual" else "pending_backend_ocr"

    inv = SupplierInvoice.objects.create(
        id=invoice_id,
        invoice_number=payload["invoice_number"].strip(),
        invoice_date=payload["invoice_date"],
        supplier=supplier,
        supplier_name=supplier.name,
        subtotal=subtotal,
        tax_amount=tax_amount,
        total_amount=total_amount,
        capture_method=capture_method,
        ocr_status=ocr_status,
        notes=payload.get("notes", ""),
        created_by=actor,
        created_by_role=actor.role,
    )

    for item in normalized_items:
        SupplierInvoiceItem.objects.create(invoice=inv, **item)

    if uploaded_file is not None:
        InvoiceAttachment.objects.create(
            invoice=inv,
            file=uploaded_file,
            original_filename=uploaded_file.name or "invoice",
            content_type=getattr(uploaded_file, "content_type", ""),
            file_size=uploaded_file.size,
        )

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="invoices",
        action="INVOICE_CREATED",
        entity_type="Invoice",
        entity_id=inv.invoice_number,
        summary=f"Recorded {inv.capture_method} invoice {inv.invoice_number} from {inv.supplier_name} (₹{inv.total_amount})",
        request=request,
    )
    return SupplierInvoice.objects.prefetch_related("items").select_related("attachment").get(pk=inv.pk)
