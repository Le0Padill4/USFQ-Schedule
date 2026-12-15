-- Verificación de producción antes y después de republicar las mallas. SOLO LECTURA.
--
-- Ejecutar como dueño del esquema (lee tablas de usuarios), guardando la salida FUERA de Git:
--   psql "$ADMIN_URL" -X -v ON_ERROR_STOP=1 -f scripts/produccion/verificar_catalogo.sql > antes.txt
--   (después de republicar)                                                             > despues.txt
--   diff antes.txt despues.txt
-- Requiere psql (usa \echo y variables). Período: -v periodo=202620 (valor por defecto).
--
-- Solo devuelve conteos y huellas MD5 de claves (nunca usuarios, nombres, contraseñas ni contenido).
-- Diferencias esperadas tras republicar: snapshot publicado (id nuevo), carreras (2 -> 66) y filas del
-- catálogo nuevo. Todo lo de la oferta y de usuarios debe ser IDÉNTICO.

\if :{?periodo}
\else
  \set periodo 202620
\endif

BEGIN READ ONLY;

\echo '== 1. Base, esquema y roles'
SELECT current_database() AS base, current_user AS rol, version_num AS alembic FROM alembic_version;
SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'catalog_snapshot'
               AND column_name = 'offer_digest') AS columna_0006,
       EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'catalog_snapshot_offer_digest') AS indice_0006,
       (SELECT count(*) FROM pg_tables WHERE schemaname = 'public' AND NOT rowsecurity) AS tablas_sin_rls,
       (SELECT count(DISTINCT tablename) FROM pg_policies WHERE policyname = 'usfq_roles_de_aplicacion')
           AS tablas_con_politica_0005;
SELECT rolname, rolcanlogin, rolconnlimit FROM pg_roles WHERE rolname LIKE 'usfq%' ORDER BY rolname;
SELECT has_column_privilege('usfq_importador', 'user_profile', 'career_code', 'SELECT')
           AS importador_lee_career_code,
       has_table_privilege('usfq_importador', 'app_user', 'SELECT') AS importador_lee_usuarios_debe_ser_false
WHERE EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'usfq_importador');

\echo '== 2. Snapshots del período (el anterior se conserva como retired)'
SELECT id, term_id, source, status, curriculum_id, offer_digest, created_at
FROM catalog_snapshot WHERE term_id = :'periodo' ORDER BY id;

\echo '== 3. Oferta publicada (debe ser idéntica antes y después)'
WITH p AS (SELECT id, offer_digest FROM catalog_snapshot WHERE term_id = :'periodo' AND status = 'published'
           AND source = 'authorized')
SELECT p.id AS snapshot, p.offer_digest,
       (SELECT count(*) FROM offering o WHERE o.snapshot_id = p.id) AS nrc,
       (SELECT count(DISTINCT label) FROM offering_instructor i WHERE i.snapshot_id = p.id) AS docentes,
       (SELECT count(*) FROM meeting m WHERE m.snapshot_id = p.id) AS reuniones,
       (SELECT count(*) FROM offering_restriction r WHERE r.snapshot_id = p.id) AS restricciones,
       (SELECT count(*) FROM offering_link l WHERE l.snapshot_id = p.id) AS vinculos,
       (SELECT sum(capacity) FROM offering o WHERE o.snapshot_id = p.id) AS cupos,
       (SELECT md5(string_agg(nrc || '|' || course_code || '|' || md5(raw::text), ',' ORDER BY nrc))
          FROM offering o WHERE o.snapshot_id = p.id) AS huella_nrc,
       (SELECT md5(string_agg(nrc || '|' || day || '|' || start_minute || '|' || end_minute, ','
                              ORDER BY nrc, day, start_minute, end_minute))
          FROM meeting m WHERE m.snapshot_id = p.id) AS huella_horarios,
       (SELECT md5(string_agg(nrc || '|' || position || '|' || md5(label), ',' ORDER BY nrc, position))
          FROM offering_instructor i WHERE i.snapshot_id = p.id) AS huella_docentes
FROM p;

\echo '== 4. Mallas publicadas'
SELECT count(*) AS carreras,
       (SELECT count(*) FROM curriculum_course c WHERE c.snapshot_id = s.curriculum_id) AS entradas_malla
FROM catalog_snapshot s JOIN career k ON k.snapshot_id = s.curriculum_id
WHERE s.term_id = :'periodo' AND s.status = 'published' AND s.source = 'authorized'
GROUP BY s.curriculum_id;

\echo '== 5. Usuarios (deben ser idénticos; solo conteos y huellas de claves)'
SELECT (SELECT count(*) FROM app_user) AS usuarios,
       (SELECT md5(coalesce(string_agg(id::text, ',' ORDER BY id), '')) FROM app_user) AS huella_usuarios,
       (SELECT count(*) FROM user_profile) AS perfiles,
       (SELECT md5(coalesce(string_agg(user_id || '|' || coalesce(career_code, '') || '|'
                                       || coalesce(curriculum_id::text, ''), ',' ORDER BY user_id), ''))
          FROM user_profile) AS huella_perfiles,
       (SELECT count(*) FROM user_passed_course) AS aprobadas,
       (SELECT md5(coalesce(string_agg(user_id || '|' || course_code, ',' ORDER BY user_id, course_code), ''))
          FROM user_passed_course) AS huella_aprobadas,
       (SELECT count(*) FROM user_equivalence) AS equivalencias,
       (SELECT count(*) FROM user_preference) AS preferencias,
       (SELECT md5(coalesce(string_agg(md5(data::text), ',' ORDER BY user_id), '')) FROM user_preference)
           AS huella_preferencias,
       (SELECT count(*) FROM saved_schedule) AS horarios_guardados,
       (SELECT md5(coalesce(string_agg(schedule_id || '|' || snapshot_id || '|' || nrc, ','
                                       ORDER BY schedule_id, nrc), ''))
          FROM saved_schedule_offering) AS huella_horarios_guardados;
SELECT career_code, count(*) AS perfiles FROM user_profile GROUP BY career_code ORDER BY career_code;

\echo '== 6. Sesiones (cambian solas con el uso: no deben bajar por la republicación)'
SELECT count(*) AS sesiones_vigentes FROM user_session WHERE expires_at > now();

ROLLBACK;
