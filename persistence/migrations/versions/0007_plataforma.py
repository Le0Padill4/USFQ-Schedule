"""Plataforma: recuperación de cuentas, planes de carrera, reportes, administración y auditoría.

Tablas nuevas (todas con RLS, como las de la 0005):

- ``user_recovery`` y ``user_recovery_code``: códigos de recuperación de un solo uso (hash Argon2).
  El canal queda **verificado** cuando el estudiante vuelve a escribir uno de los códigos.
- ``career_plan``: planes de carrera (escenarios) del estudiante.
- ``feedback_report``: reportes de errores de materias, requisitos, horarios o experiencia.
- ``app_role``: quién es administrador. **Solo** el dueño del esquema lo concede, con SQL; la API no
  puede escribir esta tabla, así que nadie se vuelve administrador desde la aplicación.
- ``admin_audit``: registro de cambios administrativos. La API solo puede añadir y leer filas.

Funciones ``SECURITY DEFINER`` (las ejecuta ``usfq_api`` sin recibir privilegios sobre el catálogo):

- ``usfq_publicar_snapshot(snapshot, actor)``: cambia el snapshot publicado de un período a otro ya
  validado (publicado o retirado). Exige que el actor sea administrador, toma el mismo bloqueo que el
  importador, rechaza el cambio si algún estudiante quedaría con una carrera que no existe en ese
  catálogo y lo deja auditado. No borra nada: el anterior pasa a ``retired``.
- ``usfq_admin_fallos_importacion(actor)``: conteo de fallos de importación, solo para administradores
  (la API sigue sin poder leer ``import_failure``).

Si el rol ``usfq_api`` existe, recibe aquí sus permisos sobre lo nuevo; si no (CI, Compose), se omite.
Rollback: ``alembic downgrade 0006_oferta_equivalente`` borra estas tablas y funciones (y sus datos).
"""
from alembic import op

revision = '0007_plataforma'
down_revision = '0006_oferta_equivalente'
branch_labels = None
depends_on = None

POLITICA = 'usfq_roles_de_aplicacion'
TABLAS = ('user_recovery', 'user_recovery_code', 'career_plan', 'feedback_report', 'app_role', 'admin_audit')

CREAR = (
    "CREATE TABLE user_recovery (user_id uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE, "
    "created_at timestamptz NOT NULL DEFAULT now(), confirmed_at timestamptz)",
    "CREATE TABLE user_recovery_code (user_id uuid NOT NULL REFERENCES user_recovery(user_id) ON DELETE CASCADE, "
    "position smallint NOT NULL CHECK (position BETWEEN 1 AND 10), code_hash text NOT NULL, used_at timestamptz, "
    "PRIMARY KEY (user_id, position))",
    "CREATE TABLE career_plan (id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE, "
    "name text NOT NULL CHECK (length(name) BETWEEN 1 AND 60), career_code text NOT NULL CHECK (career_code <> ''), "
    "data jsonb NOT NULL CHECK (jsonb_typeof(data) = 'object' AND pg_column_size(data) <= 65536), "
    "created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now())",
    "CREATE INDEX career_plan_user ON career_plan(user_id, updated_at DESC)",
    "CREATE TABLE feedback_report (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, "
    "user_id uuid REFERENCES app_user(id) ON DELETE SET NULL, "
    "kind text NOT NULL CHECK (kind IN ('materia','requisito','horario','experiencia','otro')), "
    "career_code text CHECK (career_code IS NULL OR length(career_code) <= 10), "
    "course_code text CHECK (course_code IS NULL OR length(course_code) <= 40), "
    "nrc text CHECK (nrc IS NULL OR length(nrc) <= 40), "
    "message text NOT NULL CHECK (length(message) BETWEEN 5 AND 1000), "
    "status text NOT NULL DEFAULT 'abierto' CHECK (status IN ('abierto','en_revision','resuelto','descartado')), "
    "admin_note text CHECK (admin_note IS NULL OR length(admin_note) <= 1000), "
    "created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now())",
    "CREATE INDEX feedback_report_status ON feedback_report(status, created_at DESC)",
    "CREATE INDEX feedback_report_user ON feedback_report(user_id)",
    "CREATE TABLE app_role (user_id uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE, "
    "role text NOT NULL CHECK (role IN ('admin')), granted_at timestamptz NOT NULL DEFAULT now())",
    "CREATE TABLE admin_audit (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, "
    "actor_id uuid REFERENCES app_user(id) ON DELETE SET NULL, actor_name text NOT NULL, "
    "action text NOT NULL CHECK (action <> ''), target text, detail jsonb NOT NULL DEFAULT '{}'::jsonb "
    "CHECK (jsonb_typeof(detail) = 'object'), created_at timestamptz NOT NULL DEFAULT now())",
    "CREATE INDEX admin_audit_created ON admin_audit(created_at DESC)",
)

PUBLICAR = """
CREATE FUNCTION usfq_publicar_snapshot(p_snapshot bigint, p_actor uuid) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = {esquema}, pg_temp AS $fn$
DECLARE
    v_nombre text;
    v_destino record;
    v_anterior bigint;
    v_digest_anterior text;
BEGIN
    SELECT u.username INTO v_nombre FROM app_user u JOIN app_role r ON r.user_id = u.id
     WHERE u.id = p_actor AND r.role = 'admin';
    IF v_nombre IS NULL THEN
        RAISE EXCEPTION 'NO_ADMIN' USING ERRCODE = '42501';
    END IF;
    SELECT id, term_id, source, status, curriculum_id, offer_digest INTO v_destino
      FROM catalog_snapshot WHERE id = p_snapshot;
    IF NOT FOUND OR v_destino.status NOT IN ('published', 'retired') THEN
        RAISE EXCEPTION 'SNAPSHOT_NO_PUBLICABLE' USING ERRCODE = '22023';
    END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(v_destino.term_id, 0));
    SELECT id, offer_digest INTO v_anterior, v_digest_anterior FROM catalog_snapshot
     WHERE term_id = v_destino.term_id AND status = 'published' FOR UPDATE;
    IF v_anterior = p_snapshot THEN
        RETURN v_anterior;
    END IF;
    IF EXISTS (SELECT 1 FROM user_profile p WHERE p.career_code IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM career c WHERE c.snapshot_id = v_destino.curriculum_id AND c.code = p.career_code)) THEN
        RAISE EXCEPTION 'CARRERA_EN_USO' USING ERRCODE = '23503';
    END IF;
    UPDATE catalog_snapshot SET status = 'retired' WHERE id = v_anterior;
    UPDATE catalog_snapshot SET status = 'published' WHERE id = p_snapshot;
    INSERT INTO admin_audit(actor_id, actor_name, action, target, detail)
    VALUES (p_actor, v_nombre, 'publicar_snapshot', p_snapshot::text,
            jsonb_build_object('anterior', v_anterior, 'periodo', v_destino.term_id,
                               'misma_oferta', v_digest_anterior IS NOT DISTINCT FROM v_destino.offer_digest));
    RETURN v_anterior;
END
$fn$
"""

FALLOS = """
CREATE FUNCTION usfq_admin_fallos_importacion(p_actor uuid)
RETURNS TABLE(categoria text, total bigint, ultimo timestamptz)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = {esquema}, pg_temp AS $fn$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM app_role WHERE user_id = p_actor AND role = 'admin') THEN
        RAISE EXCEPTION 'NO_ADMIN' USING ERRCODE = '42501';
    END IF;
    RETURN QUERY SELECT f.category, count(*), max(f.happened_at) FROM import_failure f GROUP BY f.category;
END
$fn$
"""

PERMISOS = f"""
DO $$
DECLARE
    t text;
    esquema text := quote_ident(current_schema());
BEGIN
    FOREACH t IN ARRAY ARRAY{list(TABLAS)!r}::text[] LOOP
        EXECUTE 'ALTER TABLE ' || esquema || '.' || quote_ident(t) || ' ENABLE ROW LEVEL SECURITY';
        EXECUTE 'CREATE POLICY {POLITICA} ON ' || esquema || '.' || quote_ident(t) || ' FOR ALL TO PUBLIC '
             || 'USING (current_user NOT IN (''anon'', ''authenticated'')) '
             || 'WITH CHECK (current_user NOT IN (''anon'', ''authenticated''))';
    END LOOP;
    EXECUTE 'REVOKE ALL ON FUNCTION ' || esquema || '.usfq_publicar_snapshot(bigint, uuid) FROM PUBLIC';
    EXECUTE 'REVOKE ALL ON FUNCTION ' || esquema || '.usfq_admin_fallos_importacion(uuid) FROM PUBLIC';
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'usfq_api') THEN
        EXECUTE 'GRANT SELECT, INSERT, UPDATE, DELETE ON ' || esquema || '.user_recovery, '
             || esquema || '.user_recovery_code, ' || esquema || '.career_plan TO usfq_api';
        EXECUTE 'GRANT SELECT, INSERT, UPDATE ON ' || esquema || '.feedback_report TO usfq_api';
        EXECUTE 'GRANT SELECT ON ' || esquema || '.app_role TO usfq_api';
        EXECUTE 'GRANT SELECT, INSERT ON ' || esquema || '.admin_audit TO usfq_api';
        EXECUTE 'GRANT USAGE ON SEQUENCE ' || pg_get_serial_sequence(esquema || '.feedback_report', 'id') || ', '
             || pg_get_serial_sequence(esquema || '.admin_audit', 'id') || ' TO usfq_api';
        EXECUTE 'GRANT EXECUTE ON FUNCTION ' || esquema || '.usfq_publicar_snapshot(bigint, uuid) TO usfq_api';
        EXECUTE 'GRANT EXECUTE ON FUNCTION ' || esquema || '.usfq_admin_fallos_importacion(uuid) TO usfq_api';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        FOREACH t IN ARRAY ARRAY{list(TABLAS)!r}::text[] LOOP
            EXECUTE 'REVOKE ALL ON ' || esquema || '.' || quote_ident(t) || ' FROM anon, authenticated';
        END LOOP;
        EXECUTE 'REVOKE ALL ON FUNCTION ' || esquema || '.usfq_publicar_snapshot(bigint, uuid) '
             || 'FROM anon, authenticated';
        EXECUTE 'REVOKE ALL ON FUNCTION ' || esquema || '.usfq_admin_fallos_importacion(uuid) FROM anon, authenticated';
    END IF;
END $$;
"""


def _esquema():
    if op.get_context().as_sql:  # `alembic upgrade --sql` solo imprime: se asume el esquema de Supabase
        return 'public'
    return op.get_bind().exec_driver_sql('SELECT quote_ident(current_schema())').scalar_one()


def upgrade():
    for sql in CREAR:
        op.execute(sql)
    esquema = _esquema()
    op.execute(PUBLICAR.replace('{esquema}', esquema))
    op.execute(FALLOS.replace('{esquema}', esquema))
    op.execute(PERMISOS)


def downgrade():
    op.execute('DROP FUNCTION IF EXISTS usfq_admin_fallos_importacion(uuid)')
    op.execute('DROP FUNCTION IF EXISTS usfq_publicar_snapshot(bigint, uuid)')
    for tabla in reversed(TABLAS):
        op.execute('DROP TABLE IF EXISTS ' + tabla)
