# Anexos de la memoria MDR de ATARI

Material complementario de la memoria `ATARI_Memoria_MDR_v7` (anexo C), trabajo de Fase 0 de DCCAVE 2026/27, misión A (*Space Data Center*).

Cada carpeta corresponde a un rol. Los códigos (SE-01, E13, C21…) son los de la Tabla 59 de la memoria, que da el título y la versión de cada documento.

## Contenido

| Carpeta | Rol | Archivo | Qué es |
|---|---|---|---|
| `01_SE` | Ingeniería de sistemas | `SDC_Budgets_v1.4.xlsx` | Hoja única de presupuestos de masa y potencia. Es la fuente de toda cifra de masa y potencia de la memoria |
| | | `ATARI_SE_01_Notas_Decision_v4.pdf` | SE-01, notas de decisión |
| | | `ATARI_SE_07_Estudio_Orbita_Accesos_v1.pdf` | SE-07, estudio de órbita y accesos |
| | | `ATARI_SE_07_Simulador_Accesos.html` | Simulador de accesos de SE-07 (se abre en el navegador) |
| | | `ATARI_SE_08_Alternativa_Sentinel2_Completo_v1.pdf` | SE-08, alternativa con Sentinel-2 completo |
| `02_MA` | Análisis de misión | `calculos_Rev13.py` | Cálculos de cierre de MA (Rev13) |
| | | `resultados_Rev13.json` | Resultados de esos cálculos |
| | | `STK_SAFE_Rev13_Connect.txt` | Órdenes de STK Connect del caso SAFE |
| `03_PT` | Potencia, térmico y estructura | `E13_Propiedades_para_MA.pdf` | E13 v3.0: masas, inercias, arrastre y margen de potencia |
| | | `E13_propiedades_masa.csv`, `E13_potencia_masa_vigente.csv` | Datos de E13 en CSV |
| | | `E17_Lanzador_y_masas_para_SE.pdf` | E17 v5.6: lanzador, masas y bus eléctrico |
| | | `C21_Potencia_calor_modos.pdf`, `C21_potencia_por_equipo.csv` | C21 v3.4: potencia y calor por modo, con el desglose por equipo |
| | | `C25_Caso_frio.pdf` | C25 v2.12: caso frío y calentadores |
| | | `C29_ESATAN_reducido.pdf` | C29 v2.2: modelo térmico reducido en ESATAN-TMS |
| | | `cad_g3.zip` | CAD de la configuración G3 (CATIA), planos en PDF, STL y scripts de generación |
| `04_PD` | Carga útil, datos y comunicaciones | `pd_calculos.py` | Balances de enlace, volumen descargable, colas a bordo, latencia y figuras |
| | | `datos/` | Entradas del script: ventanas con Sentinel-2C (E7) y pases STK de 60 días (E20) |
| | | `resultados/` | Salidas del script (CSV y `resumen.json`) |
| | | `ATARI_PD_Base.xlsm` | Libro de cálculo de P/D (lleva macros) |
| | | `ATARI_PD_Base_hojas_tecnicas.pdf` | Hojas técnicas del libro de P/D en PDF |
| `05_Plantilla_SystemBudgets` | Todos | `ATARI_SystemBudgets_v1.1.xlsx` | Plantilla de presupuestos de la asignatura con los datos de ATARI. La hoja `Menu` enlaza con cada hoja y resume los resultados clave |

## Reproducción

- **P/D.** Desde `04_PD`: `python pd_calculos.py` (Python 3 con NumPy y Matplotlib). Lee las entradas de `datos/`, reescribe `resultados/` y genera las figuras en `figuras/`. Con los datos incluidos, los resultados salen idénticos a los publicados.
- **MA.** `calculos_Rev13.py` documenta los cálculos de cierre, pero lee entradas de las carpetas de trabajo del equipo que no están en este repositorio. Sirve como registro del cálculo; sus resultados son los de `resultados_Rev13.json`.
- **Hojas de cálculo.** Se abren con Excel. En `SystemBudgets` fallan dos comprobaciones de la hoja *System Summary*, explicadas en el propio libro (hojas *ATARI Coherence* y *ATARI Adaptations*).

## Fuera del repositorio

Los artículos con licencia de la universidad no se publican aquí; se citan en la bibliografía de la memoria.
