from django.db import migrations

SQL = """
CREATE OR REPLACE FUNCTION forbid_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Table % is append-only', TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER taskhistory_immutable BEFORE UPDATE OR DELETE ON tasks_taskhistory
    FOR EACH ROW EXECUTE FUNCTION forbid_mutation();
"""
REVERSE = """
DROP TRIGGER IF EXISTS taskhistory_immutable ON tasks_taskhistory;
"""


class Migration(migrations.Migration):
    dependencies = [("tasks", "0002_initial")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
