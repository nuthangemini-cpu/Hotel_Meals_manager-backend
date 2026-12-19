from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from common.permissions import IsAuthenticatedBusinessUser, IsBusinessOwner
from apps.staff.models import AttendanceRecord, Employee, SalaryRecord
from apps.staff.serializers import (
    AttendanceRecordSerializer,
    EmployeeSerializer,
    SalaryRecordSerializer,
    SalarySaveLockInputSerializer,
    SalaryUnlockInputSerializer,
)
from apps.staff.services import (
    create_employee,
    lock_salary,
    mark_attendance,
    save_and_lock_salary,
    unlock_salary,
    update_employee,
)


class EmployeeViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = EmployeeSerializer
    queryset = Employee.objects.all()
    filterset_fields = ["is_active", "designation"]
    search_fields = ["name", "employee_code", "designation", "phone"]
    pagination_class = None

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        emp = create_employee(serializer.validated_data, request.user, request=request)
        return Response(self.get_serializer(emp).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        emp = update_employee(instance, serializer.validated_data, request.user, request=request)
        return Response(self.get_serializer(emp).data)


class AttendanceListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = AttendanceRecordSerializer
    queryset = AttendanceRecord.objects.select_related("employee").all()
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["employee_id", "date", "status"]
    pagination_class = None

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rec = mark_attendance(
            employee_id=serializer.validated_data["employee_id"],
            date_val=serializer.validated_data["date"],
            status_val=serializer.validated_data["status"],
            actor=request.user,
            request=request,
        )
        return Response(self.get_serializer(rec).data, status=status.HTTP_200_OK)


class AttendanceDetailView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = AttendanceRecordSerializer
    queryset = AttendanceRecord.objects.all()

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        new_status = request.data.get("status", instance.status)
        rec = mark_attendance(
            employee_id=instance.employee_id,
            date_val=instance.date,
            status_val=new_status,
            actor=request.user,
            request=request,
        )
        return Response(self.get_serializer(rec).data)


class SalaryListCreateView(generics.ListCreateAPIView):
    """Strictly Business Owner only."""

    permission_classes = [IsBusinessOwner]
    serializer_class = SalaryRecordSerializer
    queryset = SalaryRecord.objects.select_related("employee").all()
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["employee_id", "month_key", "is_locked"]
    pagination_class = None

    def create(self, request, *args, **kwargs):
        input_ser = SalarySaveLockInputSerializer(data=request.data)
        input_ser.is_valid(raise_exception=True)
        rec = save_and_lock_salary(
            employee_id=input_ser.validated_data["employee_id"],
            month_key=input_ser.validated_data["month_key"],
            bonus_amount=input_ser.validated_data["bonus_amount"],
            working_days_in_month=input_ser.validated_data["working_days_in_month"],
            notes=input_ser.validated_data.get("notes", ""),
            actor=request.user,
            request=request,
        )
        return Response(SalaryRecordSerializer(rec).data, status=status.HTTP_201_CREATED)


class SalaryUnlockView(APIView):
    permission_classes = [IsBusinessOwner]

    def post(self, request, pk):
        serializer = SalaryUnlockInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rec = unlock_salary(
            {"pk": pk, **serializer.validated_data},
            owner_pin=serializer.validated_data["pin"],
            actor=request.user,
            request=request,
        )
        return Response(SalaryRecordSerializer(rec).data)


class SalaryUnlockByKeyView(APIView):
    permission_classes = [IsBusinessOwner]

    def post(self, request):
        serializer = SalaryUnlockInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rec = unlock_salary(
            serializer.validated_data,
            owner_pin=serializer.validated_data["pin"],
            actor=request.user,
            request=request,
        )
        return Response(SalaryRecordSerializer(rec).data)


class SalaryLockView(APIView):
    permission_classes = [IsBusinessOwner]

    def post(self, request, pk):
        rec = lock_salary(pk, actor=request.user, request=request)
        return Response(SalaryRecordSerializer(rec).data)
