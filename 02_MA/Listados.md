# Listados de la memoria

Los números de línea corresponden a los archivos originales conservados en el paquete de cálculo de MA. Los fragmentos se incluyen para localizar las ecuaciones y los algoritmos citados.

## Listado A.1. E7. Selección de ventanas útiles de S2C

`calcular_atari.py`, líneas 143–151.

~~~python
def useful_windows(mask, dt, acquisition=60, minimum=600):
    valid = np.zeros(len(mask), dtype=bool)
    spans=[]
    for first,last in sections(mask):
        start = first + round(acquisition/dt)
        if (last-start)*dt >= minimum:
            valid[start:last] = True
            spans.append((first,start,last))
    return valid,spans
~~~

## Listado A.2. E20. Unión de pases de la red terrestre

`contraste_e20.py`, líneas 14–21.

~~~python
def merge(intervals):
    union = []
    for a, b in sorted(intervals):
        if union and a <= union[-1][1]:
            union[-1][1] = max(union[-1][1], b)
        else:
            union.append([a, b])
    return union
~~~

## Listado A.3. G3. Órbita de deriva e impulsos de recuperación

`revisa_recuperacion.py`, líneas 15–20.

~~~python
    da_safe=r["delta_a_km"]*1000
    dphi=15-r["fase_final_deg"]
    nu=n-math.radians(dphi)/(10*86400)
    da_phase=(mu/nu**2)**(1/3)-a
    dv1=v/(2*a)*abs(da_phase-da_safe)
    dv2=v/(2*a)*abs(da_phase)
~~~

## Listado A.4. E14. Fluencia y eventos SEFI del Orin

`graficos_radiacion.py`, líneas 68–69.

~~~python
fluencia = (protons[3][3] - protons[4][3]) * 4 * pi / 10000
eventos = fluencia * 4e-9
~~~
