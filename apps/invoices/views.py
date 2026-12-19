import json
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from common.permissions import IsAuthenticatedBusinessUser
from apps.invoices.models import SupplierInvoice
from apps.invoices.serializers import InvoiceCreateInputSerializer, SupplierInvoiceSerializer
from apps.invoices.services import create_invoice


class InvoiceListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = SupplierInvoiceSerializer
    queryset = SupplierInvoice.objects.prefetch_related("items").select_related("attachment").all()
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["supplier_id", "capture_method", "ocr_status"]
    search_fields = ["invoice_number", "supplier_name", "notes"]
    ordering_fields = ["invoice_date", "total_amount", "created_at"]

    def create(self, request, *args, **kwargs):
        data = request.data.dict() if hasattr(request.data, "dict") else dict(request.data)
        if isinstance(data.get("items"), str):
            data["items"] = json.loads(data["items"])
        input_ser = InvoiceCreateInputSerializer(data=data)
        input_ser.is_valid(raise_exception=True)
        uploaded = request.FILES.get("file") or request.FILES.get("attachment")
        inv = create_invoice(input_ser.validated_data, request.user, uploaded_file=uploaded, request=request)
        return Response(
            SupplierInvoiceSerializer(inv, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class InvoiceDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = SupplierInvoiceSerializer
    queryset = SupplierInvoice.objects.prefetch_related("items").select_related("attachment").all()


class InvoiceUploadView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        data = request.data.dict() if hasattr(request.data, "dict") else dict(request.data)
        if isinstance(data.get("items"), str):
            data["items"] = json.loads(data["items"])
        input_ser = InvoiceCreateInputSerializer(data=data)
        input_ser.is_valid(raise_exception=True)
        uploaded = request.FILES.get("file") or request.FILES.get("attachment")
        inv = create_invoice(input_ser.validated_data, request.user, uploaded_file=uploaded, request=request)
        return Response(
            SupplierInvoiceSerializer(inv, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )
