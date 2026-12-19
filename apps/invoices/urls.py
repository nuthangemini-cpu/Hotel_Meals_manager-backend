from django.urls import path
from apps.invoices.views import InvoiceDetailView, InvoiceListCreateView, InvoiceUploadView

urlpatterns = [
    path("", InvoiceListCreateView.as_view(), name="invoice-list-create"),
    path("upload/", InvoiceUploadView.as_view(), name="invoice-upload"),
    path("<str:pk>/", InvoiceDetailView.as_view(), name="invoice-detail"),
]
