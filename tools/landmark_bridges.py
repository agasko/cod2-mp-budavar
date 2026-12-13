#!/usr/bin/env python3
"""
Detailed 3D Budapest Danube Bridges & Sculpted Chain Bridge Stone Lions (mp_budavar)
====================================================================================
Replaces `_build_three_1943_danube_bridges` in `sector0_budapest_3d_surroundings.py`
with museum-grade 1943 architectural & structural fidelity using 100% non-overlapping
`SmoothMesh` geometry (ZERO `m.faces` entries -> ZERO coplanar Z-fighting possible):

  1. HERO CENTERPIECE: SZÉCHENYI CHAIN BRIDGE (Széchenyi Lánchíd, Y ≈ -220.0):
     - Stepped rusticated Buda & Pest abutment bastions, chain-tunnel anchor housings,
       curved flared wing walls, and 4 multi-tier moulded limestone lion pedestals;
     - 4 Anatomically Sculpted Reclining Stone Lions (János Marschalkó, 1852) generated
       ONCE via vectorised SDF + Surface Nets + Taubin smoothing + clamped SDF projection
       + strict 3-vertex gradient-normal winding validation (0 CCW, 0 slivers) and
       mirrored/translated onto all 4 bridgehead pedestals (~950 tris/lion);
     - Cambered multi-layer roadway deck (cobblestone carriageway + curbs + cantilevered
       flagstone sidewalks), 34 under-deck transverse iron cross-girders & cantilever
       brackets, stiffening X-lattice girders, outer balustrades & 16 ornate lampposts;
     - 2 Monumental Neo-Classical Arched Stone River Pylons with ogival cutwaters,
       conical ice-breaker hoods, torus water-table mouldings, 16-segment semicircular
       coffered barrel-vaulted portals, proud 3D radial stone archivolts, Doric
       pilasters, Hungarian coat-of-arms relief shields + keystones, cantilevered
       corbelled pedestrian walk-around balconies, Doric triglyph frieze, 3D dentil
       cornice, coffered attic, and twin cast-iron chain-roller saddles;
     - Authentic TWIN stacked parabolic forged-iron eyebar chains (ΔZ = 9.0u), forged
       knuckle/rocker plates every ~24u, and 72 vertical suspension hanger rods (~36/side).

  2. UPGRADED 150° V-BENT MARGARET BRIDGE (Margit híd, Y ≈ +2282..+2416):
     - Pointed cutwater river piers with limestone cornices, Emil Picault's central
       V-apex stone pier with sculpted ship-prow rostrum & twin classical columns,
       6 twin-ribbed parabolic steel arches (12 ribs) with open spandrel steel posts &
       transverse cross-bracing struts, ornate parapets, island spur & 12 streetlamps.

  3. UPGRADED 1943 WHITE ELIZABETH SUSPENSION BRIDGE (Régi Erzsébet híd, Y ≈ -1760.0):
     - Stepped stone bank piers & landward anchor massifs, ornate tapered pale-cream
       eclectic steel-lattice portal towers with X-braced legs, arched portal transoms,
       overhead steel X-bracing, turret cornices & 4 pyramidal finial spires (Z to +42),
       twin stacked pale-cream parabolic eyebar chains + backstays, dense hangers & lamps.
"""

from __future__ import annotations

import math
from typing import Callable, Optional
import numpy as np

from d3dbsp_compiler import CoD2MapBuilder, SmoothMesh, resolve_material


# Guaranteed self-contained budavar_* materials
MAT_PYLON   = "budavar_bridge_pylon"
MAT_TRUSS   = "budavar_bridge_truss"
MAT_ASHLAR  = "budavar_palota_ashlar"
MAT_STONE   = "budavar_soskut_stone"
MAT_GOTHIC  = "budavar_gothic_ashlar"
MAT_TRIM    = "budavar_trim_limestone"
MAT_IRON    = "budavar_wrought_iron"
MAT_OAK     = "budavar_dark_oak"
MAT_FLAG    = "budavar_paving_flagstone"
MAT_COBBLE  = "budavar_buda_cobble"
MAT_CREAM   = "budavar_baroque_cream"
MAT_OCHRE   = "budavar_baroque_ochre"
MAT_BRONZE  = "budavar_bronze_patina"
MAT_COPPER  = "budavar_copper_slate"

HAZE_RGB = (196, 216, 238)
MAX_SAFE_RADIUS = 4358.0


# =============================================================================
# 1. VECTORISED SDF PRIMITIVES & MARSCHALKÓ CHAIN BRIDGE STONE LION SCULPTOR
# =============================================================================

def _vlen(v: np.ndarray) -> np.ndarray:
    return np.sqrt(np.sum(v * v, axis=-1))


def _sd_sphere(P: np.ndarray, c: tuple[float, float, float], r: float) -> np.ndarray:
    return _vlen(P - np.asarray(c, np.float32)) - float(r)


def _sd_ellipsoid(P: np.ndarray, c: tuple[float, float, float], r: tuple[float, float, float]) -> np.ndarray:
    ra = np.asarray(r, np.float32)
    q = P - np.asarray(c, np.float32)
    k0 = _vlen(q / ra)
    k1 = _vlen(q / (ra * ra))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def _sd_round_cone(
    P: np.ndarray,
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    ra: float,
    rb: float,
) -> np.ndarray:
    aa = np.asarray(a, np.float32)
    bb = np.asarray(b, np.float32)
    ba = bb - aa
    l2 = float(np.dot(ba, ba))
    pa = P - aa
    t = np.clip((pa @ ba) / max(l2, 1e-9), 0.0, 1.0)
    r = float(ra) + (float(rb) - float(ra)) * t
    return _vlen(pa - t[:, None] * ba[None, :]) - r


def _smin(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    h = np.clip(0.5 + 0.5 * (b - a) / float(k), 0.0, 1.0)
    return b * (1.0 - h) + a * h - float(k) * h * (1.0 - h)


def _smax(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    return -_smin(-a, -b, k)


def _chain_capsules(
    P: np.ndarray,
    pts: list[tuple[float, float, float]],
    radii: list[float],
    k: float = 1.4,
) -> np.ndarray:
    d = _sd_round_cone(P, pts[0], pts[1], radii[0], radii[1])
    for i in range(1, len(pts) - 1):
        d = _smin(d, _sd_round_cone(P, pts[i], pts[i + 1], radii[i], radii[i + 1]), k)
    return d


def chain_bridge_lion_sdf(P: np.ndarray) -> np.ndarray:
    """
    Reclining stone lion (János Marschalkó, 1852) in local coordinates:
      +X = forward (facing bridge approach), +Y = lateral inward gaze side, +Z = up.
      Torso/paws length ≈ 36u (lx in [-17.5 .. +19.5]), width ≈ 14.5u, height ≈ 26.0u (lz in [0 .. 26]).
      Resting on pedestal top Z = -192 -> head/mane crown reaches Z = -166.0!
    """
    P = P.astype(np.float32)

    # Reclining muscular haunches, croup, spine & broad ribcage (torso length ~ 34u)
    pelvis = _sd_ellipsoid(P, (-10.6, 0.0, 5.4), (6.5, 5.3, 5.3))
    belly  = _sd_ellipsoid(P, (-2.6,  0.0, 5.8), (8.5, 5.1, 5.4))
    chest  = _sd_ellipsoid(P, ( 5.2,  0.15, 8.6), (6.4, 5.7, 6.8))
    torso  = _smin(_smin(pelvis, belly, 3.5), chest, 3.8)

    # Tucked muscular hind thighs, folded hocks & resting hind paws
    for sy in (-1.0, 1.0):
        thigh = _sd_ellipsoid(P, (-10.0, sy * 4.6, 4.8), (5.2, 2.7, 4.0))
        shin  = _sd_round_cone(P, (-14.2, sy * 4.8, 2.8), (-6.0, sy * 5.0, 2.0), 2.4, 2.1)
        hpaw  = _sd_ellipsoid(P, (-4.6, sy * 5.1, 1.8), (2.8, 2.2, 1.8))
        hind  = _smin(_smin(thigh, shin, 1.5), hpaw, 1.2)
        torso = _smin(torso, hind, 2.2)

    # Heavy curling tufted lion tail wrapping over the outer haunch
    tail = _chain_capsules(
        P,
        [(-15.6, 0.0, 4.4), (-16.6, -3.4, 2.5), (-13.0, -5.6, 2.0), (-9.2, -5.8, 1.9)],
        [2.15, 1.95, 1.95, 2.25],
        k=1.2,
    )
    torso = _smin(torso, tail, 1.6)

    # Two proud extended front forelegs & heavy carved paws resting near front pedestal edge
    for sy in (-1.0, 1.0):
        shoulder = _sd_ellipsoid(P, (5.4, sy * 4.3, 8.0), (3.8, 2.6, 4.2))
        forearm  = _chain_capsules(
            P,
            [(5.8, sy * 4.2, 6.2), (9.2, sy * 4.1, 2.7), (15.2, sy * 3.9, 2.0)],
            [2.85, 2.35, 2.15],
            k=1.3,
        )
        fpaw = _sd_ellipsoid(P, (17.2, sy * 3.9, 1.9), (3.0, 2.5, 1.95))
        torso = _smin(torso, _smin(_smin(shoulder, forearm, 1.8), fpaw, 1.3), 2.0)

    # Powerful raised neck & voluminous layered leonine mane with sculpted radial ridges
    neck = _sd_round_cone(P, (5.2, 0.2, 10.0), (9.4, 0.6, 18.6), 5.7, 4.6)
    mane_lower = _sd_ellipsoid(P, (5.8, 0.25, 12.4), (6.7, 6.7, 7.1))
    mane_upper = _sd_ellipsoid(P, (8.3, 0.50, 18.5), (6.1, 6.3, 6.7))
    mane_crest = _sd_ellipsoid(P, (7.4, 0.45, 22.1), (5.0, 5.1, 4.0))
    mane = _smin(_smin(mane_lower, mane_upper, 3.0), mane_crest, 2.4)

    # Subtle radial mane ridges
    ang = np.arctan2(P[:, 1] - 0.45, -(P[:, 0] - 8.5))
    mane_waves = 0.42 * np.sin(ang * 9.0) * np.cos((P[:, 2] - 14.0) * 0.40)
    mane_mask = np.clip(1.0 - np.abs(P[:, 2] - 16.5) / 10.5, 0.0, 1.0)
    mane = mane + mane_waves * mane_mask

    torso = _smin(_smin(torso, neck, 2.5), mane, 2.4)

    # Noble raised leonine head (Z crown up to +26.0 -> world Z = -166.0)
    skull  = _sd_ellipsoid(P, (11.2, 0.70, 20.8), (4.3, 4.1, 4.3))
    brow   = _sd_ellipsoid(P, (13.3, 0.80, 21.7), (2.4, 3.3, 2.1))
    muzzle = _sd_round_cone(P, (12.4, 0.80, 19.6), (16.3, 0.95, 18.7), 3.1, 2.3)
    jaw    = _sd_round_cone(P, (11.8, 0.75, 17.3), (15.3, 0.90, 16.5), 2.5, 1.95)
    head   = _smin(_smin(_smin(skull, brow, 1.5), muzzle, 1.4), jaw, 1.1)

    # Leonine rounded ears & carved eye sockets
    for sy in (-1.0, 1.0):
        ear = _sd_ellipsoid(P, (9.6, 0.65 + sy * 4.0, 24.0), (1.95, 1.95, 2.15))
        head = _smin(head, ear, 1.0)
        eye = _sd_sphere(P, (13.8, 0.82 + sy * 2.15, 20.9), 0.85)
        head = _smax(head, -eye, 0.45)

    d = _smin(torso, head, 1.8)
    # Smoothly close bottom sole at z = 0.05 so bottom gradient points cleanly -Z
    d = _smax(d, -(P[:, 2] - 0.05), 0.30)
    return d.astype(np.float32)


def _sdf_grad(sdf_fn: Callable[[np.ndarray], np.ndarray], P: np.ndarray, h: float = 0.25) -> np.ndarray:
    ex = np.array([h, 0.0, 0.0], np.float32)
    ey = np.array([0.0, h, 0.0], np.float32)
    ez = np.array([0.0, 0.0, h], np.float32)
    return np.stack(
        [
            sdf_fn(P + ex) - sdf_fn(P - ex),
            sdf_fn(P + ey) - sdf_fn(P - ey),
            sdf_fn(P + ez) - sdf_fn(P - ez),
        ],
        axis=1,
    ) / (2.0 * h)


def _surface_nets(
    sdf_fn: Callable[[np.ndarray], np.ndarray],
    bmin: tuple[float, float, float],
    bmax: tuple[float, float, float],
    step: float,
) -> tuple[np.ndarray, np.ndarray]:
    bmin_a = np.asarray(bmin, np.float32)
    bmax_a = np.asarray(bmax, np.float32)
    n = np.ceil((bmax_a - bmin_a) / step).astype(int) + 1
    xs = [bmin_a[a] + np.arange(n[a], dtype=np.float32) * step for a in range(3)]
    G = np.stack(np.meshgrid(*xs, indexing="ij"), axis=-1).reshape(-1, 3)
    D = np.empty(G.shape[0], np.float32)
    chunk = 250000
    for i in range(0, G.shape[0], chunk):
        D[i:i + chunk] = sdf_fn(G[i:i + chunk])
    D = D.reshape(n[0], n[1], n[2])
    inside = D < 0.0
    cs = tuple(n - 1)
    corners = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]

    def cv(o):
        return D[o[0]:o[0] + cs[0], o[1]:o[1] + cs[1], o[2]:o[2] + cs[2]]

    def ci(o):
        return inside[o[0]:o[0] + cs[0], o[1]:o[1] + cs[1], o[2]:o[2] + cs[2]]

    cnt_in = sum(ci(o).astype(np.int8) for o in corners)
    active = (cnt_in > 0) & (cnt_in < 8)
    edges = []
    for o1 in corners:
        for ax in range(3):
            if o1[ax] == 0:
                o2 = list(o1)
                o2[ax] = 1
                edges.append((o1, tuple(o2)))

    acc = np.zeros(cs + (3,), np.float32)
    num = np.zeros(cs, np.float32)
    for o1, o2 in edges:
        d1, d2 = cv(o1), cv(o2)
        mk = (d1 < 0) != (d2 < 0)
        t = np.where(mk, d1 / np.where(mk, d1 - d2, 1.0), 0.0)
        p1 = np.asarray(o1, np.float32)
        p2 = np.asarray(o2, np.float32)
        acc += mk[..., None] * (p1 + t[..., None] * (p2 - p1))
        num += mk

    idx = np.argwhere(active)
    verts = (idx.astype(np.float32) + acc[active] / np.maximum(num[active], 1.0)[:, None]) * step + bmin_a
    vid = -np.ones(cs, np.int64)
    vid[active] = np.arange(idx.shape[0])

    quads = []
    for ax in range(3):
        b_ax, c_ax = [a for a in range(3) if a != ax]
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[ax] = slice(0, n[ax] - 1)
        sl1[ax] = slice(1, n[ax])
        for a2 in (b_ax, c_ax):
            sl0[a2] = slice(1, n[a2] - 1)
            sl1[a2] = slice(1, n[a2] - 1)
        e0 = inside[tuple(sl0)]
        e1 = inside[tuple(sl1)]
        sc = np.argwhere(e0 != e1)
        if sc.shape[0] == 0:
            continue
        g = sc.copy()
        g[:, b_ax] += 1
        g[:, c_ax] += 1
        cells = []
        for db, dc in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            q = g.copy()
            q[:, b_ax] += db
            q[:, c_ax] += dc
            cells.append(vid[q[:, 0], q[:, 1], q[:, 2]])
        Q = np.stack(cells, axis=1)
        Q = Q[np.all(Q >= 0, axis=1)]
        quads.append(Q)

    Q_all = np.concatenate(quads, axis=0)
    d02 = np.sum((verts[Q_all[:, 0]] - verts[Q_all[:, 2]]) ** 2, axis=1)
    d13 = np.sum((verts[Q_all[:, 1]] - verts[Q_all[:, 3]]) ** 2, axis=1)
    use02 = d02 <= d13
    T = np.concatenate(
        [
            np.where(use02[:, None], Q_all[:, [0, 1, 2]], Q_all[:, [0, 1, 3]]),
            np.where(use02[:, None], Q_all[:, [0, 2, 3]], Q_all[:, [1, 2, 3]]),
        ],
        axis=0,
    )
    return verts, T


def _taubin_smooth(V: np.ndarray, T: np.ndarray, iters: int = 3, lam: float = 0.5, mu: float = -0.53) -> np.ndarray:
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], axis=0)
    E = np.concatenate([E, E[:, ::-1]], axis=0)
    deg = np.bincount(E[:, 0], minlength=V.shape[0]).astype(np.float32)
    for _ in range(iters):
        for f in (lam, mu):
            s = np.zeros_like(V)
            np.add.at(s, E[:, 0], V[E[:, 1]])
            avg = s / np.maximum(deg, 1.0)[:, None]
            V = V + f * (avg - V)
    return V


def _project_to_surface(
    sdf_fn: Callable[[np.ndarray], np.ndarray],
    V: np.ndarray,
    iters: int = 3,
    max_step: float = 0.8,
) -> np.ndarray:
    V0 = V.copy()
    for _ in range(iters):
        d = sdf_fn(V)
        g = _sdf_grad(sdf_fn, V)
        gl2 = np.maximum(np.sum(g * g, axis=1), 1e-2)
        dv = (d / gl2)[:, None] * g
        ln = np.linalg.norm(dv, axis=1, keepdims=True)
        V = V - dv * np.minimum(1.0, max_step / np.maximum(ln, 1e-9))
    far = np.linalg.norm(V - V0, axis=1) > 2.0 * max_step
    V[far] = V0[far]
    return V


def _sdf_ao(sdf_fn: Callable[[np.ndarray], np.ndarray], V: np.ndarray, N: np.ndarray) -> np.ndarray:
    ao = np.ones(V.shape[0], np.float32)
    w = 0.52
    for dist in (1.1, 2.4, 4.8, 9.0):
        d = sdf_fn(V + N * dist)
        ao -= w * np.clip((dist - d) / dist, 0.0, 1.0)
        w *= 0.5
    return np.clip(ao, 0.38, 1.0)


_LION_MESH_CACHE: dict[float, tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}


def build_chain_bridge_lion_mesh(step: float = 2.45) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Builds & caches the canonical reclining stone lion SmoothMesh data (V, N, T, AO) (~972 tris/lion).
    Applies the exact `statue_szent_istvan.py` anti-regression filter:
      - clamp SDF projection <= 0.6 * step
      - orient every triangle by SDF gradient normal
      - drop triangles with |cross|^2 < 4e-3 or face normal opposing ANY of its 3 vertex normals!
    """
    key = round(float(step), 3)
    if key in _LION_MESH_CACHE:
        return _LION_MESH_CACHE[key]

    V, T = _surface_nets(chain_bridge_lion_sdf, (-20.5, -10.5, -2.5), (22.5, 10.5, 28.5), step)
    V = _taubin_smooth(V, T, iters=3)
    V = _project_to_surface(chain_bridge_lion_sdf, V, iters=3, max_step=0.6 * step)
    G = _sdf_grad(chain_bridge_lion_sdf, V)
    N = G / np.maximum(np.linalg.norm(G, axis=1, keepdims=True), 1e-6)
    V[:, 2] = np.maximum(V[:, 2], 0.0)

    # Anti-regression filter: orient along SDF normal, drop slivers & any triangle opposing any vertex normal
    cr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    flip = np.sum(cr * (N[T[:, 0]] + N[T[:, 1]] + N[T[:, 2]]), axis=1) < 0.0
    T = np.where(flip[:, None], T[:, [0, 2, 1]], T)
    cr = np.where(flip[:, None], -cr, cr)
    ok = np.sum(cr * cr, axis=1) >= 4e-3
    for k in range(3):
        ok &= np.sum(cr * N[T[:, k]], axis=1) > 1e-5
    T = T[ok]

    used, inv = np.unique(T.ravel(), return_inverse=True)
    V = V[used].astype(np.float32)
    N = N[used].astype(np.float32)
    T = inv.reshape(-1, 3).astype(np.int32)
    AO = _sdf_ao(chain_bridge_lion_sdf, V, N).astype(np.float32)

    _LION_MESH_CACHE[key] = (V, N, T, AO)
    return V, N, T, AO


def _emit_lion_instance(
    m: CoD2MapBuilder,
    cx: float,
    cy: float,
    z0: float,
    scale_x: float,
    scale_y: float,
    step: float = 2.45,
    material: str = MAT_STONE,
    haze_mix: float = 0.04,
) -> int:
    """
    Transforms the cached local lion mesh to pedestal top (cx, cy, z0) with:
      scale_x = +1.0 (facing +X on Buda) or -1.0 (facing -X on Pest),
      scale_y = +1.0 (inward gaze +Y on South) or -1.0 (inward gaze -Y on North).
    Reverses triangle winding whenever det(R) = scale_x * scale_y < 0 so 100% outward normals hold!
    """
    V, N, T, AO = build_chain_bridge_lion_mesh(step)
    R = np.array([[scale_x, 0.0, 0.0], [0.0, scale_y, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    Vw = V @ R.T + np.array([cx, cy, z0], dtype=np.float32)
    Nw = N @ R.T
    Nw /= np.maximum(np.linalg.norm(Nw, axis=1, keepdims=True), 1e-6)
    Tw = T[:, [0, 2, 1]].copy() if (scale_x * scale_y < 0.0) else T.copy()

    cr = np.cross(Vw[Tw[:, 1]] - Vw[Tw[:, 0]], Vw[Tw[:, 2]] - Vw[Tw[:, 0]])
    ok = np.sum(cr * cr, axis=1) >= 4e-3
    for k in range(3):
        ok &= np.sum(cr * Nw[Tw[:, k]], axis=1) > 1e-5
    Tw = Tw[ok]

    fn_avg = Nw[Tw[:, 0]] + Nw[Tw[:, 1]] + Nw[Tw[:, 2]]
    ax = np.argmax(np.abs(fn_avg), axis=1)
    sg = np.sign(fn_avg[np.arange(Tw.shape[0]), ax])
    cid = ax * 2 + (sg > 0)

    mat_r = resolve_material(material)
    hz = float(np.clip(haze_mix, 0.0, 0.85))
    n_emitted = 0
    for c in range(6):
        Tc = Tw[cid == c]
        if Tc.shape[0] == 0:
            continue
        used, inv = np.unique(Tc.ravel(), return_inverse=True)
        Tl = inv.reshape(-1, 3).astype(np.int32)
        Pc = Vw[used]
        Nc = Nw[used]
        a = c // 2
        u_ax, v_ax = [k for k in range(3) if k != a]
        uv = np.stack([Pc[:, u_ax], -Pc[:, v_ax]], axis=1) / 36.0
        pu, pv = Pc[:, u_ax], Pc[:, v_ax]
        eu = max(1e-3, float(pu.max() - pu.min()))
        ev = max(1e-3, float(pv.max() - pv.min()))
        lu = 0.04 + 0.92 * ((pu - float(pu.min())) / eu)
        lv = 0.04 + 0.92 * ((pv - float(pv.min())) / ev)
        luv = np.clip(np.stack([lu, lv], axis=1), 0.02, 0.98).astype(np.float32)
        K = int(np.clip(math.ceil(max(eu, ev) * 1.1 / 8.0), 3, 7))
        m.smooth_meshes.append(
            SmoothMesh(
                positions=Pc.astype(np.float32),
                normals=Nc.astype(np.float32),
                uvs=uv.astype(np.float32),
                lm_uvs_norm=luv,
                colors=np.full((Pc.shape[0], 4), 255, dtype=np.uint8),
                tris=Tl,
                material=mat_r,
                lm_patch_tiles=K,
                unlit=False,
                alpha_blend=False,
                haze_rgb=HAZE_RGB,
                vertex_ao=AO[used].astype(np.float32),
                vertex_haze=np.full(Pc.shape[0], hz, dtype=np.float32),
                sector_id=m.current_sector,
            )
        )
        n_emitted += int(Tl.shape[0])
    return n_emitted


# =============================================================================
# 2. ZERO-Z-FIGHT ARCHITECTURAL SMOOTHMESH BATCHER (WITH VERTEX DEDUPLICATION)
# =============================================================================

class BridgeMeshBatcher:
    """
    Collects crisp 3D architectural polygons, tubes, vaults, prisms & trusses,
    validating every triangle for non-degeneracy (|cross|^2 >= 4e-3) and radial
    containment (hypot(x, y) <= 4358), deduplicating shared co-normal quad vertices,
    and emitting dominant-normal-clustered SmoothMeshes (lm_uvs_norm in [0.04, 0.96]).
    """

    def __init__(self, default_haze: float = 0.05):
        self.default_haze = float(default_haze)
        self._buckets: dict[tuple[str, int, bool, int], list[tuple]] = {}

    @staticmethod
    def _clamp_r(pt: tuple[float, float, float]) -> np.ndarray:
        x, y, z = float(pt[0]), float(pt[1]), float(pt[2])
        r = math.hypot(x, y)
        if r > MAX_SAFE_RADIUS:
            sc = MAX_SAFE_RADIUS / r
            x *= sc
            y *= sc
        return np.array([x, y, z], dtype=np.float64)

    def add_poly(
        self,
        material: str,
        pts: list[tuple[float, float, float]],
        uv_scale: float = 96.0,
        ao: float | list[float] | tuple[float, ...] = 1.0,
        haze: Optional[float] = None,
        unlit: bool = False,
        color: tuple[int, int, int, int] = (255, 255, 255, 255),
    ) -> None:
        """Adds a 3- or 4-vertex convex polygon wound CCW when viewed from +normal."""
        n_pts = len(pts)
        if n_pts < 3:
            return
        wpts = [self._clamp_r(p) for p in pts]
        if isinstance(ao, (int, float)):
            aos = [float(ao)] * n_pts
        else:
            aos = [float(x) for x in ao]

        hz = self.default_haze if haze is None else float(haze)
        hz_q = int(round(np.clip(hz, 0.0, 0.85) * 100))
        mat_r = resolve_material(material)
        inv_s = 1.0 / max(1.0, float(uv_scale))

        if n_pts == 3:
            tri_idx = ((0, 1, 2),)
        elif n_pts == 4:
            d02 = float(np.sum((wpts[0] - wpts[2]) ** 2))
            d13 = float(np.sum((wpts[1] - wpts[3]) ** 2))
            tri_idx = ((0, 1, 2), (0, 2, 3)) if d02 <= d13 else ((0, 1, 3), (1, 2, 3))
        else:
            tri_idx = tuple((0, k, k + 1) for k in range(1, n_pts - 1))

        e_ref = wpts[1] - wpts[0]
        er_len = float(np.linalg.norm(e_ref))
        p_origin = wpts[0]

        for i0, i1, i2 in tri_idx:
            p0, p1, p2 = wpts[i0], wpts[i1], wpts[i2]
            cr = np.cross(p1 - p0, p2 - p0)
            cr2 = float(np.dot(cr, cr))
            if cr2 < 5e-3:
                continue
            fn = cr / math.sqrt(cr2)

            if er_len > 1e-4:
                t_f = e_ref - np.dot(e_ref, fn) * fn
                tf_len = float(np.linalg.norm(t_f))
            else:
                tf_len = 0.0
                t_f = np.zeros(3, dtype=np.float64)

            if tf_len > 1e-4:
                t_f = t_f / tf_len
            else:
                up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
                if abs(fn[2]) > 0.92:
                    t_f = np.array([1.0, 0.0, 0.0], dtype=np.float64)
                else:
                    t_f = np.cross(up, fn)
                    t_f /= max(float(np.linalg.norm(t_f)), 1e-9)
            b_f = np.cross(fn, t_f)
            b_f /= max(float(np.linalg.norm(b_f)), 1e-9)

            uv0 = (float(np.dot(p0 - p_origin, t_f) * inv_s), float(-np.dot(p0 - p_origin, b_f) * inv_s))
            uv1 = (float(np.dot(p1 - p_origin, t_f) * inv_s), float(-np.dot(p1 - p_origin, b_f) * inv_s))
            uv2 = (float(np.dot(p2 - p_origin, t_f) * inv_s), float(-np.dot(p2 - p_origin, b_f) * inv_s))

            ax = int(np.argmax(np.abs(fn)))
            cid = ax * 2 + (1 if fn[ax] >= 0.0 else 0)
            key = (mat_r, hz_q, bool(unlit), cid)
            self._buckets.setdefault(key, []).append(
                (p0, p1, p2, fn, uv0, uv1, uv2, aos[i0], aos[i1], aos[i2], color)
            )

    def add_box(
        self,
        material: str,
        x0: float,
        y0: float,
        z0: float,
        x1: float,
        y1: float,
        z1: float,
        faces: tuple[str, ...] = ("nx", "px", "ny", "py", "nz", "pz"),
        mats: Optional[dict[str, str]] = None,
        uv_scale: float = 96.0,
        ao_bot: float = 0.78,
        ao_top: float = 1.0,
        haze: Optional[float] = None,
        unlit: bool = False,
        color: tuple[int, int, int, int] = (255, 255, 255, 255),
    ) -> None:
        if x1 - x0 <= 0.08 or y1 - y0 <= 0.08 or z1 - z0 <= 0.08:
            return
        fset = set(faces)
        md = mats or {}
        if "nx" in fset:
            self.add_poly(md.get("nx", material), [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], uv_scale, [ao_bot, ao_bot, ao_top, ao_top], haze, unlit, color)
        if "px" in fset:
            self.add_poly(md.get("px", material), [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], uv_scale, [ao_bot, ao_bot, ao_top, ao_top], haze, unlit, color)
        if "ny" in fset:
            self.add_poly(md.get("ny", material), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], uv_scale, [ao_bot, ao_bot, ao_top, ao_top], haze, unlit, color)
        if "py" in fset:
            self.add_poly(md.get("py", material), [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], uv_scale, [ao_bot, ao_bot, ao_top, ao_top], haze, unlit, color)
        if "nz" in fset:
            self.add_poly(md.get("nz", material), [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], uv_scale, ao_bot * 0.88, haze, unlit, color)
        if "pz" in fset:
            self.add_poly(md.get("pz", material), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], uv_scale, ao_top, haze, unlit, color)

    def add_vertical_prism(
        self,
        material: str,
        xy_bot: list[tuple[float, float]],
        z0: float,
        z1: float,
        xy_top: Optional[list[tuple[float, float]]] = None,
        uv_scale: float = 96.0,
        cap_bot: bool = False,
        cap_top: bool = True,
        mat_top: Optional[str] = None,
        mat_bot: Optional[str] = None,
        ao_bot: float = 0.80,
        ao_top: float = 1.0,
        haze: Optional[float] = None,
        unlit: bool = False,
        color: tuple[int, int, int, int] = (255, 255, 255, 255),
    ) -> None:
        n = len(xy_bot)
        if n < 3 or z1 - z0 <= 0.08:
            return
        bot = list(xy_bot)
        top = list(xy_top) if xy_top is not None else list(xy_bot)
        assert len(top) == n

        area2 = sum(bot[i][0] * bot[(i + 1) % n][1] - bot[(i + 1) % n][0] * bot[i][1] for i in range(n))
        if abs(area2) < 1e-4:
            area2 = sum(top[i][0] * top[(i + 1) % n][1] - top[(i + 1) % n][0] * top[i][1] for i in range(n))
        if area2 < 0.0:
            bot.reverse()
            top.reverse()

        top_spread = max(math.hypot(top[i][0] - top[0][0], top[i][1] - top[0][1]) for i in range(n))
        is_apex = top_spread < 0.08

        for i in range(n):
            j = (i + 1) % n
            b0 = (bot[i][0], bot[i][1], z0)
            b1 = (bot[j][0], bot[j][1], z0)
            if is_apex:
                ap = (top[0][0], top[0][1], z1)
                self.add_poly(material, [b0, b1, ap], uv_scale, [ao_bot, ao_bot, ao_top], haze, unlit, color)
            else:
                t1 = (top[j][0], top[j][1], z1)
                t0 = (top[i][0], top[i][1], z1)
                self.add_poly(material, [b0, b1, t1, t0], uv_scale, [ao_bot, ao_bot, ao_top, ao_top], haze, unlit, color)

        if cap_top and not is_apex:
            mt = mat_top or material
            if n == 4:
                self.add_poly(mt, [(top[0][0], top[0][1], z1), (top[1][0], top[1][1], z1), (top[2][0], top[2][1], z1), (top[3][0], top[3][1], z1)], uv_scale, ao_top, haze, unlit, color)
            else:
                p0_t = (top[0][0], top[0][1], z1)
                for i in range(1, n - 1):
                    self.add_poly(mt, [p0_t, (top[i][0], top[i][1], z1), (top[i + 1][0], top[i + 1][1], z1)], uv_scale, ao_top, haze, unlit, color)

        if cap_bot:
            mb = mat_bot or material
            if n == 4:
                self.add_poly(mb, [(bot[3][0], bot[3][1], z0), (bot[2][0], bot[2][1], z0), (bot[1][0], bot[1][1], z0), (bot[0][0], bot[0][1], z0)], uv_scale, ao_bot * 0.88, haze, unlit, color)
            else:
                p0_b = (bot[0][0], bot[0][1], z0)
                for i in range(1, n - 1):
                    self.add_poly(mb, [p0_b, (bot[i + 1][0], bot[i + 1][1], z0), (bot[i][0], bot[i][1], z0)], uv_scale, ao_bot * 0.88, haze, unlit, color)

    def add_tube_extrusion(
        self,
        material: str,
        centerline_xyz: list[tuple[float, float, float]],
        width: float,
        height: float,
        sides: int = 4,
        uv_scale: float = 64.0,
        caps: tuple[bool, bool] = (True, True),
        ao: float = 0.94,
        haze: Optional[float] = None,
        unlit: bool = False,
        color: tuple[int, int, int, int] = (255, 255, 255, 255),
    ) -> None:
        if len(centerline_xyz) < 2 or width <= 0.1 or height <= 0.1:
            return
        pts_l = [np.array(centerline_xyz[0], dtype=np.float64)]
        for pt in centerline_xyz[1:]:
            pa = np.array(pt, dtype=np.float64)
            if float(np.linalg.norm(pa - pts_l[-1])) > 0.15:
                pts_l.append(pa)
        if len(pts_l) < 2:
            return

        pts = np.stack(pts_l, axis=0)
        n_pts = pts.shape[0]
        tangents = np.zeros_like(pts)
        for i in range(n_pts):
            if i == 0:
                d = pts[1] - pts[0]
            elif i == n_pts - 1:
                d = pts[-1] - pts[-2]
            else:
                d0 = pts[i] - pts[i - 1]
                d1 = pts[i + 1] - pts[i]
                d = d0 / max(float(np.linalg.norm(d0)), 1e-9) + d1 / max(float(np.linalg.norm(d1)), 1e-9)
            tangents[i] = d / max(float(np.linalg.norm(d)), 1e-9)

        world_up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
        rights = np.zeros_like(pts)
        ups = np.zeros_like(pts)
        for i in range(n_pts):
            rc = np.cross(tangents[i], world_up)
            rc_len = float(np.linalg.norm(rc))
            if rc_len > 1e-3:
                r_vec = rc / rc_len
            else:
                prev_r = rights[i - 1] if i > 0 else np.array([1.0, 0.0, 0.0], dtype=np.float64)
                rc = prev_r - np.dot(prev_r, tangents[i]) * tangents[i]
                r_vec = rc / max(float(np.linalg.norm(rc)), 1e-9)
            if i > 0 and float(np.dot(r_vec, rights[i - 1])) < 0.0:
                r_vec = -r_vec
            u_vec = np.cross(r_vec, tangents[i])
            u_vec /= max(float(np.linalg.norm(u_vec)), 1e-9)
            rights[i] = r_vec
            ups[i] = u_vec

        hw = 0.5 * float(width)
        hh = 0.5 * float(height)
        if sides == 4:
            prof = [(hw, -hh), (hw, hh), (-hw, hh), (-hw, -hh)]
        else:
            prof = [
                (hw * math.cos(2.0 * math.pi * k / sides), hh * math.sin(2.0 * math.pi * k / sides))
                for k in range(sides)
            ]
        m_s = len(prof)

        rings = [
            [tuple(pts[i] + r_c * rights[i] + u_c * ups[i]) for r_c, u_c in prof]
            for i in range(n_pts)
        ]

        for i in range(n_pts - 1):
            r0 = rings[i]
            r1 = rings[i + 1]
            for k in range(m_s):
                kn = (k + 1) % m_s
                ao_f = ao * (0.86 if prof[k][1] + prof[kn][1] < 0.0 else 1.0)
                self.add_poly(material, [r0[k], r1[k], r1[kn], r0[kn]], uv_scale, ao_f, haze, unlit, color)

        if caps[0]:
            r0 = rings[0]
            if m_s == 4:
                self.add_poly(material, [r0[0], r0[1], r0[2], r0[3]], uv_scale, ao * 0.92, haze, unlit, color)
            else:
                for k in range(1, m_s - 1):
                    self.add_poly(material, [r0[0], r0[k], r0[k + 1]], uv_scale, ao * 0.92, haze, unlit, color)
        if caps[1]:
            re = rings[-1]
            if m_s == 4:
                self.add_poly(material, [re[3], re[2], re[1], re[0]], uv_scale, ao * 0.92, haze, unlit, color)
            else:
                for k in range(1, m_s - 1):
                    self.add_poly(material, [re[0], re[k + 1], re[k]], uv_scale, ao * 0.92, haze, unlit, color)

    def add_strut(
        self,
        material: str,
        p_a: tuple[float, float, float],
        p_b: tuple[float, float, float],
        width: float,
        height: Optional[float] = None,
        sides: int = 4,
        uv_scale: float = 48.0,
        caps: tuple[bool, bool] = (False, False),
        ao: float = 0.92,
        haze: Optional[float] = None,
    ) -> None:
        self.add_tube_extrusion(
            material,
            [p_a, p_b],
            width=width,
            height=(width if height is None else height),
            sides=sides,
            uv_scale=uv_scale,
            caps=caps,
            ao=ao,
            haze=haze,
        )

    def flush(self, m: CoD2MapBuilder) -> int:
        """Deduplicates shared co-normal vertices and emits SmoothMesh chunks (V <= 9500, T <= 8500)."""
        MAX_TRIS_CHUNK = 4800
        total_tris = 0

        for (mat_r, hz_q, unlit, cid), recs in self._buckets.items():
            if not recs:
                continue
            hz_f = hz_q / 100.0
            a = cid // 2
            u_ax, v_ax = [k for k in range(3) if k != a]

            for c0 in range(0, len(recs), MAX_TRIS_CHUNK):
                sub = recs[c0:c0 + MAX_TRIS_CHUNK]
                v_map: dict[tuple, int] = {}
                pos_l: list[np.ndarray] = []
                nrm_l: list[np.ndarray] = []
                uv_l: list[tuple[float, float]] = []
                ao_l: list[float] = []
                col_l: list[tuple[int, int, int, int]] = []
                tri_l: list[tuple[int, int, int]] = []

                for p0, p1, p2, fn, uv0, uv1, uv2, a0, a1, a2, rgba in sub:
                    fn_k = (int(round(fn[0] * 1000)), int(round(fn[1] * 1000)), int(round(fn[2] * 1000)))
                    idxs = []
                    for pv_i, uv_i, ao_i in ((p0, uv0, a0), (p1, uv1, a1), (p2, uv2, a2)):
                        vk = (
                            int(round(pv_i[0] * 20)),
                            int(round(pv_i[1] * 20)),
                            int(round(pv_i[2] * 20)),
                            fn_k,
                            int(round(uv_i[0] * 256)),
                            int(round(uv_i[1] * 256)),
                            rgba,
                        )
                        vi = v_map.get(vk)
                        if vi is None:
                            vi = len(pos_l)
                            v_map[vk] = vi
                            pos_l.append(pv_i)
                            nrm_l.append(fn)
                            uv_l.append(uv_i)
                            ao_l.append(ao_i)
                            col_l.append(rgba)
                        idxs.append(vi)
                    if idxs[0] != idxs[1] and idxs[1] != idxs[2] and idxs[0] != idxs[2]:
                        tri_l.append((idxs[0], idxs[1], idxs[2]))

                if not tri_l:
                    continue

                pos = np.asarray(pos_l, dtype=np.float32)
                nrm = np.asarray(nrm_l, dtype=np.float32)
                uvs = np.asarray(uv_l, dtype=np.float32)
                cols = np.asarray(col_l, dtype=np.uint8)
                ao_arr = np.clip(np.asarray(ao_l, dtype=np.float32), 0.36, 1.0)
                tris = np.asarray(tri_l, dtype=np.int32)

                # Post-dedup safety filter: guarantee 0 degenerate & 100% outward normals on all 3 vertices!
                cr = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
                ok = np.sum(cr * cr, axis=1) >= 4e-3
                for k_v in range(3):
                    ok &= np.sum(cr * nrm[tris[:, k_v]], axis=1) > 1e-5
                tris = tris[ok]
                if tris.shape[0] == 0:
                    continue

                pu = pos[:, u_ax]
                pv = pos[:, v_ax]
                pu_min, pu_max = float(pu.min()), float(pu.max())
                pv_min, pv_max = float(pv.min()), float(pv.max())
                eu = max(1.0, pu_max - pu_min)
                ev = max(1.0, pv_max - pv_min)
                lu = 0.04 + 0.92 * ((pu - pu_min) / eu)
                lv = 0.04 + 0.92 * ((pv - pv_min) / ev)
                lm_uvs = np.clip(np.stack([lu, lv], axis=1), 0.02, 0.98).astype(np.float32)

                span_max = max(eu, ev)
                K = 3 if unlit else int(np.clip(math.ceil(span_max / 200.0) + 2, 3, 7))

                m.smooth_meshes.append(
                    SmoothMesh(
                        positions=pos,
                        normals=nrm,
                        uvs=uvs,
                        lm_uvs_norm=lm_uvs,
                        colors=cols,
                        tris=tris,
                        material=mat_r,
                        lm_patch_tiles=K,
                        unlit=unlit,
                        alpha_blend=False,
                        haze_rgb=HAZE_RGB,
                        vertex_ao=ao_arr,
                        vertex_haze=np.full(pos.shape[0], hz_f, dtype=np.float32),
                        sector_id=m.current_sector,
                    )
                )
                total_tris += int(tris.shape[0])

        self._buckets.clear()
        return total_tris


# =============================================================================
# 3. ORNATE VICTORIAN / 1943 BUDAPEST BRIDGE LAMPPOST HELPER
# =============================================================================

def _regular_ngon(cx: float, cy: float, rx: float, ry: float, sides: int = 8, phase_deg: float = 22.5) -> list[tuple[float, float]]:
    ph = math.radians(phase_deg)
    return [
        (cx + rx * math.cos(ph + 2.0 * math.pi * k / sides), cy + ry * math.sin(ph + 2.0 * math.pi * k / sides))
        for k in range(sides)
    ]


def _add_ornate_bridge_lamp(
    b: BridgeMeshBatcher,
    lx: float,
    ly: float,
    z_base: float,
    z_globe: float,
    bracket_dy: float = 0.0,
    post_mat: str = MAT_IRON,
    post_sides: int = 8,
    haze: float = 0.05,
) -> None:
    """
    Tapered octagonal/hexagonal cast-iron bridge lamppost + decorative scroll bracket +
    glowing pale-cream/warm glass globe lantern centered at (lx, ly + bracket_dy, z_globe).
    """
    z_top_post = z_globe - 1.8 if abs(bracket_dy) < 0.5 else z_globe + 2.2
    b.add_vertical_prism(
        post_mat,
        _regular_ngon(lx, ly, 1.80, 1.80, post_sides),
        z_base,
        z_top_post,
        _regular_ngon(lx, ly, 0.85, 0.85, post_sides),
        uv_scale=24.0,
        cap_top=False,
        haze=haze,
    )

    gx = lx
    gy = ly + bracket_dy
    if abs(bracket_dy) >= 0.5:
        b.add_strut(post_mat, (lx, ly, z_globe + 1.6), (gx, gy, z_globe + 2.2), width=1.0, height=1.1, haze=haze)
        b.add_strut(post_mat, (lx, ly, z_globe - 3.0), (gx, 0.5 * (ly + gy), z_globe + 1.6), width=0.8, height=0.8, haze=haze)

    # Glowing warm pale-cream glass globe lantern + copper pyramidal finial hood
    warm_glass = (255, 244, 208, 255)
    b.add_vertical_prism(
        MAT_CREAM,
        _regular_ngon(gx, gy, 1.65, 1.65, 6),
        z_globe - 2.0,
        z_globe + 2.1,
        _regular_ngon(gx, gy, 2.25, 2.25, 6),
        uv_scale=16.0,
        cap_bot=True,
        cap_top=False,
        haze=0.0,
        unlit=True,
        color=warm_glass,
    )
    b.add_vertical_prism(
        MAT_COPPER,
        _regular_ngon(gx, gy, 2.30, 2.30, 6),
        z_globe + 2.1,
        z_globe + 4.1,
        [(gx, gy)] * 6,
        uv_scale=16.0,
        cap_bot=False,
        cap_top=False,
        haze=haze,
    )


# =============================================================================
# 4. HERO CENTERPIECE: SZÉCHENYI CHAIN BRIDGE (Széchenyi Lánchíd, Y ≈ -220.0)
# =============================================================================

def _build_szechenyi_chain_bridge(m: CoD2MapBuilder, danube_banks_fn: Callable[[float], tuple[float, float]]) -> dict:
    cy_cb = -220.0
    xb_cb, xp_cb = danube_banks_fn(cy_cb)  # ~1480.0, ~2500.0
    span_banks = max(1.0, xp_cb - xb_cb)

    def z_deck_fn(xv: float) -> float:
        """Gently arched roadway camber Z_deck(x) = -212 + 9 * sin(pi * (x - xb_cb) / (xp_cb - xb_cb))."""
        u = (xv - xb_cb) / span_banks
        if 0.0 <= u <= 1.0:
            return -212.0 + 9.0 * math.sin(math.pi * u)
        over = (-u) if u < 0.0 else (u - 1.0)
        return -212.0 - 2.2 * min(1.0, over * 12.0)

    b = BridgeMeshBatcher(default_haze=0.04)

    # -------------------------------------------------------------------------
    # A. BUDA & PEST STONE ABUTMENTS, CHAIN ANCHOR CHAMBERS, WING WALLS & 4 LIONS
    # -------------------------------------------------------------------------
    lion_tris_total = 0
    abutment_defs = [
        ("buda", xb_cb - 62.0, xb_cb + 14.0, +1.0, xb_cb - 26.0),
        ("pest", xp_cb - 14.0, xp_cb + 62.0, -1.0, xp_cb + 26.0),
    ]
    for side_name, ax0, ax1, face_dir, ped_cx in abutment_defs:
        # 1. Lower granite water-table plinth [Z = -412..-384]
        b.add_box(MAT_GOTHIC, ax0 - 3.0, -298.0, -412.0, ax1 + 3.0, -142.0, -384.0,
                  faces=("nx", "px", "ny", "py", "pz"), uv_scale=96.0, ao_bot=0.58, ao_top=0.82)
        # 2. Rusticated stone abutment bastion body [Z = -384..-236]
        b.add_box(MAT_PYLON, ax0, -295.0, -384.0, ax1, -145.0, -236.0,
                  faces=("nx", "px", "ny", "py"), uv_scale=96.0, ao_bot=0.72, ao_top=0.96)
        # 3. Overhanging limestone cornice cap [Z = -236..-226]
        b.add_box(MAT_TRIM, ax0 - 4.0, -299.0, -236.0, ax1 + 4.0, -141.0, -226.0,
                  faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=64.0, ao_bot=0.84, ao_top=1.0)

        # 4. Flared curved stone wing walls sweeping landward & outward [4 curved segments per flank]
        x_land = (ax0 - 2.0) if side_name == "buda" else (ax1 + 2.0)
        dx_flare = -36.0 if side_name == "buda" else 36.0
        for sy_wing, y_start in ((-1.0, -295.0), (+1.0, -145.0)):
            n_wseg = 4
            for ws in range(n_wseg):
                t0, t1 = ws / n_wseg, (ws + 1) / n_wseg
                wx0, wx1 = x_land + dx_flare * t0, x_land + dx_flare * t1
                wy0 = y_start + sy_wing * (34.0 * (t0 ** 1.35))
                wy1 = y_start + sy_wing * (34.0 * (t1 ** 1.35))
                wz_top = -232.0 - 26.0 * t0
                th_y = 12.0 * sy_wing
                quad_xy = [(wx0, wy0), (wx1, wy1), (wx1, wy1 + th_y), (wx0, wy0 + th_y)]
                b.add_vertical_prism(MAT_PYLON, quad_xy, -412.0, wz_top - 5.0, uv_scale=96.0, cap_top=False, ao_bot=0.65, ao_top=0.94)
                cope_xy = [(wx0, wy0 - 1.5 * sy_wing), (wx1, wy1 - 1.5 * sy_wing), (wx1, wy1 + (th_y + 1.5 * sy_wing)), (wx0, wy0 + (th_y + 1.5 * sy_wing))]
                b.add_vertical_prism(MAT_TRIM, cope_xy, wz_top - 5.0, wz_top, uv_scale=48.0, cap_bot=False, cap_top=True, ao_bot=0.88, ao_top=1.0)

        # 5. Chain-tunnel anchor housings flanking carriageway [Y ≈ -250 & -190, Z = -226..-197]
        ch_x0 = (ax0 + 8.0) if side_name == "buda" else (ax0 + 18.0)
        ch_x1 = (ax1 - 18.0) if side_name == "buda" else (ax1 - 8.0)
        for yc_t in (-250.0, -190.0):
            b.add_box(MAT_PYLON, ch_x0, yc_t - 7.5, -226.0, ch_x1, yc_t + 7.5, -201.0,
                      faces=("nx", "px", "ny", "py"), uv_scale=64.0, ao_bot=0.82, ao_top=0.96)
            b.add_box(MAT_TRIM, ch_x0 - 1.5, yc_t - 9.0, -201.0, ch_x1 + 1.5, yc_t + 9.0, -196.5,
                      faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0)
            th_x = (ch_x1 + 0.3) if side_name == "buda" else (ch_x0 - 0.3)
            if side_name == "buda":
                b.add_poly(MAT_IRON, [(th_x, yc_t - 4.8, -223.0), (th_x, yc_t + 4.8, -223.0), (th_x, yc_t + 4.8, -202.0), (th_x, yc_t - 4.8, -202.0)], uv_scale=32.0, ao=0.38)
            else:
                b.add_poly(MAT_IRON, [(th_x, yc_t + 4.8, -223.0), (th_x, yc_t - 4.8, -223.0), (th_x, yc_t - 4.8, -202.0), (th_x, yc_t + 4.8, -202.0)], uv_scale=32.0, ao=0.38)

        # 6. Four Classical Multi-Tier Moulded Limestone Lion Pedestals [Z = -226..-192] + 4 SDF Stone Lions!
        for lym, gaze_sy in ((-288.0, +1.0), (-152.0, -1.0)):
            b.add_box(MAT_ASHLAR, ped_cx - 23.5, lym - 12.0, -226.0, ped_cx + 23.5, lym + 12.0, -219.0,
                      faces=("nx", "px", "ny", "py", "pz"), uv_scale=64.0, ao_bot=0.78, ao_top=0.94)
            b.add_box(MAT_TRIM, ped_cx - 21.5, lym - 10.4, -219.0, ped_cx + 21.5, lym + 10.4, -215.0,
                      faces=("nx", "px", "ny", "py", "pz"), uv_scale=48.0, ao_bot=0.86, ao_top=0.96)
            b.add_box(MAT_STONE, ped_cx - 19.5, lym - 8.6, -215.0, ped_cx + 19.5, lym + 8.6, -197.5,
                      faces=("nx", "px", "ny", "py"), uv_scale=48.0, ao_bot=0.86, ao_top=0.96)
            b.add_box(MAT_TRIM, ped_cx - 14.5, lym - 9.2, -212.5, ped_cx + 14.5, lym + 9.2, -200.0,
                      faces=("ny", "py", "nx", "px"), uv_scale=32.0, ao_bot=0.92, ao_top=0.98)
            b.add_box(MAT_TRIM, ped_cx - 22.5, lym - 10.8, -197.5, ped_cx + 22.5, lym + 10.8, -192.0,
                      faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, ao_bot=0.88, ao_top=1.0)

            lion_tris_total += _emit_lion_instance(
                m, cx=ped_cx, cy=lym, z0=-192.0, scale_x=face_dir, scale_y=gaze_sy, step=2.45, material=MAT_STONE, haze_mix=0.04
            )

    # -------------------------------------------------------------------------
    # B. MULTI-LAYER CAMBERED ROADWAY DECK, CANTILEVERED SIDEWALKS, 34 UNDER-DECK
    #    CROSS-GIRDERS & BRACKETS, X-LATTICE TRUSSES, BALUSTRADES & 16 LAMPPOSTS
    # -------------------------------------------------------------------------
    p1_cx, p2_cx = 1770.0, 2210.0
    pylon_hw = 42.0
    p1_x0, p1_x1 = p1_cx - pylon_hw, p1_cx + pylon_hw  # 1728..1812
    p2_x0, p2_x1 = p2_cx - pylon_hw, p2_cx + pylon_hw  # 2168..2252

    deck_x0 = xb_cb - 44.0
    deck_x1 = xp_cb + 44.0

    x_nodes = sorted(
        set(
            [round(float(v), 2) for v in np.linspace(deck_x0, p1_x0, 7)]
            + [round(float(v), 2) for v in np.linspace(p1_x0, p1_x1, 3)]
            + [round(float(v), 2) for v in np.linspace(p1_x1, p2_x0, 9)]
            + [round(float(v), 2) for v in np.linspace(p2_x0, p2_x1, 3)]
            + [round(float(v), 2) for v in np.linspace(p2_x1, deck_x1, 7)]
        )
    )

    for idx_s in range(len(x_nodes) - 1):
        xa = x_nodes[idx_s]
        xb_s = x_nodes[idx_s + 1]
        xm = 0.5 * (xa + xb_s)
        in_pylon = (p1_x0 - 0.1 <= xm <= p1_x1 + 0.1) or (p2_x0 - 0.1 <= xm <= p2_x1 + 0.1)

        za = z_deck_fn(xa)
        zb = z_deck_fn(xb_s)
        # Crowned 2-lane cobblestone carriageway [Y = -248..-192], +0.85u crown along Y = -220
        y_lanes = (-248.0, -220.0, -192.0)
        z_cr = (0.0, 0.85, 0.0)
        for li in range(2):
            ya0, ya1 = y_lanes[li], y_lanes[li + 1]
            zca0, zca1 = za + z_cr[li], za + z_cr[li + 1]
            zcb0, zcb1 = zb + z_cr[li], zb + z_cr[li + 1]
            ao_top_c = 0.78 if in_pylon else 1.0
            b.add_poly(MAT_COBBLE, [(xa, ya0, zca0), (xb_s, ya0, zcb0), (xb_s, ya1, zcb1), (xa, ya1, zca1)], uv_scale=64.0, ao=ao_top_c)

        if not in_pylon:
            b.add_poly(MAT_OAK, [(xa, -192.0, za - 5.5), (xb_s, -192.0, zb - 5.5), (xb_s, -248.0, zb - 5.5), (xa, -248.0, za - 5.5)], uv_scale=64.0, ao=0.58)

        # Limestone wheel-guard curbs [Y = -251.5..-248 & -192..-188.5]
        for cy0, cy1 in ((-251.5, -248.0), (-192.0, -188.5)):
            if in_pylon:
                cy0_p, cy1_p = (-248.0, -246.0) if cy0 < -220.0 else (-194.0, -192.0)
                b.add_poly(MAT_TRIM, [(xa, cy0_p, za + 2.2), (xb_s, cy0_p, zb + 2.2), (xb_s, cy1_p, zb + 2.2), (xa, cy1_p, za + 2.2)], uv_scale=48.0, ao=0.80)
                if cy0 < -220.0:
                    b.add_poly(MAT_TRIM, [(xa, cy1_p, za), (xb_s, cy1_p, zb), (xb_s, cy1_p, zb + 2.2), (xa, cy1_p, za + 2.2)], uv_scale=48.0, ao=0.76)
                else:
                    b.add_poly(MAT_TRIM, [(xb_s, cy0_p, zb), (xa, cy0_p, za), (xa, cy0_p, za + 2.2), (xb_s, cy0_p, zb + 2.2)], uv_scale=48.0, ao=0.76)
            else:
                b.add_poly(MAT_TRIM, [(xa, cy0, za + 2.2), (xb_s, cy0, zb + 2.2), (xb_s, cy1, zb + 2.2), (xa, cy1, za + 2.2)], uv_scale=48.0)
                b.add_poly(MAT_TRIM, [(xa, -248.0, za), (xb_s, -248.0, zb), (xb_s, -248.0, zb + 2.2), (xa, -248.0, za + 2.2)] if cy0 < -220.0 else [(xb_s, -192.0, zb), (xa, -192.0, za), (xa, -192.0, za + 2.2), (xb_s, -192.0, zb + 2.2)], uv_scale=48.0, ao=0.88)

        # Raised outer cantilevered pedestrian sidewalks [Y = -276..-251.5 & -188.5..-164] (between pylons)
        if not in_pylon:
            for sw_y0, sw_y1, is_south in ((-276.0, -251.5, True), (-188.5, -164.0, False)):
                zsa, zsb = za + 2.0, zb + 2.0
                zsa_b, zsb_b = za - 2.2, zb - 2.2
                b.add_poly(MAT_FLAG, [(xa, sw_y0, zsa), (xb_s, sw_y0, zsb), (xb_s, sw_y1, zsb), (xa, sw_y1, zsa)], uv_scale=64.0)
                b.add_poly(MAT_IRON, [(xa, sw_y1, zsa_b), (xb_s, sw_y1, zsb_b), (xb_s, sw_y0, zsb_b), (xa, sw_y0, zsa_b)], uv_scale=64.0, ao=0.64)
                if is_south:
                    b.add_poly(MAT_IRON, [(xa, sw_y0, zsa_b), (xb_s, sw_y0, zsb_b), (xb_s, sw_y0, zsb), (xa, sw_y0, zsa)], uv_scale=48.0, ao=0.90)
                else:
                    b.add_poly(MAT_IRON, [(xb_s, sw_y1, zsb_b), (xa, sw_y1, zsa_b), (xa, sw_y1, zsa), (xb_s, sw_y1, zsb)], uv_scale=48.0, ao=0.90)

    # 34 Transverse Iron Floor-Beam Cross-Girders & Cantilever Sidewalk Brackets underneath the bridge!
    cross_beam_xs = (
        list(np.linspace(xb_cb + 22.0, p1_x0 - 20.0, 9))
        + list(np.linspace(p1_x1 + 20.0, p2_x0 - 20.0, 16))
        + list(np.linspace(p2_x1 + 20.0, xp_cb - 22.0, 9))
    )  # 9 + 16 + 9 = 34 transverse floor-beam stations!
    for x_cb in cross_beam_xs:
        zd = z_deck_fn(float(x_cb))
        b.add_box(MAT_IRON, x_cb - 1.8, -252.0, zd - 18.0, x_cb + 1.8, -188.0, zd - 5.5,
                  faces=("nx", "px", "nz"), uv_scale=48.0, ao_bot=0.56, ao_top=0.72)
        # Tapered triangular cantilever sidewalk brackets on South [-275.5..-252] & North [-188..-164.5]
        for y_in, y_out in ((-252.0, -275.5), (-188.0, -164.5)):
            yb0, yb1 = min(y_in, y_out), max(y_in, y_out)
            z_in_bot, z_out_bot, z_top_br = zd - 16.5, zd - 4.5, zd - 2.2
            if y_out < y_in:
                b.add_poly(MAT_IRON, [(x_cb - 1.2, yb0, z_out_bot), (x_cb - 1.2, yb1, z_in_bot), (x_cb - 1.2, yb1, z_top_br), (x_cb - 1.2, yb0, z_top_br)], uv_scale=36.0, ao=0.64)
                b.add_poly(MAT_IRON, [(x_cb + 1.2, yb1, z_in_bot), (x_cb + 1.2, yb0, z_out_bot), (x_cb + 1.2, yb0, z_top_br), (x_cb + 1.2, yb1, z_top_br)], uv_scale=36.0, ao=0.64)
                b.add_poly(MAT_IRON, [(x_cb - 1.2, yb0, z_out_bot), (x_cb + 1.2, yb0, z_out_bot), (x_cb + 1.2, yb1, z_in_bot), (x_cb - 1.2, yb1, z_in_bot)], uv_scale=36.0, ao=0.55)
            else:
                b.add_poly(MAT_IRON, [(x_cb - 1.2, yb0, z_in_bot), (x_cb - 1.2, yb1, z_out_bot), (x_cb - 1.2, yb1, z_top_br), (x_cb - 1.2, yb0, z_top_br)], uv_scale=36.0, ao=0.64)
                b.add_poly(MAT_IRON, [(x_cb + 1.2, yb1, z_out_bot), (x_cb + 1.2, yb0, z_in_bot), (x_cb + 1.2, yb0, z_top_br), (x_cb + 1.2, yb1, z_top_br)], uv_scale=36.0, ao=0.64)
                b.add_poly(MAT_IRON, [(x_cb - 1.2, yb0, z_in_bot), (x_cb + 1.2, yb0, z_in_bot), (x_cb + 1.2, yb1, z_out_bot), (x_cb - 1.2, yb1, z_out_bot)], uv_scale=36.0, ao=0.55)

    # Stiffening Iron X-Lattice Truss Girders (Y ≈ -250 & -190, h=17u) + Outer Pedestrian Balustrades (Y ≈ -275 & -165, h=11u)
    span_ranges = [
        (deck_x0 + 2.0, p1_x0, 8),
        (p1_x1, p2_x0, 10),
        (p2_x1, deck_x1 - 2.0, 8),
    ]
    for sx0, sx1, n_seg_tr in span_ranges:
        xs_tr = np.linspace(sx0, sx1, n_seg_tr + 1)
        for y_tr in (-250.0, -190.0):
            top_chord_pts = []
            for k in range(n_seg_tr + 1):
                xk = float(xs_tr[k])
                zdk = z_deck_fn(xk)
                top_chord_pts.append((xk, y_tr, zdk + 16.5))
                if 0 < k < n_seg_tr:
                    b.add_box(MAT_IRON, xk - 1.2, y_tr - 2.2, zdk + 2.2, xk + 1.2, y_tr + 2.2, zdk + 15.6,
                              faces=("nx", "px", "ny", "py"), uv_scale=32.0, ao_bot=0.84, ao_top=0.96)

            for k in range(n_seg_tr):
                xa_t, xb_t = float(xs_tr[k]), float(xs_tr[k + 1])
                za_b, zb_b = z_deck_fn(xa_t) + 2.2, z_deck_fn(xb_t) + 2.2
                za_t, zb_t = z_deck_fn(xa_t) + 15.6, z_deck_fn(xb_t) + 15.6
                b.add_poly(MAT_TRUSS, [(xa_t, y_tr - 1.3, za_b), (xb_t, y_tr - 1.3, zb_b), (xb_t, y_tr - 1.3, zb_t), (xa_t, y_tr - 1.3, za_t)], uv_scale=64.0, ao=0.94)
                b.add_poly(MAT_TRUSS, [(xb_t, y_tr + 1.3, zb_b), (xa_t, y_tr + 1.3, za_b), (xa_t, y_tr + 1.3, za_t), (xb_t, y_tr + 1.3, zb_t)], uv_scale=64.0, ao=0.94)

            b.add_tube_extrusion(MAT_IRON, top_chord_pts, width=5.2, height=2.2, sides=4, uv_scale=48.0, caps=(True, True), ao=0.98)

        for y_bal in (-275.0, -165.0):
            bal_top_pts = [(float(x), y_bal, z_deck_fn(float(x)) + 12.6) for x in xs_tr]
            for k in range(n_seg_tr):
                xa_t, xb_t = float(xs_tr[k]), float(xs_tr[k + 1])
                za_b, zb_b = z_deck_fn(xa_t) + 2.2, z_deck_fn(xb_t) + 2.2
                za_t, zb_t = z_deck_fn(xa_t) + 12.0, z_deck_fn(xb_t) + 12.0
                b.add_poly(MAT_TRUSS, [(xa_t, y_bal, za_b), (xb_t, y_bal, zb_b), (xb_t, y_bal, zb_t), (xa_t, y_bal, za_t)], uv_scale=48.0, ao=0.94)
                b.add_poly(MAT_TRUSS, [(xb_t, y_bal, zb_b), (xa_t, y_bal, za_b), (xa_t, y_bal, za_t), (xb_t, y_bal, zb_t)], uv_scale=48.0, ao=0.94)
            b.add_tube_extrusion(MAT_IRON, bal_top_pts, width=2.6, height=1.5, sides=4, uv_scale=48.0, caps=(True, True), ao=0.98)

    # 16 Ornate 1943 Cast-Iron Bridge Lampposts (8 per side, tapered octagonal iron post + bracket + warm globe at Z_deck + 26u!)
    lamp_xs = [
        xb_cb + 58.0, xb_cb + 178.0,
        1866.0, 1948.0, 2032.0, 2114.0,
        2314.0, 2434.0,
    ]
    for lx in lamp_xs:
        zd_l = z_deck_fn(lx)
        for ly_post, br_dy in ((-250.0, +3.6), (-190.0, -3.6)):
            _add_ornate_bridge_lamp(b, lx, ly_post, z_base=zd_l + 17.5, z_globe=zd_l + 26.5, bracket_dy=br_dy, post_mat=MAT_IRON, post_sides=8, haze=0.04)

    # -------------------------------------------------------------------------
    # C. TWO MONUMENTAL NEO-CLASSICAL ARCHED STONE RIVER PYLONS (p1_cx=1770, p2_cx=2210)
    # -------------------------------------------------------------------------
    for px_c in (p1_cx, p2_cx):
        px0, px1 = px_c - pylon_hw, px_c + pylon_hw
        zd_p = z_deck_fn(px_c)

        # 1. Ogival Pointed Cutwater River Pier & Granite Plinth [Z = -436..-224, Y = -316..-124]
        def _cutwater_loop(hx_p: float, y_body_half: float, prow_len: float) -> list[tuple[float, float]]:
            pts_cw: list[tuple[float, float]] = []
            n_pr = 4
            for k in range(n_pr + 1):
                th = math.pi * k / n_pr
                pts_cw.append((px_c - hx_p * math.cos(th), cy_cb - y_body_half - prow_len * (math.sin(th) ** 0.78)))
            for k in range(n_pr + 1):
                th = math.pi * k / n_pr
                pts_cw.append((px_c + hx_p * math.cos(th), cy_cb + y_body_half + prow_len * (math.sin(th) ** 0.78)))
            return pts_cw

        loop_base = _cutwater_loop(46.5, 62.0, 34.0)
        loop_wtab = _cutwater_loop(45.5, 61.5, 33.0)
        b.add_vertical_prism(MAT_GOTHIC, loop_base, -436.0, -396.0, loop_wtab, uv_scale=96.0, cap_top=False, ao_bot=0.52, ao_top=0.76)

        # Torus water-table cordon moulding [-396 .. -388]
        loop_torus = _cutwater_loop(47.8, 63.0, 35.2)
        b.add_vertical_prism(MAT_TRIM, loop_wtab, -396.0, -392.0, loop_torus, uv_scale=64.0, cap_top=False, ao_bot=0.76, ao_top=0.86)
        b.add_vertical_prism(MAT_TRIM, loop_torus, -392.0, -388.0, loop_wtab, uv_scale=64.0, cap_top=False, ao_bot=0.82, ao_top=0.86)

        # Upper rusticated cutwater pier shaft [-388 .. -244] & conical ice-breaker hood caps [-244 .. -228]
        loop_pier_top = _cutwater_loop(44.0, 60.0, 31.5)
        loop_hood_top = _cutwater_loop(43.0, 59.0, 2.0)
        b.add_vertical_prism(MAT_PYLON, loop_wtab, -388.0, -244.0, loop_pier_top, uv_scale=96.0, cap_top=False, ao_bot=0.76, ao_top=0.92)
        b.add_vertical_prism(MAT_TRIM, loop_pier_top, -244.0, -228.0, loop_hood_top, uv_scale=64.0, cap_top=False, ao_bot=0.88, ao_top=0.98)
        b.add_box(MAT_TRIM, px0 - 2.5, -280.0, -228.0, px1 + 2.5, -160.0, -222.0,
                  faces=("nx", "px", "ny", "py", "pz"), uv_scale=64.0, ao_bot=0.90, ao_top=0.98)

        # 2. Tower Pier Legs & True 16-Segment Semicircular Coffered Barrel-Vaulted Portal Archway!
        y_out_s, y_in_s = -278.0, -246.0
        y_in_n, y_out_n = -194.0, -162.0
        z_leg0, z_spring, z_spandrel_top = -222.0, -112.0, -56.0
        r_arch = 26.0

        for leg_y0, leg_y1 in ((y_out_s, y_in_s), (y_in_n, y_out_n)):
            b.add_box(MAT_PYLON, px0, leg_y0, z_leg0, px1, leg_y1, z_spring,
                      faces=("nx", "px", "ny", "py"), uv_scale=96.0, ao_bot=0.82, ao_top=0.96)
            b.add_box(MAT_TRIM, px0 - 2.2, leg_y0 - 2.0, z_spring - 5.5, px1 + 2.2, leg_y1 + 2.0, z_spring + 0.5,
                      faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, ao_bot=0.88, ao_top=1.0)

        b.add_box(MAT_PYLON, px0, y_out_s, z_spring, px1, y_in_s, z_spandrel_top, faces=("nx", "px", "ny"), uv_scale=96.0, ao_bot=0.92, ao_top=0.98)
        b.add_box(MAT_PYLON, px0, y_in_n, z_spring, px1, y_out_n, z_spandrel_top, faces=("nx", "px", "py"), uv_scale=96.0, ao_bot=0.92, ao_top=0.98)

        # 16-Segment Semicircular Coffered Barrel Vault + West/East Spandrel Quads + Stepped 3D Radial Archivolts!
        n_arch = 16
        n_vault_bands = 3
        dx_band = (px1 - px0) / n_vault_bands

        for ka in range(n_arch):
            th0 = math.pi * ka / n_arch
            th1 = math.pi * (ka + 1) / n_arch
            ya0 = cy_cb - r_arch * math.cos(th0)
            za0 = z_spring + r_arch * math.sin(th0)
            ya1 = cy_cb - r_arch * math.cos(th1)
            za1 = z_spring + r_arch * math.sin(th1)

            for vb in range(n_vault_bands):
                vxa = px0 + vb * dx_band
                vxb = vxa + dx_band
                is_rib = (vb == 1)
                v_mat = MAT_TRIM if is_rib else MAT_ASHLAR
                r_in_v = (r_arch - 1.2) if is_rib else r_arch
                vya0, vza0 = cy_cb - r_in_v * math.cos(th0), z_spring + r_in_v * math.sin(th0)
                vya1, vza1 = cy_cb - r_in_v * math.cos(th1), z_spring + r_in_v * math.sin(th1)
                b.add_poly(v_mat, [(vxa, vya1, vza1), (vxb, vya1, vza1), (vxb, vya0, vza0), (vxa, vya0, vza0)], uv_scale=48.0, ao=0.72)

            b.add_poly(MAT_PYLON, [(px0, ya1, za1), (px0, ya0, za0), (px0, ya0, z_spandrel_top), (px0, ya1, z_spandrel_top)], uv_scale=96.0, ao=0.94)
            b.add_poly(MAT_PYLON, [(px1, ya0, za0), (px1, ya1, za1), (px1, ya1, z_spandrel_top), (px1, ya0, z_spandrel_top)], uv_scale=96.0, ao=0.94)

            # Proud 2-step 3D Radial Stone Archivolt Ring on West (-X) and East (+X) portal faces!
            for r_lo, r_hi, x_proud in ((r_arch, r_arch + 4.0, 2.0), (r_arch + 4.0, r_arch + 7.6, 3.6)):
                yi0, zi0 = cy_cb - r_lo * math.cos(th0), z_spring + r_lo * math.sin(th0)
                yi1, zi1 = cy_cb - r_lo * math.cos(th1), z_spring + r_lo * math.sin(th1)
                yo0, zo0 = cy_cb - r_hi * math.cos(th0), z_spring + r_hi * math.sin(th0)
                yo1, zo1 = cy_cb - r_hi * math.cos(th1), z_spring + r_hi * math.sin(th1)

                xw = px0 - x_proud
                b.add_poly(MAT_TRIM, [(xw, yi1, zi1), (xw, yi0, zi0), (xw, yo0, zo0), (xw, yo1, zo1)], uv_scale=48.0, ao=0.98)
                b.add_poly(MAT_TRIM, [(px0, yo0, zo0), (xw, yo0, zo0), (xw, yo1, zo1), (px0, yo1, zo1)], uv_scale=48.0, ao=0.92)

                xe = px1 + x_proud
                b.add_poly(MAT_TRIM, [(xe, yi0, zi0), (xe, yi1, zi1), (xe, yo1, zo1), (xe, yo0, zo0)], uv_scale=48.0, ao=0.98)
                b.add_poly(MAT_TRIM, [(xe, yo0, zo0), (px1, yo0, zo0), (px1, yo1, zo1), (xe, yo1, zo1)], uv_scale=48.0, ao=0.92)

        # Flanking Doric Pilasters + Sculpted Hungarian Coat-of-Arms Relief Shield & Keystone!
        for face_x, sgn_x in ((px0, -1.0), (px1, +1.0)):
            x_pil_a = face_x - 3.8 if sgn_x < 0 else face_x
            x_pil_b = face_x if sgn_x < 0 else face_x + 3.8
            f_vis = ("nx", "ny", "py") if sgn_x < 0 else ("px", "ny", "py")
            f_cap = ("nx", "ny", "py", "nz", "pz") if sgn_x < 0 else ("px", "ny", "py", "nz", "pz")

            for py_c in (-270.0, -254.0, -186.0, -170.0):
                b.add_box(MAT_TRIM, x_pil_a - (1.0 if sgn_x < 0 else 0.0), py_c - 5.2, -222.0,
                          x_pil_b + (1.0 if sgn_x > 0 else 0.0), py_c + 5.2, -214.0, faces=f_vis, uv_scale=36.0)
                b.add_box(MAT_ASHLAR, x_pil_a, py_c - 4.4, -214.0, x_pil_b, py_c + 4.4, -65.0, faces=f_vis, uv_scale=64.0)
                b.add_box(MAT_TRIM, x_pil_a - (1.4 if sgn_x < 0 else 0.0), py_c - 5.6, -65.0,
                          x_pil_b + (1.4 if sgn_x > 0 else 0.0), py_c + 5.6, -57.0, faces=f_cap, uv_scale=36.0)

            xk0, xk1 = ((face_x - 5.6), face_x) if sgn_x < 0 else (face_x, (face_x + 5.6))
            b.add_box(MAT_TRIM, xk0, cy_cb - 4.6, -87.0, xk1, cy_cb + 4.6, -74.0, faces=f_cap, uv_scale=32.0)

            xs0, xs1 = ((face_x - 4.2), face_x) if sgn_x < 0 else (face_x, (face_x + 4.2))
            b.add_box(MAT_STONE, xs0, cy_cb - 9.5, -73.5, xs1, cy_cb + 9.5, -60.5, faces=f_cap, uv_scale=32.0)
            xs_p0, xs_p1 = ((face_x - 5.8), (face_x - 4.2)) if sgn_x < 0 else ((face_x + 4.2), (face_x + 5.8))
            b.add_box(MAT_TRIM, xs_p0, cy_cb - 6.0, -72.0, xs_p1, cy_cb + 6.0, -57.2, faces=f_cap, uv_scale=24.0)

        # 3. Authentic Cantilevered Corbelled Pedestrian Walk-Around Balconies (South Y=-302..-276, North Y=-164..-138)!
        z_bal_top = zd_p + 2.0
        z_bal_bot = zd_p - 2.2
        for sy_b, y_tower_wall, y_sw_inner, y_sw_outer in (
            (-1.0, -278.0, -251.5, -276.0),
            (+1.0, -162.0, -188.5, -164.0),
        ):
            bal_stations = [
                (px0 - 6.0, y_sw_inner, y_sw_outer),
                (px0 + 4.0, y_tower_wall, y_tower_wall + sy_b * 21.0),
                (px_c,      y_tower_wall, y_tower_wall + sy_b * 24.0),
                (px1 - 4.0, y_tower_wall, y_tower_wall + sy_b * 21.0),
                (px1 + 6.0, y_sw_inner, y_sw_outer),
            ]
            rail_pts = []
            for kb in range(len(bal_stations) - 1):
                xa_b, yia, yoa = bal_stations[kb]
                xb_b, yib, yob = bal_stations[kb + 1]
                quad_xy = [(xa_b, yoa), (xb_b, yob), (xb_b, yib), (xa_b, yia)] if sy_b < 0 else [(xa_b, yia), (xb_b, yib), (xb_b, yob), (xa_b, yoa)]
                b.add_vertical_prism(MAT_FLAG, quad_xy, z_bal_bot, z_bal_top, uv_scale=48.0, cap_bot=True, cap_top=True, mat_bot=MAT_TRIM, ao_bot=0.72, ao_top=1.0)
                rail_pts.append((xa_b, yoa - sy_b * 1.0, z_bal_top + 10.6))
            rail_pts.append((bal_stations[-1][0], bal_stations[-1][2] - sy_b * 1.0, z_bal_top + 10.6))

            for kb in range(len(rail_pts) - 1):
                rx0, ry0, _ = rail_pts[kb]
                rx1, ry1, _ = rail_pts[kb + 1]
                zb0, zb1 = z_bal_top + 0.4, z_bal_top + 10.0
                b.add_poly(MAT_TRUSS, [(rx0, ry0, zb0), (rx1, ry1, zb0), (rx1, ry1, zb1), (rx0, ry0, zb1)], uv_scale=48.0, ao=0.95)
                b.add_poly(MAT_TRUSS, [(rx1, ry1, zb0), (rx0, ry0, zb0), (rx0, ry0, zb1), (rx1, ry1, zb1)], uv_scale=48.0, ao=0.95)
            b.add_tube_extrusion(MAT_IRON, rail_pts, width=2.6, height=1.6, sides=4, uv_scale=48.0, caps=(False, False), ao=0.98)

            # 4 Sculpted Stepped Limestone Corbel Brackets supporting each cantilevered balcony
            f_cor = ("nx", "px", "ny", "nz") if sy_b < 0 else ("nx", "px", "py", "nz")
            for xc_cor in np.linspace(px0 + 9.0, px1 - 9.0, 4):
                xc_f = float(xc_cor)
                y_w0 = y_tower_wall
                b.add_box(MAT_TRIM, xc_f - 2.6, min(y_w0, y_w0 + sy_b * 14.0), -220.0,
                          xc_f + 2.6, max(y_w0, y_w0 + sy_b * 14.0), -212.0,
                          faces=f_cor, uv_scale=32.0, ao_bot=0.68, ao_top=0.82)
                b.add_box(MAT_TRIM, xc_f - 3.0, min(y_w0, y_w0 + sy_b * 22.0), -212.0,
                          xc_f + 3.0, max(y_w0, y_w0 + sy_b * 22.0), z_bal_bot,
                          faces=f_cor, uv_scale=32.0, ao_bot=0.74, ao_top=0.88)

        # 4. Classical Entablature, Triglyph Frieze, Dentil Cornice, Coffered Attic & Cast-Iron Chain Saddles [Z = -56..+48]
        b.add_box(MAT_TRIM, px0 - 3.0, -281.0, -56.0, px1 + 3.0, -159.0, -44.0,
                  faces=("nx", "px", "ny", "py", "nz"), uv_scale=64.0, ao_bot=0.88, ao_top=0.98)

        b.add_box(MAT_ASHLAR, px0 - 1.5, -279.5, -44.0, px1 + 1.5, -160.5, -14.0,
                  faces=("nx", "px", "ny", "py"), uv_scale=64.0, ao_bot=0.92, ao_top=0.98)
        for ty_c in np.linspace(-270.0, -170.0, 5):
            ty_f = float(ty_c)
            b.add_box(MAT_TRIM, px0 - 3.6, ty_f - 2.8, -43.0, px0 - 1.5, ty_f + 2.8, -15.0, faces=("nx", "ny", "py"), uv_scale=32.0)
            b.add_box(MAT_TRIM, px1 + 1.5, ty_f - 2.8, -43.0, px1 + 3.6, ty_f + 2.8, -15.0, faces=("px", "ny", "py"), uv_scale=32.0)

        b.add_box(MAT_PYLON, px0 - 2.5, -280.5, -14.0, px1 + 2.5, -159.5, 8.0,
                  faces=("nx", "px", "ny", "py", "nz"), uv_scale=64.0, ao_bot=0.92, ao_top=0.96)
        for dy_c in np.linspace(-274.0, -166.0, 8):
            dy_f = float(dy_c)
            b.add_box(MAT_TRIM, px0 - 5.5, dy_f - 2.0, 3.0, px0 - 2.5, dy_f + 2.0, 8.0, faces=("nx", "ny", "py"), uv_scale=24.0, ao_bot=0.82)
            b.add_box(MAT_TRIM, px1 + 2.5, dy_f - 2.0, 3.0, px1 + 5.5, dy_f + 2.0, 8.0, faces=("px", "ny", "py"), uv_scale=24.0, ao_bot=0.82)

        # Deep Overhanging Limestone Dentil Cornice [Z = +8 .. +20]
        b.add_box(MAT_TRIM, px0 - 11.0, -289.0, 8.0, px1 + 11.0, -151.0, 14.5,
                  faces=("nx", "px", "ny", "py", "nz"), uv_scale=64.0, ao_bot=0.82, ao_top=1.0)
        b.add_box(MAT_TRIM, px0 - 13.0, -291.0, 14.5, px1 + 13.0, -149.0, 20.0,
                  faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=64.0, ao_bot=0.88, ao_top=1.0)

        # Stepped Neo-Classical Coffered Attic Pedestal [Z = +20 .. +36]
        b.add_box(MAT_PYLON, px0 - 3.0, -279.0, 20.0, px1 + 3.0, -161.0, 33.5,
                  faces=("nx", "px", "ny", "py"), uv_scale=64.0, ao_bot=0.92, ao_top=0.98)
        b.add_box(MAT_ASHLAR, px0 - 4.4, -242.0, 22.5, px1 + 4.4, -198.0, 31.5,
                  faces=("nx", "px", "ny", "py"), uv_scale=48.0)
        b.add_box(MAT_TRIM, px0 - 5.0, -281.0, 33.5, px1 + 5.0, -159.0, 36.0,
                  faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0)

        # Twin Dark Cast-Iron Chain-Roller Saddle Housings [Z = +36 .. +48]
        for yc_s in (-250.0, -190.0):
            b.add_box(MAT_IRON, px0 + 4.0, yc_s - 6.5, 36.0, px1 - 4.0, yc_s + 6.5, 40.0,
                      faces=("nx", "px", "ny", "py", "pz"), uv_scale=32.0)
            sad_bot = [(px0 + 10.0, yc_s - 5.2), (px1 - 10.0, yc_s - 5.2), (px1 - 10.0, yc_s + 5.2), (px0 + 10.0, yc_s + 5.2)]
            sad_top = [(px0 + 18.0, yc_s - 3.8), (px1 - 18.0, yc_s - 3.8), (px1 - 18.0, yc_s + 3.8), (px0 + 18.0, yc_s + 3.8)]
            b.add_vertical_prism(MAT_IRON, sad_bot, 40.0, 48.0, sad_top, uv_scale=32.0, cap_top=True)

    # -------------------------------------------------------------------------
    # D. AUTHENTIC TWIN STACKED PARABOLIC FORGED-IRON EYEBAR CHAINS (ΔZ = 9.0u),
    #    ROCKER KNUCKLE PLATES & DENSE VERTICAL HANGER RODS (~36 per side = 72 total)
    # -------------------------------------------------------------------------
    chain_dz = 9.0
    hanger_count = 0

    def _emit_twin_chain_span(
        xs_arr: np.ndarray,
        z_lower_fn: Callable[[float], float],
        y_ch: float,
    ) -> int:
        low_pts = []
        up_pts = []
        h_added = 0
        for idx_k, xv_raw in enumerate(xs_arr):
            xv = float(xv_raw)
            zl = z_lower_fn(xv)
            zu = zl + chain_dz
            low_pts.append((xv, y_ch, zl))
            up_pts.append((xv, y_ch, zu))

            if 0 < idx_k < len(xs_arr) - 1:
                if idx_k % 2 == 1:
                    # Forged-iron eyebar knuckle / rocker plate connecting Upper & Lower chains
                    b.add_box(MAT_IRON, xv - 1.8, y_ch - 2.3, zl - 1.0, xv + 1.8, y_ch + 2.3, zu + 1.0,
                              faces=("nx", "px", "ny", "py"), uv_scale=24.0, ao_bot=0.88, ao_top=0.98)

                # Vertical suspension hanger rod descending to cast-iron deck shoe!
                zd_cur = z_deck_fn(xv)
                z_shoe = zd_cur + 16.5
                if zl - z_shoe > 3.0:
                    b.add_strut(MAT_IRON, (xv, y_ch, z_shoe + 1.5), (xv, y_ch, zu - 0.5),
                                width=2.0, height=2.0, sides=4, uv_scale=24.0, caps=(False, False), ao=0.92)
                    b.add_box(MAT_IRON, xv - 2.1, y_ch - 2.9, z_shoe, xv + 2.1, y_ch + 2.9, z_shoe + 2.2,
                              faces=("nx", "px", "ny", "py"), uv_scale=24.0)
                    h_added += 1

        # Authentic stacked forged rectangular eyebar chains (Upper Chain + Lower Chain!)
        b.add_tube_extrusion(MAT_IRON, low_pts, width=3.8, height=3.6, sides=4, uv_scale=48.0, caps=(False, False), ao=0.94)
        b.add_tube_extrusion(MAT_IRON, up_pts, width=3.8, height=3.6, sides=4, uv_scale=48.0, caps=(False, False), ao=0.98)
        return h_added

    x_buda_anc = xb_cb - 46.0
    x_pest_anc = xp_cb + 46.0

    def _z_low_main(xv: float) -> float:
        t = (xv - 1810.0) / (2170.0 - 1810.0)
        return 36.5 - 218.0 * 4.0 * t * (1.0 - t)

    def _z_low_buda(xv: float) -> float:
        t = (xv - x_buda_anc) / (1730.0 - x_buda_anc)
        return -216.0 + 252.5 * (0.30 * t + 0.70 * t * t)

    def _z_low_pest(xv: float) -> float:
        t = (x_pest_anc - xv) / (x_pest_anc - 2250.0)
        return -216.0 + 252.5 * (0.30 * t + 0.70 * t * t)

    xs_buda_ch = np.linspace(x_buda_anc, 1730.0, 13)   # 11 interior hangers (~24.6u)
    xs_main_ch = np.linspace(1810.0, 2170.0, 17)       # 15 interior hangers (~22.5u)
    xs_pest_ch = np.linspace(2250.0, x_pest_anc, 13)   # 11 interior hangers (~24.6u) -> 37 stations/side (~36 hangers/side!)

    for y_chain in (-250.0, -190.0):
        hanger_count += _emit_twin_chain_span(xs_buda_ch, _z_low_buda, y_chain)
        hanger_count += _emit_twin_chain_span(xs_main_ch, _z_low_main, y_chain)
        hanger_count += _emit_twin_chain_span(xs_pest_ch, _z_low_pest, y_chain)

        for sx_a, sx_b in ((1730.0, 1810.0), (2170.0, 2250.0)):
            sx_m = 0.5 * (sx_a + sx_b)
            b.add_tube_extrusion(MAT_IRON, [(sx_a, y_chain, 36.5), (sx_m, y_chain, 38.2), (sx_b, y_chain, 36.5)],
                                 width=3.8, height=3.6, sides=4, uv_scale=48.0, caps=(False, False), ao=0.95)
            b.add_tube_extrusion(MAT_IRON, [(sx_a, y_chain, 45.5), (sx_m, y_chain, 47.2), (sx_b, y_chain, 45.5)],
                                 width=3.8, height=3.6, sides=4, uv_scale=48.0, caps=(False, False), ao=0.98)

    arch_tris = b.flush(m)
    return {"arch_tris": arch_tris, "lion_tris": lion_tris_total, "hangers": hanger_count}


# =============================================================================
# 5. UPGRADED 150° V-BENT MARGARET BRIDGE (Margit híd, Y ≈ +2282..+2416)
# =============================================================================

def _build_margaret_bridge(m: CoD2MapBuilder, danube_banks_fn: Callable[[float], tuple[float, float]]) -> int:
    xb_mg, xp_mg = danube_banks_fn(2290.0)
    p_buda = (xb_mg - 26.0, 2282.0)
    p_apex = (0.5 * (xb_mg + xp_mg) - 8.0, 2416.0)
    p_pest = (xp_mg + 26.0, 2282.0)

    hz_mg = 0.18
    b = BridgeMeshBatcher(default_haze=hz_mg)

    for ax_c in (xb_mg - 28.0, xp_mg + 28.0):
        b.add_box(MAT_PYLON, ax_c - 26.0, 2234.0, -412.0, ax_c + 26.0, 2330.0, -238.0,
                  faces=("nx", "px", "ny", "py"), uv_scale=96.0, ao_bot=0.68, ao_top=0.94, haze=hz_mg)
        b.add_box(MAT_TRIM, ax_c - 29.0, 2231.0, -238.0, ax_c + 29.0, 2333.0, -231.0,
                  faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=64.0, haze=hz_mg)

    # Monumental Central V-Apex Stone Pier (Emil Picault's Wing Pier) + Ship-Prow Rostrum & Classical Columns!
    ap_x, ap_y = p_apex
    apex_pier_loop = [
        (ap_x - 32.0, ap_y - 46.0),
        (ap_x,        ap_y - 72.0),
        (ap_x + 32.0, ap_y - 46.0),
        (ap_x + 34.0, ap_y + 42.0),
        (ap_x,        ap_y + 58.0),
        (ap_x - 34.0, ap_y + 42.0),
    ]
    b.add_vertical_prism(MAT_GOTHIC, apex_pier_loop, -436.0, -392.0, uv_scale=96.0, cap_top=False, ao_bot=0.55, ao_top=0.78, haze=hz_mg)
    b.add_vertical_prism(MAT_PYLON, apex_pier_loop, -392.0, -230.0, uv_scale=96.0, cap_top=False, ao_bot=0.78, ao_top=0.94, haze=hz_mg)
    apex_cap_loop = [(px + (px - ap_x) * 0.09, py + (py - ap_y) * 0.07) for px, py in apex_pier_loop]
    b.add_vertical_prism(MAT_TRIM, apex_cap_loop, -230.0, -221.0, uv_scale=64.0, cap_bot=True, cap_top=True, haze=hz_mg)

    # Sculpted 3D Ship-Prow Rostrum projecting South from the V-apex pier [Z = -330 .. -252]
    prow_bot = [(ap_x - 14.0, ap_y - 54.0), (ap_x, ap_y - 74.0), (ap_x + 14.0, ap_y - 54.0), (ap_x + 16.0, ap_y - 42.0), (ap_x - 16.0, ap_y - 42.0)]
    prow_top = [(ap_x - 17.0, ap_y - 60.0), (ap_x, ap_y - 92.0), (ap_x + 17.0, ap_y - 60.0), (ap_x + 18.0, ap_y - 42.0), (ap_x - 18.0, ap_y - 42.0)]
    b.add_vertical_prism(MAT_TRIM, prow_bot, -330.0, -276.0, prow_top, uv_scale=48.0, cap_bot=True, cap_top=True, ao_bot=0.72, ao_top=0.98, haze=hz_mg)
    b.add_vertical_prism(MAT_BRONZE, _regular_ngon(ap_x, ap_y - 84.0, 4.5, 6.5, 6), -276.0, -252.0,
                         _regular_ngon(ap_x, ap_y - 87.0, 2.2, 3.2, 6), uv_scale=32.0, cap_top=True, haze=hz_mg)

    # Classical Column Monument rising on the South V-apex terrace [Z = -221 .. -142]
    b.add_box(MAT_ASHLAR, ap_x - 18.0, ap_y - 54.0, -221.0, ap_x + 18.0, ap_y - 36.0, -204.0,
              faces=("nx", "px", "ny", "py", "pz"), uv_scale=48.0, haze=hz_mg)
    for col_dx in (-9.5, 9.5):
        b.add_vertical_prism(MAT_TRIM, _regular_ngon(ap_x + col_dx, ap_y - 45.0, 3.4, 3.4, 8), -204.0, -162.0,
                             _regular_ngon(ap_x + col_dx, ap_y - 45.0, 2.8, 2.8, 8), uv_scale=32.0, cap_top=True, haze=hz_mg)
    b.add_box(MAT_TRIM, ap_x - 16.0, ap_y - 51.0, -162.0, ap_x + 16.0, ap_y - 39.0, -153.0,
              faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=32.0, haze=hz_mg)
    b.add_vertical_prism(MAT_BRONZE, _regular_ngon(ap_x, ap_y - 45.0, 4.5, 4.5, 6), -153.0, -142.0,
                         [(ap_x, ap_y - 45.0)] * 6, uv_scale=24.0, cap_bot=False, cap_top=False, haze=hz_mg)

    # Connecting Margaret Island branch ramp [Y = 2420..2520]
    spur_pts = [(ap_x, ap_y + 8.0, -221.0), (ap_x, 2468.0, -310.0), (ap_x, 2520.0, -406.0)]
    b.add_tube_extrusion(MAT_STONE, spur_pts, width=54.0, height=13.0, sides=4, uv_scale=96.0, caps=(True, True), ao=0.90, haze=0.20)
    for dx_sp in (-24.5, 24.5):
        sp_par = [(px + dx_sp, py, pz + 9.5) for px, py, pz in spur_pts]
        b.add_tube_extrusion(MAT_TRUSS, sp_par, width=3.0, height=7.0, sides=4, uv_scale=48.0, caps=(True, True), ao=0.95, haze=0.20)

    # Both 15°-Angled Wings: 6 Twin-Ribbed Parabolic Steel Arches + Open Spandrel Posts & Cross-Bracing!
    for wing_idx, (w_a, w_b) in enumerate(((p_buda, p_apex), (p_apex, p_pest))):
        wx_vec = w_b[0] - w_a[0]
        wy_vec = w_b[1] - w_a[1]
        w_len = math.hypot(wx_vec, wy_vec)
        tx, ty = wx_vec / w_len, wy_vec / w_len
        nx_p, ny_p = -ty, tx

        def _wing_z_deck(f_u: float) -> float:
            prog = f_u if wing_idx == 0 else (1.0 - f_u)
            return -232.0 + 13.0 * (prog ** 0.85)

        n_dseg = 6
        par_up_pts = []
        par_dn_pts = []
        for kd in range(n_dseg):
            f0, f1 = kd / n_dseg, (kd + 1) / n_dseg
            x0_w, y0_w = w_a[0] + f0 * wx_vec, w_a[1] + f0 * wy_vec
            x1_w, y1_w = w_a[0] + f1 * wx_vec, w_a[1] + f1 * wy_vec
            zd0, zd1 = _wing_z_deck(f0), _wing_z_deck(f1)

            c00 = (x0_w - 24.0 * nx_p, y0_w - 24.0 * ny_p, zd0)
            c10 = (x1_w - 24.0 * nx_p, y1_w - 24.0 * ny_p, zd1)
            c11 = (x1_w + 24.0 * nx_p, y1_w + 24.0 * ny_p, zd1)
            c01 = (x0_w + 24.0 * nx_p, y0_w + 24.0 * ny_p, zd0)
            b.add_poly(MAT_COBBLE, [c00, c10, c11, c01], uv_scale=96.0, haze=hz_mg)

            s00 = (x0_w - 37.0 * nx_p, y0_w - 37.0 * ny_p, zd0 - 8.0)
            s10 = (x1_w - 37.0 * nx_p, y1_w - 37.0 * ny_p, zd1 - 8.0)
            s11 = (x1_w + 37.0 * nx_p, y1_w + 37.0 * ny_p, zd1 - 8.0)
            s01 = (x0_w + 37.0 * nx_p, y0_w + 37.0 * ny_p, zd0 - 8.0)
            b.add_poly(MAT_IRON, [s01, s11, s10, s00], uv_scale=96.0, ao=0.62, haze=hz_mg)

            for sw_a, sw_b in ((-38.0, -24.0), (24.0, 38.0)):
                p00 = (x0_w + sw_a * nx_p, y0_w + sw_a * ny_p, zd0 + 1.8)
                p10 = (x1_w + sw_a * nx_p, y1_w + sw_a * ny_p, zd1 + 1.8)
                p11 = (x1_w + sw_b * nx_p, y1_w + sw_b * ny_p, zd1 + 1.8)
                p01 = (x0_w + sw_b * nx_p, y0_w + sw_b * ny_p, zd0 + 1.8)
                b.add_poly(MAT_FLAG, [p00, p10, p11, p01], uv_scale=64.0, haze=hz_mg)

            b.add_poly(MAT_IRON, [s00, s10, (x1_w - 38.0 * nx_p, y1_w - 38.0 * ny_p, zd1 + 1.8), (x0_w - 38.0 * nx_p, y0_w - 38.0 * ny_p, zd0 + 1.8)], uv_scale=64.0, ao=0.88, haze=hz_mg)
            b.add_poly(MAT_IRON, [s11, s01, (x0_w + 38.0 * nx_p, y0_w + 38.0 * ny_p, zd0 + 1.8), (x1_w + 38.0 * nx_p, y1_w + 38.0 * ny_p, zd1 + 1.8)], uv_scale=64.0, ao=0.88, haze=hz_mg)

            par_dn_pts.append((x0_w - 36.5 * nx_p, y0_w - 36.5 * ny_p, zd0 + 6.2))
            par_up_pts.append((x0_w + 36.5 * nx_p, y0_w + 36.5 * ny_p, zd0 + 6.2))
            if kd == n_dseg - 1:
                par_dn_pts.append((x1_w - 36.5 * nx_p, y1_w - 36.5 * ny_p, zd1 + 6.2))
                par_up_pts.append((x1_w + 36.5 * nx_p, y1_w + 36.5 * ny_p, zd1 + 6.2))

        for p_pts in (par_dn_pts, par_up_pts):
            b.add_tube_extrusion(MAT_TRUSS, p_pts, width=2.6, height=8.4, sides=4, uv_scale=64.0, caps=(True, True), ao=0.95, haze=hz_mg)
            rail_top = [(px, py, pz + 4.8) for px, py, pz in p_pts]
            b.add_tube_extrusion(MAT_IRON, rail_top, width=3.6, height=1.6, sides=4, uv_scale=48.0, caps=(True, True), ao=0.98, haze=hz_mg)

        for bay in range(3):
            fa, fb = bay / 3.0, (bay + 1) / 3.0

            if bay < 2:
                px_r = w_a[0] + fb * wx_vec
                py_r = w_a[1] + fb * wy_vec
                zd_r = _wing_z_deck(fb)
                hw_t, hl_n, prow_n = 15.5, 42.0, 18.0
                pier_xy = [
                    (px_r - hw_t * tx - hl_n * nx_p, py_r - hw_t * ty - hl_n * ny_p),
                    (px_r - (hl_n + prow_n) * nx_p,  py_r - (hl_n + prow_n) * ny_p),
                    (px_r + hw_t * tx - hl_n * nx_p, py_r + hw_t * ty - hl_n * ny_p),
                    (px_r + hw_t * tx + hl_n * nx_p, py_r + hw_t * ty + hl_n * ny_p),
                    (px_r + (hl_n + prow_n) * nx_p,  py_r + (hl_n + prow_n) * ny_p),
                    (px_r - hw_t * tx + hl_n * nx_p, py_r - hw_t * ty + hl_n * ny_p),
                ]
                b.add_vertical_prism(MAT_GOTHIC, pier_xy, -436.0, -394.0, uv_scale=96.0, cap_top=False, ao_bot=0.55, ao_top=0.76, haze=hz_mg)
                b.add_vertical_prism(MAT_PYLON, pier_xy, -394.0, zd_r - 13.0, uv_scale=96.0, cap_top=False, ao_bot=0.76, ao_top=0.94, haze=hz_mg)
                cap_xy = [(vx + 2.4 * (vx - px_r) / 25.0, vy + 2.4 * (vy - py_r) / 25.0) for vx, vy in pier_xy]
                b.add_vertical_prism(MAT_TRIM, cap_xy, zd_r - 13.0, zd_r - 7.8, uv_scale=64.0, cap_bot=True, cap_top=True, haze=hz_mg)

            fa_s, fb_s = fa + 0.028, fb - 0.028
            xa_b, ya_b = w_a[0] + fa_s * wx_vec, w_a[1] + fa_s * wy_vec
            xb_b, yb_b = w_a[0] + fb_s * wx_vec, w_a[1] + fb_s * wy_vec
            z_arch_crown = _wing_z_deck(0.5 * (fa + fb)) - 13.5
            arch_rise = 104.0

            n_aseg = 8
            rib_curves: dict[float, list[tuple[float, float, float]]] = {}
            for rib_off, rib_mat in ((-29.0, MAT_BRONZE), (+29.0, MAT_IRON)):
                pts_rib = []
                for ka in range(n_aseg + 1):
                    u = ka / n_aseg
                    rx = xa_b + u * (xb_b - xa_b) + rib_off * nx_p
                    ry = ya_b + u * (yb_b - ya_b) + rib_off * ny_p
                    rz = (z_arch_crown - arch_rise) + arch_rise * (1.0 - (2.0 * u - 1.0) ** 2)
                    pts_rib.append((rx, ry, rz))
                rib_curves[rib_off] = pts_rib
                b.add_tube_extrusion(rib_mat, pts_rib, width=6.2, height=7.8, sides=4, uv_scale=64.0, caps=(False, False), ao=0.90, haze=hz_mg)

                # Open Spandrel Vertical Steel Posts rising from curved arch rib to deck soffit!
                for ka in range(1, n_aseg):
                    u = ka / n_aseg
                    zd_post = _wing_z_deck(fa_s + u * (fb_s - fa_s)) - 7.8
                    rx, ry, rz = pts_rib[ka]
                    if zd_post - rz > 4.5:
                        b.add_strut(MAT_IRON, (rx, ry, rz + 1.5), (rx, ry, zd_post), width=2.6, height=3.0, ao=0.86, haze=hz_mg)
                        if ka in (1, n_aseg - 1):
                            ka_n = ka + 1 if ka < n_aseg // 2 else ka - 1
                            zd_n = _wing_z_deck(fa_s + (ka_n / n_aseg) * (fb_s - fa_s)) - 8.2
                            rx_n, ry_n, _ = pts_rib[ka_n]
                            b.add_strut(MAT_IRON, (rx, ry, rz + 2.0), (rx_n, ry_n, zd_n), width=1.8, height=1.8, ao=0.82, haze=hz_mg)

            # Transverse Horizontal & Diagonal Cross-Bracing Struts between Twin Arch Ribs!
            pts_dn = rib_curves[-29.0]
            pts_up = rib_curves[+29.0]
            for ka in (2, 4, 6):
                b.add_strut(MAT_IRON, pts_dn[ka], pts_up[ka], width=2.6, height=2.6, ao=0.78, haze=hz_mg)
            b.add_strut(MAT_IRON, pts_dn[2], pts_up[4], width=1.8, height=1.8, ao=0.74, haze=hz_mg)
            b.add_strut(MAT_IRON, pts_up[2], pts_dn[4], width=1.8, height=1.8, ao=0.74, haze=hz_mg)
            b.add_strut(MAT_IRON, pts_dn[4], pts_up[6], width=1.8, height=1.8, ao=0.74, haze=hz_mg)
            b.add_strut(MAT_IRON, pts_up[4], pts_dn[6], width=1.8, height=1.8, ao=0.74, haze=hz_mg)

        # Bridge Streetlamps along each V-wing (6 per wing = 12 total)
        for f_lamp in (1.0 / 3.0, 0.5, 2.0 / 3.0):
            lx_m = w_a[0] + f_lamp * wx_vec
            ly_m = w_a[1] + f_lamp * wy_vec
            zd_l = _wing_z_deck(f_lamp)
            for sgn_l in (-1.0, +1.0):
                px_l = lx_m + sgn_l * 36.5 * nx_p
                py_l = ly_m + sgn_l * 36.5 * ny_p
                _add_ornate_bridge_lamp(b, px_l, py_l, z_base=zd_l + 10.5, z_globe=zd_l + 24.5, bracket_dy=0.0, post_mat=MAT_IRON, post_sides=6, haze=hz_mg)

    return b.flush(m)


# =============================================================================
# 6. UPGRADED 1943 WHITE ELIZABETH SUSPENSION BRIDGE (Régi Erzsébet híd, Y ≈ -1760)
# =============================================================================

def _build_elizabeth_bridge(m: CoD2MapBuilder, danube_banks_fn: Callable[[float], tuple[float, float]]) -> int:
    cy_eb = -1760.0
    xb_eb, xp_eb = danube_banks_fn(cy_eb)
    eb_p1_x = xb_eb + 34.0
    eb_p2_x = xp_eb - 34.0
    span_eb = max(1.0, xp_eb - xb_eb)

    hz_eb = 0.14
    b = BridgeMeshBatcher(default_haze=hz_eb)

    def z_eb_deck(xv: float) -> float:
        u = np.clip((xv - xb_eb) / span_eb, 0.0, 1.0)
        return -218.0 + 10.0 * math.sin(math.pi * float(u))

    # 1. Landward Chain Anchor Massifs on Buda & Pest Quays
    for anc_x0, anc_x1 in ((xb_eb - 62.0, xb_eb - 14.0), (xp_eb + 14.0, xp_eb + 62.0)):
        b.add_box(MAT_PYLON, anc_x0, cy_eb - 54.0, -412.0, anc_x1, cy_eb + 54.0, -222.0,
                  faces=("nx", "px", "ny", "py"), uv_scale=96.0, ao_bot=0.68, ao_top=0.94, haze=hz_eb)
        b.add_box(MAT_TRIM, anc_x0 - 3.0, cy_eb - 57.0, -222.0, anc_x1 + 3.0, cy_eb + 57.0, -214.0,
                  faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=64.0, haze=hz_eb)

    # 2. Stepped Stone Bank Piers & Ornate Tapered Pale-Cream Steel-Lattice Eclectic Portal Towers!
    leg_yc_list = (cy_eb - 43.0, cy_eb + 43.0)
    for px_c in (eb_p1_x, eb_p2_x):
        pier_loop = [
            (px_c - 28.0, cy_eb - 56.0),
            (px_c,        cy_eb - 76.0),
            (px_c + 28.0, cy_eb - 56.0),
            (px_c + 28.0, cy_eb + 56.0),
            (px_c,        cy_eb + 76.0),
            (px_c - 28.0, cy_eb + 56.0),
        ]
        b.add_vertical_prism(MAT_GOTHIC, pier_loop, -436.0, -394.0, uv_scale=96.0, cap_top=False, ao_bot=0.55, ao_top=0.76, haze=hz_eb)
        b.add_vertical_prism(MAT_STONE, pier_loop, -394.0, -235.0, uv_scale=96.0, cap_top=False, ao_bot=0.76, ao_top=0.94, haze=hz_eb)
        cap_loop = [(vx + (vx - px_c) * 0.1, vy + (vy - cy_eb) * 0.08) for vx, vy in pier_loop]
        b.add_vertical_prism(MAT_TRIM, cap_loop, -235.0, -228.0, uv_scale=64.0, cap_bot=True, cap_top=True, haze=hz_eb)

        # Twin Tapered Pale-Cream Steel-Lattice Tower Legs [Z = -230 .. +22]
        n_tiers = 3
        z_tiers = np.linspace(-230.0, 22.0, n_tiers + 1)
        for yc_leg in leg_yc_list:
            for kt in range(n_tiers):
                f0, f1 = kt / n_tiers, (kt + 1) / n_tiers
                za_t, zb_t = float(z_tiers[kt]), float(z_tiers[kt + 1])
                hx0, hx1 = 17.5 - 6.0 * f0, 17.5 - 6.0 * f1
                hy0, hy1 = 8.0 - 2.2 * f0, 8.0 - 2.2 * f1

                for sx in (-1.0, +1.0):
                    for sy in (-1.0, +1.0):
                        b.add_strut(MAT_CREAM, (px_c + sx * hx0, yc_leg + sy * hy0, za_t),
                                    (px_c + sx * hx1, yc_leg + sy * hy1, zb_t), width=3.3, height=3.3, ao=0.95, haze=hz_eb)

                b.add_box(MAT_CREAM, px_c - hx1 - 1.0, yc_leg - hy1 - 1.0, zb_t - 3.0,
                          px_c + hx1 + 1.0, yc_leg + hy1 + 1.0, zb_t,
                          faces=("nx", "px", "ny", "py"), uv_scale=48.0, haze=hz_eb)

                for sy in (-1.0, +1.0):
                    y_fa, y_fb = yc_leg + sy * hy0, yc_leg + sy * hy1
                    b.add_strut(MAT_CREAM, (px_c - hx0, y_fa, za_t + 1.5), (px_c + hx1, y_fb, zb_t - 2.5), width=1.9, height=1.9, ao=0.90, haze=hz_eb)
                    b.add_strut(MAT_CREAM, (px_c + hx0, y_fa, za_t + 1.5), (px_c - hx1, y_fb, zb_t - 2.5), width=1.9, height=1.9, ao=0.90, haze=hz_eb)

            # Stepped Turret Cornice [+22 .. +26.5], Chain Saddle Turret [+26.5 .. +34] & Slender Pyramidal Finial Spire [Z to +42.5]!
            b.add_box(MAT_TRIM, px_c - 14.0, yc_leg - 7.8, 22.0, px_c + 14.0, yc_leg + 7.8, 26.5,
                      faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, haze=hz_eb)
            b.add_box(MAT_CREAM, px_c - 10.5, yc_leg - 5.6, 26.5, px_c + 10.5, yc_leg + 5.6, 34.0,
                      faces=("nx", "px", "ny", "py", "pz"), uv_scale=48.0, haze=hz_eb)
            sp_base = [(px_c - 4.5, yc_leg - 4.0), (px_c + 4.5, yc_leg - 4.0), (px_c + 4.5, yc_leg + 4.0), (px_c - 4.5, yc_leg + 4.0)]
            b.add_vertical_prism(MAT_CREAM, sp_base, 34.0, 42.5, [(px_c, yc_leg)] * 4,
                                 uv_scale=32.0, cap_bot=False, cap_top=False, haze=hz_eb)

        # Arched Portal Transoms & Diagonal Steel X-Bracing Above the Roadway [Y = cy_eb - 36.5 .. cy_eb + 36.5]!
        y_p0, y_p1 = cy_eb - 36.5, cy_eb + 36.5
        for sx_a in (-10.5, +10.5):
            arch_p_pts = []
            for ka in range(7):
                u = ka / 6.0
                arch_p_pts.append((px_c + sx_a, y_p0 + u * (y_p1 - y_p0), -94.0 + 26.0 * (1.0 - (2.0 * u - 1.0) ** 2)))
            b.add_tube_extrusion(MAT_CREAM, arch_p_pts, width=3.0, height=3.8, sides=4, uv_scale=48.0, caps=(False, False), ao=0.94, haze=hz_eb)

        for z_tr0, z_tr1, hx_tr in ((-66.0, -60.0, 13.0), (-26.0, -20.0, 12.0), (12.0, 19.0, 11.5)):
            b.add_box(MAT_CREAM, px_c - hx_tr, y_p0, z_tr0, px_c + hx_tr, y_p1, z_tr1,
                      faces=("nx", "px", "nz", "pz"), uv_scale=64.0, ao_bot=0.86, ao_top=0.98, haze=hz_eb)

        for sx_xb in (-10.5, +10.5):
            for zb_lo, zb_hi in ((-60.0, -26.0), (-20.0, 12.0)):
                ym_l, ym_r = cy_eb - 35.0, cy_eb + 35.0
                b.add_strut(MAT_CREAM, (px_c + sx_xb, ym_l, zb_lo), (px_c + sx_xb, ym_r, zb_hi), width=2.2, height=2.2, ao=0.92, haze=hz_eb)
                b.add_strut(MAT_CREAM, (px_c + sx_xb, ym_r, zb_lo), (px_c + sx_xb, ym_l, zb_hi), width=2.2, height=2.2, ao=0.92, haze=hz_eb)

    # 3. Cambered Single-Span Roadway Deck, Under-Deck Cross-Beams, Side Stiffening Lattice Trusses, Sidewalks & Lamps
    eb_x0, eb_x1 = xb_eb - 48.0, xp_eb + 48.0
    n_eb_seg = 10
    xs_eb_deck = np.linspace(eb_x0, eb_x1, n_eb_seg + 1)

    for kd in range(n_eb_seg):
        xa, xb_s = float(xs_eb_deck[kd]), float(xs_eb_deck[kd + 1])
        za, zb = z_eb_deck(xa), z_eb_deck(xb_s)
        b.add_poly(MAT_COBBLE, [(xa, cy_eb - 26.0, za), (xb_s, cy_eb - 26.0, zb), (xb_s, cy_eb + 26.0, zb), (xa, cy_eb + 26.0, za)], uv_scale=96.0, haze=hz_eb)
        b.add_poly(MAT_CREAM, [(xa, cy_eb + 28.0, za - 5.5), (xb_s, cy_eb + 28.0, zb - 5.5), (xb_s, cy_eb - 28.0, zb - 5.5), (xa, cy_eb - 28.0, za - 5.5)], uv_scale=96.0, ao=0.66, haze=hz_eb)

        for sy0, sy1, is_s in ((cy_eb - 41.5, cy_eb - 28.0, True), (cy_eb + 28.0, cy_eb + 41.5, False)):
            b.add_poly(MAT_FLAG, [(xa, sy0, za + 1.6), (xb_s, sy0, zb + 1.6), (xb_s, sy1, zb + 1.6), (xa, sy1, za + 1.6)], uv_scale=64.0, haze=hz_eb)
            b.add_poly(MAT_CREAM, [(xa, sy1, za - 2.2), (xb_s, sy1, zb - 2.2), (xb_s, sy0, zb - 2.2), (xa, sy0, za - 2.2)], uv_scale=64.0, ao=0.70, haze=hz_eb)
            if is_s:
                b.add_poly(MAT_CREAM, [(xa, sy0, za - 2.2), (xb_s, sy0, zb - 2.2), (xb_s, sy0, zb + 1.6), (xa, sy0, za + 1.6)], uv_scale=48.0, haze=hz_eb)
            else:
                b.add_poly(MAT_CREAM, [(xb_s, sy1, zb - 2.2), (xa, sy1, za - 2.2), (xa, sy1, za + 1.6), (xb_s, sy1, zb + 1.6)], uv_scale=48.0, haze=hz_eb)

        if 0 < kd < n_eb_seg:
            b.add_box(MAT_CREAM, xa - 1.5, cy_eb - 41.0, za - 13.5, xa + 1.5, cy_eb + 41.0, za - 2.2,
                      faces=("nx", "px", "nz"), uv_scale=48.0, ao_bot=0.64, ao_top=0.80, haze=hz_eb)

    for y_st in (cy_eb - 27.5, cy_eb + 27.5):
        bot_c = [(float(x), y_st, z_eb_deck(float(x)) + 1.6) for x in xs_eb_deck]
        top_c = [(float(x), y_st, z_eb_deck(float(x)) + 15.0) for x in xs_eb_deck]
        for kd in range(n_eb_seg):
            xa, xb_s = float(xs_eb_deck[kd]), float(xs_eb_deck[kd + 1])
            za_b, zb_b = z_eb_deck(xa) + 2.2, z_eb_deck(xb_s) + 2.2
            za_t, zb_t = z_eb_deck(xa) + 14.2, z_eb_deck(xb_s) + 14.2
            b.add_poly(MAT_TRUSS, [(xa, y_st - 1.1, za_b), (xb_s, y_st - 1.1, zb_b), (xb_s, y_st - 1.1, zb_t), (xa, y_st - 1.1, za_t)], uv_scale=64.0, haze=hz_eb)
            b.add_poly(MAT_TRUSS, [(xb_s, y_st + 1.1, zb_b), (xa, y_st + 1.1, za_b), (xa, y_st + 1.1, za_t), (xb_s, y_st + 1.1, zb_t)], uv_scale=64.0, haze=hz_eb)
        b.add_tube_extrusion(MAT_CREAM, bot_c, width=3.8, height=1.6, sides=4, uv_scale=48.0, caps=(False, False), haze=hz_eb)
        b.add_tube_extrusion(MAT_CREAM, top_c, width=4.4, height=2.0, sides=4, uv_scale=48.0, caps=(False, False), haze=hz_eb)

    for y_rl in (cy_eb - 40.8, cy_eb + 40.8):
        rl_top = [(float(x), y_rl, z_eb_deck(float(x)) + 10.6) for x in xs_eb_deck]
        for kd in range(n_eb_seg):
            xa, xb_s = float(xs_eb_deck[kd]), float(xs_eb_deck[kd + 1])
            za_b, zb_b = z_eb_deck(xa) + 1.8, z_eb_deck(xb_s) + 1.8
            za_t, zb_t = z_eb_deck(xa) + 10.2, z_eb_deck(xb_s) + 10.2
            b.add_poly(MAT_TRUSS, [(xa, y_rl, za_b), (xb_s, y_rl, zb_b), (xb_s, y_rl, zb_t), (xa, y_rl, za_t)], uv_scale=48.0, haze=hz_eb)
            b.add_poly(MAT_TRUSS, [(xb_s, y_rl, zb_b), (xa, y_rl, za_b), (xa, y_rl, za_t), (xb_s, y_rl, zb_t)], uv_scale=48.0, haze=hz_eb)
        b.add_tube_extrusion(MAT_CREAM, rl_top, width=2.4, height=1.4, sides=4, uv_scale=48.0, caps=(False, False), haze=hz_eb)

    # 8 Ornate Elizabeth Bridge Streetlamps (4 per side)
    for lx_eb in np.linspace(eb_p1_x + 130.0, eb_p2_x - 130.0, 4):
        lx_f = float(lx_eb)
        zd_e = z_eb_deck(lx_f)
        for ly_e in (cy_eb - 27.5, cy_eb + 27.5):
            _add_ornate_bridge_lamp(b, lx_f, ly_e, z_base=zd_e + 15.8, z_globe=zd_e + 25.5, bracket_dy=0.0, post_mat=MAT_CREAM, post_sides=4, haze=hz_eb)

    # 4. Twin Stacked Pale-Cream Parabolic Eyebar Chains (ΔZ = 7.5u), Landward Anchor Backstays & Dense Hangers (~26u)!
    eb_dz = 7.5
    xs_eb_chain = np.linspace(eb_p1_x + 9.0, eb_p2_x - 9.0, 35)  # ~934u / 34 ≈ 27.4u hanger spacing (~26u!)
    for y_ec in leg_yc_list:
        eb_low = []
        eb_up = []
        for kc, xv_raw in enumerate(xs_eb_chain):
            xv = float(xv_raw)
            t = (xv - (eb_p1_x + 9.0)) / ((eb_p2_x - 9.0) - (eb_p1_x + 9.0))
            zl = 26.5 - 216.0 * 4.0 * t * (1.0 - t)
            zu = zl + eb_dz
            eb_low.append((xv, y_ec, zl))
            eb_up.append((xv, y_ec, zu))

            if 0 < kc < len(xs_eb_chain) - 1:
                if kc % 3 == 1:
                    b.add_box(MAT_CREAM, xv - 1.5, y_ec - 1.9, zl - 0.8, xv + 1.5, y_ec + 1.9, zu + 0.8,
                              faces=("nx", "px", "ny", "py"), uv_scale=24.0, haze=hz_eb)
                zd_cur = z_eb_deck(xv) + 1.6
                if zl - zd_cur > 4.0:
                    b.add_strut(MAT_CREAM, (xv, y_ec, zd_cur), (xv, y_ec, zu - 0.5), width=1.6, height=1.6, sides=4, uv_scale=24.0, haze=hz_eb)

        b.add_tube_extrusion(MAT_CREAM, eb_low, width=3.4, height=3.4, sides=4, uv_scale=48.0, caps=(False, False), haze=hz_eb)
        b.add_tube_extrusion(MAT_CREAM, eb_up, width=3.4, height=3.4, sides=4, uv_scale=48.0, caps=(False, False), haze=hz_eb)

        buda_bs_low = [(xb_eb - 50.0, y_ec, -216.0), (xb_eb - 8.0, y_ec, -96.0), (eb_p1_x - 9.0, y_ec, 26.5)]
        buda_bs_up  = [(px, py, pz + eb_dz) for px, py, pz in buda_bs_low]
        pest_bs_low = [(eb_p2_x + 9.0, y_ec, 26.5), (xp_eb + 8.0, y_ec, -96.0), (xp_eb + 50.0, y_ec, -216.0)]
        pest_bs_up  = [(px, py, pz + eb_dz) for px, py, pz in pest_bs_low]
        for bs_pts in (buda_bs_low, buda_bs_up, pest_bs_low, pest_bs_up):
            b.add_tube_extrusion(MAT_CREAM, bs_pts, width=3.3, height=3.3, sides=4, uv_scale=48.0, caps=(False, False), haze=hz_eb)

    return b.flush(m)


# =============================================================================
# 7. PUBLIC ENTRYPOINT FOR SECTOR 0 SURROUNDINGS
# =============================================================================

def build_detailed_danube_bridges(
    m: CoD2MapBuilder,
    danube_banks_fn: Callable[[float], tuple[float, float]],
) -> None:
    """
    Emits the three 1943 Budapest Danube landmark bridges (Széchenyi Chain Bridge with
    4 SDF-sculpted Marschalkó stone lions, 150° V-Bent Margaret Bridge, and White
    Elizabeth Suspension Bridge) into `m.smooth_meshes` with ZERO `m.faces` Z-fights.
    """
    _build_szechenyi_chain_bridge(m, danube_banks_fn)
    _build_margaret_bridge(m, danube_banks_fn)
    _build_elizabeth_bridge(m, danube_banks_fn)
