from django.apps import AppConfig


class CrmConfig(AppConfig):
    name = "apps.crm"
    label = "crm"

    def ready(self):
        from apps.directory.references import register_person_reference
        from apps.legal.references import register_counterparty_reference

        from .access import customers_for
        from .models import Customer, CustomerContact, Deal, Lead

        register_person_reference(Lead, "person")
        register_person_reference(CustomerContact, "person")
        register_person_reference(Deal, "student_person")
        register_counterparty_reference(Customer, "counterparty", visible_for=customers_for)
