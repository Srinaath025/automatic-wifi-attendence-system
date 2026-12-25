"""Validates Wi-Fi event payloads and device identifiers.
"""


from datetime import datetime, timedelta

from django.utils import timezone
from rest_framework import serializers

from employees.models import RegisteredDevice
from .models import WiFiEvent


class WiFiEventSerializer(serializers.ModelSerializer):

    class Meta:
        model = WiFiEvent
        fields = [
            "id",
            "event_id",
            "device",
            "device_identifier",
            "event_type",
            "event_time",
            "received_at",
            "is_processed",
        ]
        read_only_fields = fields

    device_identifier = serializers.CharField(
        source="device.device_identifier", read_only=True, allow_null=True
    )


class WiFiIngressSerializer(serializers.Serializer):
    event_id = serializers.CharField(max_length=100)
    device_identifier = serializers.CharField(max_length=100)
    event_type = serializers.ChoiceField(choices=WiFiEvent.EventType.choices)
    event_time = serializers.DateTimeField()

    def validate_device_identifier(self, value):
        try:
            device = RegisteredDevice.objects.select_related("employee").get(
                device_identifier=value,
                is_active=True,
                employee__is_active=True,
            )
        except RegisteredDevice.DoesNotExist as exc:
            raise serializers.ValidationError(
                "No active registered device matches this identifier."
            ) from exc
        self.context["device"] = device
        return value

    def validate_event_time(self, value):
        raw_value = self.initial_data.get("event_time")
        if not isinstance(raw_value, str):
            raise serializers.ValidationError(
                "Event time must be an ISO-8601 string with a timezone."
            )
        try:
            parsed_value = datetime.fromisoformat(raw_value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise serializers.ValidationError(
                "Event time must be an ISO-8601 string with a timezone."
            ) from exc
        if parsed_value.utcoffset() is None:
            raise serializers.ValidationError(
                "Event time must include a timezone offset."
            )
        if value > timezone.now() + timedelta(minutes=5):
            raise serializers.ValidationError(
                "Event time cannot be more than five minutes in the future."
            )
        return value
