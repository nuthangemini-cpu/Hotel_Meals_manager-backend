from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.hotels.views import MenuCategoryViewSet, MenuItemViewSet

router = DefaultRouter()
router.register("categories", MenuCategoryViewSet, basename="menu-category")
router.register("items", MenuItemViewSet, basename="menu-item")

urlpatterns = [
    path("", include(router.urls)),
]
