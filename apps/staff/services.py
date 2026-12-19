import uuid
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from common.money import round2, to_decimal
from apps.audit.services import record_audit
from apps.hotels.services import get_or_create_hotel
from apps.staff.models import AttendanceRecord, Employee, SalaryAdjustment, SalaryRecord


def calculate_monthly_salary(
    base_monthly_salary: Decimal,
    present_days: int,
    half_days: int,
    absent_days: int,
    working_days_in_month: int = 26,
    bonus_amount: Decimal = Decimal("0.00"),
) -> dict[str, Decimal]:
    safe_base = max(Decimal("0.00"), to_decimal(base_monthly_salary))
    safe_working_days = max(1, int(working_days_in_month))
    per_day_rate = round2(safe_base / Decimal(safe_working_days))
    effective_absent_eq = max(Decimal("0.00"), Decimal(absent_days) + Decimal(half_days) * Decimal("0.5"))
    deduction_amount = round2(min(safe_base, effective_absent_eq * per_day_rate))
    effective_paid_days = max(Decimal("0.00"), Decimal(present_days) + Decimal(half_days) * Decimal("0.5"))
    safe_bonus = max(Decimal("0.00"), to_decimal(bonus_amount))
    earned_salary = round2(max(Decimal("0.00"), safe_base - deduction_amount + safe_bonus))

    return {
        "per_day_rate": per_day_rate,
        "effective_paid_days": effective_paid_days,
        "deduction_amount": deduction_amount,
        "earned_salary": earned_salary,
    }


def summarize_employee_attendance_for_month(employee_id: str, month_key: str) -> dict[str, int]:
    year, month = map(int, month_key.split("-"))
    records = AttendanceRecord.objects.filter(
        employee_id=employee_id, date__year=year, date__month=month
    )
    present_days = 0
    half_days = 0
    absent_days = 0
    for r in records:
        if r.status == "present":
            present_days += 1
        elif r.status == "half_day":
            half_days += 1
        else:
            absent_days += 1
    return {
        "present_days": present_days,
        "half_days": half_days,
        "absent_days": absent_days,
        "recorded_days": present_days + half_days + absent_days,
    }


@transaction.atomic
def create_employee(validated_data: dict, actor, request=None) -> Employee:
    hotel = get_or_create_hotel()
    prefix = hotel.billing_settings.bill_prefix
    count = Employee.objects.count() + 1
    code = f"{prefix}-{count:02d}"
    while Employee.objects.filter(employee_code=code).exists():
        count += 1
        code = f"{prefix}-{count:02d}"

    emp = Employee.objects.create(
        id=f"emp-{uuid.uuid4().hex[:10]}",
        employee_code=code,
        **validated_data,
    )
    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="staff",
        action="EMPLOYEE_ADDED",
        entity_type="Employee",
        entity_id=emp.employee_code,
        summary=f"Added employee {emp.name} ({emp.designation})",
        request=request,
    )
    return emp


@transaction.atomic
def update_employee(instance: Employee, validated_data: dict, actor, request=None) -> Employee:
    for k, v in validated_data.items():
        setattr(instance, k, v)
    instance.save()
    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="staff",
        action="EMPLOYEE_UPDATED",
        entity_type="Employee",
        entity_id=instance.id,
        summary=f"Updated profile for {instance.name}",
        request=request,
    )
    return instance


@transaction.atomic
def mark_attendance(employee_id: str, date_val, status_val: str, actor, request=None) -> AttendanceRecord:
    emp = Employee.objects.filter(id=employee_id).first()
    if not emp:
        raise ValidationError({"employee_id": "Employee not found."})

    date_str = date_val.isoformat() if hasattr(date_val, "isoformat") else str(date_val)
    att_id = f"att-{emp.id}-{date_str}"

    record, _ = AttendanceRecord.objects.update_or_create(
        employee=emp,
        date=date_val,
        defaults={
            "id": att_id,
            "status": status_val,
            "marked_by": actor,
            "marked_by_role": actor.role,
        },
    )
    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="staff",
        action="ATTENDANCE_MARKED",
        entity_type="AttendanceRecord",
        entity_id=f"{emp.id}:{date_str}",
        summary=f"Marked {emp.name} as {status_val.replace('_', ' ')} on {date_str}",
        request=request,
    )
    return record


@transaction.atomic
def save_and_lock_salary(
    *,
    employee_id: str,
    month_key: str,
    bonus_amount: Decimal,
    working_days_in_month: int,
    notes: str,
    actor,
    request=None,
) -> SalaryRecord:
    if actor.role != "owner":
        raise PermissionDenied("Only Business Owner can save or lock employee salaries.")

    emp = Employee.objects.filter(id=employee_id).first()
    if not emp:
        raise ValidationError({"employee_id": "Employee not found."})

    existing = SalaryRecord.objects.select_for_update().filter(
        employee=emp, month_key=month_key
    ).first()
    if existing and existing.is_locked:
        raise ValidationError(
            {"detail": "Salary record is locked. Unlock with Business Owner PIN before modifying."}
        )

    att = summarize_employee_attendance_for_month(emp.id, month_key)
    calc = calculate_monthly_salary(
        emp.base_monthly_salary,
        att["present_days"],
        att["half_days"],
        att["absent_days"],
        working_days_in_month,
        bonus_amount,
    )

    prev_bonus = existing.bonus_amount if existing else None
    prev_earned = existing.earned_salary if existing else None
    now = timezone.now()

    record, _ = SalaryRecord.objects.update_or_create(
        employee=emp,
        month_key=month_key,
        defaults={
            "id": f"sal-{emp.id}-{month_key}",
            "base_monthly_salary": emp.base_monthly_salary,
            "working_days_in_month": working_days_in_month,
            "present_days": att["present_days"],
            "half_days": att["half_days"],
            "absent_days": att["absent_days"],
            "deduction_amount": calc["deduction_amount"],
            "bonus_amount": round2(bonus_amount),
            "earned_salary": calc["earned_salary"],
            "is_locked": True,
            "locked_by": actor,
            "locked_by_role": actor.role,
            "locked_at": now,
            "notes": notes or "",
        },
    )

    SalaryAdjustment.objects.create(
        salary_record=record,
        action="LOCKED" if not existing else "MODIFIED",
        actor=actor,
        actor_role=actor.role,
        previous_bonus=prev_bonus,
        new_bonus=record.bonus_amount,
        previous_earned=prev_earned,
        new_earned=record.earned_salary,
        reason=notes or "Calculated and locked monthly salary",
    )

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="salaries",
        action="SALARY_SAVED_LOCKED",
        entity_type="SalaryRecord",
        entity_id=record.id,
        summary=f"Saved & locked {month_key} salary for {emp.name} (Net: ₹{record.earned_salary})",
        request=request,
    )
    return record


@transaction.atomic
def unlock_salary(record_id_or_params: dict, owner_pin: str, actor, request=None) -> SalaryRecord:
    if actor.role != "owner":
        raise PermissionDenied("Only Business Owner can unlock salary records.")
    if actor.is_locked_out():
        raise AuthenticationFailed("Account temporarily locked due to failed PIN attempts.")
    if not actor.check_pin(owner_pin):
        actor.record_failed_attempt()
        raise AuthenticationFailed("Incorrect Business Owner PIN.")
    actor.reset_failed_attempts()

    if "pk" in record_id_or_params and record_id_or_params["pk"]:
        record = SalaryRecord.objects.select_for_update().select_related("employee").filter(
            id=record_id_or_params["pk"]
        ).first()
    else:
        record = SalaryRecord.objects.select_for_update().select_related("employee").filter(
            employee_id=record_id_or_params.get("employee_id"),
            month_key=record_id_or_params.get("month_key"),
        ).first()

    if not record:
        raise ValidationError({"detail": "Salary record not found."})

    record.is_locked = False
    record.save(update_fields=["is_locked"])

    SalaryAdjustment.objects.create(
        salary_record=record,
        action="UNLOCKED",
        actor=actor,
        actor_role=actor.role,
        previous_bonus=record.bonus_amount,
        new_bonus=record.bonus_amount,
        previous_earned=record.earned_salary,
        new_earned=record.earned_salary,
        reason="Unlocked by Business Owner using PIN",
    )

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="salaries",
        action="SALARY_UNLOCKED",
        entity_type="SalaryRecord",
        entity_id=record.id,
        summary=f"Unlocked {record.month_key} salary record for {record.employee.name} using Owner PIN",
        request=request,
    )
    return record


@transaction.atomic
def lock_salary(pk: str, actor, request=None) -> SalaryRecord:
    if actor.role != "owner":
        raise PermissionDenied("Only Business Owner can lock salary records.")
    record = SalaryRecord.objects.select_for_update().select_related("employee").filter(id=pk).first()
    if not record:
        raise ValidationError({"detail": "Salary record not found."})

    record.is_locked = True
    record.locked_by = actor
    record.locked_by_role = actor.role
    record.locked_at = timezone.now()
    record.save(update_fields=["is_locked", "locked_by", "locked_by_role", "locked_at"])

    SalaryAdjustment.objects.create(
        salary_record=record,
        action="LOCKED",
        actor=actor,
        actor_role=actor.role,
        previous_earned=record.earned_salary,
        new_earned=record.earned_salary,
        reason="Re-locked by Business Owner",
    )

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="salaries",
        action="SALARY_LOCKED",
        entity_type="SalaryRecord",
        entity_id=record.id,
        summary=f"Locked {record.month_key} salary record for {record.employee.name}",
        request=request,
    )
    return record
