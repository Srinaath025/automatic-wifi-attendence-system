"""Processes Wi-Fi events that have not been handled yet.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from wifi_integration.models import WiFiEvent
from wifi_integration.processing import process_wifi_event


class Command(BaseCommand):
    help = "Retry stored Wi-Fi events that have not been processed yet."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        limit = options["limit"]
        if limit < 1:
            raise CommandError("--limit must be at least 1.")

        event_ids = list(
            WiFiEvent.objects.filter(is_processed=False)
            .order_by("received_at")
            .values_list("pk", flat=True)[:limit]
        )
        processed = 0
        for event_id in event_ids:
            with transaction.atomic():
                event = (
                    WiFiEvent.objects.select_for_update()
                    .select_related("device", "device__employee")
                    .filter(pk=event_id, is_processed=False)
                    .first()
                )
                if event is None:
                    continue
                process_wifi_event(event)
                event.is_processed = True
                event.save(update_fields=["is_processed"])
                processed += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Processed {processed} of {len(event_ids)} pending Wi-Fi events."
            )
        )
