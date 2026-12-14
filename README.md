# Anexos de la memoria MDR de ATARI

Material complementario de la memoria `ATARI_Memoria_MDR_v7` (anexo C), trabajo de Fase 0 de DCCAVE 2026/27, misión A (*Space Data Center*).

Cada carpeta corresponde a un rol. El repositorio reúne los scripts con sus datos de entrada y sus resultados, las hojas de cálculo, el CAD y los estudios SE-07 y SE-08. Los códigos (SE-07, E13, C21…) son los de la Tabla 59 de la memoria, que da el título y la versión de cada documento. Los demás documentos internos de esa tabla no se publican aquí.

## Contenido

| Carpeta | Rol | Archivo | Qué es |
|---|---|---|---|
| `01_SE` | Ingeniería de sistemas | `SDC_Budgets_v1.4.xlsx` | Hoja única de presupuestos de masa y potencia. Es la fuente de toda cifra de masa y potencia de la memoria |
| | | `ATARI_SE_07_Estudio_Orbita_Accesos_v1.pdf` | SE-07, estudio de órbita y accesos |
| | | `ATARI_SE_07_Simulador_Accesos.html` | Simulador de accesos de SE-07 (se abre en el navegador) |
| | | `ATARI_SE_08_Alternativa_Sentinel2_Completo_v1.pdf` | SE-08, alternativa con Sentinel-2 completo |
| `02_MA` | Análisis de misión | `README.md` | Paquete de cierre MDR Rev16 de MA: qué calcula cada script y de dónde sale cada dato |
| | | `verificar_MA.py`, `resultados_MDR.json` | Recalcula las cifras de MA y las contrasta con los resultados de referencia |
| | | `calculos_g3.py`, `cierre_mdr.py`, `geometria_e7.py`, `comprueba_visuales_G3.py` | Inercias, dipolos y giros; reservas, autonomía y retirada; geometría E7 con las máscaras del CAD G3 |
| | | `generar_figuras.py` | Gráficas de MA |
| | | `datos/` | Entradas: STK (E7, E20, SAFE), SPENVIS (E14), E13 v3.0, extracto de la hoja única v1.4 y resultados de P/D |
| | | `exporta_efemerides_G3.ps1` | Exportación opcional de efemérides desde STK 11.2 |
| `03_PT` | Potencia, térmico y estructura | `E13_propiedades_masa.csv`, `E13_potencia_masa_vigente.csv` | E13 v3.0: masas, inercias y potencia en CSV |
| | | `C21_potencia_por_equipo.csv` | C21 v3.4: potencia por equipo y modo |
| | | `cad_g3.zip` | CAD de la configuración G3 (CATIA), planos en PDF, STL y scripts de generación |
| `04_PD` | Carga útil, datos y comunicaciones | `pd_calculos.py` | Balances de enlace, volumen descargable, colas a bordo, latencia y figuras |
| | | `datos/` | Entradas del script: ventanas con Sentinel-2C (E7) y pases STK de 60 días (E20) |
| | | `resultados/` | Salidas del script (CSV y `resumen.json`) |
| | | `ATARI_PD_Base.xlsm` | Libro de cálculo de P/D (lleva macros) |
| `05_Plantilla_SystemBudgets` | Todos | `ATARI_SystemBudgets_v1.1.xlsx` | Plantilla de presupuestos de la asignatura con los datos de ATARI. La hoja `Menu` enlaza con cada hoja y resume los resultados clave |

## Reproducción

- **P/D.** Desde `04_PD`: `python pd_calculos.py` (Python 3 con NumPy y Matplotlib). Lee las entradas de `datos/`, reescribe `resultados/` y genera las figuras en `figuras/`. Con los datos incluidos, los resultados salen idénticos a los publicados.
- **MA.** Desde `02_MA`: `python -m pip install -r requirements.txt`, `python verificar_MA.py` y `python generar_figuras.py`. El verificador termina con «MA Rev16. Comprobaciones superadas.». Repetir el cálculo geométrico con STK es opcional (ver `02_MA/README.md`).
- **Hojas de cálculo.** Se abren con Excel. En `SystemBudgets` fallan dos comprobaciones de la hoja *System Summary*, explicadas en el propio libro (hojas *ATARI Coherence* y *ATARI Adaptations*).

## Fuera del repositorio

Los artículos con licencia de la universidad no se publican aquí; se citan en la bibliografía de la memoria.
