-- Rol de mínimo privilegio para FastAPI (separado del dueño del esquema, que ejecuta migraciones e importador).
-- Ejecutar como el dueño de las tablas, después de `alembic upgrade head`, con psql:
--   psql "$ADMIN_URL" -v ON_ERROR_STOP=1 -v clave="$USFQ_API_DB_PASSWORD" -f persistence/sql/rol_api.sql
-- Luego la API usa USFQ_DATABASE_URL=postgresql+psycopg://usfq_api:<clave>@host/db.
-- Es idempotente. Si una migración nueva agrega tablas, vuelve a ejecutarlo y amplía las listas de abajo.
--
-- Qué puede hacer: leer el catálogo publicado y leer/escribir solo las tablas de usuarios, sesiones,
-- progreso, preferencias y horarios guardados. Qué NO puede: DDL (CREATE/ALTER/DROP), TRUNCATE,
-- escribir el catálogo, las importaciones ni alembic_version, ni crear roles o bases.

SELECT format('CREATE ROLE usfq_api LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION',
              :'clave')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'usfq_api') \gexec
SELECT format('ALTER ROLE usfq_api PASSWORD %L', :'clave') \gexec

ALTER ROLE usfq_api SET statement_timeout = '30s';
ALTER ROLE usfq_api SET idle_in_transaction_session_timeout = '60s';
ALTER ROLE usfq_api CONNECTION LIMIT 40;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM usfq_api;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM usfq_api;
REVOKE CREATE ON SCHEMA public FROM usfq_api;
GRANT USAGE ON SCHEMA public TO usfq_api;

-- Catálogo publicado: solo lectura.
GRANT SELECT ON TABLE academic_term, career, catalog_snapshot, course_equivalence, curriculum_course,
    curriculum_snapshot, meeting, offering, offering_instructor, offering_link, offering_relation,
    offering_restriction, requirement_alternative, requirement_group
    TO usfq_api;

-- Datos de usuario: lectura y escritura de filas (sin TRUNCATE, REFERENCES ni TRIGGER).
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE app_user, user_session, login_attempt, user_profile,
    user_passed_course, user_equivalence, user_preference, saved_schedule, saved_schedule_offering
    TO usfq_api;

-- Plataforma (migración 0007): solo si ya está aplicada. La API no puede conceder administración
-- (app_role es de solo lectura) ni borrar o cambiar la auditoría (admin_audit: leer y añadir).
DO $$
BEGIN
    IF to_regclass('career_plan') IS NOT NULL THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE user_recovery, user_recovery_code, career_plan TO usfq_api;
        GRANT SELECT, INSERT, UPDATE ON TABLE feedback_report TO usfq_api;
        GRANT SELECT ON TABLE app_role TO usfq_api;
        GRANT SELECT, INSERT ON TABLE admin_audit TO usfq_api;
        EXECUTE 'GRANT USAGE ON SEQUENCE ' || pg_get_serial_sequence('feedback_report', 'id') || ', '
             || pg_get_serial_sequence('admin_audit', 'id') || ' TO usfq_api';
        GRANT EXECUTE ON FUNCTION usfq_publicar_snapshot(bigint, uuid), usfq_admin_fallos_importacion(uuid) TO usfq_api;
    END IF;
END $$;

DO $$
BEGIN
    IF to_regclass('schedule_share') IS NOT NULL THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON schedule_share, daily_activity TO usfq_api;
    END IF;
END $$;

DO $$
BEGIN
    IF to_regclass('semester_workspace') IS NOT NULL THEN
        GRANT SELECT, INSERT, UPDATE ON semester_workspace TO usfq_api;
    END IF;
    IF to_regclass('profile_dual') IS NOT NULL THEN
        GRANT SELECT, INSERT, UPDATE ON profile_dual TO usfq_api;
    END IF;
    IF to_regclass('schedule_dual') IS NOT NULL THEN
        GRANT SELECT, INSERT ON schedule_dual TO usfq_api;
    END IF;
    IF to_regclass('schedule_simulation') IS NOT NULL THEN
        GRANT SELECT, INSERT ON schedule_simulation TO usfq_api;
    END IF;
END $$;
