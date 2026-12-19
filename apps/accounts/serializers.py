from rest_framework import serializers
from common.validators import PIN_REGEX
from apps.accounts.models import User


class PinField(serializers.CharField):
    def __init__(self, **kwargs):
        kwargs.setdefault("min_length", 4)
        kwargs.setdefault("max_length", 4)
        kwargs.setdefault("write_only", True)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        val = super().to_internal_value(data)
        if not PIN_REGEX.match(val):
            raise serializers.ValidationError("PIN must be exactly 4 digits.")
        return val


class PinLoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=False, allow_blank=True, max_length=60, default="")
    role = serializers.ChoiceField(choices=["owner", "staff"])
    pin = PinField()


class SetupPinSerializer(serializers.Serializer):
    owner_pin = PinField()
    staff_pin = PinField()

    def validate(self, attrs):
        if attrs["owner_pin"] == attrs["staff_pin"]:
            raise serializers.ValidationError("Owner PIN and Billing Staff PIN must be different.")
        return attrs


class ChangePinSerializer(serializers.Serializer):
    target_role = serializers.ChoiceField(choices=["owner", "staff"])
    new_pin = PinField()


class UnlockSessionSerializer(serializers.Serializer):
    pin = PinField()


class UserMeSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "role",
            "display_name",
            "pin_configured",
            "is_active",
        ]
        read_only_fields = fields
