from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.suppliers.models import Supplier


class ExpenseCategory(models.Model):
    name = models.CharField(max_length=60, unique=True)
    is_food_cost = models.BooleanField(default=False)

    class Meta:
        db_table = "expense_categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Expense(models.Model):
    CATEGORY_CHOICES = (
        ("Ingredients & Produce", "Ingredients & Produce"),
        ("Dairy, Poultry & Meat", "Dairy, Poultry & Meat"),
        ("Dry Goods & Spices", "Dry Goods & Spices"),
        ("Gas & Utilities", "Gas & Utilities"),
        ("Packaging & Disposables", "Packaging & Disposables"),
        ("Maintenance & Housekeeping", "Maintenance & Housekeeping"),
        ("Other Operating", "Other Operating"),
    )
    MEAL_CHOICES = (
        ("Breakfast", "Breakfast"),
        ("Lunch", "Lunch"),
        ("Dinner", "Dinner"),
        ("General", "General"),
    )

    id = models.CharField(max_length=50, primary_key=True)
    date = models.DateField(db_index=True)
    description = models.CharField(max_length=160)
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=24)
    unit_rate = models.DecimalField(max_digits=12, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    category = models.CharField(max_length=60, choices=CATEGORY_CHOICES, db_index=True)
    category_ref = models.ForeignKey(
        ExpenseCategory, null=True, blank=True, on_delete=models.SET_NULL, related_name="expenses"
    )
    meal_association = models.CharField(max_length=20, choices=MEAL_CHOICES, default="General", db_index=True)
    supplier = models.ForeignKey(
        Supplier, null=True, blank=True, on_delete=models.SET_NULL, related_name="expenses"
    )
    supplier_name = models.CharField(max_length=120)
    invoice_number = models.CharField(max_length=60, blank=True, default="")
    notes = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="expenses"
    )
    created_by_role = models.CharField(max_length=16, default="staff")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "expenses"
        ordering = ["-date", "-created_at"]
