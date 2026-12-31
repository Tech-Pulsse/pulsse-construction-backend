from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Shared building blocks for every app. Holds no business domain of its own."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
    label = 'core'

    def ready(self):
        from core import schema  # noqa: F401  registers the API-docs auth extension
