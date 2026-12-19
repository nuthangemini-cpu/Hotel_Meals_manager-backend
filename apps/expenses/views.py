from django.db.models import Sum
from django_filters import rest_framework as df_filters
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from common.permissions import IsAuthenticatedBusinessUser
from apps.expenses.models import Expense
from apps.expenses.serializers import ExpenseSerializer
from apps.expenses.services import create_expense, delete_expense, update_expense


class ExpenseFilter(df_filters.FilterSet):
    date_from = df_filters.DateFilter(field_name="date", lookup_expr="gte")
    date_to = df_filters.DateFilter(field_name="date", lookup_expr="lte")

    class Meta:
        model = Expense
        fields = ["category", "meal_association", "date", "date_from", "date_to", "supplier_id"]


class ExpenseViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = ExpenseSerializer
    queryset = Expense.objects.select_related("supplier").all()
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ExpenseFilter
    search_fields = ["description", "supplier_name", "invoice_number", "notes"]
    ordering_fields = ["date", "total_amount", "created_at"]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        exp = create_expense(serializer.validated_data, request.user, request=request)
        return Response(self.get_serializer(exp).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        exp = update_expense(instance, serializer.validated_data, request.user, request=request)
        return Response(self.get_serializer(exp).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        delete_expense(instance, request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        qs = self.filter_queryset(self.get_queryset())
        total = qs.aggregate(total=Sum("total_amount"))["total"] or 0
        by_category = list(
            qs.values("category").annotate(amount=Sum("total_amount")).order_by("-amount")
        )
        by_meal = list(
            qs.values("meal_association").annotate(amount=Sum("total_amount")).order_by("-amount")
        )
        return Response(
            {
                "total_amount": float(total),
                "by_category": [
                    {"category": r["category"], "amount": float(r["amount"])} for r in by_category
                ],
                "by_meal": [
                    {"meal_association": r["meal_association"], "amount": float(r["amount"])}
                    for r in by_meal
                ],
            }
        )
