from django.urls import path
from apps.analytics.views import (
    EmployeeSalariesReportView,
    ExpensesReportView,
    ProfitLossReportView,
    ReportExportCsvView,
    SalesReportView,
)

urlpatterns = [
    path("sales/", SalesReportView.as_view(), name="report-sales"),
    path("expenses/", ExpensesReportView.as_view(), name="report-expenses"),
    path("profit-loss/", ProfitLossReportView.as_view(), name="report-profit-loss"),
    path("employee-salaries/", EmployeeSalariesReportView.as_view(), name="report-employee-salaries"),
    path("export/", ReportExportCsvView.as_view(), name="report-export"),
]
