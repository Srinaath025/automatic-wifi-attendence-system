"""Closes attendance sessions with no recent Wi-Fi heartbeat.
"""

from django.conf import settings
from django.core.management.base import BaseCommand

from wifi_integration.processing import reconcile_stale_sessions


class Command(BaseCommand):
    help = "Close Wi-Fi attendance sessions after their last heartbeat exceeds the grace period."

    def add_arguments(self, parser):
        parser.add_argument(
            "--grace-seconds",
            type=int,
            default=settings.WIFI_SESSION_GRACE_SECONDS,
        )

    def handle(self, *args, **options):
        grace_seconds = options["grace_seconds"]
        if grace_seconds < 1:
            self.stderr.write("Grace period must be at least one second.")
            return
        count = reconcile_stale_sessions(grace_seconds=grace_seconds)
        self.stdout.write(self.style.SUCCESS(
            f"Closed {count} stale attendance session(s)."
        ))
