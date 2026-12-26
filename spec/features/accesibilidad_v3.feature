# language: es
Característica: Accesibilidad de los flujos estudiantiles
  Esquema del escenario: Usar la interfaz en distintas pantallas y temas
    Dada la aplicación integrada con datos sintéticos locales
    Y una pantalla de <ancho> píxeles CSS
    Cuando recorro el acceso, el perfil, la oferta, la planificación y los horarios en ambos temas
    Entonces el documento no desborda la ventana en sentido horizontal
    Y axe-core no detecta infracciones automáticas con las reglas WCAG A y AA hasta 2.2
    Y se registran las reglas inconclusas para revisión manual

    Ejemplos:
      | ancho |
      | 320   |
      | 375   |
      | 768   |
      | 1280  |

  Escenario: Consultar el panel administrativo
    Dada una cuenta sintética con rol administrativo en pruebas
    Cuando consulto el panel con axe-core
    Entonces verifico los mismos criterios sin modificar el catálogo
