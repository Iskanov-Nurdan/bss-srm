from django.apps import AppConfig


class LegalConfig(AppConfig):
    name = "apps.legal"
    label = "legal"

    def ready(self):
        from apps.directory.references import register_person_reference

        from .models import Counterparty

        register_person_reference(Counterparty, "person")
