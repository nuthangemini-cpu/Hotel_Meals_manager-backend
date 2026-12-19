from django.urls import path
from apps.hotels.views import HotelPublicInfoView, HotelSettingsView

urlpatterns = [
    path("", HotelPublicInfoView.as_view(), name="hotel-info"),
    path("settings/", HotelSettingsView.as_view(), name="hotel-settings"),
]
