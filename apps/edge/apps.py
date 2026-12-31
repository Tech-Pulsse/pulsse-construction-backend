from django.apps import AppConfig


class EdgeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.edge'
    label = 'edge'

    def ready(self):
        from apps.edge import schema  # noqa: F401  registers the API-docs auth extension
        from apps.edge import signals  # noqa: F401  raises the site's config version on changes
