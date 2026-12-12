import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0008_backfill_person"), ("directory", "0001_initial")]
    operations = [
        migrations.AlterField(
            model_name="user",
            name="person",
            field=models.ForeignKey(
                editable=False,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="accounts",
                to="directory.person",
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(
                fields=("person", "account_type"), name="uniq_person_account_type"
            ),
        ),
    ]
