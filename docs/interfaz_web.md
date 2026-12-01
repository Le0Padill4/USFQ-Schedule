# Interfaz web del planificador (`public/`)

Página estática (HTML, CSS y JavaScript sin dependencias) que se despliega en
Vercel con `vercel.json` (`outputDirectory: public`, sin paso de build).

## Flujo

1. **Carrera:** 1CMP o 1MAC.
2. **Materias aprobadas:** el asistente recorre la malla semestre por semestre
   (incluido el verano) y pregunta qué materias se aprobaron. Al final pide el
   nivel de inglés exonerado y las equivalencias que no están en la malla
   (por ejemplo `MAT 1301`). Si una materia marcada tiene su prerrequisito sin
   marcar, se resalta en rojo.
3. **Elegir clases:** se muestran las materias habilitadas (no aprobadas y con
   prerrequisitos cumplidos) y, para cada una, sus NRC con horario, docente y
   cupos. El botón **Elegir** se desactiva, con el motivo, cuando:
   - el NRC no tiene cupo disponible;
   - ya se eligió otro NRC de la misma materia;
   - se cruza con un NRC ya elegido (se indica el día y la franja del cruce).
   - la materia haría pasar el horario de **16 créditos**.
   Si la oferta no trae el dato de cupo, se permite elegir y se avisa.
   Los créditos se cuentan una vez por materia (con los de la malla), aunque tenga
   Teoría y Laboratorio. **Mi horario** solo se habilita con **12 a 16 créditos**.
4. **Mi horario:** cuadrícula semanal, lista de NRC, copiar NRC e imprimir/PDF.

El progreso se guarda en `localStorage` del navegador.

## Datos

### Malla (`public/data/mallas.json`)

Leída el 1 dic 2026 de la página pública de mallas de la USFQ
(`wsexternal.usfq.edu.ec/MallaCurricular-USFQ/DetalleMallaCurricular/DetalleMalla`,
`codigoCarrera=1CMP` y `1MAC`), la misma fuente registrada en
`docs/fuentes_academicas.md`. Se hizo una única lectura manual desde el navegador:
dos páginas de malla y la ventana de prerrequisitos de cada materia (sin inicio de
sesión, sin automatización periódica y sin scraper en el repositorio).

Los prerrequisitos se guardan como expresiones: `&` = Y, `|` = O (Y tiene mayor
precedencia), paréntesis tal como los muestra la página. `ESLEXO>=n` es el nivel de
inglés exonerado y `GREXO>=1` la exoneración de posgrado. La nota mínima (C, D, P)
no se modela: marcar una materia como aprobada significa aprobada con la nota que
exige la malla. Las categorías (HUM, ARTE, CCSS, OPT, ELECTIVA) no tienen código fijo.
La malla está sujeta a cambios: la universidad es la fuente oficial.

`tests/test_i3_mallas_web.py` carga la malla en el `CourseGraph` de I1 y comprueba
que es acíclica (orden topológico) y que cada prerrequisito interno aparece antes
que la materia que lo exige.

### Oferta de NRC (`public/data/oferta.json`)

Período **Segundo Semestre 2026/2027 (202620)**, consultado el 1 dic 2026 (07:41,
hora de Ecuador) en `catalogodecursos.usfq.edu.ec` (Oferta de cursos) con la sesión
de estudiante de Soaks2112 (I3), a pedido del equipo.

- **Método:** 19 consultas por área (ADM, ARL, CMP, DEP, DIT, ECN, ESL, ESP, FIS, GST,
  ICV, IEE, IIN, ING, MAC, MAT, PAS, PRC, REL), una cada 2 s, usando la misma búsqueda
  que ofrece la página. No hay scraper en el repositorio; es una foto de ese momento.
- **Filtro:** solo las materias de las mallas 1CMP y 1MAC y las optativas de gestión de
  proyectos de 1CMP (IIN 4011, ADM 4006, REL 4005, DIT 4001, ICV 4080): 631 NRC.
  `DEP 0010` y `DIT 4001` no tienen secciones con ese código en el período.
- **Campos:** NRC, código, nombre, componente (Teoría, Ejercicios, Laboratorio…),
  paralelo, créditos, `cupos` (capacidad máxima de registro), `inscritos` (registrados
  al momento de la consulta), aula, horario y `docente`.
- **Docentes:** desde el 2026-12-01 se guarda el nombre que muestra el catálogo
  (`"Apellidos, Nombres"`; si hay varios, separados por ` / `). Es una excepción
  aprobada por I3 en `AGENTS.md`. No se guardan correos, ID Banner ni otros datos.
- **Límites:** los cupos cambian a diario; la universidad es la fuente oficial. Para
  actualizar, repetir la consulta y reemplazar el archivo.

Teoría y Ejercicios/Laboratorio son NRC distintos de la misma materia: la interfaz
permite elegir uno de cada componente y avisa si falta alguno.

También se puede cargar otra oferta con el botón **Cargar oferta (CSV o JSON)**.

CSV (coma o punto y coma; una fila por bloque horario, las filas con el mismo
`periodo` + `nrc` se agrupan):

```
periodo;nrc;codigo;nombre;paralelo;docente;dias;inicio;fin;cupos;inscritos
```

También se aceptan `disponibles` (cupo libre directo), `lugar`, `creditos` y una
columna `horario` con texto tipo `LX 07:00-08:20; J 10:00-11:20`. Días: `L M X J V S D`
(o `W` para miércoles), nombres completos, o letras en inglés `M T W R F`.

JSON:

```json
{"periodo": "...", "ofertas": [{"nrc": "...", "codigo": "CMP 3002", "nombre": "...",
  "cupos": 30, "inscritos": 12, "horarios": [{"dias": "LX", "inicio": "07:00", "fin": "08:20"}]}]}
```

## Pruebas

```
node --test tests/web/*.test.mjs      # lógica: requisitos Y/O, oferta, cupo y cruces
python scripts/run_unittest_ci.py     # incluye tests/test_i3_mallas_web.py
```

Escenarios BDD: `spec/features/i3_interfaz_web.feature`.

## Correr en local

```
python -m http.server 8000 --directory public
```

y abrir `http://localhost:8000`. Abrir `index.html` con doble clic no funciona,
porque el navegador bloquea `fetch` de archivos locales.

## Logo

`public/assets/logo-usfq.png` (proporcionado por el equipo) se muestra en la barra
superior y en la portada; ver `public/assets/README.md`.
