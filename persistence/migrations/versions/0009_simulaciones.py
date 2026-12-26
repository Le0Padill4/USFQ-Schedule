"""Identificar hipótesis de cupo sin modificar un horario anterior."""
from alembic import op

revision = "0009_simulaciones"
down_revision = "0008_enlaces_actividad"
branch_labels = depends_on = None


def upgrade():
    op.execute("""CREATE TABLE schedule_simulation (
      schedule_id uuid PRIMARY KEY REFERENCES saved_schedule(id) ON DELETE CASCADE
    )""")
    op.execute("ALTER TABLE schedule_simulation ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON schedule_simulation FROM PUBLIC")
    op.execute("""CREATE POLICY usfq_roles_de_aplicacion ON schedule_simulation
      USING (current_user IN ('usfq_schedule_api','usfq_api'))
      WITH CHECK (current_user IN ('usfq_schedule_api','usfq_api'))""")
    op.execute("""DO $$
    DECLARE r text;
    BEGIN
      FOR r IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','usfq_schedule_api','usfq_api')
      LOOP
        EXECUTE format('REVOKE ALL ON schedule_simulation FROM %I', r);
        IF r IN ('usfq_schedule_api','usfq_api') THEN
          EXECUTE format('GRANT SELECT, INSERT ON schedule_simulation TO %I', r);
        END IF;
      END LOOP;
    END $$""")


def downgrade():
    op.execute("DROP TABLE schedule_simulation")
