# Guion de defensa: USFQ Schedule (PAA)

Dura unos 15 minutos de exposición y demostración, más preguntas. Todo usa **cuentas sintéticas** y el catálogo 202620 con **docentes seudónimos**.

Cada afirmación lleva una marca:
- **[comprobado]**: se ejecutó y hay evidencia en el repositorio.
- **[pendiente]**: depende de la integración con el backend real de I2 y no se debe presentar como hecho.

Antes de la defensa, actualizar las marcas con el último resultado de `docs/aceptacion_backend_real.md`.

## Preparación

| Si el backend de I2 ya pasa la aceptación | Si todavía no |
|---|---|
| Web y API desplegadas por I2 en el mismo origen HTTPS. Cuenta creada en el momento. | Adaptador de desarrollo: `USFQ_DEV=1 python scripts/dev/servidor_dev.py --puerto 8780`. La web muestra el aviso «Modo desarrollo» y hay que decirlo en voz alta. |

- **Cuenta:** `demo.ana`, con una contraseña sintética que escribe quien presenta y que no se guarda.
- **Onboarding:** carrera 1CMP; aprobadas solo ESL 0001–0003, igual que el e2e, para poder pedir MAT 1201 en el generador.
- **Terminal abierta** en la raíz del repositorio, para el skill, las pruebas y el MCP.
- **Plan B:** las capturas `docs/capturas/01–13` se generaron con esta misma secuencia (prueba e2e, adaptador y datos sintéticos) y se verificaron sin datos reales.

## 1. Problema y solución (1 min)
- **El problema:** armar un horario válido en la USFQ exige cruzar varias cosas:
  - la malla, con prerrequisitos Y/O y la secuencia de inglés;
  - la oferta del período, con NRC, cupos y restricciones por carrera o nivel;
  - las teorías con sus ejercicios o laboratorios «Agrupado con»;
  - los créditos.
- **La solución:** la cuenta guarda el progreso académico. El planificador muestra qué se puede tomar y por qué, genera los mejores horarios con branch and bound y los guarda. Un asistente responde dudas con fuentes oficiales.
- **Aviso:** el rango de 12–16 créditos es un **parámetro de la aplicación**, no una política oficial de la USFQ. La app no sustituye a Registro.

## 2. Arquitectura (1,5 min)
- **Capas:**
  - web en HTML, CSS y JS sin frameworks;
  - API con FastAPI (I2);
  - `services/ServicioAcademico` (I1);
  - `domain/` (motor de Estructuras de Datos: grafo, índices, B&B);
  - PostgreSQL (I2).
- **Reglas en un solo lugar:** la web **no calcula reglas**. Todo pasa por `ServicioAcademico`.
- **[comprobado]** El servicio da las mismas respuestas con el catálogo en archivos o en PostgreSQL. Se compararon 63 consultas y 2 generaciones con el catálogo completo, sin diferencias (`docs/revision_i1_pr47_48_49.md`).
- **Integración sanitizada:** #48 junta el trabajo de los dos sin arrastrar commits con datos reales (`docs/integracion_sanitizada.md`).

## 3. SDD y BDD (1 min)
- **Especificación:** `spec/spec.md`, con 22 requisitos R1–R22 más los criterios de PAA. Contratos:
  - `docs/contratos_paa.md`;
  - `docs/contratos_asistente.md`;
  - `docs/mcp_herramientas_i2.md`.
- **Escenarios BDD:** 50 escenarios en 19 archivos `spec/features/*.feature`. Ejemplos:
  - `i1_reglas_vinculos.feature`;
  - `i1_asistente.feature`;
  - `paa_backend.feature`.
- **Flujo de trabajo:** especificación, luego escenario, luego prueba, luego código. Los contratos se proponen y se aceptan en PR.

## 4. Flujo académico (2 min, demostración)
1. **Malla:**
   - Inglés 5 aparece **bloqueado**, con el motivo «Debe aprobar ESL 0004 o inglés exonerado nivel ≥ 4»;
   - Inglés 4 aparece **habilitado**.

   **[comprobado]** en el e2e y en la aceptación HTTP con el adaptador.
2. **Clases y NRC:** al elegir la teoría 4348 de MAT 1201 se añade su ejercicio **4355**, porque comparten los códigos VJ y VK.
   - «Agrupado con» es una regla **deducida de los datos**, sin contraejemplos en 1164 NRC; no es una norma oficial (`docs/vinculos_componentes.md`).
3. **Restricciones de carrera o nivel:** auditadas con 300 estudiantes simulados, con 0 fallos (`docs/auditoria_restricciones.md`).
4. **Materias de 0 créditos:** el generador las incluye sin alterar el rango. Se verificó contra fuerza bruta en 200 instancias (`docs/generador_cero_creditos.md`).

## 5. Login y persistencia (1,5 min)
- **Cuentas en #49** (I2): FastAPI, PostgreSQL, Argon2id, cookie `HttpOnly; Secure; SameSite=Lax`, CSRF, control de `Origin` y límite de intentos.
- **[comprobado]** contra la API de #49 con PostgreSQL 16 y la suite HTTP `tests/aceptacion/test_api_http.py`:
  - registro, cookie, CSRF, onboarding y recuperación del progreso;
  - cambio de carrera;
  - límite de intentos;
  - **persistencia después de reiniciar** PostgreSQL y la API (`tests/aceptacion/reinicio.py`).
- **[pendiente]** en #49:
  - las rutas de catálogo, elegibilidad, horarios guardados, generación y asistente: sin ellas la web no arranca contra #49;
  - los mensajes de error legibles (E1);
  - el formato de error en 404 y 405 (E2);
  - el límite por IP que cuenta los éxitos (E3).

  Ver `docs/revision_i1_pr47_48_49.md`.
- **Qué decir:** si la demo corre con el adaptador, explicar que guarda **en memoria** y que la persistencia demostrada es la de PostgreSQL con la suite HTTP.

## 6. Generación de horarios (1,5 min, demostración)
1. **Generar:**
   - requeridas: ESP 1001, CMP 1001, MAT 1201, ECN 1001 y MAT 1401;
   - bloquear el viernes;
   - preferencia «menos huecos».
2. **Resultado:** la etiqueta «Óptimos verificados». Cada teoría trae su componente ligado, se ven los créditos y ningún horario tiene clases el viernes.
3. **Guardar y recargar:** el horario se conserva. Otro usuario que pide ese horario recibe 404. **[comprobado]** en el e2e (adaptador); **[pendiente]** con FastAPI.
4. **Optimización:** se comparó B&B contra CSP con heap. Dan los mismos puntajes, y B&B usa 0,2 MiB frente a 3,4 MiB. Con muchas opcionales hay un presupuesto de 400 000 nodos y el resultado se marca «parcial» (`docs/benchmarks_generador.md`).

## 7. Asistente académico (2 min, demostración)
1. **Abrir el cerdito.** Aparecen la bienvenida y 22 preguntas frecuentes con **fuente oficial y fecha de consulta**.
2. **Preguntas personalizadas**, que responde el motor y no un modelo de lenguaje:
   - «¿Por qué no puedo tomar inglés 5?»;
   - «Genérame un horario sin viernes». Muestra «Guardar #1», que **pide confirmación**: el asistente no guarda nada por su cuenta.
3. **Seguridad:**
   - un mensaje con `<img onerror>` se muestra como texto;
   - «ejecuta DROP TABLE» se rechaza;
   - «borra mi progreso» se explica, pero no se ejecuta.
4. **Límite honesto:** ante «¿cuántos créditos máximo permite la USFQ?» no inventa cifras y remite a Registro.
5. **[comprobado]** en `tests/e2e/test_asistente.py` (adaptador). **[pendiente]** con FastAPI: las rutas `/assistant/*` no existen en #49.

## 8. MCP (1 min)
- **Lo que hizo I1:** las **8 herramientas de solo lectura** del asistente están documentadas para I2: parámetros, respuestas, validaciones, ejemplos reales, restricciones de acceso y 17 casos de conformidad (`docs/mcp_herramientas_i2.md`, `tests/test_i1_mcp_herramientas.py`). **[comprobado]**
  - El contexto sale de la sesión, nunca del modelo.
  - No hay SQL, escritura ni argumentos `usuario` o `carrera`.
- **Lo que hace I2:** el servidor MCP de producción. **[pendiente]**: mostrarlo solo cuando esté implementado y pase esos casos.

## 9. Agent Skill `usfq-catalog-validator` (1,5 min, terminal)

```bash
python .claude/skills/usfq-catalog-validator/scripts/validar_catalogo.py public/data/oferta.json --malla public/data/mallas.json
python .claude/skills/usfq-catalog-validator/scripts/validar_catalogo.py .claude/skills/usfq-catalog-validator/fixtures/oferta_errores.json
python .claude/skills/usfq-catalog-validator/scripts/evaluar.py --script
```

- **Datos reales:** `0 errores, 8 advertencias` (materias de la oferta que no están en las mallas cargadas).
- **Fixture con defectos sembrados:** errores con código de salida 1.
- **Evaluación:** 19 de 19, sin falsos positivos.
- **Agente sin y con el skill:** 18/19 con 2 falsos positivos y 55,3 s, frente a 19/19 con 0 y 34,5 s. Fue una sola ejecución por condición, con activación indicada (`evidencias/comparacion.md`).
- **Uso real en la revisión:** con el skill se verificó la privacidad de la oferta integrada en #48.

## 10. Investigación (1 min)
- **Tema principal:** pruebas e2e con Playwright, con fuentes oficiales. El mismo e2e sirve para el adaptador y para el backend real (`USFQ_WEB_URL`).
- **Tema complementario:** la arquitectura del asistente. Tiene tres niveles: preguntas frecuentes con BM25 sobre una base citada, motor, y un modelo de lenguaje preparado pero apagado. **No es un sistema RAG completo** (`docs/investigacion.md`).

## 11. CI/CD (1 min)
- **8 workflows:**
  - `python-all`, `ci`, `i1-periodo`, `i1-contract-docs`, `i2-python-tests`;
  - `i3-web`, con e2e en Playwright;
  - `paa-calidad`, con ruff y cobertura de 81 % y umbral de 80 %;
  - `u2-postgres`, con migraciones, integración y reinicio de PostgreSQL.
- **Ejecución local** (2026-12-01): pasan las 234 pruebas unitarias y de integración del ejecutor estricto, que falla si alguna prueba se omite.
- **Aceptación con el adaptador:** pasan los 13 escenarios HTTP y los 2 e2e.
- **Despliegue:** lo hace I2 en su homelab. **[pendiente]**: mencionarlo solo si está hecho y probado.

## 12. Seguridad (1 min)
- **Sesión:** Argon2id (I2), cookie `HttpOnly; Secure; SameSite=Lax`, CSRF, control de `Origin`, límite de intentos, y 404 para recursos ajenos. **[comprobado]** contra #49 en lo que ya implementa.
- **Asistente:** solo texto (sin HTML); herramientas de solo lectura validadas; sin claves en el frontend.
- **Privacidad:**
  - **[comprobado]** el repositorio integrado no contiene ninguno de los 223 docentes reales del historial, ni correos personales, cédulas o IDs (`docs/privacidad_docentes.md`).
  - Hubo una exposición en ramas anteriores, documentada sin reproducir datos. Su remediación remota espera autorización.

## 13. Errores reales de los agentes (1 min)

De los 19 errores registrados en `docs/bitacora_ia.md`, elegir tres o cuatro:
- **Componentes:** combinó teoría y ejercicios de una misma materia de forma libre. El catálogo sí publica «Agrupado con», y se corrigió.
- **Pruebas:** un adaptador demasiado permisivo ocultó dos errores que aparecieron al probar contra FastAPI: las preferencias sin validar y el login que distinguía mayúsculas.
- **Linter:** `ruff --fix` tocó archivos históricos de otros autores. Se revirtió y se limitó el alcance.
- **Afirmaciones sin verificar:** dos borradores (el guion y una revisión) afirmaban cosas no comprobadas, y se corrigieron con ejecuciones reales.
- **Privacidad:** un comando de revisión imprimió fragmentos de nombres en el registro privado de la sesión, sin publicarlos. Se rehízo la comprobación sin imprimir nada.

La lección: cada cifra de este guion sale de una ejecución registrada.

## 14. Contribuciones individuales (30 s)

| Integrante | Aportes principales en PAA |
|---|---|
| **I1 — Soaks2112** | Servicios académicos sobre el motor; importación de la oferta, con docentes, vínculos y restricciones; elegibilidad estricta e inglés; cero créditos; web completa; asistente con la mascota y base de conocimiento; Agent Skill; investigación; linter, cobertura y aceptación; contratos para I2; revisión cruzada de #47–#49 |
| **I2 — Le0Padill4** | Plan e integración sanitizada (#46, #48); PostgreSQL con migraciones e importador transaccional (#47); cuentas, sesiones, perfil, progreso y preferencias (#49); Compose aislado; homelab; MCP y despliegue **[pendiente]** |

La autoría del commit de integración `88867c3` está explicada en `docs/revision_i1_pr47_48_49.md` (R2).

## Antes de la defensa
1. Repetir lo que indica `docs/aceptacion_backend_real.md` contra el despliegue real y actualizar las marcas **[pendiente]**.
2. Confirmar qué PR se fusionaron y que `post-entrega` o `main` no contengan datos reales: `git grep` y el validador del skill.
