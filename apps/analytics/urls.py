from django.urls import path
from apps.analytics.views import (
    DashboardAnalyticsView,
    ExpenseBreakdownView,
    MealPerformanceView,
    OverviewAnalyticsView,
)

urlpatterns = [
    path("dashboard/", DashboardAnalyticsView.as_view(), name="analytics-dashboard"),
    path("overview/", OverviewAnalyticsView.as_view(), name="analytics-overview"),
    path("meal-performance/", MealPerformanceView.as_view(), name="analytics-meal-performance"),
    path("expense-breakdown/", ExpenseBreakdownView.as_view(), name="analytics-expense-breakdown"),
]
