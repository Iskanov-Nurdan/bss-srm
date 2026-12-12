from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "apps.accounts"
    label = "accounts"

    def ready(self):
        from apps.directory.references import register_person_reference

        from .models import User

        register_person_reference(User, "person")
