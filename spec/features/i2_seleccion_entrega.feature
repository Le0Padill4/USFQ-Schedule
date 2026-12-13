Feature: Seleccionar expresamente la entrega académica
  Scenario: Contenido ajeno junto a fuentes sintéticas
    Given fuentes académicas, datos ajenos y ejecutables en la copia de trabajo
    When se empaquetan solo las rutas indicadas en un manifiesto
    Then el ZIP contiene únicamente las rutas académicas seleccionadas
    And rechaza rutas inseguras, enlaces, secretos y ejecutables binarios
