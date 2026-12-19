from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.staff.views import (
    AttendanceDetailView,
    AttendanceListCreateView,
    EmployeeViewSet,
    SalaryListCreateView,
    SalaryLockView,
    SalaryUnlockByKeyView,
    SalaryUnlockView,
)

router = DefaultRouter()
router.register("employees", EmployeeViewSet, basename="employee")

urlpatterns = [
    path("attendance/", AttendanceListCreateView.as_view(), name="attendance-list-create"),
    path("attendance/<str:pk>/", AttendanceDetailView.as_view(), name="attendance-detail"),
    path("salaries/", SalaryListCreateView.as_view(), name="salary-list-create"),
    path("salaries/unlock/", SalaryUnlockByKeyView.as_view(), name="salary-unlock-by-key"),
    path("salaries/<str:pk>/unlock/", SalaryUnlockView.as_view(), name="salary-unlock"),
    path("salaries/<str:pk>/lock/", SalaryLockView.as_view(), name="salary-lock"),
    path("", include(router.urls)),
]
