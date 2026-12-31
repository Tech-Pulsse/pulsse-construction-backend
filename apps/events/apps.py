from django.apps import AppConfig


class EventsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.events'
    label = 'events'
    verbose_name = 'Alerts and people counts'

    def ready(self):
        from apps.events import signals  # noqa: F401
