import uuid
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from common.money import round2, to_decimal
from apps.audit.services import record_audit
from apps.billing.models import (
    ActiveOrder,
    ActiveOrderItem,
    Bill,
    BillCancellation,
    BillItem,
    BillRefund,
)
from apps.hotels.models import BillingSettings, DiningLocation, MenuItem
from apps.hotels.services import get_or_create_hotel


def calculate_bill_totals(
    items: list[dict],
    discount_type: str,
    discount_value: Decimal,
    gst_rate_pct: Decimal,
) -> dict[str, Decimal]:
    subtotal = round2(
        sum((to_decimal(i["unit_price"]) * int(i["quantity"]) for i in items), Decimal("0.00"))
    )
    d_val = to_decimal(discount_value)
    if discount_type == "percent":
        clamped = max(Decimal("0.00"), min(Decimal("100.00"), d_val))
        raw_discount = (subtotal * clamped) / Decimal("100.00")
    else:
        raw_discount = max(Decimal("0.00"), d_val)

    discount_amount = round2(min(subtotal, raw_discount))
    taxable_amount = round2(max(Decimal("0.00"), subtotal - discount_amount))
    gst_rate = max(Decimal("0.00"), to_decimal(gst_rate_pct))
    gst_amount = round2((taxable_amount * gst_rate) / Decimal("100.00"))
    cgst_amount = round2(gst_amount / Decimal("2.00"))
    sgst_amount = round2(gst_amount - cgst_amount)
    total_amount = round2(taxable_amount + gst_amount)

    return {
        "subtotal": subtotal,
        "discount_amount": discount_amount,
        "taxable_amount": taxable_amount,
        "cgst_amount": cgst_amount,
        "sgst_amount": sgst_amount,
        "gst_amount": gst_amount,
        "total_amount": total_amount,
    }


@transaction.atomic
def upsert_active_order(payload: dict, actor, request=None) -> ActiveOrder | None:
    location_id = payload["location_id"]
    location = DiningLocation.objects.filter(id=location_id).first()
    if not location:
        raise ValidationError({"location_id": "Dining location not found."})

    items_data = payload.get("items", [])
    if len(items_data) == 0:
        ActiveOrder.objects.filter(location=location).delete()
        record_audit(
            actor=actor,
            actor_role=actor.role,
            module="billing",
            action="ORDER_CLEARED",
            entity_type="ActiveOrder",
            entity_id=location.code,
            summary=f"Cleared open order for {location.code}",
            request=request,
        )
        return None

    order, created = ActiveOrder.objects.update_or_create(
        location=location,
        defaults={
            "id": f"ord-{uuid.uuid4().hex[:10]}",
            "location_code": payload.get("location_code") or location.code,
            "service_type": payload.get("service_type") or location.service_type,
            "guest_name": payload.get("guest_name", ""),
            "guest_count": max(1, int(payload.get("guest_count", 1))),
            "meal_period": payload.get("meal_period", "Lunch"),
            "discount_type": payload.get("discount_type", "percent"),
            "discount_value": to_decimal(payload.get("discount_value", 0)),
        },
    )
    if not created:
        order.items.all().delete()

    menu_map = {
        m.id: m
        for m in MenuItem.objects.filter(
            id__in=[i["menu_item_id"] for i in items_data if i.get("menu_item_id")]
        )
    }

    for item in items_data:
        menu_obj = menu_map.get(item.get("menu_item_id"))
        ActiveOrderItem.objects.create(
            order=order,
            menu_item=menu_obj,
            name=menu_obj.name if menu_obj else item["name"],
            unit_price=menu_obj.price if menu_obj else round2(item["unit_price"]),
            quantity=int(item["quantity"]),
            notes=item.get("notes", ""),
        )

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="billing",
        action="ORDER_PARKED",
        entity_type="ActiveOrder",
        entity_id=order.location_code,
        summary=(
            f"Saved open {'room-service' if order.service_type == 'room_service' else 'table'} "
            f"order for {order.location_code} ({len(items_data)} items)"
        ),
        request=request,
    )
    return ActiveOrder.objects.prefetch_related("items").get(pk=order.pk)


@transaction.atomic
def create_and_settle_bill(payload: dict, actor, idempotency_key: str | None = None, request=None) -> tuple[Bill, bool]:
    if idempotency_key:
        existing = Bill.objects.prefetch_related("items", "refunds").filter(idempotency_key=idempotency_key).first()
        if existing:
            return existing, False

    items_data = payload.get("items") or []
    if not items_data:
        raise ValidationError({"items": "At least one item is required to settle a bill."})

    hotel = get_or_create_hotel()
    # Lock billing settings row to guarantee sequential bill numbering under concurrency
    bs = BillingSettings.objects.select_for_update().get(pk=hotel.billing_settings.pk)

    today_local = timezone.localdate()
    date_stamp = today_local.strftime("%Y%m%d")
    prefix_pattern = f"{bs.bill_prefix}-{date_stamp}-"
    existing_numbers = list(
        Bill.objects.filter(bill_number__startswith=prefix_pattern).values_list("bill_number", flat=True)
    )
    max_seq = 100
    for bn in existing_numbers:
        try:
            seq = int(bn.rsplit("-", 1)[-1])
            if seq > max_seq:
                max_seq = seq
        except ValueError:
            continue
    bill_number = f"{prefix_pattern}{max_seq + 1:03d}"

    menu_map = {
        m.id: m
        for m in MenuItem.objects.filter(
            id__in=[i["menu_item_id"] for i in items_data if i.get("menu_item_id")]
        )
    }

    normalized_items = []
    for item in items_data:
        menu_obj = menu_map.get(item.get("menu_item_id"))
        qty = int(item["quantity"])
        if qty <= 0:
            raise ValidationError({"items": "Item quantity must be greater than 0."})
        unit_price = menu_obj.price if menu_obj else round2(item["unit_price"])
        item_name = menu_obj.name if menu_obj else item["name"]
        normalized_items.append(
            {
                "menu_item_id": item.get("menu_item_id") or "",
                "item_name": item_name,
                "unit_price": unit_price,
                "quantity": qty,
                "line_total": round2(unit_price * qty),
            }
        )

    calc = calculate_bill_totals(
        normalized_items,
        payload.get("discount_type", "percent"),
        to_decimal(payload.get("discount_value", 0)),
        bs.gst_rate_pct,
    )

    bill_id = f"bill-{uuid.uuid4().hex[:12]}"
    service_type = payload["service_type"]
    guest_name = (payload.get("guest_name") or "").strip() or (
        "Room Guest" if service_type == "room_service" else "Walk-in Guest"
    )

    bill = Bill.objects.create(
        id=bill_id,
        bill_number=bill_number,
        idempotency_key=idempotency_key,
        service_type=service_type,
        location_code=payload["location_code"],
        guest_name=guest_name,
        guest_count=max(1, int(payload.get("guest_count", 1))),
        meal_period=payload.get("meal_period", "Lunch"),
        subtotal=calc["subtotal"],
        discount_type=payload.get("discount_type", "percent"),
        discount_value=to_decimal(payload.get("discount_value", 0)),
        discount_amount=calc["discount_amount"],
        taxable_amount=calc["taxable_amount"],
        gst_rate_pct=bs.gst_rate_pct,
        cgst_amount=calc["cgst_amount"],
        sgst_amount=calc["sgst_amount"],
        gst_amount=calc["gst_amount"],
        total_amount=calc["total_amount"],
        refunded_amount=Decimal("0.00"),
        net_amount=calc["total_amount"],
        payment_method=payload["payment_method"],
        status="completed",
        created_by=actor,
        created_by_role=actor.role,
    )

    for idx, item in enumerate(normalized_items, start=1):
        BillItem.objects.create(
            id=f"{bill_id}-item-{idx}",
            bill=bill,
            menu_item_id=item["menu_item_id"],
            item_name=item["item_name"],
            unit_price=item["unit_price"],
            quantity=item["quantity"],
            line_total=item["line_total"],
        )

    location_id = payload.get("location_id")
    if location_id:
        ActiveOrder.objects.filter(location_id=location_id).delete()

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="billing",
        action="BILL_CREATED",
        entity_type="Bill",
        entity_id=bill.bill_number,
        summary=(
            f"Settled {'Room Service' if bill.service_type == 'room_service' else 'Table'} "
            f"bill {bill.bill_number} ({bill.location_code}) for ₹{bill.total_amount} via {bill.payment_method}"
        ),
        request=request,
    )
    return Bill.objects.prefetch_related("items", "refunds").get(pk=bill.pk), True


@transaction.atomic
def cancel_bill(bill_id: str, reason: str, actor, request=None) -> Bill:
    bill = Bill.objects.select_for_update().filter(id=bill_id).first()
    if not bill:
        raise ValidationError({"detail": "Bill not found."})
    if bill.status == "cancelled":
        raise ValidationError({"detail": "Bill is already cancelled."})
    if bill.status == "refunded":
        raise ValidationError({"detail": "Fully refunded bill cannot be cancelled."})

    clean_reason = reason.strip()
    if len(clean_reason) < 4:
        raise ValidationError({"reason": "Provide a cancellation reason of at least 4 characters."})

    bill.status = "cancelled"
    bill.cancellation_reason = clean_reason
    bill.net_amount = Decimal("0.00")
    bill.save(update_fields=["status", "cancellation_reason", "net_amount", "updated_at"])

    BillCancellation.objects.update_or_create(
        bill=bill,
        defaults={
            "reason": clean_reason,
            "cancelled_by": actor,
            "cancelled_by_role": actor.role,
        },
    )

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="billing",
        action="BILL_CANCELLED",
        entity_type="Bill",
        entity_id=bill.bill_number,
        summary=f"Cancelled bill {bill.bill_number}",
        details=f"Reason: {clean_reason}",
        request=request,
    )
    return Bill.objects.prefetch_related("items", "refunds").get(pk=bill.pk)


@transaction.atomic
def refund_bill(bill_id: str, amount: Decimal, reason: str, refund_method: str, actor, request=None) -> Bill:
    bill = Bill.objects.select_for_update().filter(id=bill_id).first()
    if not bill:
        raise ValidationError({"detail": "Bill not found."})
    if bill.status == "cancelled":
        raise ValidationError({"detail": "Cannot refund a cancelled bill."})

    max_refundable = round2(max(Decimal("0.00"), bill.total_amount - bill.refunded_amount))
    if max_refundable <= 0:
        raise ValidationError({"amount": "Bill has already been fully refunded."})

    applied = round2(min(max_refundable, to_decimal(amount)))
    if applied <= 0:
        raise ValidationError({"amount": "Refund amount must be positive."})

    clean_reason = reason.strip()
    if len(clean_reason) < 4:
        raise ValidationError({"reason": "Provide a clear refund reason."})

    new_refunded = round2(bill.refunded_amount + applied)
    new_net = round2(max(Decimal("0.00"), bill.total_amount - new_refunded))
    new_status = "refunded" if new_net == Decimal("0.00") else "partially_refunded"

    bill.refunded_amount = new_refunded
    bill.net_amount = new_net
    bill.status = new_status
    bill.save(update_fields=["refunded_amount", "net_amount", "status", "updated_at"])

    BillRefund.objects.create(
        id=f"ref-{uuid.uuid4().hex[:10]}",
        bill=bill,
        amount=applied,
        reason=clean_reason,
        refund_method=refund_method,
        processed_by=actor,
        processed_by_role=actor.role,
    )

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="billing",
        action="BILL_REFUNDED",
        entity_type="Bill",
        entity_id=bill.bill_number,
        summary=f"Processed ₹{applied} refund on bill {bill.bill_number} via {refund_method}",
        details=f"Reason: {clean_reason}",
        request=request,
    )
    return Bill.objects.prefetch_related("items", "refunds").get(pk=bill.pk)
