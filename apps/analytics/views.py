import csv
from django.http import HttpResponse
from rest_framework.response import Response
from rest_framework.views import APIView
from common.permissions import IsAuthenticatedBusinessUser, IsBusinessOwner
from apps.analytics.services import (
    build_seven_day_forecast,
    compute_period_financials,
    date_range_to_datetimes,
    resolve_date_range,
)
from apps.billing.models import Bill
from apps.billing.serializers import BillSerializer
from apps.expenses.models import Expense
from apps.expenses.serializers import ExpenseSerializer
from apps.staff.models import SalaryRecord
from apps.staff.serializers import SalaryRecordSerializer


class DashboardAnalyticsView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]

    def get(self, request):
        start_d, end_d = resolve_date_range(
            preset=request.query_params.get("preset", "today"),
            start_str=request.query_params.get("start_date"),
            end_str=request.query_params.get("end_date"),
        )
        is_owner = request.user.role == "owner"
        analytics = compute_period_financials(
            start_d,
            end_d,
            include_salary_in_profit=False,
            include_owner_metrics=is_owner,
        )
        recent_bills = Bill.objects.prefetch_related("items", "refunds").all()[:5]
        recent_expenses = Expense.objects.all()[:5]
        return Response(
            {
                "analytics": analytics,
                "recent_bills": BillSerializer(recent_bills, many=True).data,
                "recent_expenses": ExpenseSerializer(recent_expenses, many=True).data,
            }
        )


class OverviewAnalyticsView(APIView):
    permission_classes = [IsBusinessOwner]

    def get(self, request):
        start_d, end_d = resolve_date_range(
            preset=request.query_params.get("preset", "last_30_days"),
            start_str=request.query_params.get("start_date"),
            end_str=request.query_params.get("end_date"),
        )
        include_salary = request.query_params.get("include_salary", "true").lower() == "true"
        return Response(
            compute_period_financials(
                start_d, end_d, include_salary_in_profit=include_salary, include_owner_metrics=True
            )
        )


class MealPerformanceView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]

    def get(self, request):
        start_d, end_d = resolve_date_range(
            preset=request.query_params.get("preset", "last_7_days"),
            start_str=request.query_params.get("start_date"),
            end_str=request.query_params.get("end_date"),
        )
        data = compute_period_financials(
            start_d, end_d, include_owner_metrics=(request.user.role == "owner")
        )
        return Response({"mealBreakdown": data["mealBreakdown"]})


class ExpenseBreakdownView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]

    def get(self, request):
        start_d, end_d = resolve_date_range(
            preset=request.query_params.get("preset", "last_30_days"),
            start_str=request.query_params.get("start_date"),
            end_str=request.query_params.get("end_date"),
        )
        data = compute_period_financials(
            start_d, end_d, include_owner_metrics=(request.user.role == "owner")
        )
        return Response({"expenseCategoryBreakdown": data["expenseCategoryBreakdown"]})


class SalesReportView(APIView):
    permission_classes = [IsBusinessOwner]

    def get(self, request):
        start_d, end_d = resolve_date_range(
            preset=request.query_params.get("preset", "last_30_days"),
            start_str=request.query_params.get("start_date"),
            end_str=request.query_params.get("end_date"),
        )
        start_dt, end_dt = date_range_to_datetimes(start_d, end_d)
        bills = Bill.objects.prefetch_related("items", "refunds").filter(
            created_at__gte=start_dt, created_at__lte=end_dt
        )
        summary = compute_period_financials(start_d, end_d, include_owner_metrics=True)
        return Response({"summary": summary, "bills": BillSerializer(bills, many=True).data})


class ExpensesReportView(APIView):
    permission_classes = [IsBusinessOwner]

    def get(self, request):
        start_d, end_d = resolve_date_range(
            preset=request.query_params.get("preset", "last_30_days"),
            start_str=request.query_params.get("start_date"),
            end_str=request.query_params.get("end_date"),
        )
        expenses = Expense.objects.filter(date__gte=start_d, date__lte=end_d)
        summary = compute_period_financials(start_d, end_d, include_owner_metrics=True)
        return Response({"summary": summary, "expenses": ExpenseSerializer(expenses, many=True).data})


class ProfitLossReportView(APIView):
    permission_classes = [IsBusinessOwner]

    def get(self, request):
        start_d, end_d = resolve_date_range(
            preset=request.query_params.get("preset", "last_30_days"),
            start_str=request.query_params.get("start_date"),
            end_str=request.query_params.get("end_date"),
        )
        return Response(
            compute_period_financials(
                start_d, end_d, include_salary_in_profit=True, include_owner_metrics=True
            )
        )


class EmployeeSalariesReportView(APIView):
    permission_classes = [IsBusinessOwner]

    def get(self, request):
        month_key = request.query_params.get("month_key")
        qs = SalaryRecord.objects.select_related("employee").all()
        if month_key:
            qs = qs.filter(month_key=month_key)
        return Response({"salaries": SalaryRecordSerializer(qs, many=True).data})


class ReportExportCsvView(APIView):
    permission_classes = [IsBusinessOwner]

    def get(self, request):
        report_type = request.query_params.get("type", "sales")
        start_d, end_d = resolve_date_range(
            preset=request.query_params.get("preset", "last_30_days"),
            start_str=request.query_params.get("start_date"),
            end_str=request.query_params.get("end_date"),
        )

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="hotel_{report_type}_{start_d}_{end_d}.csv"'
        writer = csv.writer(response)

        if report_type == "expenses":
            writer.writerow(["Date", "Description", "Category", "Meal", "Supplier", "Quantity", "Unit", "Unit Rate", "Total"])
            for e in Expense.objects.filter(date__gte=start_d, date__lte=end_d):
                writer.writerow([e.date.isoformat(), e.description, e.category, e.meal_association, e.supplier_name, e.quantity, e.unit, e.unit_rate, e.total_amount])
        elif report_type == "salaries":
            writer.writerow(["Month", "Employee ID", "Base Salary", "Present", "Half Day", "Absent", "Deduction", "Bonus", "Earned Salary", "Locked"])
            for s in SalaryRecord.objects.all():
                writer.writerow([s.month_key, s.employee_id, s.base_monthly_salary, s.present_days, s.half_days, s.absent_days, s.deduction_amount, s.bonus_amount, s.earned_salary, s.is_locked])
        else:
            writer.writerow(["Bill Number", "Date", "Service Type", "Location", "Guest", "Meal", "Payment", "Status", "Subtotal", "GST", "Total", "Refunded", "Net"])
            start_dt, end_dt = date_range_to_datetimes(start_d, end_d)
            for b in Bill.objects.filter(created_at__gte=start_dt, created_at__lte=end_dt):
                writer.writerow([b.bill_number, b.created_at.isoformat(), b.service_type, b.location_code, b.guest_name, b.meal_period, b.payment_method, b.status, b.subtotal, b.gst_amount, b.total_amount, b.refunded_amount, b.net_amount])

        return response


class ForecastView(APIView):
    permission_classes = [IsBusinessOwner]

    def get(self, request):
        return Response(build_seven_day_forecast())
