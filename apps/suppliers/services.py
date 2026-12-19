import uuid
from decimal import Decimal
from django.db import transaction
from common.money import round2, to_decimal
from apps.audit.services import record_audit
from apps.suppliers.models import Supplier, SupplierPurchaseHistory, SupplierQuote


@transaction.atomic
def create_supplier(validated_data: dict, actor, request=None) -> Supplier:
    sup = Supplier.objects.create(
        id=f"sup-{uuid.uuid4().hex[:10]}",
        is_active=True,
        **validated_data,
    )
    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="suppliers",
        action="SUPPLIER_ADDED",
        entity_type="Supplier",
        entity_id=sup.id,
        summary=f'Added supplier "{sup.name}" ({sup.category})',
        request=request,
    )
    return sup


@transaction.atomic
def update_supplier(instance: Supplier, validated_data: dict, actor, request=None) -> Supplier:
    for k, v in validated_data.items():
        setattr(instance, k, v)
    instance.save()
    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="suppliers",
        action="SUPPLIER_UPDATED",
        entity_type="Supplier",
        entity_id=instance.id,
        summary=f'Updated supplier "{instance.name}"',
        request=request,
    )
    return instance


@transaction.atomic
def upsert_supplier_quote(validated_data: dict, actor, request=None) -> SupplierQuote:
    supplier = validated_data["supplier"]
    item_name = validated_data["item_name"].strip()

    existing = SupplierQuote.objects.filter(
        supplier=supplier, item_name__iexact=item_name
    ).first()

    if existing:
        existing.item_name = item_name
        existing.unit = validated_data["unit"].strip()
        existing.quoted_price = round2(validated_data["quoted_price"])
        existing.last_purchase_price = round2(validated_data.get("last_purchase_price", 0))
        existing.effective_date = validated_data["effective_date"]
        existing.notes = validated_data.get("notes", "")
        existing.save()
        quote = existing
        action = "QUOTE_UPDATED"
    else:
        quote = SupplierQuote.objects.create(
            id=f"sq-{uuid.uuid4().hex[:10]}",
            supplier=supplier,
            item_name=item_name,
            unit=validated_data["unit"].strip(),
            quoted_price=round2(validated_data["quoted_price"]),
            last_purchase_price=round2(validated_data.get("last_purchase_price", 0)),
            effective_date=validated_data["effective_date"],
            notes=validated_data.get("notes", ""),
        )
        action = "QUOTE_ADDED"

    if quote.last_purchase_price > Decimal("0.00"):
        SupplierPurchaseHistory.objects.create(
            supplier=supplier,
            item_name=quote.item_name,
            unit=quote.unit,
            purchase_price=quote.last_purchase_price,
            purchase_date=quote.effective_date,
        )

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="suppliers",
        action=action,
        entity_type="SupplierQuote",
        entity_id=quote.id,
        summary=f"{'Updated' if action == 'QUOTE_UPDATED' else 'Recorded'} quote from {supplier.name}: {quote.item_name} @ ₹{quote.quoted_price}/{quote.unit}",
        request=request,
    )
    return quote


def build_supplier_comparison_matrix() -> dict:
    quotes = list(SupplierQuote.objects.select_related("supplier").all())
    cheapest_by_item: dict[str, tuple[Decimal, str]] = {}

    for q in quotes:
        key = q.item_name.strip().lower()
        existing = cheapest_by_item.get(key)
        if not existing or q.quoted_price < existing[0]:
            cheapest_by_item[key] = (q.quoted_price, q.supplier.name)

    potential_monthly_savings = Decimal("0.00")
    rows = []

    for q in quotes:
        key = q.item_name.strip().lower()
        min_price, cheapest_supplier = cheapest_by_item.get(key, (q.quoted_price, q.supplier.name))
        diff = round2(max(Decimal("0.00"), q.quoted_price - min_price))
        extra_pct = round2((diff / min_price) * Decimal("100.00")) if min_price > 0 else Decimal("0.00")
        is_cheapest = diff == Decimal("0.00")
        if q.last_purchase_price > min_price:
            potential_monthly_savings += round2((q.last_purchase_price - min_price) * Decimal("10"))

        rows.append(
            {
                "quoteId": q.id,
                "itemName": q.item_name,
                "unit": q.unit,
                "supplierId": q.supplier_id,
                "supplierName": q.supplier.name,
                "quotedPrice": float(q.quoted_price),
                "cheapestPrice": float(min_price),
                "cheapestSupplierName": cheapest_supplier,
                "priceDifference": float(diff),
                "extraSpendPct": float(extra_pct),
                "lastPurchasePrice": float(q.last_purchase_price),
                "isCheapest": is_cheapest,
                "effectiveDate": q.effective_date.isoformat(),
            }
        )

    rows.sort(key=lambda r: (r["itemName"].lower(), r["quotedPrice"]))
    return {
        "rows": rows,
        "potentialMonthlySavings": float(round2(potential_monthly_savings)),
    }
