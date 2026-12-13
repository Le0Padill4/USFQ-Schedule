"""Huella de la oferta por snapshot, para reconocer snapshots con la misma oferta.

Republicar solo las mallas (``import_cli --reutilizar-oferta-publicada``) crea un
snapshot nuevo con la oferta idéntica. Sin esta huella, todos los horarios
guardados del snapshot anterior pasarían a "históricos" aunque sus NRC sigan
publicados. ``offer_digest`` es una columna generada (md5 del JSON de la oferta,
no es un control de seguridad): PostgreSQL la calcula para filas nuevas y
existentes, sin cambios en el importador.
"""
from alembic import op

revision = '0006_oferta_equivalente'
down_revision = '0005_rls_supabase'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE catalog_snapshot ADD COLUMN offer_digest text GENERATED ALWAYS AS (md5(raw::text)) STORED")
    op.execute("CREATE INDEX catalog_snapshot_offer_digest ON catalog_snapshot(term_id, source, offer_digest)")


def downgrade():
    op.execute("DROP INDEX IF EXISTS catalog_snapshot_offer_digest")
    op.execute("ALTER TABLE catalog_snapshot DROP COLUMN IF EXISTS offer_digest")
