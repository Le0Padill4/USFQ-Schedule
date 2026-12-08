"""Create a minimal versioned offering catalog foundation.

Revision ID: 0001_catalog_foundation
"""
from alembic import op

revision = "0001_catalog_foundation"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""CREATE TABLE academic_term (
        id text PRIMARY KEY CHECK (id <> '' AND id = btrim(id))
    )""")
    op.execute("""CREATE TABLE catalog_snapshot (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        term_id text NOT NULL REFERENCES academic_term(id),
        source text NOT NULL CHECK (source <> ''),
        digest text NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
        created_at timestamptz NOT NULL DEFAULT now(),
        status text NOT NULL DEFAULT 'staged' CHECK (status IN ('staged','published','retired')),
        UNIQUE (id, term_id), UNIQUE (term_id, source, digest)
    )""")
    op.execute("CREATE UNIQUE INDEX one_published_catalog_per_term ON catalog_snapshot(term_id) WHERE status = 'published'")
    op.execute("""CREATE TABLE offering (
        snapshot_id bigint NOT NULL, term_id text NOT NULL,
        nrc text NOT NULL CHECK (nrc <> '' AND nrc = btrim(nrc)),
        course_code text NOT NULL CHECK (course_code <> ''),
        raw jsonb NOT NULL CHECK (jsonb_typeof(raw) = 'object'),
        PRIMARY KEY (snapshot_id,nrc),
        FOREIGN KEY (snapshot_id,term_id) REFERENCES catalog_snapshot(id,term_id)
    )""")
    op.execute("CREATE INDEX offering_course_lookup ON offering(snapshot_id,course_code)")
    op.execute("""CREATE TABLE meeting (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        snapshot_id bigint NOT NULL, nrc text NOT NULL,
        day smallint NOT NULL CHECK (day BETWEEN 0 AND 6),
        start_minute smallint NOT NULL, end_minute smallint NOT NULL,
        CHECK (start_minute >= 0 AND start_minute < end_minute AND end_minute <= 1440),
        FOREIGN KEY (snapshot_id,nrc) REFERENCES offering(snapshot_id,nrc) ON DELETE CASCADE
    )""")
    op.execute("""CREATE TABLE offering_instructor (
        snapshot_id bigint NOT NULL, nrc text NOT NULL,
        position smallint NOT NULL CHECK (position > 0), label text NOT NULL CHECK (label <> ''),
        PRIMARY KEY (snapshot_id,nrc,position),
        FOREIGN KEY (snapshot_id,nrc) REFERENCES offering(snapshot_id,nrc) ON DELETE CASCADE
    )""")

def downgrade():
    for table in ('offering_instructor','meeting','offering','catalog_snapshot','academic_term'):
        op.execute('DROP TABLE ' + table)
