# language: es
Característica: Privacidad y continuidad del planificador
  Escenario: Compartir temporalmente
    Dado un horario del propietario
    Cuando genera un enlace y después lo revoca
    Entonces solo se muestran bloques públicos durante su vigencia
    Y un segundo estudiante no puede cambiar el enlace
  Escenario: Visita sin cuenta
    Dado que no inicié sesión
    Cuando elijo la carrera e indico mis aprobadas
    Entonces puedo revisar elegibilidad, plan y horarios sin persistir mi perfil
  Escenario: Capacidad aislada
    Dada una copia sintética local con PostgreSQL
    Cuando 100, 500 y 1000 clientes concurrentes leen el catálogo
    Entonces registro errores, latencias, memoria, CPU y conexiones sin tocar producción
