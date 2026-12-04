"""Persistent demo users, session ownership and academic profile."""
from alembic import op
revision = '0004_users'
down_revision = '0003_import_failure'
branch_labels = None
depends_on = None

def upgrade():
    for sql in (
        "CREATE TABLE app_user (id uuid PRIMARY KEY, username text NOT NULL UNIQUE, password_hash text NOT NULL, created_at timestamptz NOT NULL DEFAULT now())",
        "CREATE TABLE user_profile (user_id uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE, nickname text NOT NULL, curriculum_id bigint, career_code text, english_exempt_level smallint NOT NULL DEFAULT 0 CHECK(english_exempt_level BETWEEN 0 AND 7), postgrad_exemption boolean NOT NULL DEFAULT false, class_standing text, onboarding_completed boolean NOT NULL DEFAULT false, CHECK ((curriculum_id IS NULL) = (career_code IS NULL)), FOREIGN KEY(curriculum_id,career_code) REFERENCES career(snapshot_id,code))",
        "CREATE TABLE user_session (token_hash text PRIMARY KEY, user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE, csrf text NOT NULL, expires_at timestamptz NOT NULL, created_at timestamptz NOT NULL DEFAULT now())",
        "CREATE INDEX user_session_expiry ON user_session(expires_at)",
        "CREATE TABLE login_attempt (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, scope_hash text NOT NULL, attempted_at timestamptz NOT NULL DEFAULT now())",
        "CREATE INDEX login_attempt_window ON login_attempt(scope_hash,attempted_at)",
        "CREATE TABLE user_passed_course (user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE, course_code text NOT NULL, PRIMARY KEY(user_id,course_code))",
        "CREATE TABLE user_equivalence (user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE, course_code text NOT NULL, description text NOT NULL, PRIMARY KEY(user_id,course_code))",
        "CREATE TABLE user_preference (user_id uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE, data jsonb NOT NULL CHECK(jsonb_typeof(data)='object'))",
        "CREATE TABLE saved_schedule (id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE, snapshot_id bigint NOT NULL REFERENCES catalog_snapshot(id), name text NOT NULL, origin text NOT NULL CHECK(origin IN ('manual','generado')), score integer, created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(id,snapshot_id))",
        "CREATE TABLE saved_schedule_offering (schedule_id uuid NOT NULL, snapshot_id bigint NOT NULL, nrc text NOT NULL, PRIMARY KEY(schedule_id,nrc), FOREIGN KEY(schedule_id,snapshot_id) REFERENCES saved_schedule(id,snapshot_id) ON DELETE CASCADE, FOREIGN KEY(snapshot_id,nrc) REFERENCES offering(snapshot_id,nrc))",
    ): op.execute(sql)

def downgrade():
    for table in ('saved_schedule_offering','saved_schedule','user_preference','user_equivalence','user_passed_course','login_attempt','user_session','user_profile','app_user'):
        op.execute('DROP TABLE '+table)
