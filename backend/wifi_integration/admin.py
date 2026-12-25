"""Registers this app's database models with Django admin.
"""

from django.contrib import admin
from .models import WiFiEvent


@admin.register(WiFiEvent)
class WiFiEventAdmin(admin.ModelAdmin):
    list_display = (
        "event_id",
        "device",
        "event_type",
        "event_time",
        "is_processed"
    )
    list_filter = ("event_type", "is_processed")
    search_fields = ("event_id", "device__device_identifier")