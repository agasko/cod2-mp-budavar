#!/usr/bin/env python3
"""
v1.5 – Realistic sculpted equestrian statue of King St. Stephen (Szent István lovasszobra, Stróbl Alajos, 1906)
and real 3D displaced neo-Romanesque relief panels for its pedestal.

Technique (CoD2 1.3 safe, no XModel needed):
  * The horse + rider are modelled as a signed distance field (smooth-unioned ellipsoids, tapered capsules,
    rounded boxes), polygonised with vectorised Surface Nets, Taubin-smoothed and re-projected onto the
    exact SDF surface.  Normals = analytic SDF gradient, vertex AO = SDF cone sampling.
  * The mesh is split into 6 dominant-normal clusters so every cluster gets an overlap-tolerant planar
    lightmap patch (same-facing surfaces share the same sun ndotl), then emitted as SmoothMesh
    TriangleSoups by d3dbsp_compiler (CW for BSP, CCW for WebGL, Gram-Schmidt tangents).
  * Purely visual (non-colliding); the caller keeps the player-clip hull around the statue.
"""
from __future__ import annotations

import glob
import math
import os

import numpy as np
from PIL import Image

from d3dbsp_compiler import SmoothMesh, resolve_material

ARTIFACT_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f"

# =============================================================================
# 1. SDF primitives (P: (N,3) float32 in local statue space: x = rider's right, y = forward, z = up)
# =============================================================================


def _len(v):
    return np.sqrt(np.sum(v * v, axis=-1))


def sd_sphere(P, c, r):
    return _len(P - np.asarray(c, np.float32)) - r


def sd_ellipsoid(P, c, r):
    r = np.asarray(r, np.float32)
    q = (P - np.asarray(c, np.float32))
    k0 = _len(q / r)
    k1 = _len(q / (r * r))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def sd_round_cone(P, a, b, ra, rb):
    """Tapered capsule from a (radius ra) to b (radius rb)."""
    a = np.asarray(a, np.float32)
    b = np.asarray(b, np.float32)
    ba = b - a
    l2 = float(np.dot(ba, ba))
    pa = P - a
    t = np.clip((pa @ ba) / max(l2, 1e-9), 0.0, 1.0)
    r = ra + (rb - ra) * t
    return _len(pa - t[:, None] * ba[None, :]) - r


def sd_round_box(P, c, half, rad):
    q = np.abs(P - np.asarray(c, np.float32)) - (np.asarray(half, np.float32) - rad)
    return _len(np.maximum(q, 0.0)) + np.minimum(np.max(q, axis=-1), 0.0) - rad


def sd_capped_cyl_z(P, c, r, h):
    q = P - np.asarray(c, np.float32)
    d0 = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - r
    d1 = np.abs(q[:, 2]) - h
    return np.minimum(np.maximum(d0, d1), 0.0) + np.sqrt(np.maximum(d0, 0.0) ** 2 + np.maximum(d1, 0.0) ** 2)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


# =============================================================================
# 2. St. Stephen equestrian statue SDF (units = CoD inches, ~1.15x life size, hooves at z = 0)
# =============================================================================


def _leg(P, pts, radii, k=1.2):
    d = None
    for i in range(len(pts) - 1):
        s = sd_round_cone(P, pts[i], pts[i + 1], radii[i], radii[i + 1])
        d = s if d is None else smin(d, s, k)
    return d


def statue_sdf(P: np.ndarray) -> np.ndarray:
    P = P.astype(np.float32)
    # ---------------- Horse (calm processional walk, right foreleg lifted) ----------------
    barrel = sd_ellipsoid(P, (0.0, 0.0, 41.0), (12.0, 26.0, 14.0))
    chest = sd_ellipsoid(P, (0.0, 20.0, 42.0), (10.5, 11.0, 13.5))
    rump = sd_ellipsoid(P, (0.0, -21.0, 43.5), (12.3, 12.5, 13.0))
    horse = smin(smin(barrel, chest, 6.0), rump, 6.0)
    # Hip bones / croup muscles
    for sx in (-1.0, 1.0):
        horse = smin(horse, sd_ellipsoid(P, (sx * 6.5, -24.0, 47.0), (5.5, 8.0, 6.0)), 3.0)
        horse = smin(horse, sd_ellipsoid(P, (sx * 6.0, 22.0, 44.0), (4.5, 6.0, 7.0)), 3.0)  # shoulders
    # Neck (arched, collected) + crest
    neck = sd_round_cone(P, (0.0, 24.0, 48.0), (0.0, 34.0, 64.0), 10.0, 6.2)
    crest = sd_round_cone(P, (0.0, 22.5, 55.0), (0.0, 32.5, 70.0), 3.4, 2.4)
    horse = smin(horse, smin(neck, crest, 2.5), 4.5)
    # Head: skull -> muzzle (nose pointing down/forward), jaw, ears, forelock
    skull = sd_ellipsoid(P, (0.0, 36.0, 67.5), (4.8, 6.2, 5.2))
    face = sd_round_cone(P, (0.0, 39.0, 65.5), (0.0, 48.0, 54.0), 4.6, 3.4)
    jaw = sd_ellipsoid(P, (0.0, 36.0, 62.5), (4.2, 5.5, 4.2))
    head = smin(smin(skull, face, 2.0), jaw, 2.0)
    for sx in (-1.0, 1.0):
        head = smin(head, sd_round_cone(P, (sx * 2.6, 35.0, 71.5), (sx * 3.2, 34.2, 76.5), 1.4, 0.5), 0.8)
        # nostrils (carved)
        head = smax(head, -sd_sphere(P, (sx * 1.8, 49.0, 54.6), 1.0), 0.4)
        # eye sockets
        head = smax(head, -sd_sphere(P, (sx * 4.7, 38.5, 67.5), 0.9), 0.4)
    horse = smin(horse, head, 2.0)
    # Bridle: noseband + browband rings
    horse = smin(horse, sd_round_cone(P, (-4.2, 44.0, 59.5), (4.2, 44.0, 59.5), 0.65, 0.65), 0.3)
    # Legs ------------------------------------------------------------------------
    # Left fore (planted)
    lf = _leg(P, [(-5.2, 21.0, 34.0), (-5.0, 22.0, 20.0), (-4.8, 22.5, 12.0), (-4.8, 22.8, 3.0), (-4.8, 23.4, 1.2)],
              [4.0, 2.6, 2.1, 1.9, 2.5])
    # Right fore (lifted, knee bent forward, hoof tucked)
    rf = _leg(P, [(5.2, 21.0, 34.0), (5.4, 25.0, 22.0), (5.4, 29.5, 17.5), (5.3, 27.0, 9.5), (5.3, 28.2, 8.0)],
              [4.0, 2.6, 2.2, 1.9, 2.4])
    # Left hind (back, weight bearing) & right hind (stepping forward)
    lh = _leg(P, [(-6.5, -21.0, 40.0), (-6.4, -17.0, 24.0), (-6.0, -24.5, 15.0), (-5.8, -22.5, 3.0), (-5.8, -22.0, 1.2)],
              [5.6, 3.4, 2.4, 1.9, 2.5])
    rh = _leg(P, [(6.5, -21.0, 40.0), (6.4, -14.0, 24.0), (6.0, -20.0, 15.0), (5.8, -16.5, 3.0), (5.8, -16.0, 1.2)],
              [5.6, 3.4, 2.4, 1.9, 2.5])
    horse = smin(horse, smin(smin(lf, rf, 1.0), smin(lh, rh, 1.0), 1.0), 3.0)
    # Hooves flattened on the plinth (z >= 0)
    # Tail (full, flowing down)
    tail = _leg(P, [(0.0, -32.5, 46.0), (0.0, -36.5, 40.0), (0.0, -37.5, 28.0), (0.0, -36.0, 17.0)],
                [2.4, 3.0, 3.4, 2.0], k=1.5)
    horse = smin(horse, tail, 2.0)
    # Mane locks (row of soft bumps along the crest)
    for i in range(7):
        t = i / 6.0
        horse = smin(horse, sd_ellipsoid(P, (0.8 * (-1) ** i, 23.0 + 9.5 * t, 58.0 + 12.5 * t), (1.6, 1.7, 2.6)), 0.8)

    # ---------------- Royal saddle cloth & coronation mantle over the croup ----------------
    saddle = sd_round_box(P, (0.0, 1.0, 54.6), (7.5, 8.0, 1.6), 1.4)
    shell = np.abs(sd_ellipsoid(P, (0.0, 0.0, 41.0), (12.7, 26.6, 14.6))) - 0.55
    cloth = smax(smax(shell, np.abs(P[:, 1] - 1.0) - 11.0, 0.5), -(P[:, 2] - 33.0), 0.5)
    deco = smin(saddle, cloth, 1.0)

    # ---------------- King St. Stephen (seated, upright, crowned) ----------------
    pelvis = sd_ellipsoid(P, (0.0, 1.0, 56.0), (7.0, 5.4, 4.6))
    torso = sd_ellipsoid(P, (0.0, 1.0, 66.0), (6.9, 4.8, 9.6))
    chest_k = sd_ellipsoid(P, (0.0, 2.0, 69.0), (6.4, 4.0, 5.2))
    body = smin(smin(pelvis, torso, 3.0), chest_k, 2.0)
    belt = sd_round_cone(P, (0.0, 1.2, 60.5), (0.0, 1.2, 61.5), 7.6, 7.6)
    body = smin(body, belt, 0.6)
    for sx in (-1.0, 1.0):
        body = smin(body, sd_sphere(P, (sx * 7.0, 0.5, 73.0), 3.4), 2.0)  # shoulders
        # thighs over the saddle, shins down the flanks, feet in stirrups
        body = smin(body, _leg(P, [(sx * 5.5, 3.5, 55.0), (sx * 11.2, 11.0, 50.0), (sx * 12.2, 9.0, 37.0),
                                   (sx * 12.0, 12.5, 34.5)], [3.9, 3.0, 2.3, 1.8]), 1.5)
    # neck & head
    body = smin(body, sd_round_cone(P, (0.0, 0.8, 74.0), (0.0, 1.2, 78.5), 2.6, 2.3), 1.2)
    headk = sd_ellipsoid(P, (0.0, 1.5, 82.0), (3.5, 3.9, 4.6))
    beard = sd_ellipsoid(P, (0.0, 3.9, 78.8), (2.7, 1.7, 2.9))
    nose = sd_round_cone(P, (0.0, 4.9, 82.6), (0.0, 5.6, 81.0), 0.6, 0.7)
    hair = sd_ellipsoid(P, (0.0, 0.2, 81.0), (3.8, 3.6, 4.0))
    headk = smin(smin(smin(headk, beard, 1.2), nose, 0.5), hair, 1.0)
    for sx in (-1.0, 1.0):
        headk = smax(headk, -sd_sphere(P, (sx * 1.4, 5.0, 83.3), 0.65), 0.3)
    body = smin(body, headk, 1.0)
    # Holy Crown of Hungary: band + 2 crossing arches + leaning cross
    crown_band = smax(sd_capped_cyl_z(P, (0.0, 1.5, 86.6), 3.9, 1.3), -sd_capped_cyl_z(P, (0.0, 1.5, 86.6), 3.0, 2.0), 0.2)
    arch1 = smax(sd_ellipsoid(P, (0.0, 1.5, 87.4), (3.9, 0.7, 3.2)), -(P[:, 2] - 87.4), 0.2)
    arch2 = smax(sd_ellipsoid(P, (0.0, 1.5, 87.4), (0.7, 3.9, 3.2)), -(P[:, 2] - 87.4), 0.2)
    ccross = sd_round_cone(P, (0.0, 1.5, 90.4), (0.5, 1.4, 93.0), 0.55, 0.45)
    crown = smin(smin(smin(crown_band, arch1, 0.4), arch2, 0.4), ccross, 0.3)
    for k in range(8):  # pendilia gems on the band
        a = k * math.pi / 4.0
        crown = smin(crown, sd_sphere(P, (3.95 * math.cos(a), 1.5 + 3.95 * math.sin(a), 86.9), 0.55), 0.2)
    body = smin(body, crown, 0.6)
    # Right arm raised forward holding the apostolic double-cross staff (hand at x=12, y=14, z=74)
    body = smin(body, _leg(P, [(7.2, 0.5, 73.0), (11.0, 4.5, 66.5), (12.0, 12.5, 72.5)], [2.6, 2.1, 1.8]), 1.4)
    body = smin(body, sd_ellipsoid(P, (12.0, 14.0, 73.5), (1.9, 1.9, 2.4)), 0.8)
    # Left arm lowered holding the reins
    body = smin(body, _leg(P, [(-7.2, 0.5, 73.0), (-9.5, 3.5, 63.5), (-4.0, 11.5, 58.5)], [2.5, 2.1, 1.8]), 1.4)
    body = smin(body, sd_ellipsoid(P, (-3.4, 12.8, 58.5), (1.8, 2.0, 1.7)), 0.8)
    # Reins from the left hand to the bit
    reins = smin(sd_round_cone(P, (-3.4, 13.5, 58.5), (-4.2, 44.0, 59.5), 0.55, 0.55),
                 sd_round_cone(P, (-3.0, 13.5, 58.5), (4.2, 44.0, 59.5), 0.55, 0.55), 0.3)
    # Coronation mantle: cape from the shoulders flaring back over the croup
    cape_cone = sd_round_cone(P, (0.0, -0.5, 73.5), (0.0, -8.0, 49.0), 7.9, 11.8)
    cape = np.abs(cape_cone) - 1.3                              # thin draped shell
    cape = smax(cape, P[:, 1] + 0.5, 1.0)                       # back half + sides only
    cape = smax(cape, -(P[:, 2] - 47.5), 0.8)                   # hem above the saddle cloth
    folds = 0.55 * np.sin(np.arctan2(P[:, 0], -(P[:, 1] + 1.5)) * 9.0)
    cape = cape + folds * np.clip((72.0 - P[:, 2]) / 20.0, 0.0, 1.0)
    king = smin(smin(body, cape, 2.0), reins, 0.4)

    d = smin(smin(horse, deco, 1.2), king, 1.6)
    # Keep everything above the bronze base cap (flat hoof soles)
    d = np.maximum(d, -(P[:, 2] - 0.02))
    return d.astype(np.float32)


# =============================================================================
# 3. Surface Nets polygonisation (vectorised) + smoothing + projection
# =============================================================================


def _grad(sdf, P, h=0.25):
    ex = np.array([h, 0, 0], np.float32)
    ey = np.array([0, h, 0], np.float32)
    ez = np.array([0, 0, h], np.float32)
    g = np.stack([sdf(P + ex) - sdf(P - ex), sdf(P + ey) - sdf(P - ey), sdf(P + ez) - sdf(P - ez)], axis=1) / (2 * h)
    return g


def surface_nets(sdf, bmin, bmax, step):
    bmin = np.asarray(bmin, np.float32)
    bmax = np.asarray(bmax, np.float32)
    n = np.ceil((bmax - bmin) / step).astype(int) + 1
    xs = [bmin[a] + np.arange(n[a], dtype=np.float32) * step for a in range(3)]
    G = np.stack(np.meshgrid(*xs, indexing="ij"), axis=-1).reshape(-1, 3)
    D = np.empty(G.shape[0], np.float32)
    CH = 400000
    for i in range(0, G.shape[0], CH):
        D[i:i + CH] = sdf(G[i:i + CH])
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
        m = (d1 < 0) != (d2 < 0)
        t = np.where(m, d1 / np.where(m, d1 - d2, 1.0), 0.0)
        p1 = np.asarray(o1, np.float32)
        p2 = np.asarray(o2, np.float32)
        acc += m[..., None] * (p1 + t[..., None] * (p2 - p1))
        num += m
    idx = np.argwhere(active)
    verts = (idx.astype(np.float32) + acc[active] / np.maximum(num[active], 1)[:, None]) * step + bmin
    vid = -np.ones(cs, np.int64)
    vid[active] = np.arange(idx.shape[0])

    quads = []
    for ax in range(3):
        b, c = [a for a in range(3) if a != ax]
        # edges along ax from grid point g to g+e_ax, with g[b], g[c] in 1..n-2
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[ax] = slice(0, n[ax] - 1)
        sl1[ax] = slice(1, n[ax])
        for a2 in (b, c):
            sl0[a2] = slice(1, n[a2] - 1)
            sl1[a2] = slice(1, n[a2] - 1)
        e0 = inside[tuple(sl0)]
        e1 = inside[tuple(sl1)]
        sc = np.argwhere(e0 != e1)
        if sc.shape[0] == 0:
            continue
        g = sc.copy()
        g[:, b] += 1
        g[:, c] += 1
        cells = []
        for db, dc in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            q = g.copy()
            q[:, b] += db
            q[:, c] += dc
            cells.append(vid[q[:, 0], q[:, 1], q[:, 2]])
        Q = np.stack(cells, axis=1)
        Q = Q[np.all(Q >= 0, axis=1)]
        quads.append(Q)
    Q = np.concatenate(quads, axis=0)
    # split along the shorter diagonal
    d02 = np.sum((verts[Q[:, 0]] - verts[Q[:, 2]]) ** 2, axis=1)
    d13 = np.sum((verts[Q[:, 1]] - verts[Q[:, 3]]) ** 2, axis=1)
    use02 = d02 <= d13
    T = np.concatenate([
        np.where(use02[:, None], Q[:, [0, 1, 2]], Q[:, [0, 1, 3]]),
        np.where(use02[:, None], Q[:, [0, 2, 3]], Q[:, [1, 2, 3]]),
    ], axis=0)
    return verts, T


def taubin_smooth(V, T, iters=4, lam=0.5, mu=-0.53):
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], axis=0)
    E = np.concatenate([E, E[:, ::-1]], axis=0)
    deg = np.bincount(E[:, 0], minlength=V.shape[0]).astype(np.float32)
    for _ in range(iters):
        for f in (lam, mu):
            s = np.zeros_like(V)
            np.add.at(s, E[:, 0], V[E[:, 1]])
            avg = s / np.maximum(deg, 1)[:, None]
            V = V + f * (avg - V)
    return V


def project_to_surface(sdf, V, iters=3, max_step=0.6):
    V0 = V.copy()
    for _ in range(iters):
        d = sdf(V)
        g = _grad(sdf, V)
        gl2 = np.maximum(np.sum(g * g, axis=1), 1e-2)
        dv = (d / gl2)[:, None] * g
        ln = np.linalg.norm(dv, axis=1, keepdims=True)
        V = V - dv * np.minimum(1.0, max_step / np.maximum(ln, 1e-9))
    far = np.linalg.norm(V - V0, axis=1) > 2.0 * max_step
    V[far] = V0[far]
    return V


def sdf_ao(sdf, V, N):
    ao = np.ones(V.shape[0], np.float32)
    w = 0.55
    for dist in (1.2, 2.5, 5.0, 10.0):
        d = sdf(V + N * dist)
        ao -= w * np.clip((dist - d) / dist, 0.0, 1.0)
        w *= 0.5
    return np.clip(ao, 0.35, 1.0)


# =============================================================================
# 4. Builder integration
# =============================================================================


def _emit_clustered(m, V, N, T, AO, material, tex_scale, texels_per_unit=1.4, sector_id=2):
    """Splits a mesh into 6 dominant-axis clusters with planar lightmap patches -> SmoothMeshes."""
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    fn_avg = N[T[:, 0]] + N[T[:, 1]] + N[T[:, 2]]
    ax = np.argmax(np.abs(fn_avg), axis=1)
    sg = np.sign(fn_avg[np.arange(T.shape[0]), ax])
    cid = ax * 2 + (sg > 0)
    _ = fn
    mat_r = resolve_material(material)
    n_tris = 0
    for c in range(6):
        Tc = T[cid == c]
        if Tc.shape[0] == 0:
            continue
        used, inv = np.unique(Tc.ravel(), return_inverse=True)
        Tl = inv.reshape(-1, 3).astype(np.int32)
        Pc = V[used]
        Nc = N[used]
        a = c // 2
        u_ax, v_ax = [k for k in range(3) if k != a]
        uv = np.stack([Pc[:, u_ax], -Pc[:, v_ax]], axis=1) / tex_scale
        pu, pv = Pc[:, u_ax], Pc[:, v_ax]
        eu = max(1e-3, float(pu.max() - pu.min()))
        ev = max(1e-3, float(pv.max() - pv.min()))
        luv = np.stack([(pu - pu.min()) / eu, (pv - pv.min()) / ev], axis=1)
        K = int(np.clip(math.ceil(max(eu, ev) * texels_per_unit / 8.0), 3, 24))
        m.smooth_meshes.append(SmoothMesh(
            positions=Pc.astype(np.float32),
            normals=Nc.astype(np.float32),
            uvs=uv.astype(np.float32),
            lm_uvs_norm=np.clip(luv, 0.0, 1.0).astype(np.float32),
            colors=np.full((Pc.shape[0], 4), 255, np.uint8),
            tris=Tl,
            material=mat_r,
            lm_patch_tiles=K,
            unlit=False,
            alpha_blend=False,
            vertex_ao=AO[used].astype(np.float32),
            vertex_haze=np.zeros(Pc.shape[0], np.float32),
            sector_id=sector_id,
        ))
        n_tris += Tl.shape[0]
    return n_tris


_STATUE_CACHE: dict = {}


def build_statue_mesh(step: float = 0.8):
    key = round(step, 3)
    if key in _STATUE_CACHE:
        return _STATUE_CACHE[key]
    V, T = surface_nets(statue_sdf, (-19.0, -43.0, -1.0), (19.0, 52.0, 96.0), step)
    V = taubin_smooth(V, T, iters=3)
    V = project_to_surface(statue_sdf, V, iters=3, max_step=0.6 * step)
    V[:, 2] = np.maximum(V[:, 2], 0.0)
    G = _grad(statue_sdf, V)
    N = G / np.maximum(np.linalg.norm(G, axis=1, keepdims=True), 1e-6)
    # Orient every triangle along the SDF normal, then drop slivers & folded triangles whose geometric normal
    # disagrees with any of its vertex normals (they would read as CCW in LUMP_DRAWINDICES).
    cr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    flip = np.sum(cr * (N[T[:, 0]] + N[T[:, 1]] + N[T[:, 2]]), axis=1) < 0.0
    T = np.where(flip[:, None], T[:, [0, 2, 1]], T)
    cr = np.where(flip[:, None], -cr, cr)
    ok = np.sum(cr * cr, axis=1) > 4e-3
    for k in range(3):
        ok &= np.sum(cr * N[T[:, k]], axis=1) > 0.0
    T = T[ok]
    AO = sdf_ao(statue_sdf, V, N)
    _STATUE_CACHE[key] = (V, N, T, AO)
    return V, N, T, AO


def add_st_stephen_statue(m, cx: float, cy: float, z0: float, facing: str = "-y", step: float = 0.8,
                          material: str = "budavar_bronze_patina") -> dict:
    """Places the sculpted bronze equestrian statue + double-cross staff on top of the pedestal at (cx, cy, z0)."""
    V, N, T, AO = build_statue_mesh(step)
    if facing == "-y":      # rotate 180 deg about Z: local (x, y) -> world (-x, -y)
        R = np.array([[-1, 0, 0], [0, -1, 0], [0, 0, 1]], np.float32)
    elif facing == "+y":
        R = np.eye(3, dtype=np.float32)
    elif facing == "+x":    # local forward +y -> world +x
        R = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]], np.float32)
    else:                   # "-x"
        R = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], np.float32)
    Vw = V @ R.T + np.array([cx, cy, z0], np.float32)
    Nw = N @ R.T
    n_tris = _emit_clustered(m, Vw, Nw, T, AO, material, tex_scale=48.0, texels_per_unit=1.5,
                             sector_id=m.current_sector)

    # Apostolic double-cross staff held in the right hand (local x=12, y=14)
    hand = np.array([12.0, 14.0, 0.0], np.float32) @ R.T
    sx, sy = cx + float(hand[0]), cy + float(hand[1])
    m.add_revolved_mesh(sx, sy, [(0.0, z0 + 47.0), (0.95, z0 + 47.5), (0.85, z0 + 108.0), (1.3, z0 + 109.0),
                                 (0.0, z0 + 111.0)], material, segments=10, uv_scale=48.0, lm_patch_tiles=3)
    # Cross bars span across the rider (local x axis) — lower bar wide, upper bar short
    lat = np.abs(np.array([1.0, 0.0, 0.0], np.float32) @ R.T)
    for zc, half in ((z0 + 97.0, 6.5), (z0 + 103.5, 4.2)):
        hx = half * lat[0] + 0.7 * (1 - lat[0])
        hy = half * lat[1] + 0.7 * (1 - lat[1])
        m.add_detail_box(sx - hx, sy - hy, zc - 0.8, sx + hx, sy + hy, zc + 0.8, material,
                         visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    return {"verts": int(V.shape[0]), "tris": int(n_tris)}


# =============================================================================
# 5. Real 3D displaced relief panels (Stróbl neo-Romanesque reliefs)
# =============================================================================


def _box_blur(a, r):
    if r <= 0:
        return a
    p = np.pad(a, r, mode="edge")
    c = np.cumsum(np.cumsum(p, 0), 1)
    c = np.pad(c, ((1, 0), (1, 0)))
    k = 2 * r + 1
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


_RELIEF_H: dict = {}


def _relief_height(res_u, res_v):
    key = (res_u, res_v)
    if key in _RELIEF_H:
        return _RELIEF_H[key]
    src = sorted(glob.glob(os.path.join(ARTIFACT_DIR, "strobl_relief_panel*.jpg")))[-1]
    img = Image.open(src).convert("L")
    w, h = img.size
    cw = min(w, h * 2)
    ch = min(h, cw // 2)
    img = img.crop(((w - cw) // 2, (h - ch) // 2, (w - cw) // 2 + cw, (h - ch) // 2 + ch))
    L = np.asarray(img.resize((res_u * 4, res_v * 4), Image.Resampling.LANCZOS), np.float32) / 255.0
    lo, hi = np.percentile(L, 3), np.percentile(L, 97)
    L = np.clip((L - lo) / max(1e-3, hi - lo), 0.0, 1.0)
    H = 0.65 * _box_blur(L, 10) + 0.35 * _box_blur(L, 2)
    H = (H - H.min()) / max(1e-6, H.max() - H.min())
    Hs = np.asarray(Image.fromarray((H * 255).astype(np.uint8)).resize((res_u + 1, res_v + 1), Image.Resampling.BILINEAR), np.float32) / 255.0
    # Fade to 0 at the panel border so the relief meets its frame cleanly
    uu = np.linspace(0, 1, res_u + 1)[None, :]
    vv = np.linspace(0, 1, res_v + 1)[:, None]
    edge = np.clip(np.minimum(np.minimum(uu, 1 - uu) * res_u, np.minimum(vv, 1 - vv) * res_v) / 2.0, 0.0, 1.0)
    Hs = Hs * edge
    _RELIEF_H[key] = Hs
    return Hs


def add_relief_panel(m, face: str, pos_fixed: float, u_min: float, u_max: float, z_min: float, z_max: float,
                     depth: float = 2.6, base_off: float = 0.35, res_u: int = 84, res_v: int = 42,
                     material: str = "budavar_strobl_relief") -> int:
    """Heightfield-displaced relief on a pedestal face ('nx','px','ny','py'); image reads correctly from outside."""
    H = _relief_height(res_u, res_v)  # rows: top (v=0) -> bottom
    s = np.linspace(0.0, 1.0, res_u + 1)[None, :].repeat(res_v + 1, 0)       # left -> right as seen by viewer
    t = np.linspace(1.0, 0.0, res_v + 1)[:, None].repeat(res_u + 1, 1)       # row 0 = top
    z = z_min + t * (z_max - z_min)
    out = base_off + depth * H
    if face == "ny":
        X, Y, nrm = u_min + s * (u_max - u_min), pos_fixed - out, (0.0, -1.0, 0.0)
    elif face == "py":
        X, Y, nrm = u_max - s * (u_max - u_min), pos_fixed + out, (0.0, 1.0, 0.0)
    elif face == "nx":
        Y, X, nrm = u_max - s * (u_max - u_min), pos_fixed - out, (-1.0, 0.0, 0.0)
    elif face == "px":
        Y, X, nrm = u_min + s * (u_max - u_min), pos_fixed + out, (1.0, 0.0, 0.0)
    else:
        raise ValueError(face)
    if np.ndim(X) == 0:
        X = np.full_like(z, X)
    if np.ndim(Y) == 0:
        Y = np.full_like(z, Y)
    P = np.stack([X, Y, z], axis=-1).reshape(-1, 3).astype(np.float32)
    # Normals from the displaced grid (central differences)
    Pg = P.reshape(res_v + 1, res_u + 1, 3)
    du = np.gradient(Pg, axis=1)
    dv = np.gradient(Pg, axis=0)
    Nn = np.cross(du, dv).reshape(-1, 3)
    o = np.asarray(nrm, np.float32)
    Nn = Nn * np.sign(np.sum(Nn * o, axis=1, keepdims=True) + 1e-9)
    Nn = Nn / np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-6)
    uv = np.stack([s.ravel(), 1.0 - t.ravel()], axis=1).astype(np.float32)
    # Cavity AO from the height map (recesses darker)
    Hb = _box_blur(H, 3)
    ao = np.clip(1.0 - 1.6 * np.maximum(Hb - H, 0.0), 0.45, 1.0).ravel().astype(np.float32)
    ii, jj = np.meshgrid(np.arange(res_v), np.arange(res_u), indexing="ij")
    v00 = (ii * (res_u + 1) + jj).ravel()
    v01 = v00 + 1
    v10 = v00 + res_u + 1
    v11 = v10 + 1
    T = np.concatenate([np.stack([v00, v10, v11], 1), np.stack([v00, v11, v01], 1)]).astype(np.int32)
    m.smooth_meshes.append(SmoothMesh(
        positions=P, normals=Nn.astype(np.float32), uvs=uv, lm_uvs_norm=np.stack([s.ravel(), t.ravel()], 1).astype(np.float32),
        colors=np.full((P.shape[0], 4), 255, np.uint8), tris=T, material=resolve_material(material),
        lm_patch_tiles=int(np.clip(math.ceil(max(u_max - u_min, z_max - z_min) * 1.6 / 8.0), 4, 24)),
        vertex_ao=ao, vertex_haze=np.zeros(P.shape[0], np.float32), sector_id=m.current_sector,
    ))
    return int(T.shape[0])


if __name__ == "__main__":
    import time
    t0 = time.time()
    V, N, T, AO = build_statue_mesh(0.8)
    print(f"statue: {V.shape[0]} verts, {T.shape[0]} tris, bbox {V.min(0)} .. {V.max(0)}, {time.time() - t0:.1f}s")
