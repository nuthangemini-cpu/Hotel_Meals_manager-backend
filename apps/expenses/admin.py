import uuid
from django.contrib import admin
from apps.audit.services import record_audit
from apps.expenses.models import Expense, ExpenseCategory
from apps.expenses.services import FOOD_COST_CATEGORIES, calculate_expense_total


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "is_food_cost")
    list_filter = ("is_food_cost",)
    search_fields = ("name",)


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("category", "description", "total_amount", "date", "meal_association", "supplier_name")
    list_filter = ("category", "meal_association", "date")
    search_fields = ("description", "supplier_name", "invoice_number", "notes")
    date_hierarchy = "date"
    ordering = ("-date", "-created_at")
    list_select_related = ("category_ref", "supplier", "created_by")
    list_per_page = 50
    readonly_fields = ("id", "total_amount", "created_by", "created_by_role", "created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        if not obj.id:
            obj.id = f"exp-{uuid.uuid4().hex[:10]}"
        if not change:
            obj.created_by = request.user
            obj.created_by_role = getattr(request.user, "role", "owner")
        obj.total_amount = calculate_expense_total(obj.quantity, obj.unit_rate)
        cat_obj, _ = ExpenseCategory.objects.get_or_create(
            name=obj.category,
            defaults={"is_food_cost": obj.category in FOOD_COST_CATEGORIES},
        )
        obj.category_ref = cat_obj
        if obj.supplier and not obj.supplier_name:
            obj.supplier_name = obj.supplier.name
        super().save_model(request, obj, form, change)
        record_audit(
            actor=request.user,
            actor_role=getattr(request.user, "role", "owner"),
            module="expenses",
            action="EXPENSE_UPDATED" if change else "EXPENSE_CREATED",
            entity_type="Expense",
            entity_id=obj.id,
            summary=f'{"Updated" if change else "Added"} expense "{obj.description}" (₹{obj.total_amount}) via Admin',
            request=request,
        )
