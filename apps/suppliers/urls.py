from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.suppliers.views import (
    SupplierComparisonView,
    SupplierQuoteListCreateView,
    SupplierViewSet,
)

router = DefaultRouter()
router.register("", SupplierViewSet, basename="supplier")

urlpatterns = [
    path("quotes/", SupplierQuoteListCreateView.as_view(), name="supplier-quotes"),
    path("comparison/", SupplierComparisonView.as_view(), name="supplier-comparison"),
    path("", include(router.urls)),
]
