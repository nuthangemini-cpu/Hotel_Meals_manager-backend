from rest_framework import serializers
from common.validators import PIN_REGEX
from apps.staff.models import AttendanceRecord, Employee, SalaryRecord


class EmployeeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Employee
        fields = [
            "id",
            "employee_code",
            "name",
            "designation",
            "phone",
            "joining_date",
            "base_monthly_salary",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "employee_code", "created_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["joining_date"] = instance.joining_date.isoformat()
        request = self.context.get("request")
        role = getattr(getattr(request, "user", None), "role", None)
        if role != "owner":
            # Billing Staff must never access salary amounts
            data.pop("base_monthly_salary", None)
        else:
            data["base_monthly_salary"] = float(instance.base_monthly_salary)
        return data


class AttendanceRecordSerializer(serializers.ModelSerializer):
    employee_id = serializers.CharField()

    class Meta:
        model = AttendanceRecord
        fields = ["id", "employee_id", "date", "status", "marked_by_role", "updated_at"]
        read_only_fields = ["id", "marked_by_role", "updated_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["date"] = instance.date.isoformat()
        return data


class SalaryRecordSerializer(serializers.ModelSerializer):
    employee_id = serializers.CharField(read_only=True)

    class Meta:
        model = SalaryRecord
        fields = [
            "id",
            "employee_id",
            "month_key",
            "base_monthly_salary",
            "working_days_in_month",
            "present_days",
            "half_days",
            "absent_days",
            "deduction_amount",
            "bonus_amount",
            "earned_salary",
            "is_locked",
            "locked_by_role",
            "locked_at",
            "notes",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        for f in ("base_monthly_salary", "deduction_amount", "bonus_amount", "earned_salary"):
            data[f] = float(getattr(instance, f))
        return data


class SalarySaveLockInputSerializer(serializers.Serializer):
    employee_id = serializers.CharField(max_length=50)
    month_key = serializers.RegexField(regex=r"^\d{4}-\d{2}$")
    bonus_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, default=0)
    working_days_in_month = serializers.IntegerField(min_value=1, max_value=31, default=26)
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class SalaryUnlockInputSerializer(serializers.Serializer):
    pin = serializers.RegexField(regex=PIN_REGEX)
    employee_id = serializers.CharField(max_length=50, required=False)
    month_key = serializers.RegexField(regex=r"^\d{4}-\d{2}$", required=False)
