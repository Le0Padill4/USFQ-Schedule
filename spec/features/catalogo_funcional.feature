# language: es
Característica: Publicación del catálogo académico autorizado
  Escenario: El entorno funcional no sirve un snapshot de pruebas
    Dado que el período solo tiene un catálogo de pruebas publicado
    Cuando se solicita la malla o la oferta en el entorno funcional
    Entonces la API informa que el catálogo académico no está disponible

  Escenario: Una importación autorizada conserva el historial de las cuentas
    Dado un usuario con progreso, preferencias y un horario de un snapshot anterior
    Cuando se publica el catálogo autorizado del mismo período
    Entonces sus datos guardados permanecen
    Y su horario anterior se identifica como histórico sin detalles de oferta vigentes
    Y la elegibilidad usa solamente códigos reconocidos por la nueva malla

  Escenario: FastAPI y MCP consultan el mismo snapshot publicado
    Dado un catálogo autorizado validado y publicado en PostgreSQL
    Cuando se consultan secciones y docentes en ambos servicios
    Entonces sus resultados académicos coinciden
