"""Registers Wi-Fi event API routes.
"""


from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import WiFiEventViewSet, WiFiWebhookView

router = DefaultRouter()

router.register("events", WiFiEventViewSet, basename="wifi-event")

urlpatterns = [
    path("webhook/", WiFiWebhookView.as_view(), name="wifi-webhook"),
] + router.urls
