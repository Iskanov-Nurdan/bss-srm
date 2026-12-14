from django.db import migrations

SQL = """
CREATE OR REPLACE FUNCTION forbid_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Table % is append-only', TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER attendancemark_immutable BEFORE UPDATE OR DELETE ON timekeeping_attendancemark
    FOR EACH ROW EXECUTE FUNCTION forbid_mutation();
"""
REVERSE = "DROP TRIGGER IF EXISTS attendancemark_immutable ON timekeeping_attendancemark;"


class Migration(migrations.Migration):
    dependencies = [("timekeeping", "0001_initial")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
