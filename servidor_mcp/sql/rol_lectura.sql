-- Rol de solo lectura del MCP (R24). Lo aplica I2, dueño de la base, después de `alembic upgrade head`.
-- No es una migración: no cambia el esquema ni toca las tablas de usuarios.
--
--   psql "$URL_ADMIN" -v ON_ERROR_STOP=1 -v clave="$USFQ_MCP_DB_PASSWORD" -f servidor_mcp/sql/rol_lectura.sql
--
-- La contraseña se pasa como variable de psql; no se guarda en el repositorio.

SELECT format('CREATE ROLE usfq_mcp_lectura LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION',
              :'clave')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'usfq_mcp_lectura') \gexec

ALTER ROLE usfq_mcp_lectura SET default_transaction_read_only = on;
ALTER ROLE usfq_mcp_lectura SET statement_timeout = '10s';
ALTER ROLE usfq_mcp_lectura CONNECTION LIMIT 8;

-- Nada por defecto en las tablas existentes (por si alguien otorgó permisos de más).
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM usfq_mcp_lectura;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM usfq_mcp_lectura;
REVOKE CREATE ON SCHEMA public FROM usfq_mcp_lectura;
GRANT USAGE ON SCHEMA public TO usfq_mcp_lectura;

-- Lo único que necesita CatalogRepository.service_catalog: el catálogo publicado.
GRANT SELECT ON TABLE catalog_snapshot, curriculum_snapshot TO usfq_mcp_lectura;
