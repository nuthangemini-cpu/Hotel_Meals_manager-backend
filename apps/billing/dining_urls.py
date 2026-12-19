from django.urls import path
from apps.billing.views import ActiveOrderDetailView, ActiveOrderListCreateView
from apps.hotels.views import DiningLocationListView

urlpatterns = [
    path("locations/", DiningLocationListView.as_view(), name="dining-locations"),
    path("orders/", ActiveOrderListCreateView.as_view(), name="active-orders"),
    path("orders/<str:pk>/", ActiveOrderDetailView.as_view(), name="active-order-detail"),
]
