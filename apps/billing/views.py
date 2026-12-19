from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from common.permissions import IsAuthenticatedBusinessUser
from apps.billing.models import ActiveOrder, Bill
from apps.billing.serializers import (
    ActiveOrderSerializer,
    BillCancelSerializer,
    BillCreateInputSerializer,
    BillRefundInputSerializer,
    BillSerializer,
)
from apps.billing.services import (
    cancel_bill,
    create_and_settle_bill,
    refund_bill,
    upsert_active_order,
)


class ActiveOrderListCreateView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]

    def get(self, request):
        orders = ActiveOrder.objects.prefetch_related("items").all()
        return Response(ActiveOrderSerializer(orders, many=True).data)

    def post(self, request):
        serializer = ActiveOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = upsert_active_order(serializer.validated_data, request.user, request=request)
        if order is None:
            return Response({"cleared": True}, status=status.HTTP_200_OK)
        return Response(ActiveOrderSerializer(order).data, status=status.HTTP_200_OK)


class ActiveOrderDetailView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]

    def patch(self, request, pk):
        serializer = ActiveOrderSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        payload = {**serializer.validated_data, "location_id": serializer.validated_data.get("location_id", pk)}
        order = upsert_active_order(payload, request.user, request=request)
        if order is None:
            return Response({"cleared": True}, status=status.HTTP_200_OK)
        return Response(ActiveOrderSerializer(order).data)


class BillListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = BillSerializer
    queryset = Bill.objects.prefetch_related("items", "refunds").all()
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status", "service_type", "meal_period", "payment_method"]
    search_fields = ["bill_number", "location_code", "guest_name"]
    ordering_fields = ["created_at", "total_amount", "net_amount"]

    def create(self, request, *args, **kwargs):
        input_serializer = BillCreateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        idem_key = request.headers.get("Idempotency-Key") or input_serializer.validated_data.get("idempotency_key") or None
        bill, created = create_and_settle_bill(
            input_serializer.validated_data,
            request.user,
            idempotency_key=idem_key,
            request=request,
        )
        return Response(
            BillSerializer(bill).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class BillDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = BillSerializer
    queryset = Bill.objects.prefetch_related("items", "refunds").all()


class BillCancelView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]

    def post(self, request, pk):
        serializer = BillCancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        bill = cancel_bill(pk, serializer.validated_data["reason"], request.user, request=request)
        return Response(BillSerializer(bill).data)


class BillRefundView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]

    def post(self, request, pk):
        serializer = BillRefundInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        bill = refund_bill(
            pk,
            amount=serializer.validated_data["amount"],
            reason=serializer.validated_data["reason"],
            refund_method=serializer.validated_data["refund_method"],
            actor=request.user,
            request=request,
        )
        return Response(BillSerializer(bill).data)
