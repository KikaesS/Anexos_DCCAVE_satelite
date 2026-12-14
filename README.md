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
| | | `ATARI_Baseline_v1.2.pdf` | Baseline v1.2 y CONOPS v0. Define los criterios G1 a G7 de la órbita (§03.2) |
| `02_MA` | Análisis de misión | `README.md` | Paquete de cierre MDR Rev16 de MA: qué calcula cada script y de dónde sale cada dato |
| | | `verificar_MA.py`, `resultados_MDR.json` | Recalcula las cifras de MA y las contrasta con los resultados de referencia |
| | | `calculos_g3.py`, `cierre_mdr.py`, `geometria_e7.py`, `comprueba_visuales_G3.py` | Inercias, dipolos y giros; reservas, autonomía y retirada; geometría E7 con las máscaras del CAD G3 |
| | | `generar_figuras.py` | Gráficas de MA |
| | | `datos/` | Entradas: STK (E7, E20, SAFE), SPENVIS (E14), E13 v3.0, extracto de la hoja única v1.4 y resultados de P/D |
| | | `exporta_efemerides_G3.ps1` | Exportación opcional de efemérides desde STK 11.2 |
| | | `entregas/` | Entregas E7, E14 y E15–E16 en PDF |
| `03_PT` | Potencia, térmico y estructura | `E13_Propiedades_para_MA.pdf` | E13 v3.0: masas, inercias, arrastre y margen de potencia |
| | | `E13_propiedades_masa.csv`, `E13_potencia_masa_vigente.csv` | Datos de E13 en CSV |
| | | `E17_Lanzador_y_masas_para_SE.pdf` | E17 v5.6: lanzador, masas y bus eléctrico |
| | | `C21_Potencia_calor_modos.pdf`, `C21_potencia_por_equipo.csv` | C21 v3.4: potencia y calor por modo, con el desglose por equipo |
| | | `C25_Caso_frio.pdf` | C25 v2.12: caso frío y calentadores |
| | | `C29_ESATAN_reducido.pdf` | C29 v2.2: modelo térmico reducido en ESATAN-TMS |
| | | `C11_Dimensionado_1mas1.pdf` | C11 v3.5: cambio a 1 + 1 (potencia, alas, batería, radiador y masa) |
| | | `C13_Distribucion_1mas1.pdf` | C13 v2.2: distribución de equipos y centro de masas |
| | | `C14_CAD_estructura_1mas1.pdf` | C14 v5: CAD, rigidez, resistencia y pandeo |
| | | `C18_Contraste_con_otros_roles.pdf` | C18 v2.5: contraste con los otros roles |
| | | `C28_Nastran_modal_cuasiestatico.pdf` | C28 v1.5: modal y cuasiestático con MSC Nastran |
| | | `C30_Anillo_interfaz_1194.pdf` | C30 v1.1: anillo de interfaz con el adaptador de 1194 mm |
| | | `cad_g3.zip` | CAD de la configuración G3 (CATIA), planos en PDF, STL y scripts de generación |
| `04_PD` | Carga útil, datos y comunicaciones | `pd_calculos.py` | Balances de enlace, volumen descargable, colas a bordo, latencia y figuras |
| | | `datos/` | Entradas del script: ventanas con Sentinel-2C (E7) y pases STK de 60 días (E20) |
| | | `resultados/` | Salidas del script (CSV y `resumen.json`) |
| | | `ATARI_PD_Base.xlsm` | Libro de cálculo de P/D (lleva macros) |
| | | `ATARI_PD_Base_hojas_tecnicas.pdf` | Hojas técnicas del libro de P/D en PDF |
| `05_Plantilla_SystemBudgets` | Todos | `ATARI_SystemBudgets_v1.1.xlsx` | Plantilla de presupuestos de la asignatura con los datos de ATARI. La hoja `Menu` enlaza con cada hoja y resume los resultados clave |

## Reproducción

- **P/D.** Desde `04_PD`: `python pd_calculos.py` (Python 3 con NumPy y Matplotlib). Lee las entradas de `datos/`, reescribe `resultados/` y genera las figuras en `figuras/`. Con los datos incluidos, los resultados salen idénticos a los publicados.
- **MA.** Desde `02_MA`: `python -m pip install -r requirements.txt`, `python verificar_MA.py` y `python generar_figuras.py`. El verificador termina con «MA Rev16. Comprobaciones superadas.». Repetir el cálculo geométrico con STK es opcional (ver `02_MA/README.md`).
- **Hojas de cálculo.** Se abren con Excel. En `SystemBudgets` fallan dos comprobaciones de la hoja *System Summary*, explicadas en el propio libro (hojas *ATARI Coherence* y *ATARI Adaptations*).

## Fuera del repositorio

Los artículos con licencia de la universidad no se publican aquí; se citan en la bibliografía de la memoria.
