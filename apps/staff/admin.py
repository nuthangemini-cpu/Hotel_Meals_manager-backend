import uuid
from django.contrib import admin
from apps.audit.services import record_audit
from apps.hotels.services import get_or_create_hotel
from apps.staff.models import AttendanceRecord, Employee, SalaryAdjustment, SalaryRecord
from apps.staff.services import calculate_monthly_salary


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("employee_code", "name", "phone", "designation", "is_active", "joining_date")
    list_filter = ("is_active", "designation", "joining_date")
    search_fields = ("employee_code", "name", "phone", "designation")
    ordering = ("employee_code",)
    list_per_page = 50
    readonly_fields = ("id", "employee_code", "created_at")

    def save_model(self, request, obj, form, change):
        if not obj.id:
            obj.id = f"emp-{uuid.uuid4().hex[:10]}"
        if not obj.employee_code:
            hotel = get_or_create_hotel()
            prefix = hotel.billing_settings.bill_prefix
            count = Employee.objects.count() + 1
            code = f"{prefix}-{count:02d}"
            while Employee.objects.filter(employee_code=code).exists():
                count += 1
                code = f"{prefix}-{count:02d}"
            obj.employee_code = code
        super().save_model(request, obj, form, change)
        record_audit(
            actor=request.user,
            actor_role=getattr(request.user, "role", "owner"),
            module="staff",
            action="EMPLOYEE_UPDATED" if change else "EMPLOYEE_ADDED",
            entity_type="Employee",
            entity_id=obj.employee_code,
            summary=f'{"Updated" if change else "Added"} employee {obj.name} ({obj.designation}) via Admin',
            request=request,
        )


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ("employee", "date", "status", "marked_by_role", "updated_at")
    list_filter = ("status", "date", "marked_by_role")
    search_fields = ("employee__name", "employee__employee_code")
    date_hierarchy = "date"
    ordering = ("-date", "employee__employee_code")
    list_select_related = ("employee", "marked_by")
    list_per_page = 50
    readonly_fields = ("id", "marked_by", "marked_by_role", "updated_at")

    def save_model(self, request, obj, form, change):
        if not obj.id and obj.employee_id and obj.date:
            obj.id = f"att-{obj.employee_id}-{obj.date.isoformat()}"
        obj.marked_by = request.user
        obj.marked_by_role = getattr(request.user, "role", "owner")
        super().save_model(request, obj, form, change)


@admin.register(SalaryRecord)
class SalaryRecordAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "month_key",
        "earned_salary",
        "deduction_amount",
        "bonus_amount",
        "is_locked",
        "locked_at",
    )
    list_filter = ("month_key", "is_locked", "locked_by_role")
    search_fields = ("employee__name", "employee__employee_code", "month_key")
    ordering = ("-month_key", "employee__employee_code")
    list_select_related = ("employee", "locked_by")
    list_per_page = 50

    def get_readonly_fields(self, request, obj=None):
        base = [
            "id",
            "employee",
            "month_key",
            "base_monthly_salary",
            "working_days_in_month",
            "present_days",
            "half_days",
            "absent_days",
            "deduction_amount",
            "earned_salary",
            "is_locked",
            "locked_by",
            "locked_by_role",
            "locked_at",
        ]
        if obj and obj.is_locked:
            return base + ["bonus_amount", "notes"]
        return base

    def save_model(self, request, obj, form, change):
        if obj.is_locked:
            return
        calc = calculate_monthly_salary(
            obj.base_monthly_salary,
            obj.present_days,
            obj.half_days,
            obj.absent_days,
            obj.working_days_in_month,
            obj.bonus_amount,
        )
        obj.deduction_amount = calc["deduction_amount"]
        obj.earned_salary = calc["earned_salary"]
        super().save_model(request, obj, form, change)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SalaryAdjustment)
class SalaryAdjustmentAdmin(admin.ModelAdmin):
    list_display = ("salary_record", "action", "actor_role", "previous_earned", "new_earned", "created_at")
    list_filter = ("action", "actor_role", "created_at")
    search_fields = ("salary_record__employee__name", "reason")
    ordering = ("-created_at",)
    list_select_related = ("salary_record", "salary_record__employee", "actor")
    list_per_page = 50
    readonly_fields = (
        "salary_record",
        "action",
        "actor",
        "actor_role",
        "previous_bonus",
        "new_bonus",
        "previous_earned",
        "new_earned",
        "reason",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
