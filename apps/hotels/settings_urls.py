from django.urls import path
from apps.hotels.views import HotelSettingsView

urlpatterns = [
    path("", HotelSettingsView.as_view(), name="settings-root"),
]
