"""Database schema for Wi-Fi event ingress records.
"""


from django.db import models
from employees.models import RegisteredDevice


class WiFiEvent(models.Model):

    class EventType(models.TextChoices):
        CONNECTED = "CONNECTED", "Connected"
        DISCONNECTED = "DISCONNECTED", "Disconnected"
        HEARTBEAT = "HEARTBEAT", "Heartbeat"

    device = models.ForeignKey(
        RegisteredDevice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="wifi_events"
    )
    event_id = models.CharField(max_length=100, unique=True)
    event_type = models.CharField(
        max_length=20,
        choices=EventType.choices
    )
    event_time = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    is_processed = models.BooleanField(default=False)
    payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-event_time"]
        indexes = [
            models.Index(fields=["event_type", "event_time"]),
            models.Index(fields=["is_processed", "received_at"]),
        ]

    def __str__(self):
        return f"{self.event_id} - {self.event_type}"
