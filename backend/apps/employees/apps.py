from django.apps import AppConfig


class EmployeesConfig(AppConfig):
    name = "apps.employees"
    label = "employees"

    def ready(self):
        from .services import register_handlers

        register_handlers()
