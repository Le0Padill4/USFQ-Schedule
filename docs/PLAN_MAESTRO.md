# Plan maestro — PAA

Actualizado el 1 de diciembre de 2026. La entrega prevista es el 8 de diciembre. Este plan no certifica que los PR estén integrados ni que la aplicación funcione con persistencia real.

## Estado y dependencias

La base `post-entrega` todavía no contiene estas ramas: #38 y #39 parten de la base por separado; #40 reúne ambas y #41–#43 se apilan después:

1. [#38](https://github.com/Le0Padill4/USFQ-Schedule/pull/38): servicios sobre `domain/`; consolida #26 y #33, cuya integración debe confirmarse con sus autores.
2. [#39](https://github.com/Le0Padill4/USFQ-Schedule/pull/39): docentes; publica nombres reales sin permiso de redistribución verificado. No integrar su árbol ni historial en la base pública.
3. [#40](https://github.com/Le0Padill4/USFQ-Schedule/pull/40): componentes y restricciones; revisar con #38 y proteger la privacidad heredada de #39.
4. [#41](https://github.com/Le0Padill4/USFQ-Schedule/pull/41): web y propuesta `docs/contratos_paa.md`; su servidor de desarrollo es un adaptador en memoria.
5. [#42](https://github.com/Le0Padill4/USFQ-Schedule/pull/42): solución propuesta para materias de cero créditos; revisar su diferencial y límites antes de aceptarla.
6. [#43](https://github.com/Le0Padill4/USFQ-Schedule/pull/43): seudónimos sintéticos y separación de importaciones privadas; no elimina la exposición anterior del historial y referencias.

Revisar e integrar solo con aprobación humana. Preservar la autoría y acordar con los autores una integración que no incorpore commits o capturas con datos reales. Comprobar el árbol y el historial que se publicará, capturas y despliegues de vista previa. Coordinar la remediación de ramas, referencias y copias con el equipo y GitHub Support; no prometer retirada de copias ajenas. No reescribir ni borrar historial sin un procedimiento explícito revisado.

## Contrato y criterios

La propuesta de Soaks en `docs/contratos_paa.md` de #41 es la referencia para la implementación y prevalecerá sobre propuestas anteriores una vez aceptada conjuntamente en PR. Mantener `/api/v1/auth/{register,login,logout,session}` y `/api/v1/me/` sin autenticación paralela en la web. La API valida y delega elegibilidad, vínculos y generación a `ServicioAcademico` y al motor.

«Agrupado con» es una deducción empírica, no una especificación oficial. Para cero créditos, #42 adapta los créditos para el motor sin modificar `domain/`; revisar con Soaks límites, poda, créditos mostrados, restricciones y pruebas diferenciales.

## Orden de trabajo y PR independientes

1. **Privacidad y contrato:** revisar la pila y #43, acordar con sus autores cómo integrar sin publicar datos reales y formalizar el contrato en PR. Usar datos sintéticos en demo pública hasta acreditar autorización.
2. **PostgreSQL y autenticación:** migraciones reproducibles; usuarios, perfiles, avance, equivalencias, preferencias y sesiones persistentes; contraseñas Argon2id o scrypt, expiración y revocación, cookie HttpOnly/Secure/SameSite=Lax, CSRF y límite de intentos por usuario e IP. Derivar identidad de la sesión; recursos ajenos responden 404. Probar concurrencia, expiración y reinicio.
3. **API académica y oferta:** FastAPI conforme al contrato; guardar oferta autorizada, profesores, NRC, reuniones, vínculos y restricciones en PostgreSQL mediante adaptadores. Delegar operaciones académicas a `ServicioAcademico`; preservar procedencia y período.
4. **Flujo integrado:** ejecutar E2E del frontend contra HTTPS y backend real; comprobar registro, login, onboarding, recuperación de carrera y aprobadas, elegibilidad, componentes, generación, guardado, aislamiento y reinicio de PostgreSQL. Complementar con pruebas HTTP para CSRF y recursos ajenos.
5. **Infraestructura aislada:** preparar Compose separado para PostgreSQL, API, frontend y luego MCP, con volúmenes y redes propios, secretos fuera de git y sin alterar servicios existentes. Acceso privado mediante Tailscale y HTTPS; comprobar conectividad y puertos. Solicitar autorización antes del despliegue permanente.
6. **MCP:** después del backend real, herramientas explícitas, validadas y de lectura, sin SQL arbitrario ni secretos. Documentar permisos, pruebas y límites.

## Evidencia y pruebas

Ejecutar pruebas en revisiones exactas de cada rama, sin sumar suites acumulativas. Las cifras de PR son afirmaciones de sus autores hasta su reproducción. Registrar comandos, dependencias, resultado y origen de datos; distinguir CI, pruebas locales, navegador, backend real y reinicio de PostgreSQL.

En #41, `tests/e2e/test_web_cuentas.py` usa `USFQ_WEB_URL` para evitar arrancar el servidor en memoria; **no lee `USFQ_API_BASE`**. La URL de la API se establece en `public/config.js` o en la configuración servida por la web. Verificar ambas configuraciones y observar peticiones al backend real: definir solo `USFQ_API_BASE` no cambia el destino. Evitar capturas con datos reales.

El frontend obtiene el CSRF de `/auth/session`; acordar el manejo de CSRF de registro y login y la topología de mismo origen/HTTPS para compatibilidad con cookies `SameSite=Lax`. El adaptador de desarrollo no demuestra seguridad de producción.
