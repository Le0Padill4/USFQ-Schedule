-- Ejecutar como dueño en el esquema de Schedule tras Alembic, con ON_ERROR_STOP.
-- Se requiere el parámetro psql clave solo al crear el rol. No imprimir ni guardar el valor.
\set ON_ERROR_STOP on
BEGIN;
SELECT current_schema() AS esquema \gset
DO $$
BEGIN
    IF (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON c.relnamespace=n.oid
        WHERE n.nspname=current_schema() AND c.relname IN ('catalog_snapshot','curriculum_snapshot')
        AND c.relrowsecurity) <> 2 THEN
        RAISE EXCEPTION 'El esquema debe contener las dos tablas de catálogo con RLS';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='usfq_mcp_lectura'
               AND (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication)) OR
       EXISTS (SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member
               WHERE r.rolname='usfq_mcp_lectura') THEN
        RAISE EXCEPTION 'El rol existente tiene privilegios adicionales';
    END IF;
END $$;
SELECT format('CREATE ROLE usfq_mcp_lectura LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION',
              :'clave')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'usfq_mcp_lectura') \gexec

ALTER ROLE usfq_mcp_lectura SET default_transaction_read_only = on;
ALTER ROLE usfq_mcp_lectura SET statement_timeout = '10s';
ALTER ROLE usfq_mcp_lectura CONNECTION LIMIT 8;
ALTER ROLE usfq_mcp_lectura SET search_path TO :"esquema";
REVOKE ALL ON ALL TABLES IN SCHEMA :"esquema" FROM usfq_mcp_lectura;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA :"esquema" FROM usfq_mcp_lectura;
REVOKE CREATE ON SCHEMA :"esquema" FROM usfq_mcp_lectura;
GRANT USAGE ON SCHEMA :"esquema" TO usfq_mcp_lectura;

-- La política permisiva de 0005 sigue vigente. Estas restricciones solo se aplican al MCP.
DROP POLICY IF EXISTS mcp_solo_publicados ON catalog_snapshot;
CREATE POLICY mcp_solo_publicados ON catalog_snapshot AS RESTRICTIVE
    FOR SELECT TO usfq_mcp_lectura USING (status='published');
DROP POLICY IF EXISTS mcp_solo_publicados ON curriculum_snapshot;
CREATE POLICY mcp_solo_publicados ON curriculum_snapshot AS RESTRICTIVE
    FOR SELECT TO usfq_mcp_lectura USING (EXISTS (
        SELECT 1 FROM catalog_snapshot cs WHERE cs.curriculum_id=curriculum_snapshot.id AND cs.status='published'
    ));
GRANT SELECT ON TABLE catalog_snapshot, curriculum_snapshot TO usfq_mcp_lectura;
COMMIT;
