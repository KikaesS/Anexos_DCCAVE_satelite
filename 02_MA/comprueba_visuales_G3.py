from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import zipfile

import numpy as np


HERE = Path(__file__).resolve().parent
OUT = HERE / "salidas"
from geometria_e7 import (DAY, inner, lvlh_rate, norm, queue, read_e, sections,
                            s2c_geometry, unit, useful_windows, weights_by_day)

STK_SPIN = np.array([0.0, 0.0, 7.292115e-5])


def load_triangles(raw):
    if raw[:5] == b"solid" and b"facet" in raw[:400]:
        vertices = [[float(x) for x in line.split()[1:4]]
                    for line in raw.decode("latin-1").splitlines() if line.strip().startswith("vertex")]
        return np.array(vertices).reshape(-1, 3, 3)
    count = struct.unpack_from("<I", raw, 80)[0]
    facets = np.frombuffer(raw, dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), count=count, offset=84)
    return facets["v"].astype(float).reshape(-1, 3, 3)


def instances(cad):
    with zipfile.ZipFile(cad) as archive:
        prefix = "cad_g3/"
        names = archive.namelist()
        state = json.loads(archive.read(prefix + "e03_posiciones.json"))["DES"]
        equipment = json.loads(archive.read(prefix + "e05_posiciones.json"))
        fixed = [entry for entry in names if entry.startswith(prefix + "stl/ATARI-STR-")]
        transforms = [(Path(p).stem, np.eye(3), np.zeros(3)) for p in fixed]
        transforms.append(("ATARI-TCS-001", np.eye(3), np.zeros(3)))
        transforms.extend((pn, np.array(r), np.array(t)) for pn, _, r, t in equipment + state["SA"] + state["RD"])
        return [(pn, load_triangles(archive.read(prefix + f"stl/{pn}.stl")) @ r.T + t)
                for pn, r, t in transforms]


def body_direction(position, fixed_velocity, los):
    z = -unit(position)
    y = unit(np.cross(position, fixed_velocity + np.cross(STK_SPIN, position)))
    x = np.cross(y, z)
    d = unit(los)
    return np.column_stack((inner(d, x), inner(d, y), inner(d, z)))


def intersections(direction, start, triangles):
    v0 = triangles[:, 0]
    e1, e2 = triangles[:, 1] - v0, triangles[:, 2] - v0
    s = np.broadcast_to(start, (len(direction), 3))[:, None, :] - v0
    h = np.cross(direction[:, None, :], e2)
    det = np.einsum("ijk,jk->ij", h, e1)
    f = np.divide(1, det, out=np.zeros_like(det), where=np.abs(det) > 1e-8)
    u = f * np.einsum("ijk,ijk->ij", s, h)
    q = np.cross(s, e1)
    v = f * np.einsum("ik,ijk->ij", direction, q)
    distance = f * np.einsum("jk,ijk->ij", e2, q)
    return np.any((f != 0) & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (distance > 1e-5), axis=1)


def trace(direction, origin, meshes, terminal, beam_radius):
    shadow = np.zeros(len(direction), dtype=bool)
    obstruction = {}
    if beam_radius and len(direction):
        cross = np.cross(direction, np.array([0, 1, 0]))
        cross[norm(cross) < 1e-6] = np.cross(direction[norm(cross) < 1e-6], np.array([1, 0, 0]))
        u = unit(cross)
        v = np.cross(direction, u)
        angles = np.arange(8) * math.pi / 4
        rays = [origin] + [origin + beam_radius * (math.cos(a) * u + math.sin(a) * v) for a in angles]
    else:
        rays = [origin]
    for name, triangles in meshes:
        if name == terminal:
            continue
        low = triangles.min(axis=(0, 1))
        high = triangles.max(axis=(0, 1))
        for start in rays:
            keep = np.flatnonzero(~shadow)
            if not len(keep):
                break
            d = direction[keep]
            p = start if start.ndim == 1 else start[keep]
            with np.errstate(divide="ignore", invalid="ignore"):
                lo = (low - p) / d
                hi = (high - p) / d
            parallel = np.abs(d) < 1e-12
            inside = np.all(~parallel | ((p >= low) & (p <= high)), axis=1)
            near = np.where(parallel, -np.inf, np.minimum(lo, hi)).max(axis=1)
            far = np.where(parallel, np.inf, np.maximum(lo, hi)).min(axis=1)
            indices = keep[inside & (far >= np.maximum(near, 0))]
            for block in np.array_split(indices, max(1, math.ceil(len(indices) / 96))):
                if not len(block):
                    continue
                hit = intersections(direction[block], start if start.ndim == 1 else start[block], triangles)
                blocked = block[hit]
                shadow[blocked] = True
                obstruction[name] = obstruction.get(name, 0) + len(blocked)
    return shadow, {k: int(v) for k, v in obstruction.items() if v}


def terminal(side):
    tilt = math.radians(10 if side < 0 else 0)
    axis = np.array([-math.sin(tilt), 0.0, -math.cos(tilt)])
    z_base = -1315 - 760 + 322 * math.cos(tilt) + 306 * math.sin(tilt)
    geom = np.array([side * 1200, 750, z_base]) + 322 * axis
    # A millimetre outside the cap avoids the terminal housing in the proxy geometry.
    return axis, geom + axis


def s2c_campaign(ephemeris, meshes):
    step, days = 10, 60
    stop = days * DAY // step
    t, ra, va = read_e(ephemeris / "A2_61d.e")
    tc, rc, vc = read_e(ephemeris / "S2C_61d.e")
    t, ra, va, tc, rc, vc = (r[:(days + 1) * DAY // step] for r in (t, ra, va, tc, rc, vc))
    assert np.array_equal(t, tc) and int(t[-1]) + step == (days + 1) * DAY
    sun, rg, ray, depression, limbo, sun_angle, rates = s2c_geometry(t, ra, va, rc, vc)
    base = (ray >= 100) & (rg <= 8000) & (limbo >= 2) & (sun_angle >= 10) & (depression <= 25)
    lat = np.degrees(np.arcsin(rc[:, 2] / norm(rc)))
    lon = np.degrees(np.arctan2(rc[:, 1], rc[:, 0]))
    li = np.clip(np.floor((lat + 90) / .5).astype(int), 0, 359)
    lj = np.clip(np.floor((lon + 180) / .5).astype(int), 0, 719)
    with np.load(HERE / "datos/mascara_tierra_0p5.npz") as data:
        land = data[data.files[0]]
    assert land.shape == (360, 720)
    active = (inner(rc, sun) > 0) & (lat >= -56) & (lat <= 84) & land[li, lj]
    production = 1500 * np.r_[weights_by_day(active, DAY // step, days), np.zeros(DAY // step)]
    axis, origin = terminal(1)
    body = body_direction(ra, va, rc - ra)
    mounts = base & (body @ axis >= 0)
    cand = np.flatnonzero(mounts)

    def transfer(mask):
        valid, spans = useful_windows(mask, step)
        gen, sent, dropped, expired, pending = queue(production, valid, step, 300, 600)
        assert abs(float(pending[:days].sum())) < 1e-6
        return {"contacto_bruto_h_dia": int(mask[:stop].sum()) * step / (3600 * days),
                "contacto_util_h_dia": int(valid[:stop].sum()) * step / (3600 * days),
                "ventana_bruta_max_min": float(max(((b-a)*step/60 for a,b in sections(mask[:stop])), default=0)),
                "ventanas_utiles": int(sum(ready < stop for _, ready, _ in spans)),
                "entregado_pct": float(100 * sent[:days].sum() / gen[:days].sum()),
                "entregado_GB": float(sent[:days].sum()),
                "desborde_GB": float(dropped[:days].sum()), "caducidad_GB": float(expired[:days].sum())}

    ideal = transfer(base)
    assert ideal["ventanas_utiles"] == 528 and abs(ideal["entregado_pct"] - 31.3584367) < 1e-4, ideal
    output = {"replica_E7_sin_mascara": ideal, "hemisferio_sin_malla": transfer(mounts)}
    for radius in (0, 70):
        hit, parts = trace(body[cand], origin, meshes, "ATARI-COM-102", radius)
        visible = mounts.copy()
        visible[cand[hit]] = False
        output[f"STL_radio_{radius}_mm"] = {**transfer(visible), "muestras_ocultas_61d": int(hit.sum()), "piezas": parts}
    return output


def s1d_campaign(ephemeris, meshes):
    axis, origin = terminal(-1)
    t, ra, va = read_e(ephemeris / "A2_7d.e")
    cases = []
    for phase in (14, 15, 16):
        ts, rs, vs = read_e(ephemeris / f"S1D_{phase}_7d.e")
        assert np.array_equal(t, ts)
        body = body_direction(ra, va, rs - ra)
        halfspace = body @ axis >= 0
        index = np.flatnonzero(halfspace)
        hit, obstruction = trace(body[index], origin, meshes, "ATARI-COM-101", 70)
        visible = len(index) - int(hit.sum())
        angles = np.degrees(np.arcsin(np.clip(inner(unit(rs - ra), unit(rs)), -1, 1)))
        rate = lvlh_rate(ra, va, rs-ra, 20)
        case = {"fase_deg": phase, "visibilidad_mastil_pct": 100 * visible / len(t),
                "margen_ATARI_min_deg": float(np.degrees(np.arcsin(np.clip(body @ axis, -1, 1))).min()),
                "depresion_S1D_max_deg": float(angles.max()), "alcance_max_km": float(norm(rs-ra).max()),
                "seguimiento_ATARI_max_deg_s": float(rate.max()), "piezas": obstruction}
        cases.append(case)
    return cases


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("ephemerides", type=Path)
    cli.add_argument("--cad", type=Path, required=True, help="Archivo cad_g3.zip entregado por PT")
    cli.add_argument("--out", type=Path, default=OUT)
    args = cli.parse_args()
    OUT = args.out
    eph, CAD = args.ephemerides, args.cad
    OUT.mkdir(exist_ok=True)
    meshes = instances(CAD)
    result = {"sha256_CAD": hashlib.sha256(CAD.read_bytes()).hexdigest(),
              "configuracion": "CAD G3 desplegado, A2 en nadir LVLH sin guiñada; centro de tapa como proxy",
              "S2C_60d_STK": s2c_campaign(eph, meshes),
              "S1D_7d_STK": s1d_campaign(eph, meshes)}
    (OUT / "E7_mascaras_CAD_G3.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "STK_E7_G3_Connect.txt").write_text((eph / "STK_E7_G3_Connect.txt").read_text(encoding="utf-8-sig"), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
