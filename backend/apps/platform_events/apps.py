from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules


class PlatformEventsConfig(AppConfig):
    name = "apps.platform_events"
    label = "platform_events"

    def ready(self):
        # Модули регистрируют подписчиков в своём `event_handlers.py`; core их не импортирует явно.
        autodiscover_modules("event_handlers")
