"""Add relational curriculum, catalog detail and import provenance."""
from alembic import op
revision = '0002_catalog_structure'
down_revision = '0001_catalog_foundation'
branch_labels = None
depends_on = None

def upgrade():
    for sql in (
        "CREATE TABLE curriculum_snapshot (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, digest text NOT NULL UNIQUE, raw jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now())",
        "CREATE TABLE career (snapshot_id bigint NOT NULL REFERENCES curriculum_snapshot(id), code text NOT NULL, title text NOT NULL, modality text NOT NULL, PRIMARY KEY(snapshot_id,code))",
        "CREATE TABLE curriculum_course (snapshot_id bigint NOT NULL, career_code text NOT NULL, code text NOT NULL, name text NOT NULL, credits integer NOT NULL CHECK(credits>=0), semester text NOT NULL, requirement text, placeholder boolean NOT NULL DEFAULT false, PRIMARY KEY(snapshot_id,career_code,code), FOREIGN KEY(snapshot_id,career_code) REFERENCES career(snapshot_id,code))",
        "CREATE TABLE requirement_group (snapshot_id bigint NOT NULL,career_code text NOT NULL,course_code text NOT NULL,position integer NOT NULL CHECK(position>0),PRIMARY KEY(snapshot_id,career_code,course_code,position),FOREIGN KEY(snapshot_id,career_code,course_code) REFERENCES curriculum_course(snapshot_id,career_code,code))",
        "CREATE TABLE requirement_alternative (snapshot_id bigint NOT NULL,career_code text NOT NULL,course_code text NOT NULL,group_position integer NOT NULL,position integer NOT NULL CHECK(position>0),code text NOT NULL,PRIMARY KEY(snapshot_id,career_code,course_code,group_position,position),FOREIGN KEY(snapshot_id,career_code,course_code,group_position) REFERENCES requirement_group(snapshot_id,career_code,course_code,position))",
        "CREATE TABLE course_equivalence (snapshot_id bigint NOT NULL, career_code text NOT NULL, course_code text NOT NULL, equivalent_code text NOT NULL, source text NOT NULL CHECK(source<>''), PRIMARY KEY(snapshot_id,career_code,course_code,equivalent_code), FOREIGN KEY(snapshot_id,career_code,course_code) REFERENCES curriculum_course(snapshot_id,career_code,code))",
        "ALTER TABLE catalog_snapshot ADD COLUMN curriculum_id bigint REFERENCES curriculum_snapshot(id), ADD COLUMN raw jsonb",
        "ALTER TABLE offering ADD COLUMN credits integer CHECK(credits>=0), ADD COLUMN capacity integer CHECK(capacity>=0), ADD COLUMN enrolled integer CHECK(enrolled>=0), ADD COLUMN component text, ADD COLUMN link_raw text, ADD COLUMN meeting_state text NOT NULL DEFAULT 'unknown' CHECK(meeting_state IN ('known','unknown')), ADD COLUMN restriction_state text NOT NULL DEFAULT 'unknown' CHECK(restriction_state IN ('known','unknown'))",
        "CREATE TABLE offering_link (snapshot_id bigint NOT NULL,nrc text NOT NULL,position integer NOT NULL,code text NOT NULL,PRIMARY KEY(snapshot_id,nrc,position), UNIQUE(snapshot_id,nrc,code),FOREIGN KEY(snapshot_id,nrc) REFERENCES offering(snapshot_id,nrc) ON DELETE CASCADE)",
        "CREATE INDEX offering_link_lookup ON offering_link(snapshot_id,code)",
        "CREATE TABLE offering_restriction (snapshot_id bigint NOT NULL,nrc text NOT NULL,kind text NOT NULL,position integer NOT NULL,value text NOT NULL,PRIMARY KEY(snapshot_id,nrc,kind,position),FOREIGN KEY(snapshot_id,nrc) REFERENCES offering(snapshot_id,nrc) ON DELETE CASCADE)",
        "CREATE TABLE offering_relation (snapshot_id bigint NOT NULL, nrc text NOT NULL, related_nrc text NOT NULL, source text NOT NULL CHECK(source<>''), interpretation text NOT NULL CHECK(interpretation IN ('verified','observed')), CHECK(nrc<>related_nrc), PRIMARY KEY(snapshot_id,nrc,related_nrc), FOREIGN KEY(snapshot_id,nrc) REFERENCES offering(snapshot_id,nrc), FOREIGN KEY(snapshot_id,related_nrc) REFERENCES offering(snapshot_id,nrc))",
        "CREATE TABLE import_run (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, snapshot_id bigint NOT NULL REFERENCES catalog_snapshot(id), source text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), offering_count integer NOT NULL CHECK(offering_count>0))",
    ): op.execute(sql)

def downgrade():
    for sql in (
        'DROP TABLE import_run', 'DROP TABLE offering_relation', 'DROP TABLE offering_restriction', 'DROP TABLE offering_link',
        'ALTER TABLE offering DROP COLUMN restriction_state, DROP COLUMN meeting_state, DROP COLUMN link_raw, DROP COLUMN component, DROP COLUMN enrolled, DROP COLUMN capacity, DROP COLUMN credits',
        'ALTER TABLE catalog_snapshot DROP COLUMN raw, DROP COLUMN curriculum_id',
        'DROP TABLE course_equivalence', 'DROP TABLE requirement_alternative', 'DROP TABLE requirement_group', 'DROP TABLE curriculum_course', 'DROP TABLE career', 'DROP TABLE curriculum_snapshot',
    ): op.execute(sql)
