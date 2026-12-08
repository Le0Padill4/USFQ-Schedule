"""Record failure category without recording input or exception text."""
from alembic import op
revision = '0003_import_failure'
down_revision = '0002_catalog_structure'
branch_labels = None
depends_on = None

def upgrade():
    op.execute("CREATE TABLE import_failure (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, happened_at timestamptz NOT NULL DEFAULT now(), category text NOT NULL CHECK(category IN ('validation','storage')))" )

def downgrade():
    op.execute('DROP TABLE import_failure')
