-- Ejecutar dentro de la transacción de 0007, como propietario del esquema.
-- Alcance mínimo de la API alojada. No crea credenciales ni asigna administradores.
SET LOCAL search_path TO usfq_schedule_private;
GRANT SELECT, INSERT, UPDATE, DELETE ON user_recovery, user_recovery_code, career_plan TO usfq_schedule_api;
GRANT SELECT, INSERT, UPDATE ON feedback_report TO usfq_schedule_api;
GRANT SELECT ON app_role, academic_term TO usfq_schedule_api;
GRANT SELECT (snapshot_id, nrc) ON offering TO usfq_schedule_api;
GRANT SELECT, INSERT ON admin_audit TO usfq_schedule_api;
GRANT USAGE ON SEQUENCE feedback_report_id_seq, admin_audit_id_seq TO usfq_schedule_api;
GRANT EXECUTE ON FUNCTION usfq_publicar_snapshot(bigint, uuid), usfq_admin_fallos_importacion(uuid) TO usfq_schedule_api;
GRANT DELETE ON app_user TO usfq_schedule_api;
