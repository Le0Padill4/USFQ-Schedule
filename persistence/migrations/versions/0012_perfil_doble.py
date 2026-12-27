"""Segunda carrera opcional del perfil e historial de aprobadas por pareja."""
from alembic import op

revision = "0012_perfil_doble"
down_revision = "0011_horario_doble"
branch_labels = depends_on = None


def upgrade():
    op.execute("""CREATE TABLE profile_dual (
      user_id uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
      revision bigint NOT NULL CHECK (revision > 0),
      second_career text CHECK (second_career ~ '^[0-9][A-Z0-9]{2,5}$'),
      history jsonb NOT NULL CHECK (jsonb_typeof(history) = 'object')
    )""")
    op.execute("ALTER TABLE profile_dual ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON profile_dual FROM PUBLIC")
    op.execute("""CREATE POLICY usfq_roles_de_aplicacion ON profile_dual
      USING (current_user IN ('usfq_schedule_api','usfq_api'))
      WITH CHECK (current_user IN ('usfq_schedule_api','usfq_api'))""")
    op.execute("""DO $$
    DECLARE r text;
    BEGIN
      FOR r IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','usfq_schedule_api','usfq_api')
      LOOP
        EXECUTE format('REVOKE ALL ON profile_dual FROM %I', r);
        IF r IN ('usfq_schedule_api','usfq_api') THEN
          EXECUTE format('GRANT SELECT, INSERT, UPDATE ON profile_dual TO %I', r);
        END IF;
      END LOOP;
    END $$""")


def downgrade():
    op.execute("DROP TABLE profile_dual")
