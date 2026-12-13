"""Tell Django about the store application when the project starts."""
from django.apps import AppConfig


class StoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'store'

    def ready(self):
        from . import signals  # noqa: F401 - register staff-profile lifecycle hooks
