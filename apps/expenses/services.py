import uuid
from decimal import Decimal
from django.db import transaction
from common.money import round2, to_decimal
from apps.audit.services import record_audit
from apps.expenses.models import Expense, ExpenseCategory
from apps.suppliers.models import Supplier

FOOD_COST_CATEGORIES = {
    "Ingredients & Produce",
    "Dairy, Poultry & Meat",
    "Dry Goods & Spices",
}


def calculate_expense_total(quantity, unit_rate) -> Decimal:
    q = max(Decimal("0.00"), to_decimal(quantity))
    r = max(Decimal("0.00"), to_decimal(unit_rate))
    return round2(q * r)


@transaction.atomic
def create_expense(validated_data: dict, actor, request=None) -> Expense:
    total = calculate_expense_total(validated_data["quantity"], validated_data["unit_rate"])
    cat_name = validated_data["category"]
    cat_obj, _ = ExpenseCategory.objects.get_or_create(
        name=cat_name, defaults={"is_food_cost": cat_name in FOOD_COST_CATEGORIES}
    )
    supplier_obj = None
    supplier_id = validated_data.pop("supplier_id", None)
    if supplier_id:
        supplier_obj = Supplier.objects.filter(id=supplier_id).first()

    exp = Expense.objects.create(
        id=f"exp-{uuid.uuid4().hex[:10]}",
        total_amount=total,
        category_ref=cat_obj,
        supplier=supplier_obj,
        created_by=actor,
        created_by_role=actor.role,
        **validated_data,
    )
    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="expenses",
        action="EXPENSE_CREATED",
        entity_type="Expense",
        entity_id=exp.id,
        summary=f'Added expense "{exp.description}" (₹{exp.total_amount}) under {exp.category}',
        request=request,
    )
    return exp


@transaction.atomic
def update_expense(instance: Expense, validated_data: dict, actor, request=None) -> Expense:
    if "supplier_id" in validated_data:
        sid = validated_data.pop("supplier_id")
        instance.supplier = Supplier.objects.filter(id=sid).first() if sid else None

    for k, v in validated_data.items():
        setattr(instance, k, v)

    instance.total_amount = calculate_expense_total(instance.quantity, instance.unit_rate)
    cat_obj, _ = ExpenseCategory.objects.get_or_create(
        name=instance.category,
        defaults={"is_food_cost": instance.category in FOOD_COST_CATEGORIES},
    )
    instance.category_ref = cat_obj
    instance.save()

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="expenses",
        action="EXPENSE_UPDATED",
        entity_type="Expense",
        entity_id=instance.id,
        summary=f'Updated expense "{instance.description}" to ₹{instance.total_amount}',
        request=request,
    )
    return instance


@transaction.atomic
def delete_expense(instance: Expense, actor, request=None) -> None:
    exp_id = instance.id
    desc = instance.description
    total = instance.total_amount
    instance.delete()
    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="expenses",
        action="EXPENSE_DELETED",
        entity_type="Expense",
        entity_id=exp_id,
        summary=f'Deleted expense "{desc}" (₹{total})',
        request=request,
    )
