# Especificación del producto

## Problema y usuario
Un estudiante necesita saber qué materias puede tomar y combinar NRC/paralelos sin violar prerrequisitos ni horarios.

## MVP
Cuenta de demostración; carrera y malla; materias aprobadas; consulta de oferta académica permitida; materias habilitadas; generación de horarios según restricciones/preferencias; explicación del resultado. Datos sintéticos hasta autorización de la fuente.

## Requisitos

- R1: autenticar y asociar materias aprobadas a un usuario de demostración.
- R2: mostrar malla y prerrequisitos por carrera.
- R3: no ofrecer una materia cuyo prerrequisito no esté aprobado.
- R4: obtener NRC/profesor/horario solo de fuente registrada o fixture identificado.
- R5: no generar horarios con reuniones superpuestas.
- R6: ordenar resultados según preferencias declaradas y explicar el puntaje.
- R7: MCP responde consultas académicas permitidas con acceso de solo lectura.
- R8: CI verifica lint, pruebas y build; release final documenta límites.

Criterios verificables y BDD están en `spec/features/`. Toda ampliación del MVP necesita aceptación en PR.

## Contrato PAA propuesto para integración

El contrato de la web de Soaks en `docs/contratos_paa.md` de la rama `feat/i1-web-cuentas` es la referencia a revisar y aceptar en PR antes de cerrar la integración. PostgreSQL conserva cuentas, progreso, horarios y oferta autorizada; FastAPI autentica, valida y delega las reglas a `ServicioAcademico` y `domain/`. La sesión usa cookie HttpOnly, Secure y SameSite=Lax, CSRF, expiración y revocación. El aislamiento, la persistencia tras reinicio y los límites de acceso son criterios verificables, no capacidades ya demostradas. Los escenarios propuestos están en `spec/features/paa_backend.feature`.

## U2: primer incremento de persistencia

La primera migración propuesta conserva instantáneas por período y procedencia,
NRC como texto, reuniones y múltiples docentes. Una clave foránea compuesta
impide mezclar períodos. Una publicación por período es única; la publicación
transaccional, importación, usuarios y el resto del esquema requieren incrementos
posteriores y no se consideran implementados por esta migración.

### Contrato de importación sintética U2

El importador acepta el formato explícito de #43, valida antes de escribir,
retiene el texto de vinculación y los códigos sin convertir una deducción empírica
en norma, y publica bajo bloqueo transaccional por período. Los resultados y
metadatos no incluyen etiquetas de docentes que no sean sintéticas. Una fuente
vacía o inválida no retira el catálogo anterior. La importación no confiere
permisos sobre fuentes privadas ni demuestra completitud institucional.

Las importaciones rechazadas registran una categoría fija, sin texto ni datos
recibidos, mediante una transacción separada cuando PostgreSQL está disponible.

### U3: sesiones y perfiles

Las cuentas de demostración usan contraseñas con Argon2id y sesiones persistentes
revocables; las solicitudes autenticadas se asocian al usuario de la sesión.
La cookie es HttpOnly, Secure y SameSite=Lax. La escritura exige CSRF y origen
permitido; sus garantías se acreditan con pruebas PostgreSQL e HTTP.
