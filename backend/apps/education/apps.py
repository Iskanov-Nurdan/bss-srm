from django.apps import AppConfig


class EducationConfig(AppConfig):
    name = "apps.education"
    label = "education"

    def ready(self):
        from apps.directory.references import register_person_reference

        from .models import Student

        register_person_reference(Student, "person")
