"""Lectura de efemérides de STK, geometría del enlace y cola de datos de E7."""
from math import pi, radians
import numpy as np

DAY = 86400
RE = 6378.137


def sections(mask):
    edge = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return list(zip(edge[::2], edge[1::2]))


def read_e(file):
    with file.open(encoding="utf-8-sig") as f:
        for line in f:
            if line.strip() == "EphemerisTimePosVel":
                break
        data = np.loadtxt((line for line in f if not line.strip().startswith("END")), ndmin=2)
    assert data.shape[1] == 7, file
    return data[:,0], data[:,1:4] / 1000, data[:,4:7] / 1000


def inner(a, b):
    return np.einsum("ij,ij->i", a, b)


def norm(a):
    return np.linalg.norm(a, axis=1)


def unit(a):
    return a / norm(a)[:,None]


def cosine(a, b):
    return np.clip(inner(unit(a),unit(b)), -1, 1)


def angles(a,b):
    return np.degrees(np.arccos(cosine(a,b)))


def approximate_sun_fixed(t):
    """Sun direction at mean solar longitude, with seasonal declination."""
    angle = 2*pi*t/DAY
    dec = radians(23.44)*np.sin(2*pi*(t/DAY-78.5)/365.25)
    return np.column_stack((-np.cos(dec)*np.cos(angle),np.cos(dec)*np.sin(angle),np.sin(dec)))


def lvlh_rate(pos, fixed_velocity, los, step):
    spin = [0,0,7.2921150e-5]
    v = fixed_velocity + np.cross(spin,pos)
    radial = unit(pos)
    normal = unit(np.cross(pos,v))
    along = np.cross(normal,radial)
    direction = unit(los)
    lv = np.column_stack(tuple(inner(direction,x) for x in (radial, along, normal)))
    w = np.degrees(2*np.arcsin(np.clip(norm(np.diff(lv,axis=0))/2,0,1)))/step
    return np.r_[w,w[-1]]


def s2c_geometry(t, ra, va, rc, vc):
    dt = float(t[1]-t[0])
    sun = approximate_sun_fixed(t)
    d = ra-rc
    link_range = norm(d)
    along = np.clip(-inner(rc,d)/link_range**2,0,1)
    ray = norm(rc+along[:,None]*d)-RE
    depression = angles(d,rc) - 90
    limbo = np.minimum(angles(d,-rc)-np.degrees(np.arcsin(RE/norm(rc))),
                       angles(-d,-ra)-np.degrees(np.arcsin(RE/norm(ra))))
    sun_sep = np.minimum(angles(d,sun),angles(-d,sun))
    rates = (lvlh_rate(rc,vc,d,dt),lvlh_rate(ra,va,-d,dt))
    return sun, link_range, ray, depression, limbo, sun_sep, rates


def useful_windows(mask, dt, acquisition=60, minimum=600):
    valid = np.zeros(len(mask), dtype=bool)
    spans=[]
    for first,last in sections(mask):
        start = first + round(acquisition/dt)
        if (last-start)*dt >= minimum:
            valid[start:last] = True
            spans.append((first,start,last))
    return valid,spans


def weights_by_day(profile, batches_per_day, days):
    weights = profile[:batches_per_day*days].astype(float).reshape(days,batches_per_day)
    daily = weights.sum(axis=1)
    if np.any(daily == 0):
        raise ValueError("Hay días sin puntos de adquisición en la máscara.")
    return (weights/daily[:,None]).ravel()


def queue(arrivals, enabled, dt, memory, rate, deadline=DAY):
    """FIFO with drop-new at full buffer. Batches are dated at the start of the step."""
    eligible = np.flatnonzero(arrivals > 0)
    pending = np.zeros(len(eligible))
    day_count = (len(arrivals)*dt + DAY-1)//DAY
    served = np.zeros(day_count)
    dropped = np.zeros(day_count)
    expired = np.zeros(day_count)
    arrival_clock = eligible*dt
    birth_day = arrival_clock//DAY
    memory_used = 0.
    head = tail = 0
    maximum_memory = 0.
    for k,on in enumerate(enabled):
        finish_time = (k+1)*dt
        while head < tail and finish_time-arrival_clock[head] >= deadline:
            expired[birth_day[head]] += pending[head]
            memory_used -= pending[head]
            head += 1
        if tail < len(eligible) and eligible[tail] == k:
            amount = arrivals[k]
            accepted = min(amount,max(0.,memory-memory_used))
            pending[tail] = accepted
            memory_used += accepted
            dropped[birth_day[tail]] += amount-accepted
            tail += 1
            maximum_memory = max(maximum_memory,memory_used)
        if on:
            capacity = rate*dt/8000
            while head < tail and capacity > 1e-12:
                transmitted = min(capacity,pending[head])
                served[birth_day[head]] += transmitted
                pending[head] -= transmitted
                memory_used -= transmitted
                capacity -= transmitted
                if pending[head] <= 1e-12:
                    head += 1
    remaining = np.bincount(birth_day[head:tail], weights=pending[head:tail], minlength=day_count)
    generated = arrivals.reshape(day_count,DAY//dt).sum(axis=1)
    assert np.allclose(served+dropped+expired+remaining,generated,rtol=0,atol=2e-6)
    assert maximum_memory <= memory + 2e-8
    return generated,served,dropped,expired,remaining
