"""ATARI · P/D · cálculos de la Fase 0 (v0.3, 11 dic 2026).

Reproduce los números del informe P/D:
  1. Balance de enlace de descarga en banda X y de TT&C en banda S.
  2. Volumen descargable al día (V_DL) con los pases STK de 60 días de MA E20 (4 estaciones, máscara 10°).
  3. Simulación de colas a bordo (ISL -> buffer bruto -> ORU -> buffer de producto -> descarga):
     ocupación máxima del buffer (PL-DM-01), latencia por tramos y p95 de la distribución extremo a extremo (MI-06,
     criterio de SE-01 v2 #17), latencia de las alertas y caso con cribado de alertas EO.
  4. Figuras para el informe.

Uso (desde esta carpeta):  python pd_calculos.py
Entradas: ventanas S2C de MA E7 (E7_S2C_ventanas_25deg.csv) y pases STK de 60 días de MA E20 (E20_STK_Pases_60dias_UTC.csv).
v0.2: los pases son la serie STK de 60 días (antes se repetía la semana de E7, lo que desalineaba pases y ventanas S2C).
v0.3: portadora X a 8.20 GHz (la de 8.15 GHz se salía de la banda por abajo); p95 de t1 = 0.95 T; balances en SAFE con la peor
     actitud; estadística de pases; disponibilidad por modo; MI-04; volumen de telemetría; tasa de SEFI con toda la fluencia > 100 MeV.
Redondeo: se calcula sin redondear; el redondeo de presentación es el de Normas_redaccion_memoria.md §3.
Salidas: resultados/*.csv, resultados/resumen.json y figuras/*.png.
Etiquetas: [BL] Baseline v1.2 · [F] fuente publicada · [M] analogía · [TBC] valor de trabajo.
"""
import csv, json, math, os
from collections import deque
from datetime import datetime
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AQUI = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(AQUI, "resultados"); FIG = os.path.join(AQUI, "figuras")
os.makedirs(RES, exist_ok=True); os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10, "axes.grid": True, "grid.color": "#D9D9D9", "grid.linewidth": .6,
                     "axes.edgecolor": "black", "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black",
                     "xtick.labelcolor": "black", "ytick.labelcolor": "black", "axes.axisbelow": True, "legend.frameon": False})
# colores de la plantilla de la memoria (Normas_redaccion_memoria.md)
VERDE, VERDE2, GRIS, AZUL, ROJO = "#76923C", "#5FBE1C", "#555555", "#31849B", "#C0504D"

# ------------------------------------------------------------------ hipótesis
H = {
    "h_km": 693.0,              # [BL] órbita A2
    "R_E_km": 6378.137,
    "V_SAR_GB_dia": 1450.0,     # [BL] dimensionante S1D
    "V_EO_GB_dia": 1500.0,      # [BL] dimensionante S2C
    "mem_EO_GB": 300.0,         # [F7] 2,4 Tbit
    "R_ISL_Gbit_s": 0.6,        # [F4] tasa útil
    "t_adq_s": 60.0,            # [TBC] adquisición por ventana
    "T_orb_min": 98.626,        # [BL] A2
    "theta_SAR": 0.037,         # GB/s por ORU [IAC26]
    "theta_EO": 0.020,          # GB/s por ORU [IAC26]
    "r_SAR": 0.30, "r_EO": 0.16,  # [IAC26]
    "N_trab": 1,                # D-09 cerrada: 1 + 1
    "f_EO": 0.3626,             # PT C11: valor de dimensionado de cómputo (MA, perfil uniforme)
    "R_X_Mbit_s": 600.0,        # [BL] por cadena
    "cadenas_X": 1,             # propuesta P/D: una cadena activa
    "eta_DL": 0.90,             # [TBC] eficiencia de protocolo y adquisición
    "mascara_deg": 10,          # [BL]
    "dt_s": 60.0,
    "f_X_GHz": 8.20,            # [C] centro tal que la banda ocupada quede dentro de 8025–8400 MHz
    "rolloff_X": 0.20,          # [M] DVB-S2
    "f_S_TM_GHz": 2.25, "f_S_TC_GHz": 2.05,  # bandas S espacio-Tierra (2200–2290 MHz) y Tierra-espacio (2025–2110 MHz)
    "G_S_peor_dBi": -10.0,      # [M] peor actitud en SAFE: zona de unión de los dos hemisferios
    "Rb_TM_SAFE_bps": 64e3,     # [M] telemetría reducida en SAFE
    "Rb_TM_HK_bps": 16e3,       # [M] telemetría de mantenimiento de plataforma, continua
}

def db(x): return 10 * math.log10(x)

def alcance_km(el_deg, h=H["h_km"], R=H["R_E_km"]):
    el = math.radians(el_deg); r = R + h
    return -R * math.sin(el) + math.sqrt(r * r - (R * math.cos(el)) ** 2)

def fspl_db(d_km, f_ghz): return 92.45 + 20 * math.log10(d_km) + 20 * math.log10(f_ghz)

def balance(nombre, f_ghz, p_w, l_tx, g_tx, el, l_prop, g_t, rb_bps, ebn0_req, extra=None):
    d = alcance_km(el); L = fspl_db(d, f_ghz); eirp = db(p_w) - l_tx + g_tx
    cn0 = eirp - L - l_prop + g_t + 228.6; ebn0 = cn0 - db(rb_bps)
    filas = [("Frecuencia", f"{f_ghz:.3f}", "GHz"), ("Potencia RF", f"{db(p_w):.1f}", "dBW"), ("Pérdidas en transmisión", f"{-l_tx:.1f}", "dB"),
             ("Ganancia de antena (Tx)", f"{g_tx:.1f}", "dBi"), ("PIRE", f"{eirp:.1f}", "dBW"), ("Elevación mínima", f"{el:.0f}", "°"),
             ("Distancia", f"{d:.0f}", "km"), ("Pérdida de espacio libre", f"{-L:.1f}", "dB"), ("Pérdidas de propagación y apuntamiento", f"{-l_prop:.1f}", "dB"),
             ("G/T del receptor", f"{g_t:.1f}", "dB/K"), ("Constante de Boltzmann", "228.6", "dBW/K/Hz"), ("C/N0", f"{cn0:.1f}", "dBHz"),
             ("Tasa binaria", f"{db(rb_bps):.1f}", "dBHz"), ("Eb/N0 recibido", f"{ebn0:.1f}", "dB"), ("Eb/N0 necesario (con pérdida de implementación)", f"{ebn0_req:.1f}", "dB"),
             ("Margen", f"{ebn0 - ebn0_req:.1f}", "dB")]
    with open(os.path.join(RES, f"enlace_{nombre}.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";"); w.writerow(["Concepto", "Valor", "Unidad"]); w.writerows(filas)
    return {"distancia_km": d, "FSPL_dB": L, "PIRE_dBW": eirp, "CN0_dBHz": cn0, "EbN0_dB": ebn0, "margen_dB": ebn0 - ebn0_req}

# 1 · Balances de enlace ------------------------------------------------------
enl = {
    # X: 8PSK LDPC 3/4 (DVB-S2, Es/N0 7,9 dB -> Eb/N0 4,4 dB) + 1,6 dB de implementación [TBC]
    "X_descarga": balance("X_descarga", H["f_X_GHz"], 10.0, 1.5, 18.0, 10, 2.5, 31.0, 600e6, 6.0),
    # S TM: BPSK, convolucional + RS (Eb/N0 2,5 dB) + 2 dB; antena hemisférica en el borde (-3 dBi) para SAFE
    "S_TM": balance("S_TM", H["f_S_TM_GHz"], 2.0, 2.0, -3.0, 5, 1.5, 18.0, 2e6, 4.5),
    # S TC: estación 60 dBW de PIRE [TBC]; G/T a bordo = -3 dBi - 10log(500 K)
    "S_TC": balance("S_TC", H["f_S_TC_GHz"], 1e6, 0.0, 0.0, 5, 1.5, -3.0 - db(500), 64e3, 9.6),
    # SAFE con la peor actitud: ganancia de -10 dBi [M]; TM reducida a 64 kbit/s
    "S_TM_SAFE": balance("S_TM_SAFE", H["f_S_TM_GHz"], 2.0, 2.0, H["G_S_peor_dBi"], 5, 1.5, 18.0, H["Rb_TM_SAFE_bps"], 4.5),
    "S_TC_SAFE": balance("S_TC_SAFE", H["f_S_TC_GHz"], 1e6, 0.0, 0.0, 5, 1.5, H["G_S_peor_dBi"] - db(500), 64e3, 9.6),
}
# Banda ocupada en X: 8PSK (3 bit/símbolo), LDPC 3/4, roll-off
Rs_X = 600e6 / (3 * 0.75); B_X = Rs_X * (1 + H["rolloff_X"])
banda_X = {"Rs_Msym_s": Rs_X / 1e6, "B_MHz": B_X / 1e6, "f_min_MHz": H["f_X_GHz"] * 1e3 - B_X / 2e6,
           "f_max_MHz": H["f_X_GHz"] * 1e3 + B_X / 2e6, "dentro_8025_8400": (H["f_X_GHz"] * 1e3 - B_X / 2e6 >= 8025) and (H["f_X_GHz"] * 1e3 + B_X / 2e6 <= 8400)}

# 2 · Pases de MA y V_DL --------------------------------------------------------
DATOS = os.path.join(AQUI, "datos")  # copia de las entradas de MA en el repositorio de anexos
MA_E7 = os.path.join(AQUI, "..", "..", "MA", "ATARI_MA_Avance_2026-11-30_STK", "resultados")
if os.path.isdir(DATOS): MA_E7 = DATOS
T0 = datetime.fromisoformat("2030-01-01T00:00:00+00:00")
def _t(x): return (datetime.fromisoformat(x.replace("Z", "+00:00")) - T0).total_seconds()

MA_E20 = os.path.join(AQUI, "..", "..", "MA", "ATARI_MA_Resultados_E20_2026-12-08")
if os.path.isdir(DATOS): MA_E20 = DATOS
def leer_pases(dias=61):
    """Pases STK de MA E20 (STK 11.2, J2, 4 estaciones, 10 grados, 60 días) unidos:
    una sola antena X apunta a una estación cada vez."""
    seg_all = []
    with open(os.path.join(MA_E20, "E20_STK_Pases_60dias_UTC.csv"), encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh): seg_all.append((_t(r["inicio_utc"]), _t(r["fin_utc"])))
    uni = []
    for a, b in sorted(seg_all):
        if uni and a <= uni[-1][1]: uni[-1][1] = max(uni[-1][1], b)
        else: uni.append([a, b])
    return uni

pases = leer_pases()
dias_pases = 60
cont_dia = np.zeros(dias_pases)
for a, b in pases:  # cada pase se reparte entre los días que ocupa
    x = a
    while x < b:
        k = int(x // 86400); y = min(b, (k + 1) * 86400)
        if k < dias_pases: cont_dia[k] += (y - x) / 60
        x = y
min_dia = float(cont_dia.mean()); min_dia_min = float(cont_dia.min())
huecos = [pases[i + 1][0] - pases[i][1] for i in range(len(pases) - 1)]
_dur = np.array([(b - a) / 60 for a, b in pases if b <= dias_pases * 86400])
est_pases = {"pases_union_dia": len(_dur) / dias_pases, "dur_media_min": float(_dur.mean()), "dur_min_min": float(_dur.min()),
             "dur_max_min": float(_dur.max()), "frac_tiempo_contacto": min_dia / 1440, "hueco_medio_h": float(np.mean(huecos)) / 3600}
# Telemetría de plataforma: volumen diario, tiempo de bajada a 2 Mbit/s y memoria para 24 h sin contacto (x2)
tm_hk = {"V_GB_dia": H["Rb_TM_HK_bps"] * 86400 / 8 / 1e9, "t_bajada_min_dia": H["Rb_TM_HK_bps"] * 86400 / 2e6 / 60,
         "memoria_24h_x2_GB": 2 * H["Rb_TM_HK_bps"] * 86400 / 8 / 1e9}
VDL = {}
for nc in (1, 2):
    for eta in (1.0, H["eta_DL"]):
        VDL[f"{nc}cad_eta{eta:.2f}"] = min_dia * 60 * nc * H["R_X_Mbit_s"] * 1e6 * eta / 8 / 1e12  # TB/día
necesidad = H["r_SAR"] * H["V_SAR_GB_dia"] / 1000 + H["r_EO"] * H["f_EO"] * H["V_EO_GB_dia"] / 1000

# 3 · Simulación de colas -------------------------------------------------------
def leer_ventanas_s2c():
    """Ventanas útiles ISL con S2C de MA E7 (límite de depresión de 25 grados, 60 días, ya descontada la adquisición)."""
    v = []
    with open(os.path.join(MA_E7, "E7_S2C_ventanas_25deg.csv"), encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh): v.append((_t(r["inicio_util_utc"]), _t(r["fin_utc"])))
    return sorted(v)

def simular(dias=60, n_oru=H["N_trab"], caida_estacion=None, etiqueta="nominal", x_crib=0.0, detalle=False):
    dt = H["dt_s"]; n = int(dias * 86400 / dt)
    Tor = H["T_orb_min"] * 60; R = H["R_ISL_Gbit_s"] / 8  # GB/s
    sar_por_orb = H["V_SAR_GB_dia"] / (86400 / Tor); dur_sar = sar_por_orb / R
    ven = leer_ventanas_s2c()
    def en(lista, t):
        for a, b in lista:
            if a <= t < b: return a
            if a > t: return None
        return None
    gen_eo = H["V_EO_GB_dia"] / 86400; mem = 0.0
    q_raw = deque(); q_prod = deque()  # [t_llegada, GB, tipo]
    serie = np.zeros((n, 4)); lat_sar, lat_eo = [], []; servido_eo = 0.0; gen_tot_eo = 0.0
    q_crib = deque(); fin_proc = {"SAR": [], "EO": []}; fin_crib = []
    pases_l = [p for p in pases if not (caida_estacion and caida_estacion[0] <= p[0] < caida_estacion[1])]
    ip = 0; iv = 0
    R_DL = H["cadenas_X"] * H["R_X_Mbit_s"] * 1e6 * H["eta_DL"] / 8 / 1e9
    for k in range(n):
        t = k * dt
        # S1D: un volcado por órbita al inicio de cada órbita
        if (t % Tor) < dur_sar: q_raw.append([t, R * dt, "SAR"])
        # S2C: genera continuo en su memoria; vuelca en ventana útil (tras adquisición)
        mem += gen_eo * dt; gen_tot_eo += gen_eo * dt
        if mem > H["mem_EO_GB"]: mem = H["mem_EO_GB"]  # el sobrante baja por su banda X
        while iv < len(ven) and ven[iv][1] <= t: iv += 1
        if iv < len(ven) and ven[iv][0] <= t < ven[iv][1]:
            x = min(mem, R * dt); mem -= x; servido_eo += x
            if x > 0:
                q_raw.append([t, x, "EO"])
                if x_crib > 0: q_crib.append([t, x])
        # Proceso: n_oru ORU, capacidad en ORU·s; cribado de alertas EO primero (si lo hay), después SAR
        cap = n_oru * dt
        while cap > 1e-9 and q_crib:
            it = q_crib[0]; th = H["theta_EO"] / x_crib
            gb = min(it[1], cap * th); it[1] -= gb; cap -= gb / th
            if it[1] <= 1e-9: fin_crib.append((it[0], t + dt)); q_crib.popleft()
        while cap > 1e-9 and q_raw:
            it = next((x for x in q_raw if x[2] == "SAR"), q_raw[0])  # prioridad SAR
            th = H["theta_SAR"] if it[2] == "SAR" else H["theta_EO"]
            gb = min(it[1], cap * th); it[1] -= gb; cap -= gb / th
            r = H["r_SAR"] if it[2] == "SAR" else H["r_EO"]
            q_prod.append([it[0], gb * r, it[2]])
            if it[1] <= 1e-9: fin_proc[it[2]].append((it[0], t + dt)); q_raw.remove(it)
        # Descarga en pases
        while ip < len(pases_l) and pases_l[ip][1] <= t: ip += 1
        if ip < len(pases_l) and pases_l[ip][0] <= t < pases_l[ip][1]:
            cap = R_DL * dt
            while cap > 1e-9 and q_prod:
                it = q_prod[0]; x = min(it[1], cap); it[1] -= x; cap -= x
                if it[1] <= 1e-9:
                    (lat_sar if it[2] == "SAR" else lat_eo).append((t - it[0]) / 3600); q_prod.popleft()
        serie[k] = (t / 86400, sum(i[1] for i in q_raw), sum(i[1] for i in q_prod), mem)
    raw_max = serie[:, 1].max(); prod_max = serie[:, 2].max(); tot_max = (serie[:, 1] + serie[:, 2]).max()
    def pct(v, p): return float(np.percentile(v, p)) if v else float("nan")
    return {"caso": etiqueta, "bruto_max_GB": raw_max, "producto_max_GB": prod_max, "total_max_GB": tot_max,
            "f_EO_servida": servido_eo / gen_tot_eo,
            "lat_SAR_p50_h": pct(lat_sar, 50), "lat_SAR_p95_h": pct(lat_sar, 95), "lat_SAR_p99_h": pct(lat_sar, 99), "lat_SAR_max_h": max(lat_sar) if lat_sar else float("nan"),
            "lat_EO_p50_h": pct(lat_eo, 50), "lat_EO_p95_h": pct(lat_eo, 95)}, serie, (lat_sar if not detalle else
            {"lat_SAR": lat_sar, "lat_EO": lat_eo, "fin_proc": fin_proc, "fin_crib": fin_crib})

casos = []
base, serie_base, det_base = simular(detalle=True)
lat_base = det_base["lat_SAR"]
casos.append(base)
deg, serie_deg, det_deg = simular(n_oru=0.8 * H["N_trab"], etiqueta="ORU al 80 %", detalle=True)
casos.append(deg)
cai, serie_cai, _ = simular(caida_estacion=(10 * 86400, 11 * 86400), etiqueta="24 h sin descarga (día 10)")
casos.append(cai)
with open(os.path.join(RES, "simulacion_buffer_latencia.csv"), "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=list(base.keys()), delimiter=";"); w.writeheader(); w.writerows(casos)

# Latencia por tramos (SAR): t1 y t5-red son analíticos; t2+t3+t4+t5 sale de la simulación
Tor_h = H["T_orb_min"] / 60
tramos = [
    # (tramo, típico = p50, p95, peor, fuente); t1 uniforme en [0, T]: p50 = T/2, p95 = 0.95 T, peor = T
    ("t1 espera al ISL (dato generado a lo largo de la órbita)", Tor_h / 2, 0.95 * Tor_h, Tor_h, "[C] uniforme en una órbita"),
    ("t2+t3+t4+t5 a bordo y descarga", base["lat_SAR_p50_h"], base["lat_SAR_p95_h"], base["lat_SAR_max_h"], "[C] simulación 60 días"),
    ("Red terrestre hasta el usuario", 0.25, 0.5, 0.5, "[TBC] valor de trabajo"),
]
tot50 = sum(t[1] for t in tramos); tot95 = sum(t[2] for t in tramos); totmax = sum(t[3] for t in tramos)
with open(os.path.join(RES, "latencia_tramos.csv"), "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh, delimiter=";"); w.writerow(["Tramo", "Típico [h]", "p95 [h]", "Peor [h]", "Fuente"])
    w.writerows([(a, f"{b:.4f}", f"{c:.4f}", f"{d_:.4f}", e) for a, b, c, d_, e in tramos])
    w.writerow(["Suma por tramos (cota)", f"{tot50:.4f}", f"{tot95:.4f}", f"{totmax:.4f}", "no es el criterio de SE"])

# Distribución extremo a extremo (SE-01 v2 #17: p95 de la distribución, no suma de p95)
rng = np.random.default_rng(1); NMC = 200_000
T_RED = 0.5          # [TBC] red terrestre, valor p95 de trabajo
T_RED_ALERTA = 0.25  # requisito derivado propuesto para el reenvío de alertas
def e2e_sar(lat, t_red):
    return rng.uniform(0, Tor_h, NMC) + rng.choice(np.array(lat), NMC) + t_red
_ini = np.array([a for a, b in pases]); _fin = np.array([b for a, b in pases])
def espera_pase(t):
    i = np.searchsorted(_fin, t, side="right")
    return np.nan if i >= len(_ini) else max(0.0, _ini[i] - t)
def lat_alerta(pares, t_red):
    v = np.array([(f_ - l_ + espera_pase(f_)) / 3600 + t_red for l_, f_ in pares]); return v[np.isfinite(v)]
def p95(v): return float(np.percentile(v, 95))
e2e = e2e_sar(lat_base, T_RED)
lat_dist = {"SAR_p50_h": float(np.median(e2e)), "SAR_p95_h": p95(e2e), "SAR_max_h": Tor_h + max(lat_base) + T_RED,
            "SAR_p95_red_0p25_h": p95(e2e_sar(lat_base, 0.25)), "suma_p95_tramos_h": tot95,
            "EO_p50_h": float(np.median(det_base["lat_EO"])) + T_RED, "EO_p95_h": p95(det_base["lat_EO"]) + T_RED,
            "EO_max_h": max(det_base["lat_EO"]) + T_RED}
al_sar = lat_alerta(det_base["fin_proc"]["SAR"], T_RED); al_eo = lat_alerta(det_base["fin_proc"]["EO"], T_RED)
alertas = {"SAR_p50_h": float(np.median(al_sar)), "SAR_p95_h": p95(al_sar), "SAR_max_h": float(al_sar.max()),
           "SAR_p95_red_0p25_h": p95(lat_alerta(det_base["fin_proc"]["SAR"], T_RED_ALERTA)),
           "EO_cola_p50_h": float(np.median(al_eo)), "EO_cola_p95_h": p95(al_eo), "EO_cola_max_h": float(al_eo.max())}
cribado = {}
for xc in (0.05, 0.10):
    rc, _, dc = simular(x_crib=xc, detalle=True, etiqueta=f"cribado {xc:.2f}")
    ac = lat_alerta(dc["fin_crib"], T_RED); ac25 = lat_alerta(dc["fin_crib"], T_RED_ALERTA)
    cribado[f"{xc:.2f}"] = {"alerta_EO_p95_h": p95(ac), "alerta_EO_max_h": float(ac.max()), "alerta_EO_p95_red_0p25_h": p95(ac25),
                            "SAR_p95_h": p95(e2e_sar(dc["lat_SAR"], T_RED)), "EO_p95_h": p95(dc["lat_EO"]) + T_RED,
                            "q_extra_ORU": xc * H["f_EO"] * H["V_EO_GB_dia"] / H["theta_EO"] / 86400, "buffer_max_GB": rc["total_max_GB"]}

ven_s2c = leer_ventanas_s2c()
def solape(A, B):
    tot = 0.0; j = 0
    for a, b in A:
        for c, d_ in B:
            if c >= b: break
            if d_ > a: tot += min(b, d_) - max(a, c)
    return tot
t_s2c = sum(b - a for a, b in ven_s2c); t_x60 = sum(b - a for a, b in pases if b <= 60 * 86400)
simult = {"S2C_h_dia": t_s2c / 3600 / 60, "S2C_ventanas_dia": len(ven_s2c) / 60, "S2C_dias_sin_ventana": 60 - len({int(a // 86400) for a, _ in ven_s2c}),
          "S2C_hueco_max_h": max(ven_s2c[i + 1][0] - ven_s2c[i][1] for i in range(len(ven_s2c) - 1)) / 3600,
          "frac_S2C_con_pase_X": solape(ven_s2c, [p for p in pases if p[1] <= 60 * 86400]) / t_s2c,
          "frac_X_con_S2C": solape(ven_s2c, [p for p in pases if p[1] <= 60 * 86400]) / t_x60}
# MI-04: tiempo desde la llegada a ATARI hasta el fin del proceso (h)
def t_proc(pares): v = np.array([(f_ - l_) / 3600 for l_, f_ in pares]); return {"p50_h": float(np.median(v)), "p95_h": p95(v), "max_h": float(v.max())}
mi04 = {"SAR": t_proc(det_base["fin_proc"]["SAR"]), "EO": t_proc(det_base["fin_proc"]["EO"]),
        "SAR_ORU80": t_proc(det_deg["fin_proc"]["SAR"]), "EO_ORU80": t_proc(det_deg["fin_proc"]["EO"])}
# DEGRADADO (ORU de reserva al 80 % de rendimiento): latencias p95
lat_deg = {"SAR_p95_h": p95(e2e_sar(det_deg["lat_SAR"], T_RED)), "EO_p95_h": p95(det_deg["lat_EO"]) + T_RED}
# Disponibilidad de enlace por modo: fracción del tiempo con enlace, por cliente y con tierra
disp_modos = {
    "NOMINAL":   {"S1D": 1.0, "S2C": simult["S2C_h_dia"] / 24, "X": min_dia / 1440, "S": min_dia / 1440},
    "DEGRADADO": {"S1D": 1.0, "S2C": simult["S2C_h_dia"] / 24, "X": min_dia / 1440, "S": min_dia / 1440},
    "SERVICIO":  {"S1D": 1.0, "S2C": 0.0, "X": 0.0, "S": min_dia / 1440},
    "SAFE":      {"S1D": 0.0, "S2C": 0.0, "X": 0.0, "S": min_dia / 1440},
}
# SERVICIO: acumulación en el buffer sin descarga X (SAR bruto de S1D; S2C sin enlace)
srv = {"bruto_SAR_GB_h": H["V_SAR_GB_dia"] / 24, "producto_SAR_GB_h": H["r_SAR"] * H["V_SAR_GB_dia"] / 24,
       "h_hasta_llenar_8TB_bruto": 8000 / (H["V_SAR_GB_dia"] / 24)}
# Visita de servicio de 3 días (SE-01 v2 #14; SE-03 v1): la ORU activa procesa el SAR y el producto se queda a bordo
srv["visita_h"] = 72.0
srv["producto_acumulado_GB"] = srv["producto_SAR_GB_h"] * srv["visita_h"]
srv["ocupacion_buffer"] = srv["producto_acumulado_GB"] / 8000
srv["dias_para_vaciar"] = srv["producto_acumulado_GB"] / 1000 / (VDL["1cad_eta0.90"] - necesidad)
# Cifra de mérito (SE-01 v4 #18, dato servido por kg; masa de referencia en lanzamiento de SE, n.º 4)
M_LANZ = 2529.0
servido_GB_dia = H["V_SAR_GB_dia"] + H["f_EO"] * H["V_EO_GB_dia"]
merito = {"servido_TB_dia": servido_GB_dia / 1000, "servido_MB_s": servido_GB_dia * 1000 / 86400,
          "GB_dia_por_kg": servido_GB_dia / M_LANZ, "kB_s_por_kg": servido_GB_dia * 1e6 / 86400 / M_LANZ,
          "producto_GB_dia_por_kg": necesidad * 1000 / M_LANZ}
# SEFI del Orin (MA E14 SPENVIS): fluencias integrales a 10 mm Al en 8 años (m^-2 sr^-1)
PHI100, PHI200, SIG = 6.4750e12, 2.2297e12, 4e-9
def sefi(phi): return phi * 4 * math.pi * 1e-4 * SIG  # por módulo en 8 años (incidencia isotrópica)
sefi_res = {"banda_100_200_modulo_8a": sefi(PHI100 - PHI200), "mayor_100_modulo_8a": sefi(PHI100),
            "mayor_100_ORU_2a": sefi(PHI100) / 4 * 16, "dias_entre_SEFI_ORU": 730 / (sefi(PHI100) / 4 * 16)}
resumen = {"simultaneidad": simult, "banda_X": banda_X, "pases_estadistica": est_pases, "tm_plataforma": tm_hk, "MI04_proceso": mi04,
           "latencia_DEGRADADO": lat_deg, "disponibilidad_modos": disp_modos, "SERVICIO": srv, "SEFI_Orin": sefi_res, "merito": merito, "hipotesis": H, "enlaces": enl,
           "pases": {"min_dia_red": min_dia, "min_dia_red_minimo": min_dia_min, "hueco_max_h": max(huecos) / 3600, "dias": dias_pases,
                     "fuente": "MA E20, STK 60 días"},
           "latencia_distribucion": lat_dist, "alertas": alertas, "cribado_EO": cribado,
           "V_DL_TB_dia": VDL, "producto_necesario_TB_dia": necesidad, "casos": casos,
           "latencia_SAR_h": {"tipica": tot50, "suma_p95": tot95, "suma_peor": totmax}}
with open(os.path.join(RES, "resumen.json"), "w", encoding="utf-8") as fh: json.dump(resumen, fh, indent=2, ensure_ascii=False)

# 4 · Figuras ---------------------------------------------------------------------
C1, C2, C3 = VERDE, AZUL, GRIS
fig, ax = plt.subplots(figsize=(6.3, 2.8))
d = serie_base
ax.plot(d[:, 0], d[:, 1], color=C1, lw=1.0, label="Bruto pendiente", zorder=3)
ax.plot(d[:, 0], d[:, 2], color=C2, lw=.8, label="Producto pendiente")
ax.plot(serie_cai[:, 0], serie_cai[:, 1] + serie_cai[:, 2], color=C3, lw=.7, ls="--", label="Total con 24 h sin descarga", zorder=1)
ax.set_xlabel("Tiempo (días)"); ax.set_ylabel("Ocupación (GB)"); ax.legend(loc="upper right"); ax.set_xlim(0, 60)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_buffer.png"), dpi=200); plt.close(fig)

fig, ax = plt.subplots(figsize=(6.3, 2.6))
v = np.sort(lat_base); ax.plot(v, np.arange(1, len(v) + 1) / len(v), color=C2, lw=.9, label="A bordo y descarga")
v2 = np.sort(e2e); ax.plot(v2, np.arange(1, len(v2) + 1) / len(v2), color=C1, lw=1.2, label="Extremo a extremo")
ax.axvline(lat_dist["SAR_p95_h"], color=GRIS, ls="--", lw=.8); ax.text(lat_dist["SAR_p95_h"], .1, "p95  ", color=GRIS, ha="right")
ax.axvline(3.0, color=ROJO, ls=":", lw=1.0); ax.text(3.0, .5, "  límite de 3 h", color=ROJO)   # rojo solo para límites (normas, §5)
ax.set_xlabel("Latencia del producto SAR (h)"); ax.set_ylabel("Fracción acumulada"); ax.legend(loc="lower right")
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_latencia.png"), dpi=200); plt.close(fig)

# Potencia por modo (Tabla 5 del informe; libro ATARI_PD_Base.xlsm, hoja Potencia_modos, filas 23 a 25,
# con madurez y sin margen de sistema; apoyo de PT según C21 v3.4 de PT, 12 dic)
MODOS = ["LAUNCH", "SEP./DESPL.", "NOMINAL", "SAFE", "DEGRADADO", "SERVICIO"]
P_PL_SOL = [0, 0, 1746, 24, 1746, 1546]          # carga útil (SAFE: calentadores de los terminales, 2 × 10 W)
APOYO_ECL = [0, 84, 84, 420, 134, 288]           # lazo, calentadores de la bahía, hueco libre aparte (C21 v3.4) y derivación
OBDH_TTC = [0, 70, 70, 70, 70, 70]           # madurez del 10 % en OBC y transpondedor (v0.3)
fig, ax = plt.subplots(figsize=(6.3, 2.8)); x = np.arange(len(MODOS)); w = .27
ax.bar(x - w, P_PL_SOL, w, color=VERDE, label="Carga útil (Sol)")
ax.bar(x, APOYO_ECL, w, color=AZUL, label="Apoyo de PT (eclipse)")
ax.bar(x + w, OBDH_TTC, w, color=GRIS, label="OBDH + TT&C")
ax.set_xticks(x, MODOS); ax.set_ylabel("Potencia (W)"); ax.legend(loc="upper left"); ax.grid(axis="x", visible=False)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_ppl_modos.png"), dpi=200); plt.close(fig)

# Mapa de sensibilidad q/u frente a f_EO y u
fs = np.linspace(0.25, 0.55, 61); us = np.linspace(0.6, 1.0, 41)
F, U = np.meshgrid(fs, us)
Q = (H["V_SAR_GB_dia"] / (86400 * H["theta_SAR"]) + F * H["V_EO_GB_dia"] / (86400 * H["theta_EO"])) / U
fig, ax = plt.subplots(figsize=(6.3, 3.0))
# mapa divergente con los colores de la plantilla: verde por debajo de 1 (cumple), blanco en 1 y rojo por encima (no cumple)
from matplotlib.colors import LinearSegmentedColormap, ListedColormap, BoundaryNorm
NIV = np.round(np.arange(0.5, 1.75, 0.05), 2); centros = (NIV[:-1] + NIV[1:]) / 2
_verde = LinearSegmentedColormap.from_list("v", [VERDE, VERDE2, "#FFFFFF"]); _rojo = LinearSegmentedColormap.from_list("r", ["#FFFFFF", ROJO])
CMAP_PD = ListedColormap([_verde((c - 0.5) / 0.5) if c < 1 else _rojo((c - 1.0) / 0.7) for c in centros])
cs = ax.contourf(F, U, Q, levels=NIV, cmap=CMAP_PD, norm=BoundaryNorm(NIV, CMAP_PD.N)); fig.colorbar(cs, label="ORU de trabajo equivalentes, q/u (−)")
ax.contour(F, U, Q, levels=[1.0], colors=ROJO, linewidths=1.4)   # límite q/u = 1
ax.plot([0.42], [0.8], "o", color=GRIS); ax.annotate("Baseline G0 (0.42)", (0.42, 0.8), xytext=(0.45, 0.66), arrowprops={"arrowstyle": "->", "color": GRIS})
ax.plot([0.3626], [0.8], "s", color=GRIS); ax.annotate("Dimensionado 1 + 1 (0.3626)", (0.3626, 0.8), xytext=(0.26, 0.93), arrowprops={"arrowstyle": "->", "color": GRIS})
ax.plot([0.3136], [0.8], "^", color=AZUL); ax.annotate("Entregada, MA E7 (0.3136)", (0.3136, 0.8), xytext=(0.26, 0.65), arrowprops={"arrowstyle": "->", "color": AZUL})
ax.set_xlabel("Fracción servida de S2C, f_EO (−)"); ax.set_ylabel("Utilización sostenible, u (−)")
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_sensibilidad_oru.png"), dpi=200); plt.close(fig)

print(json.dumps({"enlaces": {k: round(v["margen_dB"], 1) for k, v in enl.items()}, "dist_X_km": round(enl["X_descarga"]["distancia_km"]),
                  "pases_min_dia": round(min_dia, 1), "hueco_max_h": round(max(huecos) / 3600, 2), "VDL": {k: round(v, 2) for k, v in VDL.items()},
                  "necesidad": round(necesidad, 3), "casos": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in c.items()} for c in casos],
                  "lat_SAR_total": [round(tot50, 2), round(tot95, 2)], "lat_dist": lat_dist, "alertas": alertas, "cribado": cribado,
                  "simult": simult}, indent=1, ensure_ascii=False, default=float))
