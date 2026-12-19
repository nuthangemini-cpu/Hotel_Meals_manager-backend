from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer
from apps.audit.services import record_audit
from apps.backups.models import BackupHistory
from apps.billing.models import ActiveOrder, ActiveOrderItem, Bill, BillItem, BillRefund
from apps.billing.serializers import ActiveOrderSerializer, BillSerializer
from apps.expenses.models import Expense
from apps.expenses.serializers import ExpenseSerializer
from apps.hotels.models import DiningLocation, MenuCategory, MenuItem
from apps.hotels.serializers import (
    DiningLocationSerializer,
    HotelSettingsCombinedSerializer,
    MenuCategorySerializer,
    MenuItemSerializer,
)
from apps.hotels.services import get_or_create_hotel, update_hotel_settings
from apps.invoices.models import SupplierInvoice, SupplierInvoiceItem
from apps.invoices.serializers import SupplierInvoiceSerializer
from apps.staff.models import AttendanceRecord, Employee, SalaryRecord
from apps.staff.serializers import (
    AttendanceRecordSerializer,
    EmployeeSerializer,
    SalaryRecordSerializer,
)
from apps.suppliers.models import Supplier, SupplierQuote
from apps.suppliers.serializers import SupplierQuoteSerializer, SupplierSerializer


def export_backup_bundle(actor, request=None) -> dict:
    hotel = get_or_create_hotel()
    categories = list(MenuCategory.objects.all())
    menu_items = list(MenuItem.objects.select_related("category").all())
    locations = list(DiningLocation.objects.all())
    active_orders = list(ActiveOrder.objects.prefetch_related("items").all())
    bills = list(Bill.objects.prefetch_related("items", "refunds").all())
    expenses = list(Expense.objects.all())
    invoices = list(SupplierInvoice.objects.prefetch_related("items").select_related("attachment").all())
    employees = list(Employee.objects.all())
    attendance = list(AttendanceRecord.objects.all())
    salaries = list(SalaryRecord.objects.all())
    suppliers = list(Supplier.objects.all())
    quotes = list(SupplierQuote.objects.all())
    audit_logs = list(AuditLog.objects.all()[:500])

    counts = {
        "bills": len(bills),
        "expenses": len(expenses),
        "invoices": len(invoices),
        "employees": len(employees),
        "suppliers": len(suppliers),
        "audit_logs": len(audit_logs),
    }

    bundle = {
        "app": "HotelMealsManager",
        "schema_version": 1,
        "exported_at": timezone.now().isoformat(),
        "exported_by_role": actor.role,
        "record_counts": counts,
        "data": {
            "schema_version": 1,
            "settings": HotelSettingsCombinedSerializer(hotel).data,
            "categories": MenuCategorySerializer(categories, many=True).data,
            "menu_items": MenuItemSerializer(menu_items, many=True).data,
            "locations": DiningLocationSerializer(locations, many=True).data,
            "active_orders": ActiveOrderSerializer(active_orders, many=True).data,
            "bills": BillSerializer(bills, many=True).data,
            "expenses": ExpenseSerializer(expenses, many=True).data,
            "invoices": SupplierInvoiceSerializer(invoices, many=True, context={"request": request}).data,
            "employees": EmployeeSerializer(employees, many=True, context={"request": request}).data,
            "attendance": AttendanceRecordSerializer(attendance, many=True).data,
            "salaries": SalaryRecordSerializer(salaries, many=True).data,
            "suppliers": SupplierSerializer(suppliers, many=True).data,
            "supplier_quotes": SupplierQuoteSerializer(quotes, many=True).data,
            "audit_logs": AuditLogSerializer(audit_logs, many=True).data,
        },
    }

    BackupHistory.objects.create(
        operation="export",
        performed_by=actor,
        performed_by_role=actor.role,
        record_counts=counts,
        notes="Exported full JSON business snapshot",
    )
    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="backup",
        action="BACKUP_EXPORTED",
        entity_type="AppDatabase",
        entity_id=bundle["exported_at"],
        summary=f"Exported JSON backup ({counts['bills']} bills, {counts['expenses']} expenses)",
        request=request,
    )
    return bundle


@transaction.atomic
def restore_backup_bundle(bundle: dict, actor, confirm: bool = False, request=None) -> dict:
    if not confirm:
        raise ValidationError({"confirm": "Explicit confirmation (confirm=true) is required to restore a backup."})

    if not isinstance(bundle, dict) or bundle.get("app") != "HotelMealsManager" or "data" not in bundle:
        raise ValidationError({"detail": "Invalid backup bundle schema."})

    data = bundle["data"]
    required_keys = {
        "settings",
        "categories",
        "menu_items",
        "locations",
        "bills",
        "expenses",
        "employees",
        "suppliers",
    }
    missing = required_keys - set(data.keys())
    if missing:
        raise ValidationError({"detail": f"Backup bundle missing required sections: {', '.join(sorted(missing))}"})

    # Clear transactional tables in safe FK order
    ActiveOrderItem.objects.all().delete()
    ActiveOrder.objects.all().delete()
    BillRefund.objects.all().delete()
    BillItem.objects.all().delete()
    Bill.objects.all().delete()
    SupplierInvoiceItem.objects.all().delete()
    SupplierInvoice.objects.all().delete()
    Expense.objects.all().delete()
    SalaryRecord.objects.all().delete()
    AttendanceRecord.objects.all().delete()
    Employee.objects.all().delete()
    SupplierQuote.objects.all().delete()
    Supplier.objects.all().delete()
    MenuItem.objects.all().delete()
    MenuCategory.objects.all().delete()
    DiningLocation.objects.all().delete()

    hotel = get_or_create_hotel()
    s_data = data.get("settings") or {}
    allowed_settings = {
        k: s_data[k]
        for k in (
            "hotel_name",
            "tagline",
            "address",
            "gstin",
            "phone",
            "email",
            "gst_rate_pct",
            "table_count",
            "room_count",
            "upi_id",
            "bill_prefix",
            "receipt_footer",
            "session_timeout_minutes",
        )
        if k in s_data
    }
    if allowed_settings:
        update_hotel_settings(hotel, allowed_settings, actor, request=request)

    for c in data.get("categories", []):
        MenuCategory.objects.create(id=c["id"], name=c["name"], sort_order=c.get("sort_order", 1))

    for m in data.get("menu_items", []):
        MenuItem.objects.create(
            id=m["id"],
            category_id=m["category_id"],
            name=m["name"],
            description=m.get("description", ""),
            price=Decimal(str(m["price"])),
            dietary_type=m.get("dietary_type", "veg"),
            meal_periods=m.get("meal_periods", ["General"]),
            is_available=m.get("is_available", True),
            image_url=m.get("image_url", ""),
        )

    for loc in data.get("locations", []):
        DiningLocation.objects.update_or_create(
            id=loc["id"],
            defaults={
                "hotel": hotel,
                "code": loc["code"],
                "label": loc["label"],
                "service_type": loc["service_type"],
                "capacity": loc.get("capacity", 2),
                "guest_name": loc.get("guest_name", ""),
            },
        )

    for sup in data.get("suppliers", []):
        Supplier.objects.create(
            id=sup["id"],
            name=sup["name"],
            contact_person=sup["contact_person"],
            phone=sup["phone"],
            email=sup.get("email", ""),
            category=sup["category"],
            address=sup.get("address", ""),
            is_active=sup.get("is_active", True),
        )

    for q in data.get("supplier_quotes", []):
        SupplierQuote.objects.create(
            id=q["id"],
            supplier_id=q["supplier_id"],
            item_name=q["item_name"],
            unit=q["unit"],
            quoted_price=Decimal(str(q["quoted_price"])),
            last_purchase_price=Decimal(str(q.get("last_purchase_price", 0))),
            effective_date=q["effective_date"],
            notes=q.get("notes", ""),
        )

    for e in data.get("expenses", []):
        Expense.objects.create(
            id=e["id"],
            date=e["date"],
            description=e["description"],
            quantity=Decimal(str(e["quantity"])),
            unit=e["unit"],
            unit_rate=Decimal(str(e["unit_rate"])),
            total_amount=Decimal(str(e["total_amount"])),
            category=e["category"],
            meal_association=e.get("meal_association", "General"),
            supplier_id=e.get("supplier_id") or None,
            supplier_name=e.get("supplier_name", ""),
            invoice_number=e.get("invoice_number", ""),
            notes=e.get("notes", ""),
            created_by_role=e.get("created_by_role", "owner"),
        )

    for inv in data.get("invoices", []):
        inv_obj = SupplierInvoice.objects.create(
            id=inv["id"],
            invoice_number=inv["invoice_number"],
            invoice_date=inv["invoice_date"],
            supplier_id=inv["supplier_id"],
            supplier_name=inv["supplier_name"],
            subtotal=Decimal(str(inv["subtotal"])),
            tax_amount=Decimal(str(inv.get("tax_amount", 0))),
            total_amount=Decimal(str(inv["total_amount"])),
            capture_method=inv.get("capture_method", "manual"),
            ocr_status=inv.get("ocr_status", "manual_verified"),
            notes=inv.get("notes", ""),
            created_by_role=inv.get("created_by_role", "owner"),
        )
        for item in inv.get("items", []):
            SupplierInvoiceItem.objects.create(
                id=item["id"],
                invoice=inv_obj,
                item_name=item["item_name"],
                quantity=Decimal(str(item["quantity"])),
                unit=item["unit"],
                unit_price=Decimal(str(item["unit_price"])),
                line_total=Decimal(str(item["line_total"])),
            )

    for emp in data.get("employees", []):
        Employee.objects.create(
            id=emp["id"],
            employee_code=emp["employee_code"],
            name=emp["name"],
            designation=emp["designation"],
            phone=emp["phone"],
            joining_date=emp["joining_date"],
            base_monthly_salary=Decimal(str(emp.get("base_monthly_salary", 15000))),
            is_active=emp.get("is_active", True),
        )

    for att in data.get("attendance", []):
        AttendanceRecord.objects.create(
            id=att["id"],
            employee_id=att["employee_id"],
            date=att["date"],
            status=att["status"],
            marked_by_role=att.get("marked_by_role", "owner"),
        )

    for sal in data.get("salaries", []):
        SalaryRecord.objects.create(
            id=sal["id"],
            employee_id=sal["employee_id"],
            month_key=sal["month_key"],
            base_monthly_salary=Decimal(str(sal["base_monthly_salary"])),
            working_days_in_month=sal.get("working_days_in_month", 26),
            present_days=sal.get("present_days", 0),
            half_days=sal.get("half_days", 0),
            absent_days=sal.get("absent_days", 0),
            deduction_amount=Decimal(str(sal.get("deduction_amount", 0))),
            bonus_amount=Decimal(str(sal.get("bonus_amount", 0))),
            earned_salary=Decimal(str(sal["earned_salary"])),
            is_locked=sal.get("is_locked", True),
            locked_by_role=sal.get("locked_by_role"),
            notes=sal.get("notes", ""),
        )

    for b in data.get("bills", []):
        bill_obj = Bill.objects.create(
            id=b["id"],
            bill_number=b["bill_number"],
            service_type=b["service_type"],
            location_code=b["location_code"],
            guest_name=b["guest_name"],
            guest_count=b.get("guest_count", 1),
            meal_period=b["meal_period"],
            subtotal=Decimal(str(b["subtotal"])),
            discount_type=b.get("discount_type", "percent"),
            discount_value=Decimal(str(b.get("discount_value", 0))),
            discount_amount=Decimal(str(b.get("discount_amount", 0))),
            taxable_amount=Decimal(str(b["taxable_amount"])),
            gst_rate_pct=Decimal(str(b["gst_rate_pct"])),
            cgst_amount=Decimal(str(b["cgst_amount"])),
            sgst_amount=Decimal(str(b["sgst_amount"])),
            gst_amount=Decimal(str(b["gst_amount"])),
            total_amount=Decimal(str(b["total_amount"])),
            refunded_amount=Decimal(str(b.get("refunded_amount", 0))),
            net_amount=Decimal(str(b["net_amount"])),
            payment_method=b["payment_method"],
            status=b["status"],
            cancellation_reason=b.get("cancellation_reason", ""),
            created_by_role=b.get("created_by_role", "owner"),
            created_at=b["created_at"],
        )
        for item in b.get("items", []):
            BillItem.objects.create(
                id=item["id"],
                bill=bill_obj,
                menu_item_id=item.get("menu_item_id", ""),
                item_name=item["item_name"],
                unit_price=Decimal(str(item["unit_price"])),
                quantity=item["quantity"],
                line_total=Decimal(str(item["line_total"])),
            )
        for ref in b.get("refunds", []):
            BillRefund.objects.create(
                id=ref["id"],
                bill=bill_obj,
                amount=Decimal(str(ref["amount"])),
                reason=ref["reason"],
                refund_method=ref["refund_method"],
                processed_by_role=ref.get("processed_by_role", "owner"),
            )

    counts = bundle.get("record_counts", {})
    BackupHistory.objects.create(
        operation="restore",
        performed_by=actor,
        performed_by_role=actor.role,
        record_counts=counts,
        notes=f"Restored backup exported at {bundle.get('exported_at', '')}",
    )
    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="backup",
        action="BACKUP_RESTORED",
        entity_type="AppDatabase",
        entity_id=str(bundle.get("exported_at", "")),
        summary=f"Restored backup snapshot ({counts.get('bills', 0)} bills, {counts.get('expenses', 0)} expenses)",
        request=request,
    )
    return {"restored": True, "record_counts": counts}
