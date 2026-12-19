import uuid
from decimal import Decimal
from django.db import transaction
from apps.audit.services import record_audit
from apps.hotels.models import (
    BillingSettings,
    DiningLocation,
    Hotel,
    HotelSettings,
    MenuItem,
)


def get_or_create_hotel() -> Hotel:
    hotel = Hotel.objects.select_related("hotel_settings", "billing_settings").first()
    if not hotel:
        hotel = Hotel.objects.create(
            name="The Cedar Leaf Hotel & Bistro",
            tagline="Boutique Business Stay & All-Day Dining",
            address="42 Residency Road, Ashok Nagar, Bengaluru 560025",
            gstin="",
            phone="+91 80 4128 7900",
            email="desk@cedarleafhotel.in",
        )
    if not hasattr(hotel, "hotel_settings"):
        HotelSettings.objects.create(hotel=hotel)
    if not hasattr(hotel, "billing_settings"):
        BillingSettings.objects.create(hotel=hotel)
    return Hotel.objects.select_related("hotel_settings", "billing_settings").get(pk=hotel.pk)


def sync_dining_locations(hotel: Hotel, table_count: int, room_count: int) -> None:
    for i in range(1, table_count + 1):
        code = f"T-{i:02d}"
        DiningLocation.objects.update_or_create(
            id=f"loc-{code}",
            defaults={
                "hotel": hotel,
                "code": code,
                "label": f"Table {i}",
                "service_type": "table",
                "capacity": 6 if i % 3 == 0 else (4 if i % 2 == 0 else 2),
            },
        )

    for i in range(1, room_count + 1):
        floor = (i - 1) // 6 + 1
        room_num = floor * 100 + (((i - 1) % 6) + 1)
        code = f"R-{room_num}"
        DiningLocation.objects.get_or_create(
            id=f"loc-{code}",
            defaults={
                "hotel": hotel,
                "code": code,
                "label": f"Room {room_num}",
                "service_type": "room_service",
                "capacity": 2,
                "guest_name": "In-House Guest",
            },
        )


@transaction.atomic
def update_hotel_settings(hotel: Hotel, validated_data: dict, actor, request=None) -> Hotel:
    hs = hotel.hotel_settings
    bs = hotel.billing_settings

    if "hotel_name" in validated_data:
        hotel.name = validated_data["hotel_name"]
    for field in ("tagline", "address", "gstin", "phone", "email"):
        if field in validated_data:
            setattr(hotel, field, validated_data[field])
    hotel.save()

    if "session_timeout_minutes" in validated_data:
        hs.session_timeout_minutes = validated_data["session_timeout_minutes"]
        hs.save()

    for field in ("gst_rate_pct", "table_count", "room_count", "upi_id", "bill_prefix", "receipt_footer"):
        if field in validated_data:
            val = validated_data[field]
            if field == "gst_rate_pct":
                val = Decimal(str(val))
            setattr(bs, field, val)
    bs.save()

    if "table_count" in validated_data or "room_count" in validated_data:
        sync_dining_locations(hotel, bs.table_count, bs.room_count)

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="settings",
        action="SETTINGS_UPDATED",
        entity_type="HotelSettings",
        entity_id=str(hotel.id),
        summary="Updated hotel business & billing configuration",
        request=request,
    )
    return Hotel.objects.select_related("hotel_settings", "billing_settings").get(pk=hotel.pk)


@transaction.atomic
def upsert_menu_item(validated_data: dict, instance: MenuItem | None, actor, request=None) -> MenuItem:
    is_edit = instance is not None
    if is_edit:
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        item = instance
    else:
        item_id = validated_data.pop("id", None) or f"menu-{uuid.uuid4().hex[:8]}"
        item = MenuItem.objects.create(id=item_id, **validated_data)

    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="settings",
        action="MENU_ITEM_UPDATED" if is_edit else "MENU_ITEM_ADDED",
        entity_type="MenuItem",
        entity_id=item.id,
        summary=f"{'Updated' if is_edit else 'Added'} menu item \"{item.name}\" (₹{item.price})",
        request=request,
    )
    return item


@transaction.atomic
def delete_menu_item(instance: MenuItem, actor, request=None) -> None:
    item_id = instance.id
    item_name = instance.name
    instance.delete()
    record_audit(
        actor=actor,
        actor_role=actor.role,
        module="settings",
        action="MENU_ITEM_DELETED",
        entity_type="MenuItem",
        entity_id=item_id,
        summary=f'Removed menu item "{item_name}"',
        request=request,
    )
