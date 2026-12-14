from django.db import migrations

# Проведённая запись не меняется и не удаляется. Единственное допустимое изменение —
# переход posted -> reversed (меняются только status и updated_at).
SQL = """
CREATE OR REPLACE FUNCTION finance_forbid_posted_mutation() RETURNS trigger AS $$
DECLARE
    probe record;
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status <> 'draft' AND OLD.status <> 'pending' AND OLD.status <> 'cancelled' THEN
            RAISE EXCEPTION 'immutable_record: % % is posted', TG_TABLE_NAME, OLD.id;
        END IF;
        RETURN OLD;
    END IF;
    IF OLD.status IN ('posted', 'reversed') THEN
        IF OLD.status = 'posted' AND NEW.status = 'reversed' THEN
            probe := NEW;
            probe.status := OLD.status;
            probe.updated_at := OLD.updated_at;
            IF probe IS DISTINCT FROM OLD THEN
                RAISE EXCEPTION 'immutable_record: % % may only change status', TG_TABLE_NAME, OLD.id;
            END IF;
            RETURN NEW;
        END IF;
        RAISE EXCEPTION 'immutable_record: % % is posted', TG_TABLE_NAME, OLD.id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER finance_transaction_immutable BEFORE UPDATE OR DELETE ON finance_transaction
    FOR EACH ROW EXECUTE FUNCTION finance_forbid_posted_mutation();
CREATE TRIGGER finance_payment_immutable BEFORE UPDATE OR DELETE ON finance_payment
    FOR EACH ROW EXECUTE FUNCTION finance_forbid_posted_mutation();
"""
REVERSE = """
DROP TRIGGER IF EXISTS finance_payment_immutable ON finance_payment;
DROP TRIGGER IF EXISTS finance_transaction_immutable ON finance_transaction;
DROP FUNCTION IF EXISTS finance_forbid_posted_mutation();
"""


class Migration(migrations.Migration):
    dependencies = [("finance", "0001_initial")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
