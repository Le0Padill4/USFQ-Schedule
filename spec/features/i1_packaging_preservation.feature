Feature: Conservar paquetes existentes al preparar la entrega
  Scenario: Un archivo de destino ya existe
    Given una carpeta externa con un ZIP de una entrega anterior
    When se solicita crear otro paquete con el mismo nombre y destino
    Then la operación falla y conserva exactamente los bytes anteriores

  Scenario: La API recibe una salida dentro del repositorio
    Given una carpeta de salida que resuelve a la raíz o a un descendiente
    When se solicita construir el ZIP mediante build_zip
    Then se rechaza la salida antes de crear el archivo
