from datetime import date, datetime, time, timedelta
from decimal import Decimal
from django.utils import timezone
from common.money import round2, to_decimal
from apps.billing.models import Bill
from apps.expenses.models import Expense
from apps.expenses.services import FOOD_COST_CATEGORIES
from apps.staff.models import Employee, SalaryRecord
from apps.staff.services import calculate_monthly_salary, summarize_employee_attendance_for_month


def resolve_date_range(preset: str | None = None, start_str: str | None = None, end_str: str | None = None) -> tuple[date, date]:
    today = timezone.localdate()
    if start_str and end_str:
        return date.fromisoformat(start_str), date.fromisoformat(end_str)
    if preset == "yesterday":
        y = today - timedelta(days=1)
        return y, y
    if preset == "last_7_days":
        return today - timedelta(days=6), today
    if preset == "last_30_days":
        return today - timedelta(days=29), today
    if preset == "this_month":
        return today.replace(day=1), today
    return today, today


def _compute_net_bill_revenue(bill: Bill) -> Decimal:
    if bill.status == "cancelled":
        return Decimal("0.00")
    return round2(max(Decimal("0.00"), bill.total_amount - bill.refunded_amount))


def _compute_bill_net_factor(bill: Bill) -> Decimal:
    if bill.status == "cancelled" or bill.total_amount <= 0:
        return Decimal("0.00")
    factor = _compute_net_bill_revenue(bill) / bill.total_amount
    return max(Decimal("0.00"), min(Decimal("1.00"), factor))


def compute_pro_rated_salary_for_range(start_date: date, end_date: date) -> Decimal:
    days = max(1, (end_date - start_date).days + 1)
    month_key = end_date.strftime("%Y-%m")
    active_employees = Employee.objects.filter(is_active=True)
    saved_map = {
        s.employee_id: s
        for s in SalaryRecord.objects.filter(month_key=month_key)
    }

    monthly_payroll = Decimal("0.00")
    for emp in active_employees:
        saved = saved_map.get(emp.id)
        if saved:
            monthly_payroll += saved.earned_salary
        else:
            att = summarize_employee_attendance_for_month(emp.id, month_key)
            calc = calculate_monthly_salary(
                emp.base_monthly_salary,
                att["present_days"],
                att["half_days"],
                att["absent_days"],
                26,
                Decimal("0.00"),
            )
            monthly_payroll += calc["earned_salary"]

    return round2((monthly_payroll / Decimal("30.00")) * Decimal(days))


def date_range_to_datetimes(start_date: date, end_date: date) -> tuple[datetime, datetime]:
    tz = timezone.get_current_timezone()
    start_dt = timezone.make_aware(datetime.combine(start_date, time.min), tz)
    end_dt = timezone.make_aware(datetime.combine(end_date, time.max), tz)
    return start_dt, end_dt


def compute_period_financials(
    start_date: date,
    end_date: date,
    *,
    include_salary_in_profit: bool = False,
    include_owner_metrics: bool = True,
) -> dict:
    start_dt, end_dt = date_range_to_datetimes(start_date, end_date)
    bills = list(
        Bill.objects.prefetch_related("items").filter(
            created_at__gte=start_dt,
            created_at__lte=end_dt,
        )
    )
    expenses = list(Expense.objects.filter(date__gte=start_date, date__lte=end_date))

    gross_sales = Decimal("0.00")
    net_sales = Decimal("0.00")
    gst_collected = Decimal("0.00")
    completed_bills = 0
    cancelled_bills = 0
    refunded_bills = 0
    total_guests = 0
    table_revenue = Decimal("0.00")
    room_service_revenue = Decimal("0.00")

    meal_map = {
        m: {"revenue": Decimal("0.00"), "expenses": Decimal("0.00"), "bills": 0, "guests": 0}
        for m in ("Breakfast", "Lunch", "Dinner", "General")
    }
    item_totals: dict[str, dict] = {}

    for bill in bills:
        gross_sales += bill.total_amount
        net = _compute_net_bill_revenue(bill)
        factor = _compute_bill_net_factor(bill)
        net_sales += net
        gst_collected += round2(bill.gst_amount * factor)

        if bill.status == "cancelled":
            cancelled_bills += 1
        else:
            if bill.status in ("refunded", "partially_refunded"):
                refunded_bills += 1
            if bill.status in ("completed", "partially_refunded"):
                completed_bills += 1
                total_guests += bill.guest_count

        if bill.service_type == "table":
            table_revenue += net
        else:
            room_service_revenue += net

        bucket = meal_map.get(bill.meal_period, meal_map["General"])
        bucket["revenue"] += net
        if bill.status != "cancelled":
            bucket["bills"] += 1
            bucket["guests"] += bill.guest_count

        if factor > 0:
            for item in bill.items.all():
                key = item.menu_item_id or item.item_name
                cur = item_totals.get(key) or {
                    "menuItemId": item.menu_item_id,
                    "name": item.item_name,
                    "quantity": 0,
                    "revenue": Decimal("0.00"),
                }
                cur["quantity"] += item.quantity
                cur["revenue"] += round2(item.line_total * factor)
                item_totals[key] = cur

    food_expenses = Decimal("0.00")
    operating_expenses = Decimal("0.00")
    exp_cat_map: dict[str, Decimal] = {}

    for exp in expenses:
        if exp.category in FOOD_COST_CATEGORIES:
            food_expenses += exp.total_amount
        else:
            operating_expenses += exp.total_amount
        exp_cat_map[exp.category] = round2(exp_cat_map.get(exp.category, Decimal("0.00")) + exp.total_amount)
        bucket = meal_map.get(exp.meal_association, meal_map["General"])
        bucket["expenses"] += exp.total_amount

    total_direct_expenses = round2(food_expenses + operating_expenses)
    pro_rated_salary = (
        compute_pro_rated_salary_for_range(start_date, end_date)
        if include_owner_metrics
        else Decimal("0.00")
    )
    operating_profit = round2(net_sales - total_direct_expenses)
    net_profit_after_payroll = round2(net_sales - total_direct_expenses - pro_rated_salary)
    effective_profit = net_profit_after_payroll if include_salary_in_profit else operating_profit

    profit_margin_pct = (
        round2((effective_profit / net_sales) * Decimal("100.00")) if net_sales > 0 else Decimal("0.00")
    )
    food_cost_pct = (
        round2((food_expenses / net_sales) * Decimal("100.00")) if net_sales > 0 else Decimal("0.00")
    )
    avg_rev_per_guest = (
        round2(net_sales / Decimal(total_guests)) if total_guests > 0 else Decimal("0.00")
    )

    daily_map: dict[str, dict] = {}
    cursor = start_date
    guard = 0
    while cursor <= end_date and guard < 366:
        daily_map[cursor.isoformat()] = {
            "date_obj": cursor,
            "sales": Decimal("0.00"),
            "expenses": Decimal("0.00"),
            "guests": 0,
        }
        cursor += timedelta(days=1)
        guard += 1

    for bill in bills:
        day_key = timezone.localtime(bill.created_at).date().isoformat()
        slot = daily_map.get(day_key)
        if slot:
            slot["sales"] = round2(slot["sales"] + _compute_net_bill_revenue(bill))
            if bill.status != "cancelled":
                slot["guests"] += bill.guest_count

    for exp in expenses:
        slot = daily_map.get(exp.date.isoformat())
        if slot:
            slot["expenses"] = round2(slot["expenses"] + exp.total_amount)

    daily_series = [
        {
            "date": d_str,
            "label": val["date_obj"].strftime("%d %b"),
            "sales": float(val["sales"]),
            "expenses": float(val["expenses"]),
            "profit": float(round2(val["sales"] - val["expenses"])) if include_owner_metrics else 0.0,
            "guests": val["guests"],
        }
        for d_str, val in daily_map.items()
    ]

    meal_breakdown = []
    for meal in ("Breakfast", "Lunch", "Dinner", "General"):
        m = meal_map[meal]
        meal_breakdown.append(
            {
                "meal": meal,
                "revenue": float(round2(m["revenue"])),
                "expenses": float(round2(m["expenses"])),
                "bills": m["bills"],
                "guests": m["guests"],
                "sharePct": float(round2((m["revenue"] / net_sales) * Decimal("100.00"))) if net_sales > 0 else 0.0,
            }
        )

    expense_category_breakdown = sorted(
        [
            {
                "category": cat,
                "amount": float(round2(amt)),
                "sharePct": float(round2((amt / total_direct_expenses) * Decimal("100.00")))
                if total_direct_expenses > 0
                else 0.0,
            }
            for cat, amt in exp_cat_map.items()
        ],
        key=lambda x: x["amount"],
        reverse=True,
    )

    top_selling_items = sorted(
        [
            {
                "menuItemId": v["menuItemId"],
                "name": v["name"],
                "quantity": v["quantity"],
                "revenue": float(round2(v["revenue"])),
            }
            for v in item_totals.values()
        ],
        key=lambda x: x["revenue"],
        reverse=True,
    )[:8]

    return {
        "startDate": start_date.isoformat(),
        "endDate": end_date.isoformat(),
        "grossSales": float(round2(gross_sales)),
        "refundsAndVoids": float(round2(max(Decimal("0.00"), gross_sales - net_sales))),
        "netSales": float(round2(net_sales)),
        "gstCollected": float(round2(gst_collected)),
        "foodExpenses": float(round2(food_expenses)),
        "operatingExpenses": float(round2(operating_expenses)),
        "totalDirectExpenses": float(total_direct_expenses),
        "proRatedSalaryExpense": float(pro_rated_salary) if include_owner_metrics else None,
        "operatingProfit": float(operating_profit) if include_owner_metrics else None,
        "netProfitAfterPayroll": float(net_profit_after_payroll) if include_owner_metrics else None,
        "profitMarginPct": float(profit_margin_pct) if include_owner_metrics else None,
        "foodCostPct": float(food_cost_pct),
        "totalBills": len(bills),
        "completedBills": completed_bills,
        "cancelledBills": cancelled_bills,
        "refundedBills": refunded_bills,
        "totalGuests": total_guests,
        "avgRevenuePerGuest": float(avg_rev_per_guest),
        "tableRevenue": float(round2(table_revenue)),
        "roomServiceRevenue": float(round2(room_service_revenue)),
        "mealBreakdown": meal_breakdown,
        "expenseCategoryBreakdown": expense_category_breakdown,
        "dailySeries": daily_series,
        "topSellingItems": top_selling_items,
    }


def build_seven_day_forecast(today_date: date | None = None) -> dict:
    today = today_date or timezone.localdate()
    history_start = today - timedelta(days=13)
    analytics = compute_period_financials(history_start, today, include_salary_in_profit=False, include_owner_metrics=True)
    active_days = [d for d in analytics["dailySeries"] if d["sales"] > 0]

    has_sufficient_history = len(active_days) >= 3
    if len(active_days) == 0:
        days = []
        for i in range(1, 8):
            target = today + timedelta(days=i)
            days.append(
                {
                    "date": target.isoformat(),
                    "label": target.strftime("%d %b"),
                    "estimated_guests": 0,
                    "expected_sales": 0.0,
                    "estimated_ingredient_expenses": 0.0,
                    "estimated_operating_expenses": 0.0,
                    "estimated_total_expenses": 0.0,
                    "expected_profit": 0.0,
                    "confidence_note": "No historical sales data available yet",
                }
            )
        return {
            "confidence_status": "insufficient_data",
            "historical_active_days": 0,
            "days": days,
        }

    avg_daily_sales = Decimal(str(sum(d["sales"] for d in active_days))) / Decimal(len(active_days))
    avg_daily_guests = sum(d["guests"] for d in active_days) / len(active_days)

    net_sales = to_decimal(analytics["netSales"])
    food_ratio = (to_decimal(analytics["foodExpenses"]) / net_sales) if net_sales > 0 else Decimal("0.34")
    op_ex_ratio = (to_decimal(analytics["operatingExpenses"]) / net_sales) if net_sales > 0 else Decimal("0.14")

    # Python weekday(): Monday=0 .. Sunday=6
    day_multipliers = {
        6: (Decimal("1.14"), "Weekend family & brunch traffic"),
        0: (Decimal("0.88"), "Standard corporate check-in day"),
        1: (Decimal("0.94"), "Mid-week business occupancy"),
        2: (Decimal("0.98"), "Steady corporate lunch & dinner"),
        3: (Decimal("1.04"), "Peak mid-week room service demand"),
        4: (Decimal("1.18"), "Friday evening dining surge"),
        5: (Decimal("1.24"), "Saturday full-house leisure & dining"),
    }

    days = []
    for i in range(1, 8):
        target = today + timedelta(days=i)
        mult, note = day_multipliers.get(target.weekday(), (Decimal("1.00"), "Baseline demand"))
        est_guests = max(12, round(avg_daily_guests * float(mult)))
        exp_sales = round2(avg_daily_sales * mult)
        clamped_food = min(Decimal("0.45"), max(Decimal("0.24"), food_ratio))
        clamped_opex = min(Decimal("0.25"), max(Decimal("0.08"), op_ex_ratio))
        est_ing = round2(exp_sales * clamped_food)
        est_opex = round2(exp_sales * clamped_opex)
        est_total = round2(est_ing + est_opex)
        exp_profit = round2(exp_sales - est_total)

        days.append(
            {
                "date": target.isoformat(),
                "label": target.strftime("%d %b"),
                "estimated_guests": est_guests,
                "expected_sales": float(exp_sales),
                "estimated_ingredient_expenses": float(est_ing),
                "estimated_operating_expenses": float(est_opex),
                "estimated_total_expenses": float(est_total),
                "expected_profit": float(exp_profit),
                "confidence_note": note,
            }
        )

    return {
        "confidence_status": "historical_baseline" if has_sufficient_history else "low_confidence_baseline",
        "historical_active_days": len(active_days),
        "days": days,
    }
