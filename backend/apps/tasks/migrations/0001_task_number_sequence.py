from django.db import migrations


class Migration(migrations.Migration):
    """Последовательность для человекочитаемого номера задачи (T-123). Отдельная миграция до создания Task."""

    initial = True
    dependencies = []
    operations = [
        migrations.RunSQL(
            "CREATE SEQUENCE IF NOT EXISTS task_number_seq START 1",
            reverse_sql="DROP SEQUENCE IF EXISTS task_number_seq",
        )
    ]
