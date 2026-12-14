# Análisis de misión de ATARI

MDR Rev16 del 12 de diciembre de 2026. La carpeta `02_MA` reúne los cálculos finales, las entradas numéricas, los resultados y el código de las gráficas. La reproducción básica se realiza con Python 3.11 o posterior desde esta carpeta. Se ha probado con Python 3.12, NumPy 2.3.5 y Pillow 13.0.

## Comprobación y gráficas

~~~console
python -m pip install -r requirements.txt
python verificar_MA.py
python generar_figuras.py
~~~

El verificador recalcula las cifras de MA y las contrasta con [los resultados de referencia](resultados_MDR.json). Se comprueban también los datos exportados de STK, SPENVIS y P/D. El mensaje final es «MA Rev16. Comprobaciones superadas.».

Las once gráficas se escriben en `salidas/`. Se usa Times New Roman si está disponible. Con otra fuente pueden variar los rótulos. Las figuras 1, 4, 9 y 10 son capturas de STK. Los quince PNG de la memoria se entregan por separado en `Figuras/MA`.

## Procedencia de los datos

| Cálculo | Datos y alcance |
|---|---|
| Órbita e iluminación | A2, 693 km y LTAN 18:00. Serie y resumen de la campaña E6 de 2030. |
| SAFE orbital | Barrido G3 de la figura 5 y ampliación a ±200 m en `SAFE_200m.json`. Se recalculan los impulsos de retorno a partir de las fases de STK. |
| Enlaces E7 y E20 | Ventanas, cohortes de 24 h, máscaras G3 y pases de las cuatro estaciones. Se comprueban el balance de datos y la unión de pases. |
| Radiación E14 | Dosis y espectros de SPENVIS. El verificador calcula los eventos SEFI del Orin con las fluencias de protones. |
| Masa, potencia y actitud | E13 v3.0 de PT y extracto de la Hoja Única v1.4 de SE en `hoja_v14.json`. Se usan B24 a B26 de MassBudget.Summary, D8 de Parametros, C6 a C8 de PowerBudget.Sizing y la fila PL-TCS-HHL de Equipos. |
| Retirada, SERVICIO y SAFE | `calculos_g3.py` calcula inercias, dipolos y giros. `cierre_mdr.py` evalúa reservas, autonomía y tres quemas finitas a 440 N. |
| Latencia | `pd_v07.json` contiene resultados de P/D v0.7. La figura 15 compara el caso inicial con 0.5 h de red. La tabla 16 distingue el caso de cribado EO del 5 %. |

El 31.36 % de entrega EO se obtiene sin máscara. Con el mástil G3 quedan cero ventanas útiles y MI-02 no cumple. Los percentiles EO requieren recepción. Los límites de SERVICIO y recuperación del Sol son estimaciones de Fase 0. MI-10 y MI-12 siguen abiertos.

## Repetición opcional con STK

La comprobación habitual emplea las salidas archivadas. Para repetir el cálculo geométrico de E7 se necesitan Windows, STK 11.2 con automatización COM y el archivo `cad_g3.zip` de PT. Se usa una carpeta de salida vacía y se indica la ruta local al CAD.

~~~powershell
.\exporta_efemerides_G3.ps1 -Destination .\salidas\efemerides
python comprueba_visuales_G3.py salidas/efemerides --cad "RUTA/cad_g3.zip"
~~~

El resultado de `salidas/E7_mascaras_CAD_G3.json` se compara con [la simulación de referencia](datos/E7_mascaras_CAD_G3.json), que incluye la huella SHA-256 del CAD. Las efemérides y el CAD se mantienen fuera del repositorio.

Los [cuatro listados del anexo](Listados.md) conservan la numeración de los scripts originales. El archivo interno `Calculos_MA_MDR.zip` de MA conserva las campañas históricas y las entradas completas de los roles.
