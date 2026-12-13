-- Rollback de los roles de mínimo privilegio (usfq_api, usfq_importador, usfq_mcp_lectura).
-- Uso, como el dueño de las tablas y SOLO después de volver a apuntar la API, el importador y el MCP
-- al rol anterior (y de desplegar ese cambio):
--   psql "$ADMIN_URL" -v ON_ERROR_STOP=1 -f persistence/sql/rollback_roles.sql
-- No borra datos ni tablas: retira privilegios y elimina los roles. Las sesiones abiertas con esos
-- roles se cierran primero. Es idempotente.

SELECT pg_terminate_backend(pid) FROM pg_stat_activity
 WHERE usename IN ('usfq_api', 'usfq_importador', 'usfq_mcp_lectura') AND pid <> pg_backend_pid();

DO $$
DECLARE rol text;
BEGIN
    FOREACH rol IN ARRAY ARRAY['usfq_api', 'usfq_importador', 'usfq_mcp_lectura'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = rol) THEN
            EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM %I', rol);
            EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM %I', rol);
            EXECUTE format('REVOKE ALL ON SCHEMA public FROM %I', rol);
            EXECUTE format('DROP OWNED BY %I', rol);  -- solo privilegios: estos roles no son dueños de objetos
            EXECUTE format('DROP ROLE %I', rol);
        END IF;
    END LOOP;
END $$;
