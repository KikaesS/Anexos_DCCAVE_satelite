from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from openpyxl import load_workbook


OUT = Path(__file__).resolve().parent
MA = OUT.parents[1]
ROLES = MA.parent
PREVIOUS = OUT.parent / "Resultados_Rev12/resultados_Rev12.json"
G3 = MA / "ATARI_MA_Cierre_G3_2026-12-10"
E6 = MA / "ATARI_MA_Entregas_23_24nov/datos/PT_resumen_2030.csv"
E13 = ROLES / "PT/01_Entregas/E13_propiedades_masa.csv"
E17 = ROLES / "PT/01_Entregas/E17_Lanzador_y_masas_para_SE.pdf"
C21 = ROLES / "PT/01_Entregas/C21_Potencia_calor_modos.pdf"
E13_PDF = ROLES / "PT/01_Entregas/E13_Propiedades_para_MA.pdf"
BUDGET = ROLES / "SE/02_Hoja_Unica/SDC_Budgets_v1.3.xlsx"
SE_MDR = ROLES / "SE/05_Memoria_SE/ATARI_SE_Memoria_Ingenieria_Sistemas_v1.0.docx"
PT_ISL = ROLES / "PT/02_Respuestas_y_peticiones/Respuesta_PT_a_PD_PD8-PD11_20261211.pdf"
A_NOMINAL_M = 7071137.0
MU = 3.986004418e14
DAY = 86400
N = math.sqrt(MU / A_NOMINAL_M**3)
V = N * A_NOMINAL_M


def restore_phase(final_phase_deg, final_da_m):
    target_n = N - math.radians(15 - final_phase_deg) / (10 * DAY)
    drift_da = (MU / target_n**2)**(1 / 3) - A_NOMINAL_M
    return V * (abs(drift_da - final_da_m) + abs(drift_da)) / (2 * A_NOMINAL_M)


def stk_check():
    # Reuse the archived STK session and ephemeris reader. Exports are temporary.
    sys.path.insert(0, str(G3))
    from simula_safe import Session, read_e, stk

    archived = json.loads((G3 / "Resultados/G3_SAFE_STK.json").read_text(encoding="utf-8-sig"))
    baseline_anchor = next(r for r in archived["tabla"]
                           if r["fase_inicial_deg"] == 15 and math.isclose(r["delta_a_km"], -0.18))
    client = Session()
    rows = []
    try:
        version = client.command("GetSTKVersion /", True).strip()
        if client.command("CheckScenario /", True).strip() != "0":
            raise RuntimeError("STK tiene un escenario abierto. Se conserva.")
        with TemporaryDirectory(prefix="atari_ma_safe_") as scratch:
            directory = Path(scratch)
            client.command("New / Scenario ATARI_MA_Cierre_SAFE")
            try:
                client.command(f'SetAnalysisTimePeriod * "{stk.START}" "{stk.STOP_WEEK}"')
                client.command("SetEpoch * UseAnalysisStartTime")
                client.command("Units_SetConnect / Default")

                def states(name, orbit, phase):
                    path = directory / f"{name}.e"
                    stk.satellite(client, name, orbit, phase, 20)
                    client.command(f'ExportDataFile */Satellite/{name} Ephemeris "{path}" Type STK CoordSys Fixed')
                    return read_e(path)

                a, inc, raan = stk.A2
                t, s1, vs1 = states("S1D", (a, 98.18, raan), 0)
                assert t[0] == 0 and math.isclose(t[-1], 7 * DAY)
                radial = s1 / np.linalg.norm(s1, axis=1, keepdims=True)
                velocity = vs1 + np.cross([0, 0, 7.292115e-5], s1)
                transverse = velocity - np.sum(velocity * radial, axis=1, keepdims=True) * radial
                transverse /= np.linalg.norm(transverse, axis=1, keepdims=True)

                def measure(i, phase, da):
                    tt, r, _ = states(f"A2_{i}", (a + da / 1000, inc, raan), -phase)
                    assert np.array_equal(t, tt)
                    separation = np.linalg.norm(r - s1, axis=1)
                    phi = np.degrees(np.arctan2(-np.sum(r * transverse, axis=1), np.sum(r * radial, axis=1)))
                    return {
                        "fase_inicial_deg": phase, "sesgo_semieje_m": da, "min_separacion_km": float(separation.min()),
                        "fase_final_deg": float(phi[-1]), "delta_v_retorno_10d_m_s": restore_phase(float(phi[-1]), da),
                    }

                anchor = measure(0, 15, -180)
                assert math.isclose(anchor["min_separacion_km"], baseline_anchor["separacion_min_km"], abs_tol=0.1)
                assert math.isclose(anchor["fase_final_deg"], baseline_anchor["fase_final_deg"], abs_tol=0.002)
                cases = [(phase, da) for phase in (14, 15, 16) for da in (-200, 200)]
                for index, (phase, da) in enumerate(cases, 1):
                    rows.append(measure(index, phase, da))
            finally:
                client.command("Unload / *")
            assert client.command("CheckScenario /", True).strip() == "0"
            log = "\n".join(client.log).replace(str(directory), "{efemerides_temporales}")
    finally:
        client.socket.close()

    (OUT / "STK_SAFE_Rev13_Connect.txt").write_text(log, encoding="utf-8")
    return {"version": version, "duracion_dias": 7, "paso_s": 20, "replica_G3": anchor,
            "casos": rows, "separacion_min_km": min(r["min_separacion_km"] for r in rows),
            "fase_final_intervalo_deg": [min(r["fase_final_deg"] for r in rows), max(r["fase_final_deg"] for r in rows)],
            "delta_v_max_retorno_m_s": max(r["delta_v_retorno_10d_m_s"] for r in rows)}


def calculations(stk_results):
    data = json.loads(PREVIOUS.read_text(encoding="utf-8"))
    mass = data["masa_y_dv"]["seca_kg"]
    rho, cda = 1e-13, 62
    drop = A_NOMINAL_M * rho * cda / mass * V * 7 * DAY
    with E6.open(encoding="utf-8-sig", newline="") as stream:
        e6 = next(r for r in csv.DictReader(stream) if r["caso"] == "A2")
    angle = 90 - float(e6["abs_beta_min_deg"])
    inertia = data["ma10_sensibilidad"]["inercia_E13_kgm2"]
    torque = data["ma10_sensibilidad"]["par_Nm"]
    recoveries = []
    for deg in (angle, 180):
        for available in (29.36, 20, 10):
            radians = math.radians(deg)
            peak = min(math.sqrt(inertia * torque * radians), available)
            minutes = (inertia * radians / peak + peak / torque) / 60
            recoveries.append({"angulo_deg": deg, "momento_disponible_Nms": available, "tiempo_ideal_min": minutes})

    service_days = 3
    stored_momentum_80_percent = 0.8 * 36.7
    maneuver_reserve = 3.91
    housed_per_day = 1.3
    extended_per_day = 27.0
    housed_h = housed_per_day * service_days
    maximum_extended_h = 24 * (stored_momentum_80_percent - maneuver_reserve - housed_h) / (extended_per_day - housed_per_day)
    assert 20 < maximum_extended_h < 21

    s1d = [
        {"fase_deg": phase, "depresion_deg": phase / 2, "margen_base_deg": 10 - phase / 2,
         "separacion_coplanaria_km": 2 * A_NOMINAL_M * math.sin(math.radians(phase) / 2) / 1000}
        for phase in (14, 15, 16)
    ]
    assert 100 + drop <= 200
    assert stk_results["separacion_min_km"] > 100 and stk_results["delta_v_max_retorno_m_s"] < 1

    # Compare the approved workbook with the C21 v3.4 sensitivity.
    book = load_workbook(BUDGET, data_only=True, read_only=True)
    sizing = book["PowerBudget.Sizing"]
    baseline_safe_w = sizing["C8"].value
    baseline_nominal_w = sizing["C7"].value
    mass_summary = book["MassBudget.Summary"]
    assert math.isclose(mass_summary["B24"].value, mass)
    assert math.isclose(mass_summary["B25"].value, data["masa_y_dv"]["propelente_kg"])
    assert math.isclose(mass_summary["B26"].value, data["masa_y_dv"]["lanzamiento_kg"])
    heater = next(r for r in book["Equipos"].values if r[0] == "PL-TCS-HHL")
    assert heater[10] == 0
    book.close()

    pt_safe_w = 1197
    pt_nominal_eclipse_wh = 871
    pt_nominal_w = 2763
    backup_w = (166.2 - 25.6) * 1.32
    supply_wh = 4000 * 0.8 * 0.70 * 0.90
    pt_eclipse_19p4_wh = pt_nominal_eclipse_wh + pt_nominal_w * (19.4 - 18.91) / 60
    pt_usable_wh = supply_wh - pt_nominal_eclipse_wh
    c21_endurance = {
        "sin_sol_h": pt_usable_wh / pt_safe_w,
        "sin_sol_respaldo_h": pt_usable_wh / (pt_safe_w + backup_w),
        "bateria_1p3h_eclipse_19p4_kWh": (pt_eclipse_19p4_wh + 1.3 * pt_safe_w) / 504,
        "bateria_1p3h_eclipse_19p4_respaldo_kWh": (pt_eclipse_19p4_wh + 1.3 * (pt_safe_w + backup_w)) / 504,
    }
    assert abs(c21_endurance["sin_sol_h"] - 0.957) < 0.001
    source_paths = (PREVIOUS, G3 / "Resultados/G3_SAFE_STK.json", E6, E13, E13_PDF, E17, PT_ISL, BUDGET, SE_MDR, C21)
    return {
        "fuentes_sha256": {str(p.relative_to(ROLES)): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths},
        "safe_orbital": {"masa_seca_kg": mass, "CdA_m2": cda, "densidad_kg_m3": rho, "caida_semieje_7d_m": drop,
                         "sesgo_de_diseno_m": 200, "STK": stk_results},
        "ma10_giros_ideales": recoveries,
        "contraste_potencia_safe": {
            "se_v4_autonomia_nominal_y_respaldo_h": [1.05, 0.90],
            "hoja_v1p3_nominal_y_safe_eclipse_W": [baseline_nominal_w, baseline_safe_w],
            "pt_c21_v3p4": c21_endurance,
        },
        "servicio_solo_ruedas": {"momento_80_pct_Nms": stored_momentum_80_percent, "reserva_giro_Nms": maneuver_reserve,
                                "momento_gradiente_integ_72h_ORU_en_hueco_Nms": housed_h,
                                "momento_gradiente_integ_72h_ORU_fuera_Nms": extended_per_day * service_days,
                                "horas_ORU_fuera_escenario_gradiente_sin_perturbaciones_adicionales": maximum_extended_h},
        "mi01_visibilidad_geometrica": s1d,
        "inyeccion_E17": {"delta_v_asignado_m_s": 21, "delta_v_3sigma_sin_nodo_m_s": 19.7,
                          "delta_v_3sigma_con_nodo_m_s": 23.6, "deficit_3sigma_con_nodo_m_s": 2.6},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reusar-stk", action="store_true", help="Actualiza el contraste con el SAFE orbital ya ejecutado")
    output = OUT / "resultados_Rev13.json"
    if parser.parse_args().reusar_stk:
        stk_results = json.loads(output.read_text(encoding="utf-8"))["safe_orbital"]["STK"]
    else:
        stk_results = stk_check()
    result = calculations(stk_results)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "fuentes_sha256"}, ensure_ascii=False, indent=2))

