"""Registro privado del semestre con control de revisión."""
from alembic import op

revision = "0010_semestre"
down_revision = "0009_simulaciones"
branch_labels = depends_on = None


def upgrade():
    op.execute("""CREATE TABLE semester_workspace (
      user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
      term_id text NOT NULL,
      revision bigint NOT NULL CHECK (revision > 0),
      data jsonb NOT NULL CHECK (jsonb_typeof(data) = 'object'),
      PRIMARY KEY (user_id, term_id)
    )""")
    op.execute("ALTER TABLE semester_workspace ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON semester_workspace FROM PUBLIC")
    op.execute("""CREATE POLICY usfq_roles_de_aplicacion ON semester_workspace
      USING (current_user IN ('usfq_schedule_api','usfq_api'))
      WITH CHECK (current_user IN ('usfq_schedule_api','usfq_api'))""")
    op.execute("""DO $$
    DECLARE r text;
    BEGIN
      FOR r IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','usfq_schedule_api','usfq_api')
      LOOP
        EXECUTE format('REVOKE ALL ON semester_workspace FROM %I', r);
        IF r IN ('usfq_schedule_api','usfq_api') THEN
          EXECUTE format('GRANT SELECT, INSERT, UPDATE ON semester_workspace TO %I', r);
        END IF;
      END LOOP;
    END $$""")


def downgrade():
    op.execute("DROP TABLE semester_workspace")
