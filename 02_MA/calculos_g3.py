"""E13 v3.0, consumos de la Hoja Única v1.4 y última quema de referencia."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent / "datos"
E13 = DATA / "E13_propiedades_masa_g3.csv"
E6 = DATA / "PT_resumen_2030.csv"
RE, MU, G0, DAY = 6378137.0, 3.986004418e14, 9.80665, 86400
R_APO = RE + 693000
MOTION = math.sqrt(MU / R_APO**3)


def tensor(row):
    xx, yy, zz, xy, xz, yz = [float(row[f"I{k}_kgm2"]) for k in ("xx", "yy", "zz", "xy", "xz", "yz")]
    return np.array([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]])


def finite_check(initial_mass, impulse, exhaust, thrust, step):
    v_apogee = math.sqrt(MU * (2 / R_APO - 2 / (R_APO + RE + 120000)))
    initial = np.array([R_APO, 0.0, 0.0, v_apogee, initial_mass])
    duration = initial_mass * exhaust * -math.expm1(-impulse/exhaust) / thrust

    def derivative(state):
        pos, vel, mass = state[:2], state[2:4], state[4]
        accel = -MU * pos / np.linalg.norm(pos)**3 - thrust * vel / (mass * np.linalg.norm(vel))
        return np.r_[vel, accel, -thrust / exhaust]

    state = initial
    remaining = duration
    while remaining > 1e-10:
        h = min(step, remaining)
        k1 = derivative(state)
        k2 = derivative(state + h / 2 * k1)
        k3 = derivative(state + h / 2 * k2)
        k4 = derivative(state + h * k3)
        state = state + h / 6 * (k1 + 2*k2 + 2*k3 + k4)
        remaining -= h

    pos, vel = state[:2], state[2:4]
    rn, vn2 = np.linalg.norm(pos), vel @ vel
    e = np.linalg.norm((vn2 - MU / rn) * pos - (pos @ vel) * vel) / MU
    a = 1 / (2 / rn - vn2 / MU)
    return {"duracion_min": duration / 60, "perigeo_osculante_km": (a * (1 - e) - RE) / 1000}


def main():
    se = json.loads((DATA / "hoja_v14.json").read_text(encoding="utf-8"))
    dry, fuel, wet = se["masa_seca_prop_lanz_kg"]
    t_ecl_h = se["eclipse_min"] / 60
    sep_w, nom_ecl_w, safe_ecl_w = se["potencia_sep_nom_ecl_safe_ecl_W"]
    assert se["calentador_PL_TCS_HHL_W"] == 60 and abs(safe_ecl_w - 1197) < 1

    with E13.open(encoding="utf-8-sig", newline="") as stream:
        props = list(csv.DictReader(stream))
    inertias = [tensor(row) for row in props]
    theta = math.radians(1)
    rates = [
        {"estado": row["estado"], "masa_kg": float(row["m_kg"]),
         "inercia_principal_max_kgm2": float(max(np.linalg.eigvalsh(matrix))),
         "momento_Y_gravedad_Nms_dia": float(-3 * MOTION**2 * matrix[0, 2] * DAY)}
        for row, matrix in zip(props, inertias)
    ]
    for row in rates:
        i_max = row["inercia_principal_max_kgm2"]
        row["giro_1deg_120s_par_Nm"] = i_max * 4 * theta / 120**2
        row["giro_1deg_120s_pico_Nms"] = i_max * 2 * theta / 120

    i_safe = rates[2]["inercia_principal_max_kgm2"]
    assert abs(rates[2]["masa_kg"] - wet) < 0.1
    p_radial_mm = math.hypot(float(props[0]["x_m"]), float(props[0]["y_m"])) * 1000
    service_normal = max(abs(row["momento_Y_gravedad_Nms_dia"]) for row in rates[5:7])
    service_transfer = max(abs(row["momento_Y_gravedad_Nms_dia"]) for row in rates[7:11])
    service_slew = max(row["giro_1deg_120s_pico_Nms"] for row in rates[5:])
    cap = .8 * 36.7
    duty_limit_hours = 24 * (cap - service_slew - 3 * service_normal) / (service_transfer - service_normal)
    assert 0 < duty_limit_hours < 72 and service_slew < cap

    tau_other = 0.00072
    dipoles = {}
    for case, rate in (("servicio_transferencia", service_transfer), ("safe_en_plano", 41.0), ("safe_fuera_plano", 361.0)):
        torque = rate / DAY + tau_other
        dipoles[case] = {"requerido_Am2": torque / (25e-6 * .5), "hasta_80pct_sin_descarga_h": cap / torque / 3600}

    eclipse_19p4_h = 19.4 / 60
    backed_up_w = safe_ecl_w + (166.2 - 25.6) * 1.32
    wh_per_installed_kwh = 1000 * .8 * .70 * .90

    def available_minutes(eclipse_h, power):
        return 60 * (4 * wh_per_installed_kwh - nom_ecl_w * eclipse_h) / power

    with E6.open(encoding="utf-8-sig", newline="") as stream:
        orbit = next(row for row in csv.DictReader(stream) if row["caso"] == "A2")
    angle_nominal = 90 - float(orbit["abs_beta_min_deg"])
    slews = []
    for deg in (angle_nominal, 180):
        angle = math.radians(deg)
        for h_available in (cap, 20, 10):
            peak = min(h_available, math.sqrt(i_safe * .20 * angle))
            minutes = (i_safe * angle / peak + peak / .20) / 60
            slews.append({"angulo_deg": deg, "momento_Nms": h_available, "giro_min": minutes})

    # Terminal descent sensitivity in a central field, starting from the 120 km pre-orbit.
    exhaust = 220 * G0
    v_apo = lambda altitude: math.sqrt(MU * (2/R_APO - 2/(R_APO + RE + altitude*1000)))
    delta = v_apo(120) - v_apo(50)
    terminal_initial_mass = (dry + 230) * math.exp((v_apo(120) - v_apo(693)) / exhaust)
    finite = {}
    for force in (440, 88, 44):
        one = finite_check(terminal_initial_mass, delta, exhaust, force, 1.0)
        check = finite_check(terminal_initial_mass, delta, exhaust, force, 0.5)
        assert abs(one["perigeo_osculante_km"] - check["perigeo_osculante_km"]) < .001
        finite[str(force)] = one

    pd = json.loads((DATA / "pd_v07.json").read_text(encoding="utf-8"))
    return {
            "masa_kg": {"seca": dry, "propelente": fuel, "lanzamiento": wet},
            "centro_masas_radial_lanzamiento_mm": p_radial_mm,
            "aocs_E13_G3": rates,
            "servicio_72h": {"ORU_en_hueco_Nms": 3*service_normal, "ORU_en_transferencia_Nms": 3*service_transfer,
                             "max_h_transferencia_solo_gradiente": duty_limit_hours, "reserva_giro_Nms": service_slew},
            "dipolo": dipoles,
            "SAFE": {"P_separacion_W": sep_w, "P_safe_eclipse_W": safe_ecl_w, "P_nom_eclipse_W": nom_ecl_w,
                     "autonomia_eclipse_18p91_min": [available_minutes(t_ecl_h, p) for p in (safe_ecl_w, backed_up_w)],
                     "autonomia_eclipse_19p4_min": [available_minutes(eclipse_19p4_h, p) for p in (safe_ecl_w, backed_up_w)],
                     "bateria_1p3h_eclipse_19p4_kWh": [(nom_ecl_w * eclipse_19p4_h + p*1.3)/wh_per_installed_kwh
                                                      for p in (safe_ecl_w, backed_up_w)],
                     "giros_ideales": slews, "e6_irradiancia_minima_utc": orbit["flujo_min_utc"],
                     "e6_temporada_eclipse_inicio_fin_utc": [orbit["temporada_inicio_utc"], orbit["temporada_fin_utc"]]},
            "E15_quema_terminal_finita_apogeo": {"masa_inicial_kg": terminal_initial_mass, "dv_comparacion_m_s": delta,
                                                "casos_por_empuje_N": finite},
            "PD_v0p7": {key: pd[key] for key in ("latencia_distribucion", "alertas", "cribado_EO", "SEFI_Orin")}}


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, ensure_ascii=False))
