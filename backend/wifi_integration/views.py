"""Wi-Fi event API and signed HMAC webhook ingestion.
"""

import hashlib
import hmac

from django.conf import settings
from django.db import IntegrityError, transaction
from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsAdminOrManager
from .models import WiFiEvent
from .processing import process_wifi_event
from .serializers import WiFiEventSerializer, WiFiIngressSerializer


class WiFiEventViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = WiFiEvent.objects.select_related(
        "device",
        "device__employee",
    ).all()
    serializer_class = WiFiEventSerializer
    permission_classes = [IsAdminOrManager]
    search_fields = ["event_id", "device__device_identifier"]
    ordering_fields = ["event_time", "received_at", "event_type"]

    def get_queryset(self):
        return super().get_queryset()


class WiFiWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        if settings.WIFI_EVENT_PROVIDER != "hmac_webhook":
            return Response(
                {"detail": "Wi-Fi event provider is not enabled."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if not settings.WIFI_EVENT_SECRET:
            return Response(
                {"detail": "Wi-Fi event ingestion is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if len(request.body) > 32768:
            return Response(
                {"detail": "Event payload is too large."},
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        signature = request.headers.get("X-WiFi-Signature", "")
        expected = hmac.new(
            settings.WIFI_EVENT_SECRET.encode("utf-8"),
            request.body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(signature, "sha256=" + expected):
            return Response(
                {"detail": "Invalid event signature."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = WiFiIngressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            with transaction.atomic():
                event = WiFiEvent.objects.create(
                    event_id=data["event_id"],
                    device=serializer.context["device"],
                    event_type=data["event_type"],
                    event_time=data["event_time"],
                    payload={"provider": settings.WIFI_EVENT_PROVIDER},
                )
        except IntegrityError:
            return Response(
                {"detail": "An event with this event_id has already been received."},
                status=status.HTTP_409_CONFLICT,
            )

        with transaction.atomic():
            event = WiFiEvent.objects.select_for_update().get(pk=event.pk)
            process_wifi_event(event)
            event.is_processed = True
            event.save(update_fields=["is_processed"])

        return Response(
            WiFiEventSerializer(event).data,
            status=status.HTTP_201_CREATED,
        )
