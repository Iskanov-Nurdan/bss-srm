from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.utils.module_loading import autodiscover_modules


def _sync(sender, **kwargs):
    from .definitions import sync_definitions

    sync_definitions()


class WorkflowConfig(AppConfig):
    name = "apps.workflow"
    label = "workflow"

    def ready(self):
        post_migrate.connect(_sync, sender=self, dispatch_uid="workflow_sync_definitions")
        autodiscover_modules("workflow_handlers")
