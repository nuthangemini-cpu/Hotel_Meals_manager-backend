from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone


class Employee(models.Model):
    id = models.CharField(max_length=50, primary_key=True)
    employee_code = models.CharField(max_length=24, unique=True)
    name = models.CharField(max_length=100)
    designation = models.CharField(max_length=80)
    phone = models.CharField(max_length=24)
    joining_date = models.DateField()
    base_monthly_salary = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "employees"
        ordering = ["employee_code"]

    def __str__(self):
        return f"{self.employee_code} - {self.name}"


class AttendanceRecord(models.Model):
    STATUS_CHOICES = (
        ("present", "Present"),
        ("half_day", "Half Day"),
        ("absent", "Absent"),
    )

    id = models.CharField(max_length=70, primary_key=True)
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="attendance_records")
    date = models.DateField(db_index=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES)
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    marked_by_role = models.CharField(max_length=16, default="staff")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "attendance_records"
        unique_together = [("employee", "date")]
        ordering = ["-date", "employee__employee_code"]


class SalaryRecord(models.Model):
    id = models.CharField(max_length=70, primary_key=True)
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="salary_records")
    month_key = models.CharField(max_length=7, db_index=True)  # YYYY-MM
    base_monthly_salary = models.DecimalField(max_digits=12, decimal_places=2)
    working_days_in_month = models.PositiveIntegerField(default=26)
    present_days = models.PositiveIntegerField(default=0)
    half_days = models.PositiveIntegerField(default=0)
    absent_days = models.PositiveIntegerField(default=0)
    deduction_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    bonus_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    earned_salary = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    is_locked = models.BooleanField(default=True)
    locked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="locked_salaries"
    )
    locked_by_role = models.CharField(max_length=16, null=True, blank=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "salary_records"
        unique_together = [("employee", "month_key")]
        ordering = ["-month_key", "employee__employee_code"]


class SalaryAdjustment(models.Model):
    ACTION_CHOICES = (
        ("LOCKED", "Locked"),
        ("UNLOCKED", "Unlocked"),
        ("MODIFIED", "Modified"),
    )

    salary_record = models.ForeignKey(
        SalaryRecord, on_delete=models.CASCADE, related_name="adjustments"
    )
    action = models.CharField(max_length=16, choices=ACTION_CHOICES)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    actor_role = models.CharField(max_length=16)
    previous_bonus = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    new_bonus = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    previous_earned = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    new_earned = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "salary_adjustments"
        ordering = ["-created_at"]
