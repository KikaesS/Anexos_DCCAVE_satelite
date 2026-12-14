"""Verifica los resultados de MA Rev16 con las entradas incluidas en datos/."""
import calculos_g3
import cierre_mdr
from datetime import datetime, timedelta, timezone
from pathlib import Path
import csv
import json
import math
from statistics import mean, quantiles

HERE = Path(__file__).resolve().parent
DATA = HERE / "datos"
EPOCH = datetime(2030, 1, 1, tzinfo=timezone.utc)
SECONDS_PER_DAY = 86400


def rows(file):
    with file.open(encoding='utf-8-sig', newline='') as source:
        return list(csv.DictReader(source))


def near(label, value, expected, tolerance):
    if not math.isclose(value, expected, rel_tol=0, abs_tol=tolerance):
        raise SystemExit(f'{label}: {value:.9g}, esperado {expected:.9g} ± {tolerance:g}')
    print(f'{label} = {value:.9g}')


def s2c(ma):
    source = ma
    cohorts = [r for r in rows(source / 'E7_S2C_cohortes_24h.csv') if float(r['TB_dia']) == 1.5]
    if len(cohorts) != 60:
        raise SystemExit(f'E7: {len(cohorts)} cohortes, esperadas 60')
    daily = [float(r['servido_GB']) / float(r['generado_GB']) for r in cohorts]
    generated = sum(float(r['generado_GB']) for r in cohorts)
    delivered = sum(float(r['servido_GB']) for r in cohorts)
    dropped = sum(float(r['desborde_GB']) for r in cohorts)
    expired = sum(float(r['vencimiento_GB']) for r in cohorts)
    near('E7 volumen generado (GB)', generated, 90000, 0.001)
    near('E7 volumen recibido en plazo (GB)', delivered, 28222.593001376383, 0.001)
    near('E7 balance de volumen (GB)', delivered + dropped + expired, generated, 0.001)
    near('E7 fracción media en plazo (%)', 100 * mean(daily), 31.35843666819598, 1e-8)
    window = rows(source / 'E7_S2C_ventanas_25deg.csv')[0]
    near('E7 capacidad de la primera ventana útil (GB)', float(window['duracion_util_s']) * 600 / 8000, 111.0, 1e-9)


def parse_utc(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc)


def e20(ma):
    source = ma / 'E20_STK_Pases_60dias_UTC.csv'
    spans = sorted((parse_utc(r['inicio_utc']), parse_utc(r['fin_utc'])) for r in rows(source))
    union = []
    for start, stop in spans:
        if start >= stop:
            raise SystemExit('E20: se encontró un pase con duración no positiva')
        if union and start <= union[-1][1]:
            union[-1] = (union[-1][0], max(union[-1][1], stop))
        else:
            union.append((start, stop))
    daily_seconds = []
    for i in range(60):
        start = EPOCH + timedelta(days=i)
        stop = start + timedelta(days=1)
        daily_seconds.append(sum(
            (min(b, stop) - max(a, start)).total_seconds()
            for a, b in union if a < stop and b > start
        ))
    durations = [(stop - start).total_seconds() / 60 for start, stop in union]
    gaps = [(after[0] - before[1]).total_seconds() / 3600 for before, after in zip(union, union[1:])]
    near('E20 ventanas unidas', len(union), 2186, 0)
    near('E20 pases unidos al día', len(union) / len(daily_seconds), 36.43, 0.005)
    near('E20 duración media de pase (min)', mean(durations), 7.73, 0.005)
    near('E20 duración mínima de pase (min)', min(durations), 0.54, 0.005)
    near('E20 duración máxima de pase (min)', max(durations), 9.61, 0.005)
    near('E20 tiempo en contacto (%)', 100 * mean(daily_seconds) / SECONDS_PER_DAY, 19.56, 0.005)
    near('E20 hueco interior medio (h)', mean(gaps), 0.530, 0.0005)
    near('E20 p95 del hueco interior (h)', quantiles(gaps, n=100, method='inclusive')[94], 1.369, 0.0005)
    near('E20 contacto medio (min/día)', mean(daily_seconds) / 60, 281.6692641666695, 1e-6)
    near('E20 mínimo diario (min/día)', min(daily_seconds) / 60, 273.82806666670365, 1e-6)
    near('E20 hueco interior máximo (h)', max(gaps), 1.4743836111112292, 1e-6)
    volume = mean(daily_seconds) * 600e6 * 0.90 / (8 * 1e12)
    near('E20 capacidad geométrica (TB/día)', volume, 1.1407605198750115, 1e-8)


def radiation(ma):
    folder = ma
    by_depth = {float(r['al_mm']): r for r in rows(folder / 'ATARI_E14_SPENVIS_Dosis.csv')}
    for depth, short, long in ((2.8, 4.042, 16.760), (10.0, 0.5858, 2.423)):
        near(f'E14 TID SAPPHIRE a {depth:g} mm y 2 años (krad(Si))',
             float(by_depth[depth]['sapphire_2a_rad_si']) / 1000, short, 1e-9)
        near(f'E14 TID SAPPHIRE a {depth:g} mm y 8 años (krad(Si))',
             float(by_depth[depth]['sapphire_8a_rad_si']) / 1000, long, 1e-9)
    protons = {
        float(r['eje_original']): float(r['fluencia_integral_10mm_menos2_sr_menos1'])
        for r in rows(folder / 'ATARI_E14_SPENVIS_Espectros.csv') if r['espectro'] == 'proton'
    }
    fluence_to_events = (4 * math.pi / 1e4) * 4e-9
    events_band = (protons[100.0] - protons[200.0]) * fluence_to_events
    events_saturation = protons[100.0] * fluence_to_events
    events_oru = events_saturation * (730 / 2920) * 16
    near('E14 SEFI Orin, 100 a 200 MeV (eventos por módulo en 8 años)', events_band, 21.3, 0.05)
    near('E14 SEFI Orin, >100 MeV (eventos por módulo en 8 años)', events_saturation, 32.5, 0.05)
    near('E14 SEFI Orin, >100 MeV (eventos por ORU en 2 años)', events_oru, 130, 0.5)
    near('E14 intervalo medio entre SEFI Orin (días por ORU)', 730 / events_oru, 5.6, 0.05)


A_NOMINAL_M = 7071137.0
MU = 3.986004418e14
DAY = 86400
N = math.sqrt(MU / A_NOMINAL_M**3)
V = N * A_NOMINAL_M


def restore_phase(final_phase_deg, final_da_m):
    target_n = N - math.radians(15 - final_phase_deg) / (10 * DAY)
    drift_da = (MU / target_n**2)**(1 / 3) - A_NOMINAL_M
    return V * (abs(drift_da - final_da_m) + abs(drift_da)) / (2 * A_NOMINAL_M)



def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def compare(actual, expected, label):
    if isinstance(expected, dict):
        if set(actual) != set(expected):
            raise ValueError(f"{label} tiene campos distintos a la referencia")
        for key in expected:
            compare(actual[key], expected[key], f"{label}.{key}")
    elif isinstance(expected, list):
        for i, (x, y) in enumerate(zip(actual, expected, strict=True)):
            compare(x, y, f"{label}[{i}]")
    elif isinstance(expected, (float, int)):
        if not math.isclose(actual, expected, rel_tol=1e-8, abs_tol=1e-7):
            raise ValueError(f"{label} = {actual}, referencia {expected}")
    elif actual != expected:
        raise ValueError(f"{label} = {actual}, referencia {expected}")


def orbital(model):
    a2 = next(r for r in rows(DATA / "PT_resumen_2030.csv") if r["caso"] == "A2")
    near("A2 altitud (km)", float(a2["altura_km"]), 693, 0)
    near("A2 LTAN (h)", float(a2["ltan_h"]), 18, 0)
    near("A2 periodo circular (min)", 2*math.pi/N/60, float(a2["periodo_min"]), 1e-5)
    near("E6 eclipse cilíndrico (min)", float(a2["eclipse_cil_min"]), 18.91, .005)
    near("E6 irradiancia mínima (W/m²)", float(a2["flujo_min_W_m2"]), 1316.6, .05)
    dry = model["masa_kg"]["seca"]
    dv = 255 * 1.1 / math.cos(math.radians(20))
    near("Presupuesto de maniobras (m/s)", dv, 298.5, .05)
    near("Propelente (kg)", dry*math.expm1(dv/(220*9.80665)), model["masa_kg"]["propelente"], 1e-5)
    safe = read(DATA / "SAFE_200m.json")
    drop = A_NOMINAL_M * safe["densidad_kg_m3"] * safe["CdA_m2"] / dry * V * 7 * DAY
    near("SAFE caída de semieje en 7 días (m)", drop, safe["caida_semieje_7d_m"], 1e-5)
    cases = safe["STK"]["casos"]
    if len(cases) != 6 or drop + 100 > safe["sesgo_de_diseno_m"]:
        raise ValueError("Revisar el barrido SAFE de 200 m")
    near("SAFE separación mínima, ±200 m (km)", min(r["min_separacion_km"] for r in cases), 1535, .5)
    costs = [restore_phase(r["fase_final_deg"], r["sesgo_semieje_m"]) for r in cases]
    compare(costs, [r["delta_v_retorno_10d_m_s"] for r in cases], "SAFE")
    near("SAFE recuperación en diez días (m/s)", max(costs), .351, .0005)


def main():
    if not __debug__:
        raise SystemExit("Ejecutar sin -O para mantener todas las comprobaciones.")
    model = calculos_g3.main()
    final = cierre_mdr.calculate(model)
    compare({"g3": model, "cierre": final}, read(HERE / "resultados_MDR.json"), "Rev16")
    orbital(model)
    links = read(DATA / "E7_mascaras_CAD_G3.json")
    near("S1D visibilidad mínima muestreada en ATARI (%)",
         min(r["visibilidad_mastil_pct"] for r in links["S1D_7d_STK"]), 100, 0)
    print("E7. Caso geométrico sin máscara")
    s2c(DATA)
    near("Ventanas sin máscara", links["S2C_60d_STK"]["replica_E7_sin_mascara"]["ventanas_utiles"], 528, 0)
    mast = links["S2C_60d_STK"]["STL_radio_70_mm"]
    near("E7 ventanas útiles con el mástil G3", mast["ventanas_utiles"], 0, 0)
    near("E7 volumen recibido con el mástil G3 (%)", mast["entregado_pct"], 0, 0)
    e20(DATA)
    radiation(DATA)
    near("SERVICIO límite con reserva cíclica (h)", final["servicio"]["limite_con_reserva_h"], 12.54, .005)
    near("SAFE con respaldo tras 19.4 min (min)", model["SAFE"]["autonomia_eclipse_19p4_min"][1], 48.7, .05)
    near("Retirada en tres quemas finitas (m/s)", final["tres_tramos_finitos"]["dv_total_ms"], 182.21, .005)
    subset = model["PD_v0p7"]["cribado_EO"]["0.05"]
    near("P/D p95 EO con recepción y cribado del 5 % (h)", subset["EO_p95_h"], 23.47, .005)
    print("MA Rev16. Comprobaciones superadas.")


if __name__ == "__main__":
    main()
