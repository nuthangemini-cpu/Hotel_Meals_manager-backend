from django.urls import path
from apps.analytics.views import ForecastView

urlpatterns = [
    path("", ForecastView.as_view(), name="forecast-root"),
    path("seven-day/", ForecastView.as_view(), name="forecast-seven-day"),
]
