from django.urls import path
from apps.billing.views import (
    BillCancelView,
    BillDetailView,
    BillListCreateView,
    BillRefundView,
)

urlpatterns = [
    path("bills/", BillListCreateView.as_view(), name="bill-list-create"),
    path("bills/<str:pk>/", BillDetailView.as_view(), name="bill-detail"),
    path("bills/<str:pk>/cancel/", BillCancelView.as_view(), name="bill-cancel"),
    path("bills/<str:pk>/refund/", BillRefundView.as_view(), name="bill-refund"),
]
