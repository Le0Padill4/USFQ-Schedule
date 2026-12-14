# Cobertura de la oferta de producción por carrera

Oferta: `https://usfq-schedule.vercel.app/api/v1/offerings`, período 202620, **1181 NRC** (catálogo funcional autorizado). Mallas: `public/data/mallas.json` (66 carreras). Generado con `python -m scripts.produccion.catalogo_publico cobertura`; no se extrajo nada de la universidad.

**Cómo leerlo.** «Sin NRC» significa que el catálogo **cargado** no tiene secciones de esa materia, no que la universidad no la ofrezca: los 1.181 NRC cubren 19 áreas. En la aplicación esas materias muestran «Esta materia no tiene secciones disponibles en el catálogo académico cargado». «NRC» cuenta las secciones cuyo código está en la malla (incluye componentes vinculados). «Requisitos por verificar» son entradas con requisito no interpretable: se tratan como desconocidos, nunca como «sin requisitos».

Carreras con al menos una materia con NRC: **66 de 66**.

| Código | Carrera | Colegio | Verificación | Materias reales | Con NRC | Sin NRC | NRC | Cobertura | Requisitos por verificar |
|---|---|---|---|---|---|---|---|---|---|
| 1CMP | Ingeniería en Ciencias de la Computación | Colegio de Ciencias e Ingenierías | a mano | 46 | 45 | 1 | 617 | 98 % | 0 |
| 1MAC | Matemáticas Aplicadas y Computación | Colegio de Ciencias e Ingenierías | a mano | 46 | 45 | 1 | 591 | 98 % | 0 |
| 1ECO | Economía | Colegio de Economía | automática | 39 | 37 | 2 | 458 | 95 % | 0 |
| 1ICV | Ingeniería Civil | Colegio de Ciencias e Ingenierías | automática | 48 | 45 | 3 | 610 | 94 % | 0 |
| 1ECN | Economía | Colegio de Administración de Empresas | automática | 39 | 36 | 3 | 457 | 92 % | 0 |
| 1IEL | Electrónica y Automatización | Colegio de Ciencias e Ingenierías | automática | 47 | 43 | 4 | 626 | 91 % | 1 |
| 1IIN | Ingeniería Industrial | Colegio de Ciencias e Ingenierías | automática | 46 | 42 | 4 | 598 | 91 % | 0 |
| 1REL | Relaciones Internacionales | Colegio de Ciencias Sociales y Humanidades | automática | 36 | 31 | 5 | 444 | 86 % | 0 |
| 1ADM | Administración de Empresas | Colegio de Administración de Empresas | automática | 39 | 33 | 6 | 548 | 85 % | 1 |
| 3ADM | Administración de Empresas | Colegio de Administración de Empresas | automática | 40 | 32 | 8 | 541 | 80 % | 1 |
| 1FIS | Física | Colegio de Ciencias e Ingenierías | automática | 45 | 35 | 10 | 489 | 78 % | 0 |
| 1ARL | Artes Liberales | Colegio de Ciencias Sociales y Humanidades | automática | 21 | 16 | 5 | 425 | 76 % | 0 |
| 1GST | Gastronomía | Colegio de Hospitalidad, Arte Culinario y Turismo | automática | 41 | 31 | 10 | 472 | 76 % | 0 |
| 1DIT | Diseño Interior | Colegio de Arquitectura y Diseño Interior | automática | 39 | 28 | 11 | 450 | 72 % | 0 |
| 1MAT | Matemática | Colegio de Ciencias e Ingenierías | automática | 44 | 31 | 13 | 479 | 70 % | 2 |
| 1LIT | Literatura | Colegio de Ciencias Sociales y Humanidades | automática | 23 | 16 | 7 | 429 | 70 % | 0 |
| 1FIN | Finanzas | Colegio de Administración de Empresas | automática | 39 | 26 | 13 | 517 | 67 % | 0 |
| 1MAK | Marketing | Colegio de Administración de Empresas | automática | 39 | 26 | 13 | 517 | 67 % | 0 |
| 1NIT | Negocios Internacionales | Colegio de Administración de Empresas | automática | 39 | 26 | 13 | 518 | 67 % | 2 |
| 1ANT | Antropología | Colegio de Ciencias Sociales y Humanidades | automática | 25 | 16 | 9 | 425 | 64 % | 0 |
| 2ADM | Administración de Empresas | Colegio de Administración de Empresas | automática | 39 | 24 | 15 | 501 | 62 % | 1 |
| 2HSP | Hospitalidad y Hotelería | Colegio de Hospitalidad, Arte Culinario y Turismo | automática | 36 | 21 | 15 | 483 | 58 % | 0 |
| 1IME | Ingeniería Mecánica | Colegio de Ciencias e Ingenierías | automática | 46 | 26 | 20 | 551 | 57 % | 0 |
| 1HSP | Hospitalidad y Hotelería | Colegio de Hospitalidad, Arte Culinario y Turismo | automática | 37 | 20 | 17 | 482 | 54 % | 0 |
| 2MAK | Mercadotecnia | Colegio de Administración de Empresas | automática | 37 | 20 | 17 | 455 | 54 % | 0 |
| 1INQ | Ingeniería Química | Colegio de Ciencias e Ingenierías | automática | 45 | 24 | 21 | 542 | 53 % | 1 |
| 1ALI | Ingeniería de Alimentos | Colegio de Ciencias e Ingenierías | automática | 47 | 25 | 22 | 511 | 53 % | 1 |
| 1POL | Ciencias Políticas | Colegio de Ciencias Sociales y Humanidades | automática | 36 | 19 | 17 | 430 | 53 % | 0 |
| 1BIG | Biología | Colegio de Ciencias Biológicas y Ambientales | automática | 37 | 18 | 19 | 435 | 49 % | 0 |
| 1BIO | Biología | Colegio de Ciencias Biológicas y Ambientales | automática | 37 | 18 | 19 | 435 | 49 % | 0 |
| 1ARV | Artes Visuales | Colegio de Comunicación y Artes Contemporáneas | automática | 33 | 16 | 17 | 429 | 48 % | 0 |
| 1AGE | Ingeniería en Agroempresa | Colegio de Ciencias e Ingenierías | automática | 46 | 21 | 25 | 439 | 46 % | 1 |
| 1BTC | Ingeniería en Biotecnología | Colegio de Ciencias Biológicas y Ambientales | automática | 46 | 21 | 25 | 483 | 46 % | 0 |
| 2PSI | Psicología | Colegio de Ciencias Sociales y Humanidades | automática | 38 | 17 | 21 | 426 | 45 % | 0 |
| 1INA | Ingeniería Ambiental | Colegio de Ciencias e Ingenierías | automática | 48 | 21 | 27 | 501 | 44 % | 0 |
| 1COM | Comunicación | Colegio de Comunicación y Artes Contemporáneas | automática | 37 | 16 | 21 | 429 | 43 % | 0 |
| 1PER | Periodismo | Colegio de Comunicación y Artes Contemporáneas | automática | 37 | 16 | 21 | 429 | 43 % | 0 |
| 1PUB | Publicidad | Colegio de Comunicación y Artes Contemporáneas | automática | 37 | 16 | 21 | 429 | 43 % | 0 |
| 2COM | Comunicación | Colegio de Comunicación y Artes Contemporáneas | automática | 37 | 16 | 21 | 425 | 43 % | 0 |
| 3GAM | Gestión Ambiental | Colegio de Ciencias Biológicas y Ambientales | automática | 42 | 18 | 24 | 472 | 43 % | 1 |
| 1AND | Animación Digital | Colegio de Comunicación y Artes Contemporáneas | automática | 38 | 16 | 22 | 429 | 42 % | 0 |
| 1ARQ | Arquitectura | Colegio de Arquitectura y Diseño Interior | automática | 38 | 16 | 22 | 420 | 42 % | 0 |
| 1DIM | Diseño Gráfico: Medios Interactivos | Colegio de Comunicación y Artes Contemporáneas | automática | 38 | 16 | 22 | 429 | 42 % | 0 |
| 1DMI | Diseño en Medios Interactivos | Colegio de Comunicación y Artes Contemporáneas | automática | 38 | 16 | 22 | 429 | 42 % | 0 |
| 1EDU | Educación | Colegio de Ciencias Sociales y Humanidades | automática | 38 | 16 | 22 | 425 | 42 % | 0 |
| 1PSI | Psicología | Colegio de Ciencias Sociales y Humanidades | automática | 38 | 16 | 22 | 425 | 42 % | 0 |
| 1DIC | Diseño Gráfico:diseño Comunicacional | Colegio de Comunicación y Artes Contemporáneas | automática | 39 | 16 | 23 | 429 | 41 % | 0 |
| 1EMC | Ejecución de Música Contemporánea | Colegio de Música | automática | 39 | 16 | 23 | 429 | 41 % | 0 |
| 1CIN | Cine | Colegio de Comunicación y Artes Contemporáneas | automática | 40 | 16 | 24 | 429 | 40 % | 0 |
| 1NUT | Nutrición y Dietética | Colegio de Ciencias de la Salud Nutrición | automática | 40 | 16 | 24 | 421 | 40 % | 0 |
| 1AGR | Ingeniería en Agronomía | Colegio de Ciencias e Ingenierías | automática | 46 | 18 | 28 | 404 | 39 % | 2 |
| 1ARM | Artes Visuales | Colegio de Comunicación y Artes Contemporáneas | automática | 41 | 16 | 25 | 429 | 39 % | 0 |
| 1PMC | Producción Medios Comunicación | Colegio de Comunicación y Artes Contemporáneas | automática | 41 | 16 | 25 | 429 | 39 % | 0 |
| 1MUS | Ejecución de Música Contemporánea | Colegio de Música | automática | 43 | 16 | 27 | 429 | 37 % | 0 |
| 1NUD | Nutrición y Dietética | Colegio de Ciencias de la Salud Nutrición | automática | 41 | 15 | 26 | 404 | 37 % | 0 |
| 1AQQ | Arquitectura | Colegio de Arquitectura y Diseño Interior | automática | 44 | 16 | 28 | 420 | 36 % | 0 |
| 1MPS | Producción Musical y Sonora | Colegio de Música | automática | 46 | 16 | 30 | 429 | 35 % | 0 |
| 1VET | Medicina Veterinaria | Colegio de Ciencias de la Salud | automática | 46 | 16 | 30 | 427 | 35 % | 0 |
| 1CMC | Composición para Medios Contemporáneos | Colegio de Música | automática | 48 | 16 | 32 | 429 | 33 % | 0 |
| 1JUR | Derecho | Colegio de Jurisprudencia | automática | 48 | 16 | 32 | 429 | 33 % | 0 |
| 1MMC | Musical Arts: Composition For Contemporary Media | Colegio de Música | automática | 49 | 16 | 33 | 429 | 33 % | 0 |
| 1PCA | Producción para Medios de Comunicación | Colegio de Comunicación y Artes Contemporáneas | automática | 47 | 15 | 32 | 410 | 32 % | 0 |
| 1PSC | Psicología Clínica | Colegio de Ciencias Sociales y Humanidades | automática | 44 | 14 | 30 | 400 | 32 % | 4 |
| 1ARF | Artes Visuales | Colegio de Comunicación y Artes Contemporáneas | automática | 49 | 15 | 34 | 427 | 31 % | 0 |
| 1MED | Medicina | Colegio de Ciencias de la Salud | automática | 95 | 15 | 80 | 408 | 16 % | 0 |
| 1ODT | Odontología | Colegio de Ciencias de la Salud | automática | 111 | 16 | 95 | 427 | 14 % | 0 |
