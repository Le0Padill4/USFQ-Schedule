"""Compartición mínima, contadores diarios e índices para rutas frecuentes."""

from alembic import op

revision = "0008_enlaces_actividad"
down_revision = "0007_plataforma"
branch_labels = depends_on = None

INDICES = {
    "session_user_expiry": "user_session(user_id, expires_at)",
    "schedule_user_created": "saved_schedule(user_id, created_at DESC)",
    "schedule_snapshot": "saved_schedule(snapshot_id)",
    "schedule_offering_fk": "saved_schedule_offering(snapshot_id, nrc)",
    "profile_curriculum": "user_profile(curriculum_id, career_code)",
    "audit_actor": "admin_audit(actor_id)",
    "share_expiry": "schedule_share(expires_at)",
    "attempt_retention": "login_attempt(attempted_at)",
}


def upgrade():
    op.execute("""CREATE TABLE schedule_share(
        schedule_id uuid PRIMARY KEY REFERENCES saved_schedule(id) ON DELETE CASCADE,
        token_hash text UNIQUE NOT NULL CHECK(length(token_hash)=64),
        expires_at timestamptz NOT NULL)""")
    op.execute("""CREATE TABLE daily_activity(
        day date NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')::date,
        kind text NOT NULL CHECK(kind IN ('generar','gaston','plan','error')),
        requests bigint NOT NULL CHECK(requests>0), elapsed_ms bigint NOT NULL CHECK(elapsed_ms>=0),
        failures bigint NOT NULL CHECK(failures BETWEEN 0 AND requests), PRIMARY KEY(day,kind))""")
    for name, definition in INDICES.items():
        op.execute(f"CREATE INDEX {name} ON {definition}")
    for tabla in ("schedule_share", "daily_activity"):
        op.execute("ALTER TABLE " + tabla + " ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON " + tabla + " FROM PUBLIC")
        op.execute(f"""CREATE POLICY usfq_roles_de_aplicacion ON {tabla}
                   USING (current_user IN ('usfq_schedule_api','usfq_api'))
                   WITH CHECK (current_user IN ('usfq_schedule_api','usfq_api'))""")
    op.execute("""DO $$
        DECLARE rol text;
        BEGIN
            FOR rol IN SELECT rolname FROM pg_roles
                WHERE rolname IN ('anon','authenticated','usfq_schedule_api','usfq_api')
            LOOP
                EXECUTE format('REVOKE ALL ON daily_activity, schedule_share FROM %I', rol);
                IF rol IN ('usfq_schedule_api','usfq_api') THEN
                    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON daily_activity, schedule_share TO %I', rol);
                END IF;
            END LOOP;
        END $$""")


def downgrade():
    for name in reversed(INDICES):
        op.execute("DROP INDEX " + name)
    op.execute("DROP TABLE daily_activity")
    op.execute("DROP TABLE schedule_share")
