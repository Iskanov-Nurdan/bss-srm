from django.db import migrations

SQL = """
CREATE OR REPLACE FUNCTION forbid_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Table % is append-only', TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER workflowevent_immutable BEFORE UPDATE OR DELETE ON workflow_workflowevent
    FOR EACH ROW EXECUTE FUNCTION forbid_mutation();
"""
REVERSE = "DROP TRIGGER IF EXISTS workflowevent_immutable ON workflow_workflowevent;"


class Migration(migrations.Migration):
    dependencies = [("workflow", "0001_initial")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
