from rest_framework import generics, status, viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from common.permissions import IsAuthenticatedBusinessUser, IsBusinessOwner
from apps.hotels.models import DiningLocation, MenuCategory, MenuItem
from apps.hotels.serializers import (
    DiningLocationSerializer,
    HotelSettingsCombinedSerializer,
    MenuCategorySerializer,
    MenuItemSerializer,
)
from apps.hotels.services import (
    delete_menu_item,
    get_or_create_hotel,
    sync_dining_locations,
    update_hotel_settings,
    upsert_menu_item,
)


class HotelPublicInfoView(APIView):
    """Returns basic hotel info for login screen, or full settings for authenticated users."""

    permission_classes = [AllowAny]

    def get(self, request):
        hotel = get_or_create_hotel()
        if request.user and request.user.is_authenticated:
            return Response(HotelSettingsCombinedSerializer(hotel).data)
        return Response(
            {
                "id": hotel.id,
                "hotel_name": hotel.name,
                "tagline": hotel.tagline,
                "pin_configured": hotel.hotel_settings.pin_configured,
                "session_timeout_minutes": hotel.hotel_settings.session_timeout_minutes,
            }
        )


class HotelSettingsView(APIView):
    def get_permissions(self):
        if self.request.method in ("PATCH", "PUT"):
            return [IsBusinessOwner()]
        return [IsAuthenticatedBusinessUser()]

    def get(self, request):
        hotel = get_or_create_hotel()
        return Response(HotelSettingsCombinedSerializer(hotel).data)

    def patch(self, request):
        hotel = get_or_create_hotel()
        serializer = HotelSettingsCombinedSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_hotel_settings(hotel, serializer.validated_data, request.user, request=request)
        return Response(HotelSettingsCombinedSerializer(updated).data)


class DiningLocationListView(generics.ListAPIView):
    permission_classes = [IsAuthenticatedBusinessUser]
    serializer_class = DiningLocationSerializer
    pagination_class = None

    def get_queryset(self):
        if not DiningLocation.objects.exists():
            hotel = get_or_create_hotel()
            sync_dining_locations(
                hotel,
                hotel.billing_settings.table_count,
                hotel.billing_settings.room_count,
            )
        return DiningLocation.objects.all()


class MenuCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = MenuCategorySerializer
    queryset = MenuCategory.objects.all()
    pagination_class = None

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsBusinessOwner()]
        return [IsAuthenticatedBusinessUser()]


class MenuItemViewSet(viewsets.ModelViewSet):
    serializer_class = MenuItemSerializer
    queryset = MenuItem.objects.select_related("category").all()
    filterset_fields = ["category_id", "dietary_type", "is_available"]
    search_fields = ["name", "description"]
    pagination_class = None

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsBusinessOwner()]
        return [IsAuthenticatedBusinessUser()]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = upsert_menu_item(serializer.validated_data, None, request.user, request=request)
        return Response(self.get_serializer(item).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        item = upsert_menu_item(serializer.validated_data, instance, request.user, request=request)
        return Response(self.get_serializer(item).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        delete_menu_item(instance, request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)
