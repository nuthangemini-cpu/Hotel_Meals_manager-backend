from rest_framework import generics, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from common.permissions import IsAuthenticatedBusinessUser
from apps.suppliers.models import Supplier, SupplierQuote
from apps.suppliers.serializers import SupplierQuoteSerializer, SupplierSerializer
from apps.suppliers.services import (
    build_supplier_comparison_matrix,
    create_supplier,
    update_supplier,
    upsert_supplier_quote,
)


class SupplierViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = SupplierSerializer
    queryset = Supplier.objects.all()
    filterset_fields = ["is_active", "category"]
    search_fields = ["name", "contact_person", "category", "phone"]
    pagination_class = None

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sup = create_supplier(serializer.validated_data, request.user, request=request)
        return Response(self.get_serializer(sup).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        sup = update_supplier(instance, serializer.validated_data, request.user, request=request)
        return Response(self.get_serializer(sup).data)


class SupplierQuoteListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = SupplierQuoteSerializer
    queryset = SupplierQuote.objects.select_related("supplier").all()
    pagination_class = None

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quote = upsert_supplier_quote(serializer.validated_data, request.user, request=request)
        return Response(self.get_serializer(quote).data, status=status.HTTP_201_CREATED)


class SupplierComparisonView(APIView):
    permission_classes = [IsAuthenticatedBusinessUser]

    def get(self, request):
        return Response(build_supplier_comparison_matrix())
