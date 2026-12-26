-- Ejecutar con psql -X -v ON_ERROR_STOP=1 sobre PostgreSQL local.
-- Solo se utilizan relaciones temporales. No se toca ningún horario de la aplicación.
BEGIN;
CREATE TEMP TABLE muestra_horarios (
    id uuid PRIMARY KEY, user_id uuid NOT NULL, created_at timestamptz NOT NULL,
    name text NOT NULL, snapshot_id bigint NOT NULL
) ON COMMIT DROP;
INSERT INTO muestra_horarios
SELECT gen_random_uuid(), lpad((i % 1000)::text, 32, '0')::uuid,
       now() - i * interval '1 minute', 'Sintético', 1 FROM generate_series(1, 20000) AS i;
ANALYZE muestra_horarios;
PREPARE listado_v3 AS
SELECT id, name, created_at FROM muestra_horarios
WHERE user_id = '00000000-0000-0000-0000-000000000001' ORDER BY created_at DESC;
EXPLAIN (ANALYZE, BUFFERS) EXECUTE listado_v3;
CREATE INDEX schedule_user_created ON muestra_horarios(user_id, created_at DESC);
EXPLAIN (ANALYZE, BUFFERS) EXECUTE listado_v3;
DEALLOCATE listado_v3;
ROLLBACK;
