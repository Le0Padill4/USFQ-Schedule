-- Rol del importador académico (separado de migraciones, API y MCP).
-- Ejecutar como el dueño de las tablas, después de `alembic upgrade head`:
--   psql "$ADMIN_URL" -v ON_ERROR_STOP=1 -v clave="$USFQ_IMPORTER_DB_PASSWORD" -f persistence/sql/rol_importador.sql
-- Luego: USFQ_DATABASE_URL=postgresql+psycopg://usfq_importador:<clave>@host/db python -m persistence.import_cli ...
-- Idempotente. En Supabase, por el pooler el usuario se escribe usfq_importador.<ref-del-proyecto>.
--
-- Puede: leer y escribir el catálogo (snapshots, mallas, oferta, importaciones y fallos de importación).
-- No puede: DDL, TRUNCATE, leer o escribir usuarios, sesiones, progreso, preferencias u horarios guardados,
-- ni tocar alembic_version. De los perfiles solo lee la columna career_code (qué carreras están en uso).

SELECT format('CREATE ROLE usfq_importador LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION',
              :'clave')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'usfq_importador') \gexec
SELECT format('ALTER ROLE usfq_importador PASSWORD %L', :'clave') \gexec

ALTER ROLE usfq_importador SET statement_timeout = '120s';
ALTER ROLE usfq_importador SET idle_in_transaction_session_timeout = '60s';
ALTER ROLE usfq_importador CONNECTION LIMIT 2;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM usfq_importador;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM usfq_importador;
REVOKE CREATE ON SCHEMA public FROM usfq_importador;
GRANT USAGE ON SCHEMA public TO usfq_importador;

GRANT SELECT, INSERT, UPDATE ON TABLE academic_term, career, catalog_snapshot, course_equivalence,
    curriculum_course, curriculum_snapshot, meeting, offering, offering_instructor, offering_link,
    offering_relation, offering_restriction, requirement_alternative, requirement_group, import_run
    TO usfq_importador;
GRANT INSERT ON TABLE import_failure TO usfq_importador;
-- Solo la columna career_code (sin user_id ni otros datos): el importador rechaza un catálogo que
-- quite una carrera elegida por algún usuario (CARRERA_EN_USO). Sin este permiso la importación falla.
GRANT SELECT (career_code) ON TABLE user_profile TO usfq_importador;
-- Las columnas identity usan secuencias propias de cada tabla del catálogo.
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO usfq_importador;
REVOKE USAGE ON SEQUENCE login_attempt_id_seq FROM usfq_importador;
