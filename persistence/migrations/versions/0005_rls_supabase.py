"""Row Level Security y cierre de la Data API de Supabase sobre las tablas de la aplicación.

Supabase expone el esquema ``public`` por PostgREST a los roles ``anon`` y ``authenticated`` y les
concede privilegios por defecto sobre las tablas nuevas. USFQ Schedule no usa esa API: toda lectura y
escritura pasa por FastAPI. Esta migración:

1. Activa RLS en todas las tablas del esquema que pertenecen a quien migra.
2. Crea en cada tabla una política que admite a cualquier rol **salvo** ``anon`` y ``authenticated``.
   El acceso real lo siguen decidiendo los GRANT de mínimo privilegio (``usfq_api``,
   ``usfq_importador``, ``usfq_mcp_lectura``); la política es una segunda barrera si alguien vuelve a
   conceder privilegios a la Data API.
3. Si existen ``anon`` y ``authenticated`` (Supabase), les revoca todo y retira los privilegios por
   defecto sobre tablas y secuencias futuras.

No cambia datos ni la autorización del backend (el aislamiento entre usuarios sigue en FastAPI).
El dueño de las tablas (migraciones e importador con el dueño) no está sujeto a RLS.
PostgreSQL sin Supabase (CI, Compose) no tiene esos roles: los pasos 1 y 2 se aplican igual.
Rollback: ``alembic downgrade 0004_users`` desactiva RLS y borra las políticas; **no** vuelve a
conceder privilegios a ``anon``/``authenticated`` (ver docs/despliegue.md).
"""
from alembic import op

revision = '0005_rls_supabase'
down_revision = '0004_users'
branch_labels = None
depends_on = None

POLITICA = 'usfq_roles_de_aplicacion'
ROLES_DATA_API = ('anon', 'authenticated')

# Sin format('%I'): los signos % atraviesan el compilador de SQLAlchemy; quote_ident es equivalente.
ENDURECER = f"""
DO $$
DECLARE
    t record;
    rol text;
    esquema text := quote_ident(current_schema());
    tabla text;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = current_schema() AND tableowner = current_user LOOP
        tabla := esquema || '.' || quote_ident(t.tablename);
        EXECUTE 'ALTER TABLE ' || tabla || ' ENABLE ROW LEVEL SECURITY';
        EXECUTE 'DROP POLICY IF EXISTS {POLITICA} ON ' || tabla;
        EXECUTE 'CREATE POLICY {POLITICA} ON ' || tabla || ' FOR ALL TO PUBLIC '
             || 'USING (current_user NOT IN (''anon'', ''authenticated'')) '
             || 'WITH CHECK (current_user NOT IN (''anon'', ''authenticated''))';
    END LOOP;
    FOREACH rol IN ARRAY ARRAY{list(ROLES_DATA_API)!r}::text[] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = rol) THEN
            EXECUTE 'REVOKE ALL ON ALL TABLES IN SCHEMA ' || esquema || ' FROM ' || quote_ident(rol);
            EXECUTE 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA ' || esquema || ' FROM ' || quote_ident(rol);
            EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA ' || esquema || ' REVOKE ALL ON TABLES FROM ' || quote_ident(rol);
            EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA ' || esquema || ' REVOKE ALL ON SEQUENCES FROM ' || quote_ident(rol);
        END IF;
    END LOOP;
END $$;
"""

DESHACER = f"""
DO $$
DECLARE
    t record;
    tabla text;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = current_schema() AND tableowner = current_user LOOP
        tabla := quote_ident(current_schema()) || '.' || quote_ident(t.tablename);
        EXECUTE 'DROP POLICY IF EXISTS {POLITICA} ON ' || tabla;
        EXECUTE 'ALTER TABLE ' || tabla || ' DISABLE ROW LEVEL SECURITY';
    END LOOP;
END $$;
"""


def upgrade():
    op.execute(ENDURECER)


def downgrade():
    op.execute(DESHACER)
