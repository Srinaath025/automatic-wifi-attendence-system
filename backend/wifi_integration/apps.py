"""Django application configuration for this app.
"""

import sys

from django.apps import AppConfig


class WifiIntegrationConfig(AppConfig):
    name = 'wifi_integration'

    def ready(self):
        from django.conf import settings

        if (
            settings.WIFI_LOCAL_MONITOR_ENABLED
            and "runserver" in sys.argv
        ):
            from .local_monitor import ensure_local_wifi_monitor_thread

            ensure_local_wifi_monitor_thread()
