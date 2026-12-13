#!/usr/bin/env python3
"""
High-detail SDF + Surface Nets sculpted 3D statues for all playable sectors of mp_budavar
(Sectors 1–6; strictly excluding Sector 0 out-of-bounds).

Reuses the proven SDF + Surface Nets + Taubin smoothing + clamped SDF re-projection +
analytic gradient normal + SDF cone AO pipeline from statue_szent_istvan.py, enhanced with:
  * Strict sliver (|cross|^2 < 4e-3) and vertex-normal fold (dot(face_n, v_n) <= 0.05) rejection
  * Exact reflection-safe mirroring (x -> -x, nx -> -nx, reversed winding tris[:, [0, 2, 1]])
  * 6 dominant-normal cluster emission with planar lm_uvs_norm in [0.04, 0.96]^2 and
    automatic spatial chunking to V <= 9000 & T <= 8500 per SmoothMesh.

Public builders:
  1. add_arpad_chieftain_statue      — Sector 2 Schulek Staircase twin Magyar Chieftains
  2. add_turul_monument_statue       — Sector 4 Buda Castle Turul + Sword of Attila + Coat of Arms
  3. add_lion_gate_guardian_lion     — Sector 5 Oroszlános-kapu twin Fadrusz Guardian Lions
  4. add_matthias_fountain_sculptures — Sector 5 Mátyás kútja crag, King Matthias, Stag, Ilonka & Hound
  5. add_baroque_urn_revolved        — Sector 4 Habsburg Gate 16-segment Neo-Baroque stone finial urns

All meshes are purely visual SmoothMeshes (non-colliding); collision stays handled by the
pedestals and player-clip brushes in each sector module.
"""
from __future__ import annotations

import math
from typing import Callable

import numpy as np

from d3dbsp_compiler import SmoothMesh, resolve_material
from statue_szent_istvan import (
    _grad,
    _leg,
    _len,
    project_to_surface,
    sd_capped_cyl_z,
    sd_ellipsoid,
    sd_round_box,
    sd_round_cone,
    sd_sphere,
    sdf_ao,
    smax,
    smin,
    surface_nets,
    taubin_smooth,
)

# =============================================================================
# 0. Shared SDF & Mesh Pipeline Helpers
# =============================================================================

_MESH_CACHE: dict = {}


def _rot_mat_z(yaw_deg: float) -> np.ndarray:
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)


def _facing_matrix(facing: str | float) -> np.ndarray:
    """Right-handed Z rotation mapping local +Y (forward) to world facing direction."""
    if isinstance(facing, (int, float)):
        return _rot_mat_z(float(facing))
    f = str(facing).strip().lower()
    if f == "+y":
        return np.eye(3, dtype=np.float32)
    if f == "-y":
        return np.array([[-1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    if f == "+x":
        return np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    if f == "-x":
        return np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    if f in ("-x/-y", "-y/-x"):
        return _rot_mat_z(135.0)
    if f in ("-x/+y", "+y/-x"):
        return _rot_mat_z(45.0)
    if f in ("+x/-y", "-y/+x"):
        return _rot_mat_z(-135.0)
    if f in ("+x/+y", "+y/+x"):
        return _rot_mat_z(-45.0)
    raise ValueError(f"Unsupported facing '{facing}'")


def _transform_local_p(P: np.ndarray, origin, yaw_deg: float = 0.0, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> np.ndarray:
    """Transforms world-local points P into a tilted/rotated sub-part coordinate frame."""
    q = P - np.asarray(origin, dtype=np.float32)
    if yaw_deg:
        rz = math.radians(-yaw_deg)
        c, s = math.cos(rz), math.sin(rz)
        x = c * q[:, 0] - s * q[:, 1]
        y = s * q[:, 0] + c * q[:, 1]
        q = np.stack([x, y, q[:, 2]], axis=1)
    if pitch_deg:
        rx = math.radians(-pitch_deg)
        c, s = math.cos(rx), math.sin(rx)
        y = c * q[:, 1] - s * q[:, 2]
        z = s * q[:, 1] + c * q[:, 2]
        q = np.stack([q[:, 0], y, z], axis=1)
    if roll_deg:
        ry = math.radians(-roll_deg)
        c, s = math.cos(ry), math.sin(ry)
        x = c * q[:, 0] + s * q[:, 2]
        z = -s * q[:, 0] + c * q[:, 2]
        q = np.stack([x, q[:, 1], z], axis=1)
    return q.astype(np.float32)


def sd_ellipsoid_rot(P: np.ndarray, c, r, yaw_deg: float = 0.0, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> np.ndarray:
    q = _transform_local_p(P, c, yaw_deg=yaw_deg, pitch_deg=pitch_deg, roll_deg=roll_deg)
    return sd_ellipsoid(q, (0.0, 0.0, 0.0), r)


def sd_round_box_rot(P: np.ndarray, c, half, rad: float, yaw_deg: float = 0.0, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> np.ndarray:
    q = _transform_local_p(P, c, yaw_deg=yaw_deg, pitch_deg=pitch_deg, roll_deg=roll_deg)
    return sd_round_box(q, (0.0, 0.0, 0.0), half, rad)


def sd_torus_z(P: np.ndarray, c, R: float, r: float) -> np.ndarray:
    q = P - np.asarray(c, dtype=np.float32)
    qx = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - float(R)
    return np.sqrt(qx * qx + q[:, 2] ** 2) - float(r)


def _polygonise_sdf(
    cache_key: tuple,
    sdf: Callable[[np.ndarray], np.ndarray],
    bmin: tuple[float, float, float],
    bmax: tuple[float, float, float],
    step: float,
    clamp_z_min: float | None = 0.0,
    smooth_iters: int = 3,
    proj_iters: int = 3,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Cached Surface Nets + Taubin smoothing + clamped SDF re-projection +
    analytic SDF gradient normals + strict sliver/fold triangle filtering + SDF cone AO.
    """
    if cache_key in _MESH_CACHE:
        return _MESH_CACHE[cache_key]

    V, T = surface_nets(sdf, bmin, bmax, float(step))
    if T.shape[0] == 0:
        empty_v = np.zeros((0, 3), np.float32)
        empty_t = np.zeros((0, 3), np.int32)
        empty_a = np.zeros((0,), np.float32)
        return empty_v, empty_v, empty_t, empty_a

    V = taubin_smooth(V, T, iters=smooth_iters)
    V = project_to_surface(sdf, V, iters=proj_iters, max_step=0.6 * float(step))
    if clamp_z_min is not None:
        V[:, 2] = np.maximum(V[:, 2], float(clamp_z_min))

    grad_h = max(0.15, min(0.30, 0.25 * float(step)))
    G = _grad(sdf, V, h=grad_h)
    gn = np.linalg.norm(G, axis=1, keepdims=True)
    N = G / np.maximum(gn, 1e-6)
    bad_n = (~np.isfinite(N).all(axis=1)) | (gn[:, 0] < 1e-5)
    if np.any(bad_n):
        N[bad_n] = np.array([0.0, 0.0, 1.0], dtype=np.float32)

    # Orient every triangle by its averaged SDF gradient normal
    cr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    flip = np.sum(cr * (N[T[:, 0]] + N[T[:, 1]] + N[T[:, 2]]), axis=1) < 0.0
    T = np.where(flip[:, None], T[:, [0, 2, 1]], T)
    cr = np.where(flip[:, None], -cr, cr)

    # Drop degenerate slivers (|cross|^2 < 4e-3) and folded triangles (dot(face_n, v_n) <= 0.05)
    cr2 = np.sum(cr * cr, axis=1)
    ok = (cr2 >= 4e-3) & np.isfinite(cr2)
    face_n = cr / np.maximum(np.sqrt(np.maximum(cr2, 0.0)), 1e-9)[:, None]
    for k in range(3):
        ok &= np.sum(face_n * N[T[:, k]], axis=1) > 0.05
    T = T[ok]

    # Compact to referenced vertices only
    used, inv = np.unique(T.ravel(), return_inverse=True)
    V = V[used].astype(np.float32)
    N = N[used].astype(np.float32)
    T = inv.reshape(-1, 3).astype(np.int32)
    AO = sdf_ao(sdf, V, N).astype(np.float32)

    result = (V, N, T, AO)
    _MESH_CACHE[cache_key] = result
    return result


def _split_cluster_chunks(
    V: np.ndarray,
    Tc: np.ndarray,
    u_ax: int,
    v_ax: int,
    max_verts: int = 9000,
    max_tris: int = 8500,
) -> list[np.ndarray]:
    """Splits a cluster's triangles spatially so every chunk satisfies V <= max_verts and T <= max_tris."""
    if Tc.shape[0] == 0:
        return []
    n_u = int(np.unique(Tc.ravel()).shape[0])
    if Tc.shape[0] <= max_tris and n_u <= max_verts:
        return [Tc]

    # Sort by centroid along the cluster's wider planar axis and bisect cleanly
    cent = (V[Tc[:, 0]] + V[Tc[:, 1]] + V[Tc[:, 2]]) * (1.0 / 3.0)
    span_u = float(cent[:, u_ax].max() - cent[:, u_ax].min())
    span_v = float(cent[:, v_ax].max() - cent[:, v_ax].min())
    split_ax = u_ax if span_u >= span_v else v_ax
    order = np.argsort(cent[:, split_ax], kind="mergesort")
    Ts = Tc[order]
    mid = Ts.shape[0] // 2
    if mid <= 0 or mid >= Ts.shape[0]:
        return [Ts]
    return (
        _split_cluster_chunks(V, Ts[:mid], u_ax, v_ax, max_verts, max_tris)
        + _split_cluster_chunks(V, Ts[mid:], u_ax, v_ax, max_verts, max_tris)
    )


def _emit_clustered_chunked(
    m,
    V: np.ndarray,
    N: np.ndarray,
    T: np.ndarray,
    AO: np.ndarray,
    material: str,
    tex_scale: float = 48.0,
    texels_per_unit: float = 1.5,
    max_verts: int = 9000,
    max_tris: int = 8500,
    sector_id: int | None = None,
) -> dict[str, int]:
    """
    Splits a mesh into 6 dominant-normal clusters, chunks each cluster to V <= 9000 & T <= 8500,
    projects planar lightmap UVs strictly into [0.04, 0.96]^2, and appends SmoothMeshes.
    """
    if T.shape[0] == 0:
        return {"verts": 0, "tris": 0, "meshes": 0}

    fn_avg = N[T[:, 0]] + N[T[:, 1]] + N[T[:, 2]]
    ax = np.argmax(np.abs(fn_avg), axis=1)
    sg = np.sign(fn_avg[np.arange(T.shape[0]), ax])
    cid = ax * 2 + (sg > 0)

    mat_r = resolve_material(material)
    sec = m.current_sector if sector_id is None else int(sector_id)
    total_v = 0
    total_t = 0
    n_meshes = 0

    for c in range(6):
        Tc = T[cid == c]
        if Tc.shape[0] == 0:
            continue
        a = c // 2
        u_ax, v_ax = [k for k in range(3) if k != a]
        chunks = _split_cluster_chunks(V, Tc, u_ax, v_ax, max_verts=max_verts, max_tris=max_tris)
        for chunk_T in chunks:
            used, inv = np.unique(chunk_T.ravel(), return_inverse=True)
            Tl = inv.reshape(-1, 3).astype(np.int32)
            Pc = V[used].astype(np.float32)
            Nc = N[used].astype(np.float32)
            AOc = AO[used].astype(np.float32)

            uv = np.stack([Pc[:, u_ax], -Pc[:, v_ax]], axis=1) / float(tex_scale)
            pu, pv = Pc[:, u_ax], Pc[:, v_ax]
            eu = max(1e-3, float(pu.max() - pu.min()))
            ev = max(1e-3, float(pv.max() - pv.min()))
            lu = 0.04 + 0.92 * ((pu - float(pu.min())) / eu)
            lv = 0.04 + 0.92 * ((pv - float(pv.min())) / ev)
            luv = np.clip(np.stack([lu, lv], axis=1), 0.04, 0.96).astype(np.float32)

            K = int(np.clip(math.ceil(max(eu, ev) * texels_per_unit / 8.0), 3, 24))
            m.smooth_meshes.append(SmoothMesh(
                positions=Pc,
                normals=Nc,
                uvs=uv.astype(np.float32),
                lm_uvs_norm=luv,
                colors=np.full((Pc.shape[0], 4), 255, np.uint8),
                tris=Tl,
                material=mat_r,
                lm_patch_tiles=K,
                unlit=False,
                alpha_blend=False,
                vertex_ao=AOc,
                vertex_haze=np.zeros(Pc.shape[0], np.float32),
                sector_id=sec,
            ))
            total_v += int(Pc.shape[0])
            total_t += int(Tl.shape[0])
            n_meshes += 1

    return {"verts": total_v, "tris": total_t, "meshes": n_meshes}


def _place_sdf_mesh(
    m,
    V: np.ndarray,
    N: np.ndarray,
    T: np.ndarray,
    AO: np.ndarray,
    cx: float,
    cy: float,
    z_base: float,
    facing: str | float,
    mirror: bool,
    material: str,
    tex_scale: float = 48.0,
    texels_per_unit: float = 1.5,
) -> dict[str, int]:
    """Transforms a cached local SDF mesh (with reflection-safe mirroring) and emits SmoothMeshes."""
    Vl = V.copy()
    Nl = N.copy()
    Tl = T.copy()
    if mirror:
        Vl[:, 0] = -Vl[:, 0]
        Nl[:, 0] = -Nl[:, 0]
        Tl = Tl[:, [0, 2, 1]]

    R = _facing_matrix(facing)
    Vw = (Vl @ R.T + np.array([cx, cy, z_base], dtype=np.float32)).astype(np.float32)
    Nw = (Nl @ R.T).astype(np.float32)
    return _emit_clustered_chunked(
        m, Vw, Nw, Tl, AO, material=material, tex_scale=tex_scale, texels_per_unit=texels_per_unit
    )


def _add_revolved_safe(
    m,
    cx: float,
    cy: float,
    profile_rz: list[tuple[float, float]],
    material: str,
    segments: int = 16,
    uv_scale: float = 48.0,
    lm_patch_tiles: int = 4,
    cap_bottom: bool = False,
    cap_top: bool = False,
    ao_fn: Callable[[np.ndarray, np.ndarray], np.ndarray] | None = None,
) -> dict[str, int]:
    """Calls m.add_revolved_mesh and clamps lm_uvs_norm safely into [0.04, 0.96]^2."""
    before = len(m.smooth_meshes)
    m.add_revolved_mesh(
        cx, cy, profile_rz, material,
        segments=segments,
        uv_scale=uv_scale,
        lm_patch_tiles=lm_patch_tiles,
        cap_bottom=cap_bottom,
        cap_top=cap_top,
    )
    if len(m.smooth_meshes) == before:
        return {"verts": 0, "tris": 0, "meshes": 0}
    sm = m.smooth_meshes[-1]
    sm.lm_uvs_norm = np.clip(0.04 + 0.92 * sm.lm_uvs_norm, 0.04, 0.96).astype(np.float32)
    if ao_fn is not None:
        sm.vertex_ao = np.clip(ao_fn(sm.positions, sm.normals), 0.35, 1.0).astype(np.float32)
    return {"verts": int(sm.positions.shape[0]), "tris": int(sm.tris.shape[0]), "meshes": 1}


# =============================================================================
# 1. ÁRPÁD CHIEFTAIN WARRIOR (Sector 2 Schulek Staircase Twin Guards)
# =============================================================================


def _arpad_chieftain_sdf(P: np.ndarray) -> np.ndarray:
    """
    Heroic standing Magyar tribal chieftain (~66u tall, local +Y = front, +X = right, Z = 0..66).
    All thin shells (cloak, kite shield) are >= 2.6u thick (>= 2.6 * step at step=1.0).
    """
    P = P.astype(np.float32)

    # Rocky stepped bronze base mound sitting flush on plinth (Z = 0..4)
    base = sd_ellipsoid(P, (0.0, 0.2, 1.4), (11.2, 9.6, 3.0))
    base = smin(base, sd_ellipsoid(P, (-3.0, 3.0, 1.6), (5.5, 5.0, 2.4)), 1.5)

    # Muscular striding legs & riding boots (left foot planted slightly forward, right braced back)
    leg_l = _leg(
        P,
        [(-4.2, 2.2, 2.0), (-4.0, 1.8, 12.0), (-4.2, 1.5, 22.0), (-3.8, 0.5, 31.0)],
        [3.1, 2.5, 3.0, 3.6],
        k=1.2,
    )
    boot_l = sd_ellipsoid(P, (-4.2, 4.4, 2.4), (2.7, 4.3, 2.3))
    cuff_l = sd_capped_cyl_z(P, (-4.0, 1.8, 14.0), 3.0, 1.4)
    leg_l = smin(smin(leg_l, boot_l, 1.0), cuff_l, 0.8)

    leg_r = _leg(
        P,
        [(4.4, -1.6, 2.0), (4.2, -1.2, 12.0), (4.2, -0.5, 22.0), (3.8, 0.2, 31.0)],
        [3.1, 2.5, 3.0, 3.6],
        k=1.2,
    )
    boot_r = sd_ellipsoid(P, (4.6, 0.8, 2.4), (2.7, 4.3, 2.3))
    cuff_r = sd_capped_cyl_z(P, (4.2, -1.2, 14.0), 3.0, 1.4)
    leg_r = smin(smin(leg_r, boot_r, 1.0), cuff_r, 0.8)

    legs = smin(leg_l, leg_r, 1.8)

    # Knee-length belted armored lamellar kaftan/tunic skirt with vertical folds (Z = 16..34)
    ang_sk = np.arctan2(P[:, 0], P[:, 1] + 1e-4)
    fold_sk = 0.55 * np.sin(ang_sk * 9.0) * np.clip((33.0 - P[:, 2]) / 14.0, 0.0, 1.0)
    skirt = sd_round_cone(P, (0.0, 0.2, 33.5), (0.0, 0.0, 17.5), 7.2, 9.8) + fold_sk
    skirt = smax(skirt, -(P[:, 2] - 16.5), 0.9)

    # Broad torso & layered lamellar chest armor (Z = 31..49)
    pelvis = sd_ellipsoid(P, (0.0, 0.2, 32.0), (7.6, 5.8, 5.2))
    torso = sd_ellipsoid(P, (0.0, 0.4, 41.2), (8.2, 6.0, 9.5))
    chest = sd_ellipsoid(P, (0.0, 2.2, 43.5), (7.4, 4.6, 5.6))
    # Horizontal lamellar armor bands across upper chest
    lam_rip = 0.28 * np.sin(P[:, 2] * 2.4) * np.clip(1.0 - np.abs(P[:, 2] - 41.0) / 7.5, 0.0, 1.0)
    body = smin(smin(pelvis, torso, 2.5), chest, 2.2) + lam_rip

    # Thick Magyar studded waist belt, sash & hanging bronze straps (veretes öv)
    belt = sd_torus_z(P, (0.0, 0.4, 33.6), 7.3, 1.45)
    buckle = sd_round_box(P, (0.0, 6.9, 33.6), (2.2, 1.3, 1.9), 0.5)
    sash_drop = sd_round_cone(P, (2.2, 6.4, 32.5), (3.0, 7.6, 22.0), 1.35, 1.0)
    body = smin(body, smin(smin(belt, buckle, 0.5), sash_drop, 0.6), 0.8)

    # Broad armored shoulders & fur mantle collar (Z = 45.5..49.5, leaving bearded face clear)
    for sx in (-1.0, 1.0):
        body = smin(body, sd_ellipsoid(P, (sx * 8.2, 0.2, 46.8), (4.0, 4.4, 3.5)), 1.8)
    collar = sd_torus_z(P, (0.0, 0.0, 47.6), 5.8, 1.65)
    body = smin(body, collar, 1.3)

    # Sweeping draped nomadic cloak behind shoulders (shell half-thickness 1.55 -> 3.1u >= 3.1*step!)
    cloak_cone = sd_round_cone(P, (0.0, -1.6, 48.0), (0.0, -4.6, 7.0), 8.2, 12.2)
    cloak = np.abs(cloak_cone) - 1.55
    # Restrict to back + wrapping sides, flared above rocky base
    cloak = smax(cloak, P[:, 1] - 1.2, 1.2)
    cloak = smax(cloak, -(P[:, 2] - 5.5), 1.0)
    cloak = smax(cloak, P[:, 2] - 49.2, 1.0)
    ang_cl = np.arctan2(P[:, 0], -(P[:, 1] + 1.0))
    cl_folds = 0.72 * np.sin(ang_cl * 7.0) * np.clip((46.0 - P[:, 2]) / 26.0, 0.0, 1.0)
    cloak = cloak + cl_folds
    # Thick shoulder cape join
    cape_top = sd_ellipsoid(P, (0.0, -3.5, 46.8), (9.4, 5.2, 3.8))
    cloak = smin(cloak, cape_top, 1.8)

    # Neck, bearded proud Magyar face, mustache & cheekguards (Z = 49..59)
    neck = sd_round_cone(P, (0.0, 0.6, 48.5), (0.0, 0.8, 53.0), 3.1, 2.7)
    skull = sd_ellipsoid(P, (0.0, 1.1, 56.2), (3.8, 4.3, 4.8))
    brow = sd_round_box(P, (0.0, 4.4, 57.2), (2.7, 1.2, 0.9), 0.45)
    nose = sd_round_cone(P, (0.0, 4.8, 57.0), (0.0, 5.8, 55.1), 0.75, 0.85)
    beard = sd_ellipsoid(P, (0.0, 3.7, 52.2), (3.0, 2.4, 3.5))
    beard_tip = sd_round_cone(P, (0.0, 4.4, 52.0), (0.0, 4.8, 48.8), 2.1, 1.1)
    mustache_l = sd_round_cone(P, (-0.4, 5.3, 54.4), (-3.1, 4.4, 53.2), 0.9, 0.65)
    mustache_r = sd_round_cone(P, (0.4, 5.3, 54.4), (3.1, 4.4, 53.2), 0.9, 0.65)
    head = smin(smin(skull, brow, 0.7), nose, 0.5)
    head = smin(head, smin(beard, beard_tip, 0.8), 1.0)
    head = smin(head, smin(mustache_l, mustache_r, 0.4), 0.5)
    for sx in (-1.0, 1.0):
        # Carved eye sockets
        head = smax(head, -sd_sphere(P, (sx * 1.55, 5.1, 56.6), 0.8), 0.35)
        # Helmet cheekguards + rear neck aventail
        head = smin(head, sd_round_box(P, (sx * 3.7, 1.6, 54.0), (1.0, 1.9, 2.6), 0.55), 0.6)
    aventail = sd_round_cone(P, (0.0, -1.8, 56.2), (0.0, -2.8, 50.8), 4.0, 4.9)
    aventail = smax(aventail, P[:, 1] - 0.5, 0.8)
    head = smin(head, aventail, 0.9)

    # Pointed conical Magyar spangenhelm helmet + brow band + ribs + horsehair plume finial (Z = 56..66.5)
    helm_band = sd_torus_z(P, (0.0, 1.0, 58.2), 4.05, 0.95)
    helm_cone = sd_round_cone(P, (0.0, 1.0, 58.0), (0.0, 0.8, 64.2), 4.2, 1.1)
    helm_nasal = sd_round_box(P, (0.0, 5.2, 57.1), (0.65, 0.65, 1.5), 0.25)
    helm_finial = sd_round_cone(P, (0.0, 0.8, 63.5), (0.0, 0.7, 66.2), 1.1, 0.85)
    plume = _leg(
        P,
        [(0.0, 0.6, 65.5), (0.0, -2.5, 65.8), (0.0, -5.6, 62.0), (0.0, -6.5, 56.5)],
        [1.15, 1.45, 1.55, 1.0],
        k=0.9,
    )
    helmet = smin(smin(smin(helm_band, helm_cone, 0.7), helm_nasal, 0.4), helm_finial, 0.5)
    helmet = smin(helmet, plume, 0.7)
    head = smin(smin(neck, head, 1.1), helmet, 0.8)

    # Left arm bracing almond kite-shield in front (-X / +Y)
    arm_l = _leg(
        P,
        [(-8.2, 0.3, 46.8), (-10.2, 3.2, 38.2), (-6.8, 7.6, 33.8)],
        [2.9, 2.4, 2.2],
        k=1.2,
    )
    hand_l = sd_ellipsoid(P, (-5.8, 8.6, 33.4), (2.0, 2.0, 2.1))
    arm_l = smin(arm_l, hand_l, 0.8)

    # Embossed Almond Kite-Shield resting in front (+Y, Z = 7..41, thickness >= 2.8u)
    # Tapered almond profile: wide rounded upper body tapering to bottom point at Z = 7
    sh_c = np.array([-1.6, 9.2, 26.5], dtype=np.float32)
    qsh = P - sh_c
    # Slight backward tilt at top for natural warrior stance
    qsh_y = qsh[:, 1] + 0.08 * qsh[:, 2]
    # Almond width narrows smoothly below z_rel = +2
    t_almond = np.clip((qsh[:, 2] + 19.5) / 22.0, 0.14, 1.0)
    w_sh = 6.9 * np.sqrt(t_almond)
    # Slight convex bow across shield face
    bow_y = qsh_y + 1.1 * (qsh[:, 0] / 7.0) ** 2
    # Almond silhouette in (x, z)
    sh_ell = np.sqrt((qsh[:, 0] / np.maximum(w_sh, 0.8)) ** 2 + ((qsh[:, 2] - 1.5) / 16.5) ** 2) - 1.0
    sh_xz = sh_ell * np.minimum(w_sh, 10.0)
    sh_thick = np.abs(bow_y) - 1.45  # full thickness 2.9u >= 2.9*step
    shield_plate = smax(sh_xz, sh_thick, 0.65)
    # Raised outer rim molding along the almond perimeter
    rim_ring = smax(np.abs(sh_xz + 0.7) - 0.85, np.abs(bow_y - 0.55) - 1.4, 0.45)
    # Embossed central boss (umbo) + heraldic cross ribs on front face
    boss = sd_ellipsoid(P, (-1.6, 10.8, 29.2), (2.4, 1.8, 2.4))
    cross_v = sd_round_box(P, (-1.6, 10.3, 25.5), (0.95, 1.1, 11.5), 0.45)
    cross_h = sd_round_box(P, (-1.6, 10.5, 29.2), (5.2, 1.1, 0.95), 0.45)
    cross_h = smax(cross_h, sh_xz + 0.5, 0.4)
    cross_v = smax(cross_v, sh_xz + 0.5, 0.4)
    shield = smin(shield_plate, rim_ring, 0.45)
    shield = smin(shield, smin(boss, smin(cross_v, cross_h, 0.35), 0.45), 0.5)

    # Right arm gripping the tall battle spear at local (+9.8, +4.2, 42.5)
    arm_r = _leg(
        P,
        [(8.2, 0.3, 46.8), (11.2, 1.2, 38.2), (9.8, 4.2, 42.2)],
        [2.9, 2.4, 2.1],
        k=1.2,
    )
    hand_r = sd_ellipsoid(P, (9.8, 4.2, 42.5), (2.1, 2.2, 2.3))
    arm_r = smin(arm_r, hand_r, 0.8)

    warrior = smin(smin(smin(base, legs, 1.6), skirt, 1.6), body, 1.8)
    warrior = smin(warrior, cloak, 1.6)
    warrior = smin(warrior, head, 1.2)
    warrior = smin(smin(warrior, arm_l, 1.4), arm_r, 1.4)
    d = smin(warrior, shield, 0.9)

    # Flat plinth contact at z = 0
    d = np.maximum(d, -(P[:, 2] - 0.02))
    return d.astype(np.float32)


def add_arpad_chieftain_statue(
    m,
    cx: float,
    cy: float,
    z_base: float,
    facing: str = "-y",
    mirror: bool = False,
    step: float = 1.0,
    material: str = "budavar_bronze_patina",
) -> dict[str, int]:
    """
    Places a heroic SDF-sculpted Árpád Chieftain Warrior (~66u tall, Z_base..Z_base+66)
    with kite shield, conical spangenhelm, cloak, and tall revolved battle spear (to Z_base+78).
    """
    key = ("arpad_chieftain", round(float(step), 3))
    V, N, T, AO = _polygonise_sdf(
        key,
        _arpad_chieftain_sdf,
        (-14.5, -13.0, -1.0),
        (14.5, 13.5, 68.5),
        step=float(step),
        clamp_z_min=0.0,
    )
    stats = _place_sdf_mesh(
        m, V, N, T, AO, cx, cy, z_base, facing=facing, mirror=mirror,
        material=material, tex_scale=40.0, texels_per_unit=1.5,
    )

    # Revolved battle spear gripped in right hand (local (+9.8, +4.2), mirrored to (-9.8, +4.2))
    sx_loc = -9.8 if mirror else 9.8
    R = _facing_matrix(facing)
    hand_w = np.array([sx_loc, 4.2, 0.0], dtype=np.float32) @ R.T
    spx = float(cx) + float(hand_w[0])
    spy = float(cy) + float(hand_w[1])

    # Wooden/dark-oak tapered spear shaft with intermediate rings & grip collar (Z_base+1 .. Z_base+62)
    shaft_prof = [
        (0.0,  z_base + 1.0),
        (1.30, z_base + 2.4),
        (1.08, z_base + 6.0),
        (1.08, z_base + 20.0),
        (1.08, z_base + 34.0),
        (1.28, z_base + 39.5),
        (1.28, z_base + 45.0),
        (1.08, z_base + 47.0),
        (1.08, z_base + 58.0),
        (1.35, z_base + 62.0),
    ]
    st_shaft = _add_revolved_safe(
        m, spx, spy, shaft_prof, material="budavar_dark_oak",
        segments=10, uv_scale=32.0, lm_patch_tiles=3,
    )
    # Bronze socket collar + sculpted leaf-shaped spearhead (Z_base+62 .. Z_base+78)
    head_prof = [
        (1.30, z_base + 62.0),
        (1.65, z_base + 63.6),
        (1.15, z_base + 65.5),
        (2.45, z_base + 69.5),
        (1.90, z_base + 73.5),
        (0.0,  z_base + 78.0),
    ]
    st_head = _add_revolved_safe(
        m, spx, spy, head_prof, material=material,
        segments=10, uv_scale=24.0, lm_patch_tiles=3,
    )

    return {
        "verts": stats["verts"] + st_shaft["verts"] + st_head["verts"],
        "tris": stats["tris"] + st_shaft["tris"] + st_head["tris"],
        "meshes": stats["meshes"] + st_shaft["meshes"] + st_head["meshes"],
    }


# =============================================================================
# 2. BUDA CASTLE TURUL MONUMENT (Sector 4 — Donáth 1905 Turul + Sword + Arms)
# =============================================================================


def _turul_raptor_sdf(P: np.ndarray) -> np.ndarray:
    """
    Gyula Donáth's iconic 1905 Buda Castle Turul mythical falcon (local +Y = East/forward,
    ±X = outstretched wing span -62..+62, Z = 0..66 -> world Z = 162..228).
    Uses X-symmetry folding for wings, legs, talons, and tail feathers for speed & crisp symmetry.
    """
    P = P.astype(np.float32)
    Ps = P.copy()
    Ps[:, 0] = np.abs(P[:, 0])  # symmetric half-space x >= 0

    # 1. Sculpted bronze perch orb & molded cornice base ring (Z = 0..13)
    base_ring = sd_capped_cyl_z(P, (0.0, 0.0, 2.0), 14.2, 2.0)
    base_mould = sd_torus_z(P, (0.0, 0.0, 3.8), 12.8, 1.6)
    orb = sd_ellipsoid(P, (0.0, 0.0, 6.2), (13.0, 13.0, 6.8))
    perch = smin(smin(base_ring, base_mould, 0.8), orb, 1.5)

    # 2. Muscular perched raptor body & puffed feathered breast (Z = 11..47)
    torso = sd_round_cone(P, (0.0, -5.5, 18.0), (0.0, 5.5, 39.0), 9.6, 11.2)
    breast = sd_ellipsoid(P, (0.0, 9.8, 34.0), (9.4, 7.6, 10.5))
    # Subtle sculpted layered breast plumage ripples
    plumage = 0.22 * np.sin(P[:, 2] * 1.45 + 0.5 * np.cos(P[:, 0] * 0.7)) * np.clip(
        (P[:, 1] - 4.0) / 8.0, 0.0, 1.0
    ) * np.clip(1.0 - np.abs(P[:, 2] - 33.0) / 14.0, 0.0, 1.0)
    back = sd_ellipsoid(P, (0.0, -3.5, 31.0), (9.8, 8.8, 11.5))
    sh_hump = sd_ellipsoid(Ps, (8.5, 2.5, 39.5), (5.2, 6.4, 5.8))
    body = smin(smin(smin(torso, breast, 3.0), back, 3.0), sh_hump, 2.8) + plumage

    # 3. Strong taloned legs & curving claws gripping perch orb + Sword of Attila (Z = 7..25)
    thigh = sd_round_cone(Ps, (6.2, 1.5, 24.5), (5.8, 3.5, 16.5), 4.6, 3.0)
    tarsus = sd_round_cone(Ps, (5.8, 3.5, 16.5), (5.6, 5.2, 11.2), 2.8, 2.1)
    # 3 forward gripping talons + rear hallux (each radius >= 1.35 -> diameter >= 2.7u > 2.5*step)
    t1 = sd_round_cone(Ps, (5.6, 5.2, 11.0), (4.4, 10.2, 8.2), 1.5, 1.15)
    t2 = sd_round_cone(Ps, (5.6, 5.2, 11.0), (6.0, 11.0, 7.8), 1.55, 1.15)
    t3 = sd_round_cone(Ps, (5.6, 5.2, 11.0), (7.8, 9.6, 8.2), 1.45, 1.15)
    hallux = sd_round_cone(Ps, (5.6, 5.2, 11.0), (5.4, 1.2, 8.5), 1.45, 1.15)
    legs = smin(smin(thigh, tarsus, 1.4), smin(smin(t1, t2, 0.6), smin(t3, hallux, 0.6), 0.6), 0.9)

    # 4. Sweeping fanned tail feathers descending behind (-Y, Z = 4..23)
    tail = sd_round_cone(P, (0.0, -9.0, 18.0), (0.0, -23.5, 5.5), 4.5, 2.2)
    for tx, ty_tip, tz_tip in (
        (3.6, -23.0, 6.2),
        (7.2, -21.5, 7.6),
        (10.6, -19.2, 9.5),
    ):
        tf = sd_round_cone(Ps, (tx * 0.42, -9.2, 18.2), (tx, ty_tip, tz_tip), 3.1, 1.95)
        tail = smin(tail, tf, 0.9)

    # 5. Fierce crowned eagle head looking East (+Y, Z = 42..58)
    neck = sd_round_cone(P, (0.0, 6.0, 40.5), (0.0, 9.8, 49.5), 6.2, 4.4)
    skull = sd_ellipsoid(P, (0.0, 11.2, 51.2), (4.6, 5.8, 4.5))
    brow = sd_round_box(P, (0.0, 14.5, 52.8), (3.8, 2.4, 1.15), 0.55)
    # Dramatic hooked raptor beak curving forward & down
    beak_u = sd_round_cone(P, (0.0, 15.2, 51.6), (0.0, 21.8, 49.8), 2.55, 1.35)
    beak_tip = sd_round_cone(P, (0.0, 21.4, 49.9), (0.0, 22.8, 46.8), 1.35, 0.85)
    beak_l = sd_round_cone(P, (0.0, 14.8, 49.2), (0.0, 19.2, 48.2), 1.9, 1.1)
    head = smin(smin(skull, brow, 0.9), smin(smin(beak_u, beak_tip, 0.5), beak_l, 0.6), 0.8)
    # Deep carved eye sockets
    head = smax(head, -sd_sphere(Ps, (4.0, 13.5, 51.6), 1.15), 0.4)
    # Hungarian crown crest atop the eagle's head (Z = 54.5..58.5)
    crown_band = sd_torus_z(P, (0.0, 10.6, 55.2), 3.1, 0.95)
    crown_dome = sd_ellipsoid(P, (0.0, 10.6, 56.2), (3.0, 3.0, 2.0))
    crown_cross = sd_round_cone(P, (0.0, 10.6, 57.6), (0.4, 10.6, 60.2), 0.75, 0.65)
    crown = smin(smin(crown_band, crown_dome, 0.5), crown_cross, 0.4)
    head = smin(smin(neck, head, 1.6), crown, 0.5)

    # 6. Dramatic outstretched arched wings (X_abs = 8..62, Z up to 66 -> world Z = 228!)
    # Structural wing arm: shoulder -> elbow -> high arched wrist -> outer pinion
    wing_arm = _leg(
        Ps,
        [(8.5, 2.0, 39.0), (22.0, -1.5, 47.0), (38.0, 2.5, 57.5), (53.5, -1.5, 61.5)],
        [5.6, 4.6, 3.8, 2.4],
        k=2.0,
    )
    # Thick sculptural covert web connecting the wing arm smoothly to the feather roots
    covert1 = sd_ellipsoid_rot(Ps, (21.0, -4.5, 40.5), (14.5, 3.2, 8.8), yaw_deg=-10.0, roll_deg=-22.0)
    covert2 = sd_ellipsoid_rot(Ps, (38.5, -3.5, 48.5), (14.0, 2.8, 8.2), yaw_deg=-12.0, roll_deg=-24.0)
    wing = smin(smin(wing_arm, covert1, 2.4), covert2, 2.4)

    # 8 Distinct Layered Primary & Secondary Flight-Feather Blades per wing
    # Every feather has radius >= 1.45 -> thickness >= 2.9u (>= 2.7*step at step=1.05 -> ZERO holes!)
    feathers = [
        # (root_xyz, tip_xyz, r_root, r_tip)
        # 4 Outer Primary Pinion Feathers sweeping up & outward to X=62, Z=66
        ((47.5, -1.5, 59.5), (61.8, -5.5, 65.5), 2.5, 1.45),
        ((43.0, -2.5, 55.5), (60.2, -9.2, 57.8), 2.6, 1.45),
        ((38.5, -3.5, 51.0), (56.5, -12.2, 49.5), 2.7, 1.45),
        ((33.5, -4.5, 46.5), (50.8, -14.0, 41.5), 2.8, 1.45),
        # 4 Inner Secondary Flight Feathers fanning downward along trailing edge
        ((28.0, -5.2, 42.5), (43.0, -14.8, 34.0), 2.9, 1.50),
        ((22.5, -5.8, 39.0), (34.5, -15.2, 28.0), 3.0, 1.50),
        ((17.0, -6.2, 36.0), (26.2, -15.0, 23.5), 3.1, 1.55),
        ((12.0, -6.4, 33.5), (18.2, -14.2, 20.5), 3.1, 1.55),
    ]
    for p0, p1, r0, r1 in feathers:
        f_blade = sd_round_cone(Ps, p0, p1, r0, r1)
        wing = smin(wing, f_blade, 1.1)

    d = smin(perch, legs, 1.2)
    d = smin(d, body, 1.8)
    d = smin(d, tail, 1.6)
    d = smin(d, head, 1.5)
    d = smin(d, wing, 2.2)

    # Flat contact on cornice top (z = 0)
    d = np.maximum(d, -(P[:, 2] - 0.02))
    return d.astype(np.float32)


def _sword_of_attila_sdf(P: np.ndarray) -> np.ndarray:
    """
    Sculpted 3D Sword of Attila gripped horizontally across the Turul's talons (local +Y = East).
    Pommel at Y = -24, curved crossguard at Y = -12, tapered blade pointing East to Y = +33.
    """
    P = P.astype(np.float32)
    z0 = 8.8

    # Faceted teardrop/spherical pommel & ribbed grip
    pommel = sd_ellipsoid(P, (0.0, -25.0, z0), (2.7, 3.1, 2.7))
    grip = sd_round_cone(P, (0.0, -22.6, z0), (0.0, -13.2, z0), 1.45, 1.55)
    grip_rings = 0.22 * np.sin(P[:, 1] * 2.8) * np.clip(1.0 - np.abs(P[:, 1] + 18.0) / 4.2, 0.0, 1.0)
    grip = grip + grip_rings

    # Swept curved Magyar crossguard / quillons spanning X = -9.5..+9.5
    Ps = P.copy()
    Ps[:, 0] = np.abs(P[:, 0])
    guard_arm = sd_round_cone(Ps, (0.0, -12.8, z0), (9.0, -10.8, z0), 1.85, 1.45)
    guard_knob = sd_sphere(Ps, (9.4, -10.6, z0), 1.8)
    guard = smin(guard_arm, guard_knob, 0.5)

    # Tapered double-edged blade (Y = -12.2..+33.0) with fuller & sharp diamond section
    t_b = np.clip((P[:, 1] + 12.2) / 45.2, 0.0, 1.0)
    half_w = 2.65 * (1.0 - 0.58 * t_b ** 1.35)
    half_z = 1.55 * (1.0 - 0.35 * t_b)
    # Diamond blade bevel in (x, z)
    bx = np.abs(P[:, 0]) / np.maximum(half_w, 0.5)
    bz = np.abs(P[:, 2] - z0) / np.maximum(half_z, 0.5)
    blade_cs = (bx + bz - 1.0) * np.minimum(half_w, half_z) * 0.72
    # Cap length smoothly at tip Y = +33 and hilt Y = -12.2
    blade_y = np.maximum(-(P[:, 1] + 12.2), P[:, 1] - 33.2)
    blade = smax(blade_cs, blade_y, 0.5)
    # Reinforce tip cleanly so it stays > 1.8*step near tip before rounding to a point
    tip_cone = sd_round_cone(P, (0.0, 26.0, z0), (0.0, 33.5, z0), 1.7, 0.95)
    blade = smin(blade, tip_cone, 0.6)

    d = smin(smin(pommel, grip, 0.5), guard, 0.6)
    d = smin(d, blade, 0.6)
    return d.astype(np.float32)


def _hungarian_coat_of_arms_sdf(P: np.ndarray) -> np.ndarray:
    """
    Sculpted 3D Hungarian Coat-of-Arms heraldic relief shield + Holy Crown for the Turul
    pedestal West face.
    Local space:
      x in [0.0, 4.0]  -> protrudes outward (-X in world when mapped to X = 860 - x)
      y in [-16, +16]  -> horizontal width across pedestal (32u, Y = -414..-382)
      z in [0, 40]     -> vertical height (40u, Z = 92..132)
    """
    P = P.astype(np.float32)

    # Baroque pointed heater shield body (z = 2..30, y = -13.5..+13.5, protrudes x = 0..2.4)
    z_rel = P[:, 2] - 16.0  # -14..+14
    t_tip = np.clip((z_rel + 14.0) / 17.0, 0.08, 1.0)
    w_sh = 13.0 * np.sqrt(t_tip)
    # Subtle Baroque scroll pinch near top
    w_sh = w_sh * (1.0 + 0.06 * np.sin(z_rel * 0.4))
    sh_y = np.abs(P[:, 1]) - w_sh
    sh_z = np.maximum(-(P[:, 2] - 2.2), P[:, 2] - 29.8)
    # Rounded shield perimeter
    sh_2d = smax(sh_y, sh_z, 2.0)
    # Convex front face protruding to x = 2.3
    shield_slab = smax(sh_2d, np.maximum(-P[:, 0], P[:, 0] - 2.25), 0.45)

    # Raised Baroque border frame rim (x = 0..3.35)
    rim = smax(np.abs(sh_2d + 1.0) - 1.05, np.maximum(-P[:, 0], P[:, 0] - 3.35), 0.35)
    # Central vertical partition ridge dividing dexter (Árpád stripes) & sinister (Double Cross)
    part_bar = sd_round_box(P, (2.3, 0.0, 16.0), (1.1, 0.75, 13.0), 0.3)
    part_bar = smax(part_bar, sh_2d + 0.4, 0.3)

    # Dexter half (Y < 0): 4 proud raised Árpád horizontal bars!
    stripes = np.full(P.shape[0], 1e4, dtype=np.float32)
    for zs in (7.8, 13.4, 19.0, 24.6):
        bar = sd_round_box(P, (2.4, -6.8, zs), (1.15, 6.2, 1.45), 0.35)
        bar = smax(bar, P[:, 1] + 0.4, 0.3)
        bar = smax(bar, sh_2d + 1.0, 0.35)
        stripes = np.minimum(stripes, bar)

    # Sinister half (Y > 0): Triple Hills (Hármashalom) + Apostolic Double Cross (Kettős kereszt)!
    hill_c = sd_ellipsoid(P, (2.4, 6.5, 8.2), (1.35, 3.0, 4.2))
    hill_l = sd_ellipsoid(P, (2.3, 3.2, 6.8), (1.25, 2.4, 3.2))
    hill_r = sd_ellipsoid(P, (2.3, 9.8, 6.8), (1.25, 2.4, 3.2))
    hills = smin(smin(hill_c, hill_l, 0.7), hill_r, 0.7)
    hills = smax(hills, -(P[:, 1] - 0.5), 0.3)
    hills = smax(hills, sh_2d + 1.0, 0.35)

    cross_stem = sd_round_box(P, (2.55, 6.5, 19.2), (1.15, 0.85, 7.6), 0.3)
    cross_lo = sd_round_box(P, (2.55, 6.5, 18.0), (1.15, 4.2, 0.85), 0.3)
    cross_hi = sd_round_box(P, (2.55, 6.5, 22.8), (1.15, 3.0, 0.85), 0.3)
    double_cross = smin(smin(cross_stem, cross_lo, 0.25), cross_hi, 0.25)

    # Holy Crown of Hungary resting atop the shield (Z = 29.5..39.5)
    cr_band = sd_round_box(P, (2.2, 0.0, 31.6), (1.55, 6.4, 1.8), 0.65)
    cr_dome = sd_ellipsoid(P, (2.0, 0.0, 33.4), (1.9, 5.8, 3.4))
    cr_dome = smax(cr_dome, -(P[:, 2] - 31.5), 0.4)
    cr_cross_v = sd_round_cone(P, (2.2, 0.0, 36.2), (2.2, 0.6, 39.5), 0.75, 0.65)
    cr_cross_h = sd_round_cone(P, (2.2, -1.6, 38.2), (2.2, 2.1, 37.7), 0.65, 0.65)
    crown = smin(smin(cr_band, cr_dome, 0.6), smin(cr_cross_v, cr_cross_h, 0.3), 0.4)

    d = smin(shield_slab, rim, 0.4)
    d = smin(d, part_bar, 0.3)
    d = smin(d, stripes, 0.3)
    d = smin(d, smin(hills, double_cross, 0.4), 0.35)
    d = smin(d, crown, 0.5)

    # Keep strictly inside [0.0, 4.0] protrusion depth
    d = np.maximum(d, -(P[:, 0] - 0.02))
    return d.astype(np.float32)


def add_turul_monument_statue(
    m,
    cx: float,
    cy: float,
    z_base: float,
    step: float = 1.05,
    facing: str = "+x",
    material: str = "budavar_bronze_patina",
    with_relief: bool = True,
) -> dict[str, int]:
    """
    Places the sculpted 3D Buda Castle Turul bronze falcon (wings spanning Y ±62, Z up to z_base+66),
    its horizontal Sword of Attila in wrought iron, and the sculpted 3D Hungarian Coat-of-Arms
    relief shield on the West pedestal face (X = 856..860, Y = -414..-382, Z = 92..132).
    """
    # 1. Turul bronze sculpture
    key_t = ("turul_raptor", round(float(step), 3))
    Vt, Nt, Tt, AOt = _polygonise_sdf(
        key_t,
        _turul_raptor_sdf,
        (-64.5, -26.5, -1.0),
        (64.5, 25.0, 68.5),
        step=float(step),
        clamp_z_min=0.0,
    )
    st_turul = _place_sdf_mesh(
        m, Vt, Nt, Tt, AOt, cx, cy, z_base, facing=facing, mirror=False,
        material=material, tex_scale=48.0, texels_per_unit=1.4,
    )

    # 2. Sword of Attila in contrasting wrought iron gripped horizontally in the talons
    sword_step = max(0.65, min(0.80, 0.75 * float(step)))
    key_s = ("turul_sword_attila", round(sword_step, 3))
    Vs, Ns, Ts, AOs = _polygonise_sdf(
        key_s,
        _sword_of_attila_sdf,
        (-12.0, -29.0, 4.0),
        (12.0, 36.0, 14.0),
        step=sword_step,
        clamp_z_min=None,
    )
    st_sword = _place_sdf_mesh(
        m, Vs, Ns, Ts, AOs, cx, cy, z_base, facing=facing, mirror=False,
        material="budavar_wrought_iron", tex_scale=24.0, texels_per_unit=1.6,
    )

    # 3. Sculpted 3D Hungarian Coat-of-Arms relief shield on West pedestal face (X=856..860)
    st_arms = {"verts": 0, "tris": 0, "meshes": 0}
    if with_relief:
        arms_step = max(0.65, min(0.85, 0.78 * float(step)))
        key_a = ("hungarian_coat_of_arms", round(arms_step, 3))
        Va, Na, Ta, AOa = _polygonise_sdf(
            key_a,
            _hungarian_coat_of_arms_sdf,
            (-0.5, -16.0, -0.5),
            (4.5, 16.0, 40.5),
            step=arms_step,
            clamp_z_min=None,
        )
        # Rotate 180 deg around Z so local +X protrudes West (-X) from shaft wall X = cx - 26 (= 860.0)
        # Local Y -> -Y (still symmetric in frame; keep Árpád stripes on viewer's left = North +Y?
        # Wait: viewer stands at X < 856 looking East (+X): viewer's left is +Y, viewer's right is -Y!
        # Under R(-y) = diag(-1, -1, 1), local -Y (Árpád stripes) maps to world +Y (viewer's left = heraldic dexter)!
        # Exact heraldic correctness!
        shaft_west_x = float(cx) - 26.0  # 886 - 26 = 860.0
        st_arms = _place_sdf_mesh(
            m, Va, Na, Ta, AOa, shaft_west_x, cy, float(z_base) - 70.0,  # 162 - 70 = 92.0
            facing="-y", mirror=False,
            material="budavar_trim_limestone", tex_scale=32.0, texels_per_unit=1.8,
        )

    return {
        "verts": st_turul["verts"] + st_sword["verts"] + st_arms["verts"],
        "tris": st_turul["tris"] + st_sword["tris"] + st_arms["tris"],
        "meshes": st_turul["meshes"] + st_sword["meshes"] + st_arms["meshes"],
    }


# =============================================================================
# 3. OROSZLÁNOS-KAPU GUARDIAN LIONS (Sector 5 — Fadrusz 1901 Crouching Lions)
# =============================================================================


def _guardian_lion_sdf(P: np.ndarray) -> np.ndarray:
    """
    János Fadrusz's iconic 1901 Buda Castle Lion Gate Guardian Lion (close-up museum grade).
    Local space: +Y = North (forward), +X = inward toward arch center for West Lion (mirrored for East).
    Strictly fits pedestal cap: X in [-18, +18], Y in [-20, +22.5], Z in [0, 39.2].
    """
    P = P.astype(np.float32)

    # Subtle carved stone plinth pad meeting the pedestal cap cleanly (Z = 0..2.2, Y <= 21.0)
    plinth = sd_round_box(P, (0.0, 1.0, 1.1), (13.6, 19.2, 1.15), 0.7)

    # Muscular reclining haunches, narrow feline loin & deep broad chest
    pelvis = sd_ellipsoid(P, (0.0, -11.8, 10.6), (8.6, 7.6, 7.8))
    loin = sd_ellipsoid(P, (0.0, -4.8, 10.4), (6.9, 7.2, 7.2))
    ribcage = sd_ellipsoid(P, (0.0, 3.2, 13.4), (8.6, 9.2, 8.8))
    # Subtle ribcage texture & dorsal spine furrow
    ribs = 0.25 * np.sin(P[:, 1] * 1.65) * np.clip(1.0 - np.abs(P[:, 1] - 1.5) / 6.5, 0.0, 1.0) * np.clip(
        (np.abs(P[:, 0]) - 4.0) / 4.0, 0.0, 1.0
    )
    torso = smin(smin(pelvis, loin, 3.2), ribcage, 3.2) + ribs

    # Raised feline shoulder blades (scapulae) & muscular tucked hind thighs + paws
    for sx in (-1.0, 1.0):
        # Shoulder blades
        torso = smin(torso, sd_ellipsoid(P, (sx * 5.8, 6.2, 19.2), (4.2, 5.2, 4.6)), 2.2)
        # Muscular haunch thigh + tucked shin + hind paw
        haunch = sd_ellipsoid(P, (sx * 7.8, -11.5, 9.8), (4.4, 6.6, 5.8))
        shin = sd_round_cone(P, (sx * 9.2, -13.5, 7.2), (sx * 9.4, -4.5, 4.2), 3.3, 2.5)
        hpaw = sd_ellipsoid(P, (sx * 9.0, -1.6, 3.0), (2.7, 3.4, 2.0))
        torso = smin(torso, smin(smin(haunch, shin, 1.6), hpaw, 1.0), 2.0)

    # Curling lion tail wrapping around outer (-X) flank onto the plinth with bushy tuft
    tail = _leg(
        P,
        [
            (0.0, -18.0, 10.2),
            (-5.2, -18.8, 7.0),
            (-10.8, -16.8, 4.2),
            (-12.6, -11.2, 3.2),
            (-12.4, -5.2, 3.2),
            (-11.2, -1.2, 3.4),
        ],
        [1.9, 1.6, 1.45, 1.35, 1.3, 1.45],
        k=1.1,
    )
    tail_tuft = sd_ellipsoid_rot(P, (-10.6, 0.5, 3.5), (2.0, 3.0, 1.8), yaw_deg=-25.0)
    tail = smin(tail, tail_tuft, 0.8)

    # Two proud extended forelegs & sculpted paw knuckles resting on front pedestal lip (+Y)
    forelegs = np.full(P.shape[0], 1e4, dtype=np.float32)
    for sx in (-1.0, 1.0):
        fl_arm = _leg(
            P,
            [
                (sx * 6.4, 7.2, 15.2),
                (sx * 6.8, 10.6, 8.2),
                (sx * 6.4, 13.5, 4.6),
                (sx * 6.2, 17.8, 3.5),
            ],
            [4.0, 3.2, 2.7, 2.5],
            k=1.5,
        )
        paw_base = sd_ellipsoid(P, (sx * 6.2, 18.6, 3.2), (3.4, 3.1, 2.2))
        # 4 sculpted toe knuckles per paw (strictly <= Y +22.4)
        knuckles = np.full(P.shape[0], 1e4, dtype=np.float32)
        for ti, dx_t in enumerate((-2.0, -0.7, 0.7, 2.0)):
            dy_t = 0.50 if ti in (1, 2) else 0.0
            kn = sd_ellipsoid(P, (sx * 6.2 + dx_t, 20.4 + dy_t, 2.6), (0.95, 1.40, 1.35))
            knuckles = np.minimum(knuckles, kn)
        fl = smin(smin(fl_arm, paw_base, 1.2), knuckles, 0.5)
        forelegs = np.minimum(forelegs, fl)

    # Voluminous sculpted multi-lock wavy mane (layered scalloped SDF lobes around chest, shoulders & neck)
    mane = sd_ellipsoid(P, (0.0, 7.4, 23.0), (9.8, 8.4, 9.6))
    # Chest ruff extending down between the forelegs
    mane = smin(mane, sd_ellipsoid(P, (0.0, 11.2, 15.8), (6.4, 4.8, 6.2)), 2.2)
    # Shoulder cape sweeping back over the withers
    mane = smin(mane, sd_ellipsoid(P, (0.0, 1.6, 22.8), (9.0, 6.8, 6.8)), 2.5)
    # 18 sculpted overlapping wavy mane locks in 3 dramatic scalloped tiers
    lock_specs = [
        # Lower chest & shoulder mane locks
        (0.0, 13.2, 13.5, (2.6, 2.2, 3.8), 0.0, 15.0),
        (-4.5, 12.2, 15.5, (2.5, 2.4, 4.0), -18.0, 12.0),
        (4.5, 12.2, 15.5, (2.5, 2.4, 4.0), 18.0, 12.0),
        (-8.6, 8.2, 18.5, (2.6, 3.2, 4.6), -25.0, -10.0),
        (8.6, 8.2, 18.5, (2.6, 3.2, 4.6), 25.0, -10.0),
        (-8.8, 3.0, 19.5, (2.5, 3.6, 4.5), -15.0, -18.0),
        (8.8, 3.0, 19.5, (2.5, 3.6, 4.5), 15.0, -18.0),
        (-5.2, -1.5, 21.8, (2.8, 3.8, 3.8), -12.0, -25.0),
        (5.2, -1.5, 21.8, (2.8, 3.8, 3.8), 12.0, -25.0),
        (0.0, -2.5, 23.0, (3.2, 4.0, 3.8), 0.0, -28.0),
        # Upper crown ruff framing the lion's turned face
        (-7.6, 11.2, 24.2, (2.6, 3.0, 3.8), -18.0, 5.0),
        (8.4, 9.8, 24.2, (2.6, 3.0, 3.8), 22.0, 5.0),
        (-6.6, 9.2, 29.5, (2.8, 3.2, 3.6), -15.0, -12.0),
        (7.4, 8.2, 29.5, (2.8, 3.2, 3.6), 18.0, -12.0),
        (-3.6, 8.6, 33.4, (2.9, 3.4, 3.4), -8.0, -18.0),
        (4.4, 7.8, 33.4, (2.9, 3.4, 3.4), 12.0, -18.0),
        (0.4, 7.6, 34.8, (3.4, 3.8, 3.2), 4.0, -22.0),
        (0.2, 3.8, 31.0, (4.8, 4.4, 4.0), 0.0, -20.0),
    ]
    for lx, ly, lz, lrad, lyaw, lpit in lock_specs:
        mane = smin(mane, sd_ellipsoid_rot(P, (lx, ly, lz), lrad, yaw_deg=lyaw, pitch_deg=lpit), 1.35)

    # Noble expressive roaring/watchful lion head, turned subtly inward (+11 deg toward +X arch)
    Ph = _transform_local_p(P, (0.4, 11.8, 26.8), yaw_deg=11.0, pitch_deg=4.0)
    Phs = Ph.copy()
    Phs[:, 0] = np.abs(Ph[:, 0])

    cranium = sd_ellipsoid(Ph, (0.0, 0.2, 1.4), (5.2, 5.8, 5.0))
    brow = sd_round_box(Ph, (0.0, 4.4, 3.1), (4.2, 1.9, 1.25), 0.65)
    cheek = sd_ellipsoid(Phs, (4.2, 3.2, 0.2), (2.2, 3.0, 2.3))
    nose_bridge = sd_round_cone(Ph, (0.0, 4.2, 2.2), (0.0, 8.6, 0.7), 2.35, 1.95)
    nose_tip = sd_ellipsoid(Ph, (0.0, 9.2, 0.8), (1.7, 1.2, 1.25))
    # Plump leonine whisker pads flanking the muzzle
    whisker = sd_ellipsoid(Phs, (1.85, 7.8, -0.8), (2.1, 2.35, 1.8))
    # Strong bearded lower jaw slightly parted in a regal watchful snarl/roar
    lower_jaw = sd_round_cone(Ph, (0.0, 3.2, -2.5), (0.0, 7.8, -3.5), 2.8, 2.1)
    chin_tuft = sd_ellipsoid(Ph, (0.0, 7.6, -4.6), (2.0, 1.8, 1.6))
    # Rounded feline ears tucked into the upper mane
    ears = sd_ellipsoid(Phs, (4.6, 0.5, 5.4), (1.75, 1.35, 2.0))
    ear_hollow = sd_sphere(Phs, (4.8, 1.6, 5.4), 0.95)
    ears = smax(ears, -ear_hollow, 0.35)

    head = smin(smin(cranium, brow, 1.0), cheek, 1.1)
    head = smin(head, smin(nose_bridge, nose_tip, 0.6), 0.9)
    head = smin(head, whisker, 0.8)
    head = smin(head, smin(lower_jaw, chin_tuft, 0.7), 1.0)
    head = smin(head, ears, 0.7)
    # Carved expressive eye sockets + subtle eyeball spheres + parted mouth cavity
    head = smax(head, -sd_sphere(Phs, (2.6, 5.4, 2.2), 1.25), 0.45)
    head = smin(head, sd_sphere(Phs, (2.4, 5.0, 2.15), 0.75), 0.25)
    mouth_cut = sd_ellipsoid(Ph, (0.0, 7.4, -2.0), (2.3, 2.5, 1.05))
    head = smax(head, -mouth_cut, 0.35)

    d = smin(plinth, torso, 1.4)
    d = smin(d, tail, 1.1)
    d = smin(d, forelegs, 1.4)
    d = smin(d, mane, 2.0)
    d = smin(d, head, 1.4)

    # Flat contact on pedestal cap (z = 0)
    d = np.maximum(d, -(P[:, 2] - 0.02))
    return d.astype(np.float32)


def add_lion_gate_guardian_lion(
    m,
    cx: float,
    cy: float,
    z_base: float,
    facing: str = "+y",
    mirror: bool = False,
    step: float = 0.95,
    material: str = "budavar_soskut_stone",
) -> dict[str, int]:
    """
    Places a museum-grade SDF-sculpted Fadrusz Guardian Lion on an Oroszlános-kapu pedestal cap.
    Fits strictly inside cx±21, cy-21..cy+23, Z=z_base..z_base+40.
    Set mirror=True for the East Gate Lion so both lions turn subtly inward toward the arch!
    """
    key = ("lion_gate_lion", round(float(step), 3))
    V, N, T, AO = _polygonise_sdf(
        key,
        _guardian_lion_sdf,
        (-16.5, -21.0, -1.0),
        (16.5, 23.2, 39.5),
        step=float(step),
        clamp_z_min=0.0,
    )
    return _place_sdf_mesh(
        m, V, N, T, AO, cx, cy, z_base, facing=facing, mirror=mirror,
        material=material, tex_scale=36.0, texels_per_unit=1.6,
    )


# =============================================================================
# 4. MÁTYÁS KÚTJA — MATTHIAS FOUNTAIN HUNTING GROUP (Sector 5)
# =============================================================================


def _matthias_grotto_crag_sdf(P: np.ndarray) -> np.ndarray:
    """
    Organic sculpted Buda karst limestone rock grotto crag crowning Tier 2 (Z = 100..136).
    Local space centered at (620, -880, 100): X in [-18, +18.8], Y in [-24, +24], Z in [0, 36].
    Includes a flat rocky summit ledge at Z_local = 34 (world Z = 134) for King Matthias.
    """
    P = P.astype(np.float32)

    # Multi-boulder natural crag core tucked against palace wall (+X = 18.8 -> world 638.8 < 640)
    b_main = sd_ellipsoid(P, (3.5, 0.0, 15.5), (15.5, 21.2, 20.0))
    b_peak = sd_ellipsoid(P, (1.5, 0.0, 27.5), (12.8, 14.5, 10.8))
    b_south = sd_ellipsoid(P, (-3.0, -13.5, 11.5), (11.8, 10.8, 14.0))
    b_north = sd_ellipsoid(P, (-2.5, 13.0, 12.0), (11.8, 10.8, 14.5))
    b_front = sd_ellipsoid(P, (-8.5, -0.5, 10.5), (9.5, 15.0, 12.5))
    b_back = sd_round_box(P, (11.0, 0.0, 15.0), (7.5, 20.0, 15.0), 3.0)

    rock = smin(smin(b_main, b_peak, 4.0), smin(b_south, b_north, 4.0), 3.5)
    rock = smin(smin(rock, b_front, 3.5), b_back, 3.5)

    # Deterministic layered karst limestone strata & angular crag ledges (solid, zero pinholes)
    strata = (
        0.78 * np.sin(P[:, 2] * 0.42 + 0.35 * np.cos(P[:, 1] * 0.18))
        + 0.55 * np.sin(P[:, 1] * 0.24 - P[:, 0] * 0.22) * np.cos(P[:, 2] * 0.26)
        + 0.32 * np.cos(P[:, 0] * 0.48 + P[:, 1] * 0.36)
    )
    rock = rock + strata

    # Flat crag landing top at Z_local = 34.5 so King Matthias stands solidly
    rock = smax(rock, P[:, 2] - 34.8, 1.5)
    # Keep strictly inside palace wall (X_local <= 18.8 -> world X <= 638.8) & bottom at Z = 0
    rock = smax(rock, P[:, 0] - 18.8, 0.8)
    rock = np.maximum(rock, -(P[:, 2] - 0.02))
    return rock.astype(np.float32)


def _king_matthias_sdf(P: np.ndarray) -> np.ndarray:
    """
    Heroic Renaissance King Matthias Corvinus (~54u tall, local +Y = front, Z = 0..54.5).
    Athletic contrapposto stance in belted pleated tunic, plumed beret, billowing cloak,
    tall hunting boots, holding a sculpted 3D medieval crossbow.
    """
    P = P.astype(np.float32)

    # Low sculpted bronze rock pad under his boots
    pad = sd_ellipsoid(P, (0.0, 0.5, 1.4), (9.5, 8.5, 2.6))
    step_rock = sd_ellipsoid(P, (-3.6, 3.2, 2.4), (3.8, 4.0, 2.8))
    base = smin(pad, step_rock, 1.2)

    # Athletic contrapposto legs in tall cuffed Renaissance hunting boots (Z = 2..26)
    leg_l = _leg(
        P,
        [(-3.6, 3.4, 4.2), (-3.8, 4.2, 13.5), (-3.4, 2.0, 22.0), (-2.8, 0.4, 27.0)],
        [2.3, 2.1, 2.7, 3.2],
        k=1.1,
    )
    boot_l = sd_ellipsoid(P, (-3.6, 5.4, 4.4), (2.2, 3.5, 1.9))
    leg_r = _leg(
        P,
        [(3.8, -1.8, 2.0), (3.6, -1.2, 12.0), (3.4, -0.4, 20.5), (2.8, 0.0, 27.0)],
        [2.3, 2.1, 2.7, 3.2],
        k=1.1,
    )
    boot_r = sd_ellipsoid(P, (4.0, 0.4, 2.2), (2.2, 3.5, 1.9))
    legs = smin(smin(leg_l, boot_l, 0.9), smin(leg_r, boot_r, 0.9), 1.6)

    # Belted pleated Renaissance tunic / doublet (Z = 18..41)
    ang_t = np.arctan2(P[:, 0], P[:, 1] + 1e-4)
    pleats = 0.45 * np.sin(ang_t * 10.0) * np.clip((29.0 - P[:, 2]) / 10.0, 0.0, 1.0)
    tunic_skirt = sd_round_cone(P, (0.0, 0.2, 29.0), (0.0, 0.4, 19.0), 5.8, 7.8) + pleats
    tunic_skirt = smax(tunic_skirt, -(P[:, 2] - 18.2), 0.8)
    torso = sd_ellipsoid(P, (0.0, 0.5, 34.5), (6.4, 4.8, 7.6))
    chest = sd_ellipsoid(P, (0.0, 1.9, 36.6), (6.0, 3.8, 4.6))
    belt = sd_torus_z(P, (0.0, 0.5, 28.5), 5.8, 1.2)
    horn = sd_round_cone(P, (5.8, -0.5, 27.5), (6.8, -4.5, 21.5), 1.4, 2.3)  # hunting horn at hip
    body = smin(smin(tunic_skirt, torso, 2.0), chest, 1.8)
    body = smin(body, smin(belt, horn, 0.8), 0.7)
    for sx in (-1.0, 1.0):
        # Puffed Renaissance doublet shoulders
        body = smin(body, sd_ellipsoid(P, (sx * 6.8, 0.4, 39.2), (3.4, 3.5, 3.2)), 1.5)

    # Billowing hunter's cloak draped from left shoulder & sweeping back (thickness >= 2.6u)
    cloak_c = sd_round_cone(P, (-1.0, -1.5, 39.5), (-2.2, -5.5, 11.0), 6.8, 10.2)
    cloak = np.abs(cloak_c) - 1.35
    cloak = smax(cloak, P[:, 1] - 0.5, 1.0)
    cloak = smax(cloak, -(P[:, 2] - 10.0), 0.9)
    cloak = smax(cloak, P[:, 2] - 40.5, 0.9)
    cl_f = 0.60 * np.sin(np.arctan2(P[:, 0] + 1.0, -(P[:, 1] + 1.0)) * 7.0) * np.clip((38.0 - P[:, 2]) / 20.0, 0.0, 1.0)
    cloak = cloak + cl_f

    # Proud Renaissance head with wavy hair & tilted plumed hunting beret (Z = 40..54.5)
    neck = sd_round_cone(P, (0.0, 0.8, 40.2), (0.0, 1.2, 43.8), 2.4, 2.1)
    skull = sd_ellipsoid(P, (0.0, 1.6, 46.8), (3.2, 3.6, 4.1))
    nose = sd_round_cone(P, (0.0, 4.8, 47.4), (0.0, 5.7, 45.8), 0.65, 0.7)
    hair = sd_ellipsoid(P, (0.0, -0.3, 45.6), (3.9, 3.4, 4.0))
    head = smin(smin(skull, nose, 0.45), hair, 0.9)
    for sx in (-1.0, 1.0):
        head = smax(head, -sd_sphere(P, (sx * 1.35, 4.8, 47.2), 0.65), 0.3)
    # Tilted plumed Renaissance hunting cap/beret
    beret = sd_ellipsoid_rot(P, (0.4, 1.2, 50.4), (4.6, 4.8, 1.85), roll_deg=-14.0, pitch_deg=-8.0)
    plume = _leg(
        P,
        [(2.6, 0.4, 51.4), (5.2, -1.8, 53.5), (6.5, -4.6, 52.8), (5.8, -6.2, 49.5)],
        [1.1, 1.35, 1.3, 0.95],
        k=0.8,
    )
    head = smin(smin(neck, head, 1.0), smin(beret, plume, 0.7), 0.7)

    # Arms & sculpted 3D medieval hunting crossbow held heroically across front (+Y)
    arm_l = _leg(
        P,
        [(-6.8, 0.4, 39.0), (-8.5, 4.0, 32.5), (-3.8, 8.8, 32.8)],
        [2.4, 2.0, 1.8],
        k=1.1,
    )
    arm_r = _leg(
        P,
        [(6.8, 0.4, 39.0), (8.6, 3.2, 31.8), (4.2, 7.6, 30.8)],
        [2.4, 2.0, 1.8],
        k=1.1,
    )
    # Crossbow tiller stock angled across chest from right hand (+6.2, +6.2, 29.8) to front (-4.5, +12.6, 33.8)
    cb_stock = sd_round_cone(P, (6.2, 6.2, 29.8), (-4.5, 12.6, 33.8), 1.45, 1.3)
    # Wide curved horizontal steel crossbow prod spanning boldly across the front (read clearly as crossbow!)
    cb_prod_l = _leg(P, [(-3.8, 12.2, 33.6), (-8.4, 11.4, 34.4), (-11.6, 8.6, 35.0)], [1.35, 1.2, 1.05], k=0.7)
    cb_prod_r = _leg(P, [(-3.8, 12.2, 33.6), ( 1.4, 13.0, 32.8), ( 5.8, 11.2, 32.0)], [1.35, 1.2, 1.05], k=0.7)
    cb_stirrup = sd_ellipsoid(P, (-5.6, 13.2, 34.2), (1.35, 1.6, 1.75))
    crossbow = smin(smin(cb_stock, smin(cb_prod_l, cb_prod_r, 0.8), 0.7), cb_stirrup, 0.5)

    d = smin(smin(base, legs, 1.4), body, 1.6)
    d = smin(d, cloak, 1.5)
    d = smin(d, head, 1.1)
    d = smin(smin(d, arm_l, 1.2), arm_r, 1.2)
    d = smin(d, crossbow, 0.8)
    d = np.maximum(d, -(P[:, 2] - 0.02))
    return d.astype(np.float32)


def _royal_stag_sdf(P: np.ndarray) -> np.ndarray:
    """
    Cornered Royal Red Stag (height ~40u, local +Y = forward, Z = 0..40).
    Reclining/rearing muscular stag on rock shelf with folded/braced legs, arched neck,
    and bold branching multi-tine antlers (tine radius >= 1.05 -> diameter >= 2.1u >= 2.1*step).
    """
    P = P.astype(np.float32)

    # Low rock ledge pad
    pad = sd_ellipsoid(P, (0.0, -1.0, 1.5), (9.0, 13.5, 2.5))

    # Muscular deer torso, barrel, haunches & narrow flank (angled slightly upward)
    barrel = sd_ellipsoid_rot(P, (0.0, -1.5, 11.8), (5.8, 10.8, 6.2), pitch_deg=14.0)
    chest = sd_ellipsoid(P, (0.0, 6.2, 14.5), (5.4, 5.8, 6.0))
    rump = sd_ellipsoid(P, (0.0, -10.5, 9.5), (5.6, 5.6, 5.6))
    tail_s = sd_round_cone(P, (0.0, -15.2, 10.5), (0.0, -17.2, 8.2), 1.4, 1.0)
    body = smin(smin(smin(barrel, chest, 2.6), rump, 2.6), tail_s, 0.8)

    # Folded hind legs tucked under haunches & bracing/rearing forelegs
    lh = _leg(P, [(-4.2, -10.0, 9.2), (-5.8, -5.5, 4.8), (-4.5, -10.5, 2.2)], [2.8, 1.9, 1.5], k=1.0)
    rh = _leg(P, [(4.2, -10.0, 9.2), (5.8, -4.2, 4.6), (4.8, -9.2, 2.2)], [2.8, 1.9, 1.5], k=1.0)
    # Left foreleg braced firmly forward, right foreleg bent/rearing dynamically!
    lf = _leg(P, [(-4.0, 6.5, 12.2), (-4.4, 10.2, 6.8), (-4.2, 12.2, 2.0)], [2.4, 1.75, 1.45], k=1.0)
    rf = _leg(P, [(4.0, 6.5, 12.8), (4.6, 11.5, 11.2), (4.2, 9.0, 5.8)], [2.4, 1.75, 1.45], k=1.0)
    legs = smin(smin(lh, rh, 1.0), smin(lf, rf, 1.0), 1.2)

    # Proud arched stag neck with shaggy throat ruff & sculpted deer head
    neck = _leg(P, [(0.0, 7.2, 16.5), (0.0, 10.2, 22.8), (0.0, 11.2, 27.6)], [4.6, 3.6, 2.8], k=1.4)
    ruff = sd_ellipsoid(P, (0.0, 10.5, 19.8), (3.8, 3.5, 4.6))
    skull = sd_ellipsoid(P, (0.0, 12.2, 28.6), (2.7, 3.4, 2.8))
    muzzle = sd_round_cone(P, (0.0, 13.8, 28.4), (0.0, 18.8, 26.2), 2.3, 1.45)
    head = smin(smin(neck, ruff, 1.4), smin(skull, muzzle, 1.0), 1.2)

    # Alert deer ears + branching multi-tine antlers (symmetric across X, radius >= 1.05 -> thick >= 2.1u!)
    Ps = P.copy()
    Ps[:, 0] = np.abs(P[:, 0])
    ear = sd_round_cone(Ps, (2.3, 10.8, 29.8), (4.8, 9.2, 32.0), 1.25, 0.95)
    # Main sweeping antler beam
    beam = _leg(
        Ps,
        [(1.4, 11.8, 30.8), (4.4, 10.2, 34.4), (7.8, 6.8, 37.6), (9.8, 3.8, 39.6)],
        [1.15, 1.1, 1.05, 0.95],
        k=0.7,
    )
    # Brow tine (forward), trez tine (mid-upward), and crown fork tine!
    brow_tine = sd_round_cone(Ps, (3.2, 10.8, 33.2), (4.8, 14.8, 35.8), 1.05, 0.95)
    trez_tine = sd_round_cone(Ps, (6.2, 8.4, 36.2), (6.6, 10.6, 39.8), 1.05, 0.95)
    back_tine = sd_round_cone(Ps, (8.2, 6.2, 37.8), (11.2, 6.8, 39.8), 1.05, 0.95)
    antlers = smin(smin(beam, brow_tine, 0.5), smin(trez_tine, back_tine, 0.5), 0.5)

    d = smin(smin(pad, body, 1.5), legs, 1.4)
    d = smin(d, head, 1.3)
    d = smin(d, smin(ear, antlers, 0.6), 0.7)
    d = np.maximum(d, -(P[:, 2] - 0.02))
    return d.astype(np.float32)


def _szep_ilonka_sdf(P: np.ndarray) -> np.ndarray:
    """
    Szép Ilonka (Fair Ilonka, height ~42u, local +Y = front, Z = 0..42.5).
    Graceful Renaissance maiden in flowing draped pleated gown, fitted bodice, shawl & braids,
    gazing gently upward toward King Matthias.
    """
    P = P.astype(np.float32)

    # Low sculpted bronze rock pad
    pad = sd_ellipsoid(P, (0.0, 0.0, 1.2), (8.6, 8.2, 2.2))

    # Flowing Renaissance draped gown with sculpted vertical folds (Z = 1..23)
    ang = np.arctan2(P[:, 0], P[:, 1] + 1e-4)
    folds = 0.65 * np.sin(ang * 8.0 + 0.12 * P[:, 2]) * np.clip((23.0 - P[:, 2]) / 14.0, 0.0, 1.0)
    gown = sd_round_cone(P, (0.0, -0.2, 23.0), (0.0, 0.4, 2.0), 4.8, 9.2) + folds
    gown = smax(gown, -(P[:, 2] - 0.8), 0.8)
    # Slight forward knee drape under the skirt
    knee_drape = sd_ellipsoid(P, (-2.2, 3.8, 12.5), (3.4, 3.6, 7.5))
    gown = smin(gown, knee_drape, 1.6)

    # Cinched waist, fitted bodice, graceful shoulders & draped shawl (Z = 22..35)
    waist = sd_ellipsoid(P, (0.0, 0.2, 23.5), (4.4, 3.6, 3.2))
    bodice = sd_ellipsoid(P, (0.0, 0.5, 29.5), (5.0, 3.9, 5.4))
    bust = sd_ellipsoid(P, (0.0, 2.5, 30.2), (4.2, 2.6, 2.6))
    shawl = sd_torus_z(P, (0.0, 0.0, 33.4), 4.6, 1.75)
    torso = smin(smin(smin(waist, bodice, 1.8), bust, 1.4), shawl, 1.2)

    # Graceful arms: right hand lifted gently to her heart, left hand gathering her skirt hem
    arm_r = _leg(
        P,
        [(5.0, 0.2, 33.2), (6.4, 2.2, 28.0), (2.2, 4.6, 30.0)],
        [1.9, 1.6, 1.45],
        k=1.0,
    )
    arm_l = _leg(
        P,
        [(-5.0, 0.2, 33.2), (-6.8, 1.8, 26.8), (-6.2, 4.4, 20.5)],
        [1.9, 1.6, 1.45],
        k=1.0,
    )

    # Head tilted gently upward (+12 deg pitch) & slightly right toward King Matthias, with braided hair!
    neck = sd_round_cone(P, (0.0, 0.4, 33.8), (0.0, 0.6, 36.8), 1.9, 1.65)
    Ph = _transform_local_p(P, (0.0, 0.8, 38.8), yaw_deg=-14.0, pitch_deg=12.0)
    skull = sd_ellipsoid(Ph, (0.0, 0.2, 0.4), (2.7, 3.0, 3.4))
    nose = sd_round_cone(Ph, (0.0, 2.9, 0.8), (0.0, 3.6, -0.4), 0.55, 0.55)
    bun = sd_ellipsoid(Ph, (0.0, -2.2, 0.8), (2.6, 2.4, 2.6))
    wreath = sd_torus_z(Ph, (0.0, 0.0, 2.2), 2.75, 0.85)
    head = smin(smin(smin(skull, nose, 0.4), bun, 0.8), wreath, 0.5)
    # Twin long braided plaits draping down over her shoulders
    braid_l = _leg(P, [(-2.6, 0.2, 36.8), (-3.8, 2.0, 32.5), (-3.5, 3.2, 27.0)], [1.2, 1.15, 0.95], k=0.7)
    braid_r = _leg(P, [(2.4, 0.0, 36.8), (3.5, 1.6, 32.5), (3.2, 2.6, 27.5)], [1.2, 1.15, 0.95], k=0.7)
    head = smin(smin(neck, head, 0.9), smin(braid_l, braid_r, 0.6), 0.7)

    d = smin(smin(pad, gown, 1.4), torso, 1.5)
    d = smin(smin(d, arm_r, 1.0), arm_l, 1.0)
    d = smin(d, head, 1.0)
    d = np.maximum(d, -(P[:, 2] - 0.02))
    return d.astype(np.float32)


def _hunting_hound_sdf(P: np.ndarray) -> np.ndarray:
    """
    Loyal Hungarian hunting hound (height ~22u, local +Y = forward looking toward the stag, Z = 0..22).
    Sleek deep-chested hound crouched alertly on the rock ledge at Ilonka's feet.
    """
    P = P.astype(np.float32)

    pad = sd_ellipsoid(P, (0.0, 0.0, 1.0), (5.5, 9.5, 1.8))
    chest = sd_ellipsoid(P, (0.0, 3.5, 10.0), (3.5, 4.6, 4.4))
    loin = sd_ellipsoid(P, (0.0, -2.5, 9.5), (2.9, 4.5, 3.3))
    rump = sd_ellipsoid(P, (0.0, -6.8, 9.2), (3.3, 3.8, 3.8))
    body = smin(smin(chest, loin, 2.0), rump, 1.8)

    # Alert braced forelegs & crouching muscular hind legs
    Ps = P.copy()
    Ps[:, 0] = np.abs(P[:, 0])
    fleg = _leg(Ps, [(2.3, 4.5, 8.8), (2.4, 6.2, 4.5), (2.3, 7.6, 1.4)], [1.7, 1.3, 1.2], k=0.8)
    hleg = _leg(Ps, [(2.5, -6.5, 8.8), (2.8, -4.5, 4.6), (2.6, -7.8, 1.4)], [2.0, 1.4, 1.2], k=0.8)
    tail = _leg(P, [(0.0, -9.8, 10.2), (0.0, -12.6, 12.2), (0.0, -14.2, 15.2)], [1.15, 1.0, 0.85], k=0.7)

    # Raised neck & alert hound head looking upward toward the stag (+Y, +Z)
    neck = sd_round_cone(P, (0.0, 5.2, 12.2), (0.0, 7.6, 17.5), 2.8, 2.1)
    skull = sd_ellipsoid(P, (0.0, 8.5, 18.8), (2.3, 2.8, 2.3))
    muzzle = sd_round_cone(P, (0.0, 10.2, 18.8), (0.0, 13.8, 19.6), 1.8, 1.2)
    # Floppy hound ears framing cheeks
    ear = sd_round_cone(Ps, (2.0, 7.8, 19.2), (2.7, 7.2, 15.2), 1.15, 1.0)
    head = smin(smin(neck, smin(skull, muzzle, 0.8), 1.0), ear, 0.6)

    d = smin(smin(pad, body, 1.2), smin(smin(fleg, hleg, 0.9), tail, 0.8), 1.0)
    d = smin(d, head, 1.0)
    d = np.maximum(d, -(P[:, 2] - 0.02))
    return d.astype(np.float32)


def add_matthias_fountain_sculptures(m, step: float = 1.0) -> dict[str, int]:
    """
    Replaces the boxy statues on Sector 5's Mátyás kútja (X[584..640], Y[-928..-832]) with:
      1. Organic sculpted limestone rock grotto crag (Z = 100..136, budavar_cliff_rock)
      2. King Matthias Corvinus atop the crag (620, -880, 134, facing -X, budavar_bronze_patina)
      3. Cornered Royal Stag with branching antlers (599, -906, 64, facing -X/-Y, budavar_bronze_patina)
      4. Szép Ilonka (599, -854, 64, facing -X/+Y) & Loyal Hunting Hound (594, -878, 64, budavar_bronze_patina)
    """
    st_total = {"verts": 0, "tris": 0, "meshes": 0}
    s_f = float(step)

    # 1. Organic Limestone Rock Grotto Crag (X=602..639, Y=-904..-856, Z=100..136)
    crag_step = max(1.0, 1.15 * s_f)
    Vc, Nc, Tc, AOc = _polygonise_sdf(
        ("matthias_grotto_crag", round(crag_step, 3)),
        _matthias_grotto_crag_sdf,
        (-19.5, -25.0, -1.0),
        (19.5, 25.0, 36.5),
        step=crag_step,
        clamp_z_min=0.0,
    )
    st_crag = _place_sdf_mesh(
        m, Vc, Nc, Tc, AOc, 620.0, -880.0, 100.0, facing="+y", mirror=False,
        material="budavar_cliff_rock", tex_scale=48.0, texels_per_unit=1.4,
    )

    # 2. King Matthias Corvinus atop the crag (620, -880, 134, facing -X)
    Vk, Nk, Tk, AOk = _polygonise_sdf(
        ("matthias_king", round(s_f, 3)),
        _king_matthias_sdf,
        (-13.5, -12.5, -1.0),
        (13.5, 16.0, 56.5),
        step=s_f,
        clamp_z_min=0.0,
    )
    st_king = _place_sdf_mesh(
        m, Vk, Nk, Tk, AOk, 620.0, -880.0, 134.0, facing="-x", mirror=False,
        material="budavar_bronze_patina", tex_scale=36.0, texels_per_unit=1.6,
    )

    # 3. Cornered Royal Stag with branching antlers (599, -906, 64, facing -X/-Y)
    stag_step = max(0.85, 0.95 * s_f)
    Vs, Ns, Ts, AOs = _polygonise_sdf(
        ("matthias_stag", round(stag_step, 3)),
        _royal_stag_sdf,
        (-13.5, -19.5, -1.0),
        (13.5, 21.5, 42.0),
        step=stag_step,
        clamp_z_min=0.0,
    )
    st_stag = _place_sdf_mesh(
        m, Vs, Ns, Ts, AOs, 599.0, -906.0, 64.0, facing="-x/-y", mirror=False,
        material="budavar_bronze_patina", tex_scale=32.0, texels_per_unit=1.6,
    )

    # 4A. Szép Ilonka (599, -854, 64, facing -X/+Y)
    Vi, Ni, Ti, AOi = _polygonise_sdf(
        ("matthias_ilonka", round(s_f, 3)),
        _szep_ilonka_sdf,
        (-11.5, -11.5, -1.0),
        (11.5, 11.5, 44.0),
        step=s_f,
        clamp_z_min=0.0,
    )
    st_ilonka = _place_sdf_mesh(
        m, Vi, Ni, Ti, AOi, 599.0, -854.0, 64.0, facing="-x/+y", mirror=False,
        material="budavar_bronze_patina", tex_scale=32.0, texels_per_unit=1.6,
    )

    # 4B. Loyal Hunting Hound at her feet (594, -878, 64, looking South/West toward the stag)
    hound_step = max(0.75, 0.85 * s_f)
    Vh, Nh, Th, AOh = _polygonise_sdf(
        ("matthias_hound", round(hound_step, 3)),
        _hunting_hound_sdf,
        (-7.0, -16.0, -1.0),
        (7.0, 15.5, 23.0),
        step=hound_step,
        clamp_z_min=0.0,
    )
    st_hound = _place_sdf_mesh(
        m, Vh, Nh, Th, AOh, 594.0, -878.0, 64.0, facing=160.0, mirror=False,
        material="budavar_bronze_patina", tex_scale=24.0, texels_per_unit=1.7,
    )

    for st in (st_crag, st_king, st_stag, st_ilonka, st_hound):
        st_total["verts"] += st["verts"]
        st_total["tris"] += st["tris"]
        st_total["meshes"] += st["meshes"]
    return st_total


# =============================================================================
# 5. NEO-BAROQUE STONE FINIAL URNS (Sector 4 Habsburg Gate 4 Piers)
# =============================================================================


def add_baroque_urn_revolved(
    m,
    cx: float,
    cy: float,
    z_base: float,
    height: float = 34.0,
    material: str = "budavar_trim_limestone",
) -> dict[str, int]:
    """
    Clean 16-segment add_revolved_mesh Neo-Baroque stone finial urn with molded foot,
    gadrooned belly, narrow waist neck, flared lip & sculpted flame finial.
    """
    sc = float(height) / 34.0
    # Normalized (radius, height) profile designed for crisp Baroque silhouette & zero slivers
    raw_prof = [
        (11.4, 0.0),   # molded plinth foot bottom
        (11.4, 2.2),
        (9.8,  3.2),   # foot torus step
        (8.8,  4.8),
        (5.4,  7.2),   # concave scotia stem
        (4.6,  9.2),   # narrow stem collar
        (5.8,  10.8),
        (8.6,  13.2),  # lower gadrooned belly swell
        (10.6, 16.4),  # full Baroque urn belly
        (10.3, 19.2),  # upper shoulder
        (8.2,  21.4),  # shoulder bead
        (5.4,  23.4),  # narrow waist neck
        (5.6,  25.0),
        (8.6,  26.8),  # flared ogee lip
        (7.8,  27.9),
        (4.8,  28.6),  # domed lid collar
        (3.2,  29.8),  # flame finial neck
        (4.4,  31.2),  # flame teardrop swell
        (2.4,  32.6),
        (0.0,  34.0),  # sculpted flame apex
    ]
    prof = [(r * sc, float(z_base) + z * sc) for r, z in raw_prof]

    def _urn_ao(pos: np.ndarray, nrm: np.ndarray) -> np.ndarray:
        # Subtle Baroque cavity AO: recessed stem/neck & under-overhangs darker, belly/finial bright
        zr = (pos[:, 2] - float(z_base)) / max(float(height), 1.0)
        ao = 0.78 + 0.16 * np.clip(nrm[:, 2], -0.6, 1.0)
        # Darken the narrow scotia stem (~0.27) and waist neck (~0.70) slightly
        ao -= 0.14 * np.exp(-((zr - 0.27) / 0.07) ** 2)
        ao -= 0.12 * np.exp(-((zr - 0.70) / 0.06) ** 2)
        return np.clip(ao, 0.50, 1.0).astype(np.float32)

    return _add_revolved_safe(
        m, float(cx), float(cy), prof, material=material,
        segments=16, uv_scale=32.0, lm_patch_tiles=4,
        cap_bottom=False, cap_top=False, ao_fn=_urn_ao,
    )


# =============================================================================
# Standalone Verification Harness
# =============================================================================


def _verify_all_smooth_meshes(m) -> dict:
    """Strictly validates every SmoothMesh emitted into CoD2MapBuilder m."""
    total_v = 0
    total_t = 0
    max_chunk_v = 0
    max_chunk_t = 0
    nan_count = 0
    degen_count = 0
    fold_count = 0
    lm_oob_count = 0

    for idx, sm in enumerate(m.smooth_meshes):
        P = sm.positions
        N = sm.normals
        T = sm.tris
        LUV = sm.lm_uvs_norm
        V_cnt = int(P.shape[0])
        T_cnt = int(T.shape[0])
        total_v += V_cnt
        total_t += T_cnt
        max_chunk_v = max(max_chunk_v, V_cnt)
        max_chunk_t = max(max_chunk_t, T_cnt)

        if not (np.isfinite(P).all() and np.isfinite(N).all() and np.isfinite(sm.uvs).all() and np.isfinite(LUV).all()):
            nan_count += 1
        if sm.vertex_ao is not None and not np.isfinite(sm.vertex_ao).all():
            nan_count += 1

        if LUV.shape[0] > 0:
            if float(LUV.min()) < 0.02 - 1e-6 or float(LUV.max()) > 0.98 + 1e-6:
                lm_oob_count += 1

        if T_cnt > 0:
            e1 = P[T[:, 1]] - P[T[:, 0]]
            e2 = P[T[:, 2]] - P[T[:, 0]]
            cr = np.cross(e1, e2)
            cr2 = np.sum(cr * cr, axis=1)
            degen_count += int(np.sum(cr2 < 4e-3))
            for k in range(3):
                fold_count += int(np.sum(np.sum(cr * N[T[:, k]], axis=1) <= 0.0))

    assert nan_count == 0, f"Found {nan_count} meshes with NaN/Inf!"
    assert degen_count == 0, f"Found {degen_count} degenerate triangles (|cross|^2 < 4e-3)!"
    assert fold_count == 0, f"Found {fold_count} vertex-normal folded triangles (dot <= 0)!"
    assert lm_oob_count == 0, f"Found {lm_oob_count} meshes with lm_uvs_norm outside [0.02, 0.98]^2!"
    assert max_chunk_v <= 9500, f"Chunk vertex limit exceeded: {max_chunk_v} > 9500!"
    assert max_chunk_t <= 8500, f"Chunk triangle limit exceeded: {max_chunk_t} > 8500!"

    return {
        "meshes": len(m.smooth_meshes),
        "total_verts": total_v,
        "total_tris": total_t,
        "max_chunk_v": max_chunk_v,
        "max_chunk_t": max_chunk_t,
    }


if __name__ == "__main__":
    import time
    from d3dbsp_compiler import CoD2MapBuilder

    t0 = time.time()
    m = CoD2MapBuilder("mp_budavar_statue_test")

    report = []

    # 1. Sector 2: Twin Árpád Chieftains (West & East mirrored pair)
    m.current_sector = 2
    t1 = time.time()
    s1w = add_arpad_chieftain_statue(m, 238.0, 362.0, 64.0, facing="-y", mirror=False, step=1.0)
    s1e = add_arpad_chieftain_statue(m, 594.0, 362.0, 64.0, facing="-y", mirror=True, step=1.0)
    report.append(("Arpad Chieftain West", s1w, time.time() - t1))
    report.append(("Arpad Chieftain East (mirrored)", s1e, 0.0))

    # 2. Sector 4: Turul Monument + Sword of Attila + Hungarian Coat of Arms
    m.current_sector = 4
    t2 = time.time()
    s2 = add_turul_monument_statue(m, 886.0, -398.0, 162.0, step=1.05)
    report.append(("Turul Monument + Sword + Coat of Arms", s2, time.time() - t2))

    # 3. Sector 4: 4 Habsburg Gate Baroque Urns
    t3 = time.time()
    urn_v = urn_t = urn_m = 0
    for ucx, ucy, uz in (
        (-452.0, -462.0, 190.0),
        (-140.0, -462.0, 222.0),
        ( 204.0, -462.0, 222.0),
        ( 620.0, -462.0, 206.0),
    ):
        su = add_baroque_urn_revolved(m, ucx, ucy, uz, height=34.0)
        urn_v += su["verts"]
        urn_t += su["tris"]
        urn_m += su["meshes"]
    report.append(("4x Habsburg Gate Baroque Urns", {"verts": urn_v, "tris": urn_t, "meshes": urn_m}, time.time() - t3))

    # 4. Sector 5: Twin Oroszlános-kapu Guardian Lions (West & East mirrored pair)
    m.current_sector = 5
    t4 = time.time()
    s4w = add_lion_gate_guardian_lion(m, 86.0, -1228.0, 48.0, facing="+y", mirror=False, step=0.95)
    s4e = add_lion_gate_guardian_lion(m, 298.0, -1228.0, 48.0, facing="+y", mirror=True, step=0.95)
    report.append(("Guardian Lion West", s4w, time.time() - t4))
    report.append(("Guardian Lion East (mirrored)", s4e, 0.0))

    # 5. Sector 5: Matthias Fountain Sculptures (Crag + King + Stag + Ilonka + Hound)
    t5 = time.time()
    s5 = add_matthias_fountain_sculptures(m, step=1.0)
    report.append(("Matthias Fountain Group (5 parts)", s5, time.time() - t5))

    summary = _verify_all_smooth_meshes(m)
    elapsed = time.time() - t0

    print("=== Playable Statues SDF Standalone Verification PASSED ===")
    for name, st, dt in report:
        print(f"  {name:40s} | V={st['verts']:6d}  T={st['tris']:6d}  meshes={st['meshes']:2d}  ({dt:.2f}s)")
    print(
        f"TOTAL: {summary['total_verts']} verts, {summary['total_tris']} tris across "
        f"{summary['meshes']} SmoothMeshes | max chunk V={summary['max_chunk_v']}, "
        f"T={summary['max_chunk_t']} | elapsed={elapsed:.2f}s"
    )
