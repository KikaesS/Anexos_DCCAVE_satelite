"""Regenera las once gráficas de MA. Las otras cuatro figuras son vistas de STK."""
from math import log10
from functools import lru_cache
from calculos_g3 import main as calcular_g3
from pathlib import Path
from datetime import datetime
import csv
import json
import math
from PIL import Image, ImageDraw, ImageFont

WORK = Path(__file__).resolve().parent
ART = WORK / 'salidas'
DATA = WORK / 'datos'
NAMES = {
    "eclipse": "MA_Fig02_Eclipses_2030.png",
    "flujo": "MA_Fig03_Irradiancia_2030.png",
    "safe": "MA_Fig05_Separacion_SAFE.png",
    "cohortes": "MA_Fig06_Entrega_EO_24h.png",
    "eo": "MA_Fig07_Montajes_EO.png",
    "red": "MA_Fig08_Contacto_red_X.png",
    "e14_dosis": "MA_Fig11_Dosis_blindaje.png",
    "e14_let": "MA_Fig12_Fluencia_LET.png",
    "quemas": "MA_Fig13_Tiempo_empuje.png",
    "dipolo": "MA_Fig14_Dipolo_G3.png",
    "latencia": "MA_Fig15_Latencia_inicial.png"
}

def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as source:
        return list(csv.DictReader(source))

def as_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def export(name, img):
    img.save(ART / NAMES[name], dpi=(300, 300), optimize=True)

GREEN = '#76923C'
LIME = '#5FBE1C'
BLUE = '#31849B'
GREY = '#555555'
RED = '#C0504D'
GRID = '#E5E7E1'
WIDTH = 1800

@lru_cache(maxsize=10)
def font(size=41):
    for name in ('times.ttf', 'Times New Roman.ttf', 'LiberationSerif-Regular.ttf', 'DejaVuSerif.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)

def put(draw, xy, s, color=GREY, anchor='mm', size=41):
    draw.text(xy, str(s), font=font(size), fill=color, anchor=anchor)

def graph(name, xbounds, ybounds, xticks, yticks, xlabel, ylabel,
          lines=(), bars=(), limits=(), labels=(), height=695):
    img = Image.new('RGB', (WIDTH, height), 'white')
    d = ImageDraw.Draw(img)
    x0, x1, y0, y1 = 196, WIDTH-65, height-142, 92
    xx = lambda x: x0 + (x-xbounds[0])/(xbounds[1]-xbounds[0])*(x1-x0)
    yy = lambda y: y0 - (y-ybounds[0])/(ybounds[1]-ybounds[0])*(y0-y1)
    for y, s in yticks:
        d.line((x0,yy(y),x1,yy(y)), fill=GRID, width=3)
        put(d,(x0-18,yy(y)),s,anchor='rm')
    for x,s in xticks:
        d.line((xx(x),y0,xx(x),y0+10),fill=GREY,width=3)
        put(d,(xx(x),y0+31),s)
    d.line((x0,y1,x0,y0,x1,y0),fill=GREY,width=4)
    if xlabel:
        put(d,(900,height-19),xlabel)
    axis = Image.new('RGBA',(height-55,65))
    put(ImageDraw.Draw(axis),((height-55)/2,32),ylabel)
    img.paste(axis.rotate(90,expand=True),(20,23),axis.rotate(90,expand=True))
    for x,y,c,bw in bars:
        if y > ybounds[0]:
            d.rectangle((xx(x-bw/2),yy(y),xx(x+bw/2),y0-1),fill=c)
    for line, color, width, markers in lines:
        pts=[(xx(x),yy(y)) for x,y in line]
        if len(pts)>1:
            d.line(pts,fill=color,width=width)
        if markers:
            for x,y in pts:
                d.ellipse((x-8,y-8,x+8,y+8),fill=color)
    for y,color in limits:
        for x in range(x0,x1,44):
            d.line((x,yy(y),min(x+23,x1),yy(y)),fill=color,width=5)
    for x,y,s,c in labels:
        put(d,(xx(x),yy(y)-18),s,c,anchor='ms',size=38)
    return img

def legend(img, items):
    d=ImageDraw.Draw(img)
    x=200
    for s,c in items:
        d.line((x,36,x+43,36),fill=c,width=6)
        put(d,(x+55,35),s,c,anchor='lm',size=39)
        x+=int(d.textlength(s,font=font(39)))+116

ticks = lambda seq: [(x,str(x)) for x in seq]
utc = lambda x: datetime.fromisoformat(x.replace('Z','+00:00'))


def main():
    ART.mkdir(exist_ok=True)
    g3 = calcular_g3()
    e7 = as_json(DATA / 'E7_mascaras_CAD_G3.json')['S2C_60d_STK']
    # Figuras 2 y 3. Campaña de iluminación de A2.
    eclipse = rows(DATA/'PT_serie_horaria_2030.csv')
    start = utc(eclipse[0]['utc'])
    day = [(utc(r['utc'])-start).total_seconds()/86400 for r in eclipse]
    months = [(0,'Ene'),(31,'Feb'),(59,'Mar'),(90,'Abr'),(120,'May'),(151,'Jun'),
              (181,'Jul'),(212,'Ago'),(243,'Sep'),(273,'Oct'),(304,'Nov'),(334,'Dic')]
    for key,name,lo,hi,ys,ylabel,colour in [
        ('eclipse_cil_min','eclipse',0,22,[0,5,10,15,20],'Eclipse por órbita (min)',GREEN),
        ('flujo_W_m2','flujo',1300,1420,[1300,1330,1360,1390,1420],'Irradiancia (W/m²)',BLUE)
    ]:
        img=graph(name,(0,365),(lo,hi),months,ticks(ys), 'Mes de 2030',ylabel,
                  lines=[(list(zip(day,[float(r[key]) for r in eclipse])),colour,6,False)],height=550)
        export(name,img)

    # Figura 5. Barrido inicial de SAFE. El caso adicional de 200 m se verifica por separado.
    safe = rows(DATA / 'G3_SAFE_STK.csv')
    series = []
    for phase, color in zip([14, 15, 16], [GREEN, BLUE, GREY]):
        points = sorted((float(r['delta_a_km'])*1000, float(r['separacion_min_km']))
                        for r in safe if int(r['fase_inicial_deg']) == phase)
        series.append((points, color, 6, True))
    img = graph('safe', (-1080, 1080), (0, 2200), ticks([-1000,-500,0,500,1000]),
                ticks([0,500,1000,1500,2000]), 'Error inicial de semieje en SAFE (m)',
                'Separación mínima (km)', lines=series, limits=[(100, RED)])
    legend(img,[('14°',GREEN),('15°',BLUE),('16°',GREY),('Límite',RED)])
    export('safe',img)

    # Figura 7. Casos de MA y alternativas ópticas preliminares de PT.
    v = [e7['replica_E7_sin_mascara']['entregado_pct'], e7['STL_radio_70_mm']['entregado_pct'],
         8.4, 13.8, 30.7, 29.2, 30.1]
    names=['MA ideal','Cenit 0°','Cenit 25°','Cenit 90°','Nadir 90°','Nadir 89°','Nadir +3.1°']
    c=[GREEN,RED,RED,RED,BLUE,RED,BLUE]
    img=graph('eo',(-.56,6.56),(0,46),list(enumerate(names)),ticks([0,10,20,30,40]),
              'Casos de geometría y orientación del terminal','Fracción recibida en 24 h (%)',
              bars=[(i,x,g,.58) for i,(x,g) in enumerate(zip(v,c))],
              limits=[(30,RED),(40,GREY)],
              labels=[(i,x,f'{x:.2f}'.rstrip('0').rstrip('.'),g) for i,(x,g) in enumerate(zip(v,c))])
    legend(img,[('Umbral MI-02, 30 %',RED),('Objetivo inicial, 40 %',GREY)])
    export('eo',img)

    # Figuras 6 y 8. Cohortes sin máscara y unión de las ventanas de las estaciones.
    coh=[r for r in rows(DATA/'E7_S2C_cohortes_24h.csv') if float(r['TB_dia'])==1.5]
    img=graph('cohortes',(0,61),(0,100),ticks([1,10,20,30,40,50,60]),ticks([0,25,50,75,100]),
              'Día de generación (UTC)','Fracción recibida en 24 h (%)',
              bars=[(i,100*float(r['fraccion']),GREEN,.75) for i,r in enumerate(coh,1)],
              limits=[(31.358436668,BLUE)])
    legend(img,[('Media de 60 días, 31.36 %',BLUE)])
    export('cohortes',img)

    passes=rows(DATA/'E20_STK_Pases_60dias_UTC.csv')
    epoch=utc('2030-01-01T00:00:00Z')
    segs=sorted(((utc(r['inicio_utc'])-epoch).total_seconds(),
                 (utc(r['fin_utc'])-epoch).total_seconds()) for r in passes)
    union=[]
    for a,b in segs:
        if union and a<=union[-1][1]:
            union[-1][1]=max(b,union[-1][1])
        else:
            union.append([a,b])
    daily=[sum(max(0,min(b,(i+1)*86400)-max(a,i*86400)) for a,b in union)/60 for i in range(60)]
    gaps=[(c-b)/3600 for (_,b),(c,_) in zip(union,union[1:])]
    assert len(union)==2186 and abs(max(gaps)-1.4743836111)<1e-8
    assert abs(min(daily)-273.8280666667)<1e-7
    img=graph('red',(0,61),(258,307),ticks([1,10,20,30,40,50,60]),ticks([260,270,280,290,300]),
              'Día de la campaña (UTC)','Contacto unido (min/día)',
              lines=[(list(enumerate(daily,1)),GREEN,6,True)],limits=[(sum(daily)/60,BLUE)])
    legend(img,[('Media, 281.67 min/día',BLUE)])
    export('red',img)


    # Figuras 11 y 12. Salidas de SPENVIS.
    green, blue, red = GREEN, BLUE, RED
    dose = [tuple(map(float,r.values())) for r in rows(DATA/'ATARI_E14_SPENVIS_Dosis.csv')]
    let_rows = [tuple(float(list(r.values())[i]) for i in (1,3,4,5,6))
                for r in rows(DATA/'ATARI_E14_SPENVIS_Espectros.csv') if r['espectro']=='LET_si']
    img = graph('e14_dosis', (0, 20.8), (-0.6, 2.15),
                [(x, f'{x:g}') for x in (1, 2, 2.8, 5, 7, 10, 15, 20)],
                [(log10(v), f'{v:g}') for v in (.3, 1, 3, 10, 30, 100)],
                'Blindaje equivalente de aluminio (mm)', 'Dosis total en Si (krad)',
                lines=[([(row[0], log10(row[k]/1000)) for row in dose], color, 7, True)
                       for k, color in [(1, green), (2, blue), (4, red)]], height=680)
    legend(img, [('2 años · SAPPHIRE', green), ('8 años · SAPPHIRE', blue), ('8 años · ESP-PSYCHIC', red)])
    export('e14_dosis', img)
    img = graph('e14_let', (-2.75, 2.04), (-1, 14),
                [(log10(v), f'{v:g}') for v in (.002, .01, .1, 1, 10, 100)],
                [(i, f'1E{i:+d}') for i in (0, 3, 6, 9, 12)],
                'LET en silicio (MeV·cm²/mg)', 'Fluencia integral (m⁻² sr⁻¹)',
                lines=[([(log10(row[0]/1000), log10(row[k])) for row in let_rows],
                        color, 6, True) for k, color in [(1, green), (3, blue)]], height=680)
    legend(img, [('2.8 mm Al', green), ('10 mm Al', blue)])
    export('e14_let', img)

    # Figura 13. Comparación de empujes para la misma masa de referencia.
    palette = [GREY,BLUE,GREEN]
    isp, G0 = 220, 9.80665
    cos_cant = math.cos(math.radians(20))
    reference_mass = g3['masa_kg']['seca'] + 230
    options = [
        ("4 × 1 N", 4 * cos_cant, isp * G0 * cos_cant),
        ("4 × 20 N", 80 * cos_cant * 0.83, isp * G0 * cos_cant),
        ("Axial 440 N", 440, isp * G0),
    ]

    times = {name: {str(dv): reference_mass * -math.expm1(-dv/speed) * speed / force / 60
                    for dv in (45,60,90,181)} for name,force,speed in options}
    lines = [
        ([(float(dv), math.log10(mins)) for dv, mins in values.items()], colour, 6, True)
        for values, colour in zip(times.values(), palette)
    ]
    img = graph("quemas", (35, 192), (0, 3.6), ticks([45, 60, 90, 120, 150, 181]),
                [(0, "1"), (1, "10"), (2, "100"), (3, "1000")],
                "Δv efectivo (m/s)", "Duración de empuje (min)", lines=lines)
    legend(img, list(zip(times, palette)))
    export("quemas", img)



    # Figura 14. Referencia de masa actual y variante nadir preliminar.
    e13 = [round(x['requerido_Am2']) for x in g3['dipolo'].values()]
    nadir=[153,100,384]
    names=['SERVICIO','SAFE en plano','SAFE fuera de plano']
    img=graph('dipolo',(-.54,2.54),(0,465),list(enumerate(names)),
              ticks([0,100,200,300,400]),None,'Dipolo requerido (A·m²)',
              bars=[(i-.16,y,GREEN,.27) for i,y in enumerate(e13)]+[(i+.16,y,BLUE,.27) for i,y in enumerate(nadir)],
              limits=[(250,GREY),(400,RED)],
              labels=[(i-.16,y,str(y),GREEN) for i,y in enumerate(e13)]+[(i+.16,y,str(y),BLUE) for i,y in enumerate(nadir)])
    legend(img,[('E13 v3.0',GREEN),('Nadir preliminar PT',BLUE),('250 A·m²',GREY),('400 A·m²',RED)])
    export('dipolo',img)


    # Figura 15. Comparación inicial previa al cribado. Los resultados finales están en la tabla 16.
    pd = g3['PD_v0p7']
    pdl = [pd['latencia_distribucion']['SAR_p95_h'], pd['latencia_distribucion']['EO_p95_h'],
           pd['alertas']['SAR_p95_h'], pd['alertas']['EO_cola_p95_h']]
    initial = as_json(DATA/'latencias_MA_iniciales.json')
    latlabels=['SAR','Imagen EO','Alerta SAR','Alerta EO']
    req=[3,24,1.5,1.5]
    vals=[100*x/y for x,y in zip(pdl,req)]
    marks=[(i-.24,100*r['latencia_p95_h']/r['limite_h'],GREEN,.27) for i,r in enumerate(
        initial)]
    img=graph('latencia',(-.6,3.6),(0,1500),list(enumerate(latlabels)),
              ticks([0,250,500,750,1000,1250,1500]),None,'p95 respecto al límite (%)',
              bars=marks+[(i+.12,y,BLUE if y<=100 else RED,.27) for i,y in enumerate(vals)],
              limits=[(100,RED)],
              labels=[(i+.12,y,f'{x:.2f} h',GREY) for i,(x,y) in enumerate(zip(pdl,vals))])
    legend(img,[('MA',GREEN),('P/D',BLUE),('Límite',RED)])
    export('latencia',img)

    print(f"Se han generado {len(NAMES)} gráficas en {ART}")


if __name__ == "__main__":
    main()
