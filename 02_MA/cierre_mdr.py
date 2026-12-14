"""Cierre de Fase 0 de MA. Python 3.11+ y NumPy."""
from pathlib import Path
import math
import csv
import json

HERE = Path(__file__).resolve().parent
DATA = HERE / "datos"
MU, RE, G0 = 3.986004418e14, 6378137., 9.80665
VEX = G0 * 220.
F = 440.
DAY = 86400.
A = RE + 693000.


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def service(g3):
    with (DATA/"E13_propiedades_masa_g3.csv").open(
            encoding="utf-8-sig", newline="") as stream:
        props = [row for row in csv.DictReader(stream) if row["estado"].startswith("Acoplado")]
    assert len(props) == 6
    n2 = MU / A**3
    rates = {row["estado"]: abs(3*n2*float(row["Ixz_kgm2"])) * DAY for row in props}
    normal = max(v for k,v in rates.items() if "sus huecos" in k)
    transfer = max(v for k,v in rates.items() if "sus huecos" not in k)
    peak = g3["servicio_72h"]["reserva_giro_Nms"]
    limit = .80 * 36.7
    # E13, tabla 3. Se reserva por sensibilidad una excursión cíclica completa
    # en el caso acoplado estable. No define la dinámica del brazo.
    cyclic = 1.8
    def remaining(t):
        return limit - peak - (normal*(72-t) + transfer*t)/24
    cap = remaining(0)*24/(transfer-normal)
    cap_cyclic = (remaining(0)-cyclic)*24/(transfer-normal)
    assert abs(cap-g3["servicio_72h"]["max_h_transferencia_solo_gradiente"]) < 1e-8
    samples = []
    for t in (0, 6, 12, 14, 48):
        free = remaining(t)
        samples.append({"transferencia_h": t, "envolvente_con_giro_Nms": limit-free,
                        "saldo_Nms": free, "saldo_con_reserva_ciclica_Nms": free-cyclic,
                        "par_medio_adicional_admisible_uNm": max(0, free-cyclic)*1e6/(72*3600)})
    # Hipótesis envolventes históricas de MA. Los brazos
    # efectivos y el dipolo residual son supuestos y no medidas de vuelo.
    aerodynamic = 0.5*1e-13*(MU/A)*62*1.
    optical = 2*1408/299792458*55*1.
    magnetic = 1*25e-6
    return {"visita_h": 72, "ventana_de_intercambio_SE_h": 48, "limite_Nms": limit,
            "reserva_giro_Nms": peak, "envolvente_alojada_Nms_dia": normal,
            "envolvente_transferencia_Nms_dia": transfer, "limite_solo_gradiente_h": cap,
            "reserva_ciclica_de_sensibilidad_Nms": cyclic, "limite_con_reserva_h": cap_cyclic,
            "casos": samples, "pares_de_sensibilidad_Nm":{"arrastre":aerodynamic,
            "solar":optical,"magnetico":magnetic,"suma":aerodynamic+optical+magnetic}}


def solar(g3):
    s = g3["SAFE"]
    p_backup = s["P_safe_eclipse_W"] + (166.2-25.6)*1.32
    # Fin de vida, DoD de contingencia y rendimiento de descarga de PT.
    wh_per_kwh = 1000*0.8*0.70*0.90
    loads = [s["P_safe_eclipse_W"], p_backup]
    result = []
    for t in [18.91,19.4]:
        wh = s["P_nom_eclipse_W"] * t / 60
        for capacity in (4,4.5):
            minutes = [(wh_per_kwh*capacity-wh)*60/p for p in loads]
            result.append({"eclipse_min": t, "bateria_kWh":capacity,
                           "minutos_normal_y_respaldo":minutes,
                           "saldo_frente_a_54_min": [x-54 for x in minutes]})
    used = s["P_nom_eclipse_W"]*19.4/60
    mins = result[2]["minutos_normal_y_respaldo"]
    assert abs(mins[1] - s["autonomia_eclipse_19p4_min"][1]) < 1e-7
    times = [dict(giro_min=r["giro_min"], angulo_deg=r["angulo_deg"], momento_Nms=r["momento_Nms"],
             plazo_resto_normal_min=min(54,mins[0])-r["giro_min"],
             plazo_resto_respaldo_min=min(54,mins[1])-r["giro_min"]) for r in s["giros_ideales"]]
    return {"potencias_W":loads, "autonomia":result,
            "capacidad_requerida_19p4_kWh":{str(t):[(used+p*t)/wh_per_kwh for p in loads]
                                           for t in (0.9,1.0,1.3)},
            "tiempo_para_el_resto_de_la_recuperacion":times}


def step_burn(apogee, perigee, mass, dv, step):
    # Cada tramo comienza en el apogeo osculante. Entre dos quemas se conserva
    # la elipse de dos cuerpos. Solo se transportan los ápsides y la masa.
    vel = math.sqrt(MU*(2/apogee-2/(apogee+perigee)))
    state = (apogee,0.,0.,vel,mass)
    duration = -mass*VEX/F*math.expm1(-dv/VEX)
    def deriv(args):
        x,y,vx,vy,m = args
        a = -MU/math.hypot(x,y)**3
        b = -F/(m*math.hypot(vx,vy))
        return vx,vy,a*x+b*vx,a*y+b*vy,-F/VEX
    def add(u,k,h):
        return tuple(v+h*d for v,d in zip(u,k))
    n = math.ceil(duration/step)
    h = duration/n
    for _ in range(n):
        k1 = deriv(state)
        k2 = deriv(add(state,k1,h/2))
        k3 = deriv(add(state,k2,h/2))
        k4 = deriv(add(state,k3,h))
        state = tuple(v+h*(a+2*b+2*c+d)/6 for v,a,b,c,d in zip(state,k1,k2,k3,k4))
    x,y,vx,vy,m = state
    semimajor = 1/(2/math.hypot(x,y)-(vx*vx+vy*vy)/MU)
    e = math.sqrt(max(0,1-(x*vy-y*vx)**2/(MU*semimajor)))
    assert abs(m-mass*math.exp(-dv/VEX))<1e-6
    return (semimajor*(1+e),semimajor*(1-e),m),duration


def finite(initial,step):
    state = (A,A,initial)
    rows = []
    for km in (300.,120.,50.):
        target = RE+1000*km
        ra,rp,m = state
        ideal = math.sqrt(MU*(2/ra-2/(ra+rp)))-math.sqrt(MU*(2/ra-2/(ra+target)))
        lo,hi = ideal*.90,ideal*1.10
        assert step_burn(*state,lo,step)[0][1] > target > step_burn(*state,hi,step)[0][1]
        for _ in range(32):
            trial = (lo+hi)/2
            if step_burn(*state,trial,step)[0][1] > target:
                lo = trial
            else:
                hi = trial
        state,duration = step_burn(*state,hi,step)
        assert abs(state[1]-target)<.01
        rows.append(dict(masa_inicial_kg=m,apogeo_final_km=(state[0]-RE)/1000,
                         perigeo_final_km=(state[1]-RE)/1000,dv_ms=hi,
                         tiempo_min=duration/60,masa_final_kg=state[2]))
    total = sum(r["dv_ms"] for r in rows)
    return dict(tramos=rows, dv_total_ms=total,tiempo_min=sum(r["tiempo_min"] for r in rows),
                consumo_kg=initial-state[2], saldo_dentro_de_199p1_ms=181*1.10-total)


def calculate(g3=None):
    if g3 is None:
        from calculos_g3 import main
        g3 = main()
    e7 = read(DATA/"E7_mascaras_CAD_G3.json")["S2C_60d_STK"]
    start = g3["masa_kg"]["seca"] + 230.
    low = finite(start,1.)
    high = finite(start,.5)
    err = max(abs(a["dv_ms"]-b["dv_ms"]) for a,b in zip(low["tramos"],high["tramos"]))
    assert err < .00001 and high["saldo_dentro_de_199p1_ms"] > 0
    high["error_max_paso_1_frente_a_0p5_ms"] = err
    fitted = e7["STL_radio_70_mm"]
    assert fitted["ventanas_utiles"]==0 and fitted["entregado_pct"]==0
    return {"S2C":{"umbral_GB_dia":0.30*1500,"volumen_mastil_GB_dia":15*fitted["entregado_pct"],
                    "deficit_ventana_bruta_min":11-fitted["ventana_bruta_max_min"]},
            "servicio":service(g3),"recuperacion_solar":solar(g3),"tres_tramos_finitos":high}


if __name__=="__main__":
    print(json.dumps(calculate(),indent=2,ensure_ascii=False))
