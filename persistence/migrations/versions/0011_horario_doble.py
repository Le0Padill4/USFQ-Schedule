"""Contexto opcional de doble carrera, asociado a un horario privado."""
from alembic import op

revision = "0011_horario_doble"
down_revision = "0010_semestre"
branch_labels = depends_on = None


def upgrade():
    op.execute("""CREATE TABLE schedule_dual (
      schedule_id uuid PRIMARY KEY REFERENCES saved_schedule(id) ON DELETE CASCADE,
      primary_career text NOT NULL CHECK (primary_career ~ '^[0-9][A-Z0-9]{2,5}$'),
      second_career text NOT NULL CHECK (second_career ~ '^[0-9][A-Z0-9]{2,5}$'),
      second_passed jsonb NOT NULL CHECK (jsonb_typeof(second_passed) = 'array'
                                          AND jsonb_array_length(second_passed) <= 300),
      CHECK (primary_career <> second_career)
    )""")
    op.execute("ALTER TABLE schedule_dual ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON schedule_dual FROM PUBLIC")
    op.execute("""CREATE POLICY usfq_roles_de_aplicacion ON schedule_dual
      USING (current_user IN ('usfq_schedule_api','usfq_api'))
      WITH CHECK (current_user IN ('usfq_schedule_api','usfq_api'))""")
    op.execute("""DO $$
    DECLARE r text;
    BEGIN
      FOR r IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','usfq_schedule_api','usfq_api')
      LOOP
        EXECUTE format('REVOKE ALL ON schedule_dual FROM %I', r);
        IF r IN ('usfq_schedule_api','usfq_api') THEN
          EXECUTE format('GRANT SELECT, INSERT ON schedule_dual TO %I', r);
        END IF;
      END LOOP;
    END $$""")


def downgrade():
    op.execute("DROP TABLE schedule_dual")
