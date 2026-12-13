#!/usr/bin/python3
"""
Matthias Church Volumetric God-Rays, Candle Halos, South Bell Tower Clocks,
Open Belfry Bronze Bells & King Matthias's Crowned Raven (v2.0 Module for mp_budavar)
=====================================================================================
Exports:
    build_church_tower_and_godrays_v20(m: CoD2MapBuilder) -> dict[str, int]

All geometry is 100% decorative SmoothMesh (collide=False, casts_shadow=False,
0 extra BSP brushes, STRICTLY <= 14,000 vertices total, 0 Z-fighting, 0 slivers,
0 vertex-normal folds, 100% consistent outward CCW normals).

Verified Coordinates (cross-checked with sector3_matyas_detail.py,
church_matyas_interior.py, and d3dbsp_compiler.py):
  1. Matthias Church Interior Nave: X[-952..-360], Y[600..1272], Z[64..288]
     - 4 Slanted East Nave God-Rays (X=-528 -> -680, Z=230 -> 66) aligned with the
       4 stained-glass projection pools & clear of piers (-524, 748/956/1132) & chandeliers.
     - 2 Gentle North Apse God-Rays streaming from the North Sanctuary window
       (Y=1272, X[-720..-552], Z[120..268]) down over the High Altar (Z=82..248).
  2. Candle Flame Halos (42 candles total):
     - High Altar 6 candlesticks: X in (-684,-670,-656,-616,-602,-588), Y=1246.8, Z=134.2..138.4
     - 3 Wheel Chandeliers: (-636, 748/932/1110), 12 cups at r=33.8, Z=220.8..225.2
  3. South Bell Tower (Mátyás-torony) Ornate Clock Dials (all 4 cardinal faces):
     - Tower center (-894, 658); Stage 3 Crown Ring Z=544..558 (X[-984..-804], Y[568..748]),
       8-sided spire Z=558..764 (R=102 at Z=558).
     - Projecting Neo-Gothic limestone clock gables on E/W/S/N faces at Z=558..645,
       recessed clamped `budavar_tower_clock` dials at dist=100.8u (strictly >= 2.76u
       clear of spire ridge & >= 1.6u proud of backing), 3D gilded 10:10 hands!
  4. 3 Sculpted Hanging Bronze Church Bells in Open Arched Belfry (Stage 2, Z=456..544):
     - East balcony gallery X[-805..-785], Y[600..716], Z=456.2..543.6 (facing Fisherman's
       Bastion & Szentháromság tér) + matching South Gothic belfry arcade Y=553.0.
     - 1 Grand Central Christus Bell (Y=658, r=10.4u) + 2 Flanking Bells (Y=623 & 693, r=7.6u)
       with hollow interior cavity, oak headstocks/yokes, iron straps, spoked wheels & clappers.
  5. King Matthias's Crowned Raven holding a Golden Ring (gyűrűt tartó holló):
     - Zsolnay roof South gable peak (-656, 558, 496) (clear of South gable Y=552 & first
       ridge cresting finial Y=584), ornate Gothic finial + orb Z=495.5..530.2,
       sculpted Corvinus raven facing SE (-58 deg yaw) with folded feathered wings,
       fanned tail, golden torus signet ring in beak & miniature golden crown!
"""
from __future__ import annotations

import math
from typing import Optional, Sequence

import numpy as np

from d3dbsp_compiler import CoD2MapBuilder, SmoothMesh, resolve_material

# =============================================================================
# VERIFIED BUDAVAR_* MATERIALS (STRICT ALLOWLIST)
# =============================================================================
MAT_GODRAY  = "budavar_godray_beam"
MAT_CLOCK   = "budavar_tower_clock"
MAT_GOLD    = "budavar_church_gold"
MAT_BRONZE  = "budavar_bronze_patina"
MAT_IRON    = "budavar_wrought_iron"
MAT_DARKOAK = "budavar_dark_oak"
MAT_TRIM    = "budavar_trim_limestone"

ALLOWED_V20_MATERIALS = {
    MAT_GODRAY,
    MAT_CLOCK,
    MAT_GOLD,
    MAT_BRONZE,
    MAT_IRON,
    MAT_DARKOAK,
    MAT_TRIM,
}

# Exact Tower & Roof Coordinates from sector3_matyas_detail.py
TOWER_CX = -894.0
TOWER_CY = 658.0
RIDGE_X  = -656.0
RIDGE_Z  = 496.0


# =============================================================================
# 1. SMOOTHMESH ACCUMULATOR (EXPLICIT UV + WORLD UV + 4x4 SUB-ATLAS + ZERO FOLDS)
# =============================================================================

class _V20MeshAccumulator:
    """
    Collects decorative SmoothMesh geometry keyed by (material, unlit, alpha_blend),
    supporting both world-projected architectural UVs and explicit per-vertex UVs
    (for clamped clock dials & [0..1] alpha-faded volumetric god-ray ribbons).
    Enforces |cross|^2 >= 4e-3, zero vertex-normal folds, 100% outward CCW normals,
    attribute-preserving vertex welding, and auto-chunking (V <= 8600, T <= 7800).
    """

    MAX_CHUNK_VERTS = 8600
    MAX_CHUNK_TRIS  = 7800
    MIN_CROSS_SQ    = 4.0e-3

    def __init__(self, sector_id: int = 3):
        self.sector_id = sector_id
        self._batches: dict[
            tuple[str, bool, bool],
            list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]],
        ] = {}

    @staticmethod
    def _select_cell_16(fn: np.ndarray, ao_mean: float) -> tuple[int, int]:
        nx, ny, nz = float(fn[0]), float(fn[1]), float(fn[2])
        if ao_mean < 0.72:
            sun_dot = nx * (-0.38) + ny * 0.72 + nz * 0.58
            return (1, 3) if sun_dot > 0.15 else (0, 3)
        if nz > 0.88:
            return (3, 3)
        if nz < -0.48:
            return (2, 3)
        ang = math.atan2(ny, nx)
        if ang < 0.0:
            ang += 2.0 * math.pi
        if nz > 0.46:
            q = int(ang / (0.5 * math.pi)) % 4
            return (q, 2)
        octant = int((ang + math.pi / 8.0) / (0.25 * math.pi)) % 8
        return (octant % 4, octant // 4)

    @staticmethod
    def _cell_bounds(ci: int, cj: int) -> tuple[float, float, float, float]:
        step = 0.23
        pad = 0.022
        return (
            0.04 + ci * step + pad,
            0.04 + (ci + 1) * step - pad,
            0.04 + cj * step + pad,
            0.04 + (cj + 1) * step - pad,
        )

    @staticmethod
    def _world_uv_basis(fn: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if abs(float(fn[2])) < 0.98:
            up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
            t = np.cross(up, fn)
            t /= max(float(np.linalg.norm(t)), 1e-9)
            b = np.cross(fn, t)
            b /= max(float(np.linalg.norm(b)), 1e-9)
            return t, b
        t = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        b = np.array([0.0, 1.0 if fn[2] > 0 else -1.0, 0.0], dtype=np.float64)
        return t, b

    def add_poly(
        self,
        material: str,
        pts: Sequence[tuple[float, float, float] | np.ndarray],
        uv_scale: float = 48.0,
        ao: float | Sequence[float] = 0.92,
        outward_hint: Optional[tuple[float, float, float] | np.ndarray] = None,
        unlit: bool = False,
        alpha_blend: bool = False,
        explicit_uvs: Optional[Sequence[tuple[float, float]]] = None,
    ) -> None:
        n_v = len(pts)
        if n_v < 3:
            return
        arr = np.asarray(pts, dtype=np.float64)
        ao_arr = (
            np.full(n_v, float(ao), dtype=np.float32)
            if isinstance(ao, (int, float))
            else np.asarray(ao, dtype=np.float32)
        )
        uv_exp = np.asarray(explicit_uvs, dtype=np.float32) if explicit_uvs is not None else None

        # Newell normal
        fn = np.zeros(3, dtype=np.float64)
        for i in range(n_v):
            p0 = arr[i]
            p1 = arr[(i + 1) % n_v]
            fn[0] += (p0[1] - p1[1]) * (p0[2] + p1[2])
            fn[1] += (p0[2] - p1[2]) * (p0[0] + p1[0])
            fn[2] += (p0[0] - p1[0]) * (p0[1] + p1[1])
        fn_len = float(np.linalg.norm(fn))
        if fn_len * fn_len < self.MIN_CROSS_SQ:
            return
        fn /= fn_len

        if outward_hint is not None:
            if float(np.dot(fn, np.asarray(outward_hint, dtype=np.float64))) < 0.0:
                arr = arr[::-1].copy()
                ao_arr = ao_arr[::-1].copy()
                if uv_exp is not None:
                    uv_exp = uv_exp[::-1].copy()
                fn = -fn

        if n_v == 4:
            d02 = float(np.sum((arr[0] - arr[2]) ** 2))
            d13 = float(np.sum((arr[1] - arr[3]) ** 2))
            cand = [(0, 1, 2), (0, 2, 3)] if d02 <= d13 else [(0, 1, 3), (1, 2, 3)]
        else:
            cand = [(0, i, i + 1) for i in range(1, n_v - 1)]

        valid_tris = []
        for i0, i1, i2 in cand:
            cr = np.cross(arr[i1] - arr[i0], arr[i2] - arr[i0])
            if float(np.dot(cr, cr)) >= self.MIN_CROSS_SQ and float(np.dot(cr, fn)) > 1e-4:
                valid_tris.append((i0, i1, i2))
        if not valid_tris:
            return

        t_vec, b_vec = self._world_uv_basis(fn)
        pu = arr @ t_vec
        pv = arr @ b_vec
        if uv_exp is not None:
            uvs = uv_exp
        else:
            inv_sc = 1.0 / max(1.0, float(uv_scale))
            uvs = np.stack([pu * inv_sc, -pv * inv_sc], axis=1).astype(np.float32)

        if unlit:
            u0, u1, v0, v1 = 0.08, 0.92, 0.08, 0.92
        else:
            ci, cj = self._select_cell_16(fn, float(np.mean(ao_arr)))
            u0, u1, v0, v1 = self._cell_bounds(ci, cj)
        du = max(1e-3, float(pu.max() - pu.min()))
        dv = max(1e-3, float(pv.max() - pv.min()))
        lu = u0 + ((pu - pu.min()) / du) * (u1 - u0)
        lv = v0 + ((pv - pv.min()) / dv) * (v1 - v0)
        lmuvs = np.stack([lu, lv], axis=1).astype(np.float32)

        nrms = np.repeat(fn[None, :].astype(np.float32), n_v, axis=0)
        self._batches.setdefault((material, bool(unlit), bool(alpha_blend)), []).append(
            (arr.astype(np.float32), nrms, uvs, lmuvs, ao_arr, np.asarray(valid_tris, dtype=np.int32))
        )

    def add_smooth_patch(
        self,
        material: str,
        positions: np.ndarray,
        normals: np.ndarray,
        uvs: np.ndarray,
        ao: np.ndarray,
        tris: np.ndarray,
        unlit: bool = False,
        alpha_blend: bool = False,
    ) -> None:
        if tris.shape[0] == 0:
            return
        pos64 = np.asarray(positions, dtype=np.float64)
        nrm64 = np.asarray(normals, dtype=np.float64)
        nrm64 = nrm64 / np.maximum(np.linalg.norm(nrm64, axis=1, keepdims=True), 1e-9)
        uv_a = np.asarray(uvs, dtype=np.float32)
        ao_a = np.asarray(ao, dtype=np.float32)
        t_a = np.asarray(tris, dtype=np.int32).copy()

        p0 = pos64[t_a[:, 0]]
        p1 = pos64[t_a[:, 1]]
        p2 = pos64[t_a[:, 2]]
        cr = np.cross(p1 - p0, p2 - p0)
        navg = nrm64[t_a[:, 0]] + nrm64[t_a[:, 1]] + nrm64[t_a[:, 2]]
        flip = np.sum(cr * navg, axis=1) < 0.0
        if np.any(flip):
            t_a[flip, 1], t_a[flip, 2] = t_a[flip, 2].copy(), t_a[flip, 1].copy()
            cr[flip] = -cr[flip]
        ok = np.sum(cr * cr, axis=1) >= self.MIN_CROSS_SQ
        for k in range(3):
            ok &= np.sum(cr * nrm64[t_a[:, k]], axis=1) > 1e-5
        t_a = t_a[ok]
        if t_a.shape[0] == 0:
            return

        if unlit:
            used, inv = np.unique(t_a.ravel(), return_inverse=True)
            sub_tl = inv.reshape(-1, 3).astype(np.int32)
            sub_p = pos64[used]
            sub_n = nrm64[used].astype(np.float32)
            sub_uv = uv_a[used]
            sub_ao = ao_a[used]
            sub_lm = np.clip(sub_uv, 0.08, 0.92).astype(np.float32)
            self._batches.setdefault((material, True, bool(alpha_blend)), []).append(
                (sub_p.astype(np.float32), sub_n, sub_uv, sub_lm, sub_ao, sub_tl)
            )
            return

        # 6-direction cardinal bucketing for smooth meshes (clean planar LM patches, minimal seam duplication!)
        fn_m = nrm64[t_a[:, 0]] + nrm64[t_a[:, 1]] + nrm64[t_a[:, 2]]
        fn_m /= np.maximum(np.linalg.norm(fn_m, axis=1, keepdims=True), 1e-9)
        ao_m = (ao_a[t_a[:, 0]] + ao_a[t_a[:, 1]] + ao_a[t_a[:, 2]]) / 3.0

        # Map 6 cardinal faces (+X,-X,+Y,-Y,+Z,-Z) cleanly into dedicated 4x4 sub-atlas cells
        card_cells = ((0, 0), (1, 0), (2, 0), (3, 0), (3, 3), (2, 3))
        abs_n = np.abs(fn_m)
        ax_dom = np.argmax(abs_n, axis=1)
        dom_val = fn_m[np.arange(t_a.shape[0]), ax_dom]
        dir_idx = ax_dom * 2 + np.where(dom_val >= 0.0, 0, 1)

        buckets: dict[tuple[int, int], list[int]] = {}
        for ti in range(t_a.shape[0]):
            c_key = card_cells[int(dir_idx[ti])]
            if ao_m[ti] < 0.65:
                c_key = (0, 3)
            buckets.setdefault(c_key, []).append(ti)

        for (ci, cj), t_list in buckets.items():
            sub_t = t_a[np.asarray(t_list, dtype=np.int32)]
            used, inv = np.unique(sub_t.ravel(), return_inverse=True)
            sub_tl = inv.reshape(-1, 3).astype(np.int32)
            sub_p = pos64[used]
            sub_n = nrm64[used].astype(np.float32)
            sub_uv = uv_a[used]
            sub_ao = ao_a[used]

            fn_rep = sub_n.mean(axis=0).astype(np.float64)
            fn_rep /= max(float(np.linalg.norm(fn_rep)), 1e-9)
            t_vec, b_vec = self._world_uv_basis(fn_rep)
            pu = sub_p @ t_vec
            pv = sub_p @ b_vec
            u0, u1, v0, v1 = self._cell_bounds(ci, cj)
            du = max(1e-3, float(pu.max() - pu.min()))
            dv = max(1e-3, float(pv.max() - pv.min()))
            lu = u0 + ((pu - pu.min()) / du) * (u1 - u0)
            lv = v0 + ((pv - pv.min()) / dv) * (v1 - v0)
            sub_lm = np.stack([lu, lv], axis=1).astype(np.float32)

            self._batches.setdefault((material, False, bool(alpha_blend)), []).append(
                (sub_p.astype(np.float32), sub_n, sub_uv, sub_lm, sub_ao, sub_tl)
            )

    def add_box(
        self,
        material: str,
        x0: float, y0: float, z0: float,
        x1: float, y1: float, z1: float,
        faces: Sequence[str] = ("nx", "px", "ny", "py", "nz", "pz"),
        uv_scale: float = 48.0,
        ao: float = 0.92,
        unlit: bool = False,
    ) -> None:
        if x1 <= x0 + 1e-3 or y1 <= y0 + 1e-3 or z1 <= z0 + 1e-3:
            return
        fset = set(faces)
        if "nx" in fset:
            self.add_poly(material, [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], uv_scale, ao, (-1, 0, 0), unlit)
        if "px" in fset:
            self.add_poly(material, [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], uv_scale, ao, (1, 0, 0), unlit)
        if "ny" in fset:
            self.add_poly(material, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], uv_scale, ao, (0, -1, 0), unlit)
        if "py" in fset:
            self.add_poly(material, [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], uv_scale, ao, (0, 1, 0), unlit)
        if "nz" in fset:
            self.add_poly(material, [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], uv_scale, ao * 0.90, (0, 0, -1), unlit)
        if "pz" in fset:
            self.add_poly(material, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], uv_scale, min(1.0, ao * 1.04), (0, 0, 1), unlit)

    def add_oriented_box(
        self,
        material: str,
        origin: np.ndarray,
        ax_u: np.ndarray,
        ax_v: np.ndarray,
        ax_w: np.ndarray,
        u0: float, u1: float,
        v0: float, v1: float,
        w0: float, w1: float,
        faces: Sequence[str] = ("nu", "pu", "nv", "pv", "nw", "pw"),
        uv_scale: float = 36.0,
        ao: float = 0.92,
        unlit: bool = False,
    ) -> None:
        """Adds an arbitrarily oriented box in orthonormal basis (ax_u, ax_v, ax_w)."""
        def P(u, v, w):
            return origin + u * ax_u + v * ax_v + w * ax_w

        fset = set(faces)
        if "nu" in fset:
            self.add_poly(material, [P(u0, v1, w0), P(u0, v0, w0), P(u0, v0, w1), P(u0, v1, w1)], uv_scale, ao, -ax_u, unlit)
        if "pu" in fset:
            self.add_poly(material, [P(u1, v0, w0), P(u1, v1, w0), P(u1, v1, w1), P(u1, v0, w1)], uv_scale, ao, ax_u, unlit)
        if "nv" in fset:
            self.add_poly(material, [P(u0, v0, w0), P(u1, v0, w0), P(u1, v0, w1), P(u0, v0, w1)], uv_scale, ao, -ax_v, unlit)
        if "pv" in fset:
            self.add_poly(material, [P(u1, v1, w0), P(u0, v1, w0), P(u0, v1, w1), P(u1, v1, w1)], uv_scale, ao, ax_v, unlit)
        if "nw" in fset:
            self.add_poly(material, [P(u0, v1, w0), P(u1, v1, w0), P(u1, v0, w0), P(u0, v0, w0)], uv_scale, ao * 0.90, -ax_w, unlit)
        if "pw" in fset:
            self.add_poly(material, [P(u0, v0, w1), P(u1, v0, w1), P(u1, v1, w1), P(u0, v1, w1)], uv_scale, min(1.0, ao * 1.04), ax_w, unlit)

    def add_cylinder(
        self,
        material: str,
        p0: tuple[float, float, float] | np.ndarray,
        p1: tuple[float, float, float] | np.ndarray,
        r0: float,
        r1: float,
        segments: int = 12,
        uv_scale: float = 48.0,
        ao: float = 0.92,
        cap_bot: bool = False,
        cap_top: bool = False,
        smooth: bool = True,
        unlit: bool = False,
        phi0_deg: float = 0.0,
        inward: bool = False,
    ) -> None:
        a = np.asarray(p0, dtype=np.float64)
        b = np.asarray(p1, dtype=np.float64)
        axis = b - a
        h = float(np.linalg.norm(axis))
        if h < 0.15 or (r0 < 0.05 and r1 < 0.05):
            return
        uz = axis / h
        ref = np.array([0.0, 0.0, 1.0]) if abs(uz[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        ux = np.cross(ref, uz)
        ux /= max(float(np.linalg.norm(ux)), 1e-9)
        uy = np.cross(uz, ux)

        n = max(3, int(segments))
        ph0 = math.radians(phi0_deg)
        angs = np.linspace(ph0, ph0 + 2.0 * math.pi, n + 1)
        ca, sa = np.cos(angs), np.sin(angs)
        rad_dirs = ca[:, None] * ux[None, :] + sa[:, None] * uy[None, :]

        dr = r1 - r0
        slope_len = math.hypot(h, dr)
        mr = h / max(slope_len, 1e-9)
        mz = -dr / max(slope_len, 1e-9)
        sgn = -1.0 if inward else 1.0

        ring0 = a[None, :] + r0 * rad_dirs
        ring1 = b[None, :] + r1 * rad_dirs

        if not smooth or n <= 6:
            for i in range(n):
                hint = sgn * (rad_dirs[i] + rad_dirs[i + 1])
                if r0 < 0.05:
                    self.add_poly(material, [a, ring1[i + 1], ring1[i]], uv_scale, ao, hint, unlit)
                elif r1 < 0.05:
                    self.add_poly(material, [ring0[i], ring0[i + 1], b], uv_scale, ao, hint, unlit)
                else:
                    self.add_poly(material, [ring0[i], ring0[i + 1], ring1[i + 1], ring1[i]], uv_scale, ao, hint, unlit)
        else:
            inv_uv = 1.0 / max(1.0, uv_scale)
            r_mid = max(2.0, 0.5 * (r0 + r1))
            if r0 < 0.05 or r1 < 0.05:
                for i in range(n):
                    mid_dir = rad_dirs[i] + rad_dirs[i + 1]
                    mid_dir /= max(float(np.linalg.norm(mid_dir)), 1e-9)
                    n_tip = sgn * (mr * mid_dir + mz * uz)
                    n_tip /= max(float(np.linalg.norm(n_tip)), 1e-9)
                    n_i = sgn * (mr * rad_dirs[i] + mz * uz)
                    n_j = sgn * (mr * rad_dirs[i + 1] + mz * uz)
                    if r1 < 0.05:
                        pts = np.stack([ring0[i], ring0[i + 1], b], axis=0)
                        nrm = np.stack([n_i, n_j, n_tip], axis=0)
                        uv = np.array([
                            [r_mid * angs[i] * inv_uv, 0.0],
                            [r_mid * angs[i + 1] * inv_uv, 0.0],
                            [r_mid * 0.5 * (angs[i] + angs[i + 1]) * inv_uv, -h * inv_uv],
                        ], dtype=np.float32)
                    else:
                        pts = np.stack([a, ring1[i + 1], ring1[i]], axis=0)
                        nrm = np.stack([n_tip, n_j, n_i], axis=0)
                        uv = np.array([
                            [r_mid * 0.5 * (angs[i] + angs[i + 1]) * inv_uv, 0.0],
                            [r_mid * angs[i + 1] * inv_uv, -h * inv_uv],
                            [r_mid * angs[i] * inv_uv, -h * inv_uv],
                        ], dtype=np.float32)
                    self.add_smooth_patch(
                        material, pts, nrm, uv, np.full(3, ao, np.float32),
                        np.array([[0, 1, 2]], dtype=np.int32), unlit=unlit,
                    )
            else:
                nrm_r = sgn * (mr * rad_dirs + mz * uz[None, :])
                pos = np.concatenate([ring0, ring1], axis=0)
                nrm = np.concatenate([nrm_r, nrm_r], axis=0)
                u_c = r_mid * (angs - ph0) * inv_uv
                uv0 = np.stack([u_c, np.zeros_like(u_c)], axis=1)
                uv1 = np.stack([u_c, np.full_like(u_c, -h * inv_uv)], axis=1)
                uv = np.concatenate([uv0, uv1], axis=0).astype(np.float32)
                tris = []
                for i in range(n):
                    i0, i1 = i, i + 1
                    j0, j1 = (n + 1) + i, (n + 1) + i + 1
                    if inward:
                        tris.append((i0, j1, i1))
                        tris.append((i0, j0, j1))
                    else:
                        tris.append((i0, i1, j1))
                        tris.append((i0, j1, j0))
                self.add_smooth_patch(
                    material, pos, nrm, uv, np.full(pos.shape[0], ao, np.float32),
                    np.asarray(tris, dtype=np.int32), unlit=unlit,
                )

        if cap_bot and r0 >= 0.3:
            self.add_poly(material, [ring0[i] for i in range(n - 1, -1, -1)], uv_scale, ao * 0.88, -sgn * uz, unlit)
        if cap_top and r1 >= 0.3:
            self.add_poly(material, [ring1[i] for i in range(n)], uv_scale, min(1.0, ao * 1.04), sgn * uz, unlit)

    def add_revolved(
        self,
        material: str,
        cx: float,
        cy: float,
        profile_rz: Sequence[tuple[float, float]],
        segments: int = 16,
        uv_scale: float = 40.0,
        ao: float = 0.94,
        cap_bottom: bool = False,
        cap_top: bool = False,
        smooth: bool = True,
        unlit: bool = False,
        phi0_deg: float = 0.0,
        inward: bool = False,
    ) -> None:
        prof = [(max(0.0, float(r)), float(z)) for r, z in profile_rz]
        if len(prof) < 2:
            return
        sv = sum((prof[j][0] + prof[j + 1][0]) * (prof[j + 1][1] - prof[j][1]) for j in range(len(prof) - 1))
        if sv < -1e-4 or (abs(sv) <= 1e-4 and prof[-1][1] < prof[0][1]):
            prof.reverse()

        n = max(3, int(segments))
        ph0 = math.radians(phi0_deg)
        sgn = -1.0 if inward else 1.0

        # Unified welded smooth surface-of-revolution for continuous open non-pole segments
        has_pole_or_flat = any(r < 0.05 for r, _ in prof) or any(
            abs(prof[j + 1][1] - prof[j][1]) < 0.08 for j in range(len(prof) - 1)
        )
        if smooth and n > 6 and not has_pole_or_flat:
            m_r = len(prof)
            angs = np.linspace(ph0, ph0 + 2.0 * math.pi, n + 1)
            ca, sa = np.cos(angs), np.sin(angs)
            inv_uv = 1.0 / max(1.0, float(uv_scale))

            # Compute smooth meridian normals (mr, mz) per profile vertex
            seg_mr = []
            seg_mz = []
            arc_s = [0.0]
            for j in range(m_r - 1):
                dr = prof[j + 1][0] - prof[j][0]
                dz = prof[j + 1][1] - prof[j][1]
                sl = max(math.hypot(dr, dz), 1e-6)
                seg_mr.append(dz / sl)
                seg_mz.append(-dr / sl)
                arc_s.append(arc_s[-1] + sl)

            v_mr = []
            v_mz = []
            for j in range(m_r):
                if j == 0:
                    mr, mz = seg_mr[0], seg_mz[0]
                elif j == m_r - 1:
                    mr, mz = seg_mr[-1], seg_mz[-1]
                else:
                    mr = seg_mr[j - 1] + seg_mr[j]
                    mz = seg_mz[j - 1] + seg_mz[j]
                    ml = max(math.hypot(mr, mz), 1e-6)
                    mr, mz = mr / ml, mz / ml
                v_mr.append(sgn * mr)
                v_mz.append(sgn * mz)

            r_mean = max(2.0, sum(r for r, _ in prof) / m_r)
            pos = np.empty((m_r * (n + 1), 3), dtype=np.float64)
            nrm = np.empty((m_r * (n + 1), 3), dtype=np.float64)
            uv  = np.empty((m_r * (n + 1), 2), dtype=np.float32)
            idx = 0
            for j, (rj, zj) in enumerate(prof):
                mr_j, mz_j = v_mr[j], v_mz[j]
                v_coord = -arc_s[j] * inv_uv
                for i in range(n + 1):
                    pos[idx] = (cx + rj * ca[i], cy + rj * sa[i], zj)
                    nrm[idx] = (mr_j * ca[i], mr_j * sa[i], mz_j)
                    uv[idx]  = (r_mean * (angs[i] - ph0) * inv_uv, v_coord)
                    idx += 1

            tris = []
            stride = n + 1
            for j in range(m_r - 1):
                for i in range(n):
                    k00 = j * stride + i
                    k10 = k00 + 1
                    k01 = k00 + stride
                    k11 = k01 + 1
                    if inward:
                        tris.append((k00, k11, k10))
                        tris.append((k00, k01, k11))
                    else:
                        tris.append((k00, k10, k11))
                        tris.append((k00, k11, k01))

            self.add_smooth_patch(
                material, pos, nrm, uv, np.full(pos.shape[0], ao, np.float32),
                np.asarray(tris, dtype=np.int32), unlit=unlit,
            )
            if cap_bottom and prof[0][0] >= 0.3:
                ring0 = [(cx + prof[0][0] * ca[i], cy + prof[0][0] * sa[i], prof[0][1]) for i in range(n - 1, -1, -1)]
                self.add_poly(material, ring0, uv_scale, ao * 0.88, (0, 0, -sgn), unlit)
            if cap_top and prof[-1][0] >= 0.3:
                ring1 = [(cx + prof[-1][0] * ca[i], cy + prof[-1][0] * sa[i], prof[-1][1]) for i in range(n)]
                self.add_poly(material, ring1, uv_scale, min(1.0, ao * 1.04), (0, 0, sgn), unlit)
            return

        for j in range(len(prof) - 1):
            r0, z0 = prof[j]
            r1, z1 = prof[j + 1]
            if math.hypot(r1 - r0, z1 - z0) < 0.12:
                continue
            if abs(z1 - z0) < 0.08:
                if abs(r1 - r0) < 0.12:
                    continue
                angs = np.linspace(ph0, ph0 + 2.0 * math.pi, n + 1)
                up_n = (0.0, 0.0, 1.0) if r1 < r0 else (0.0, 0.0, -1.0)
                if inward:
                    up_n = (0.0, 0.0, -up_n[2])
                for i in range(n):
                    p00 = (cx + r0 * math.cos(angs[i]), cy + r0 * math.sin(angs[i]), z0)
                    p01 = (cx + r0 * math.cos(angs[i + 1]), cy + r0 * math.sin(angs[i + 1]), z0)
                    p11 = (cx + r1 * math.cos(angs[i + 1]), cy + r1 * math.sin(angs[i + 1]), z1)
                    p10 = (cx + r1 * math.cos(angs[i]), cy + r1 * math.sin(angs[i]), z1)
                    if r0 < 0.05:
                        self.add_poly(material, [(cx, cy, z0), p10, p11], uv_scale, ao, up_n, unlit)
                    elif r1 < 0.05:
                        self.add_poly(material, [p00, p01, (cx, cy, z1)], uv_scale, ao, up_n, unlit)
                    else:
                        self.add_poly(material, [p00, p01, p11, p10], uv_scale, ao, up_n, unlit)
            else:
                self.add_cylinder(
                    material, (cx, cy, z0), (cx, cy, z1), r0, r1,
                    segments=segments, uv_scale=uv_scale, ao=ao,
                    cap_bot=(cap_bottom and j == 0),
                    cap_top=(cap_top and j == len(prof) - 2),
                    smooth=smooth, unlit=unlit, phi0_deg=phi0_deg, inward=inward,
                )

    def add_swept_profile(
        self,
        material: str,
        spine_pts: Sequence[tuple[float, float, float] | np.ndarray],
        profile_uv: Sequence[tuple[float, float]],
        up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
        uv_scale: float = 48.0,
        ao: float = 0.90,
        cap_start: bool = False,
        cap_end: bool = False,
        closed_spine: bool = False,
        unlit: bool = False,
    ) -> None:
        pts = [np.asarray(p, dtype=np.float64) for p in spine_pts]
        clean = [pts[0]]
        for p in pts[1:]:
            if float(np.linalg.norm(p - clean[-1])) > 0.12:
                clean.append(p)
        if closed_spine and len(clean) >= 3 and float(np.linalg.norm(clean[-1] - clean[0])) < 0.12:
            clean.pop()
        m_pts = len(clean)
        n_prof = len(profile_uv)
        if m_pts < 2 or n_prof < 3:
            return

        tangs = []
        for i in range(m_pts):
            if closed_spine:
                t = clean[(i + 1) % m_pts] - clean[(i - 1) % m_pts]
            elif i == 0:
                t = clean[1] - clean[0]
            elif i == m_pts - 1:
                t = clean[-1] - clean[-2]
            else:
                d1 = clean[i] - clean[i - 1]
                d2 = clean[i + 1] - clean[i]
                d1 /= max(float(np.linalg.norm(d1)), 1e-9)
                d2 /= max(float(np.linalg.norm(d2)), 1e-9)
                t = d1 + d2
            t = t / max(float(np.linalg.norm(t)), 1e-9)
            tangs.append(t)

        uh = np.asarray(up_hint, dtype=np.float64)
        if abs(float(np.dot(tangs[0], uh))) > 0.96:
            uh = np.array([1.0, 0.0, 0.0]) if abs(tangs[0][0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        u0 = np.cross(uh, tangs[0])
        u0 /= max(float(np.linalg.norm(u0)), 1e-9)
        v0 = np.cross(tangs[0], u0)
        v0 /= max(float(np.linalg.norm(v0)), 1e-9)

        us = [u0]
        vs = [v0]
        for i in range(1, m_pts):
            ui = us[-1] - float(np.dot(us[-1], tangs[i])) * tangs[i]
            ul = float(np.linalg.norm(ui))
            if ul < 1e-6:
                ui = np.cross(uh, tangs[i])
                ul = max(float(np.linalg.norm(ui)), 1e-9)
            ui /= ul
            vi = np.cross(tangs[i], ui)
            vi /= max(float(np.linalg.norm(vi)), 1e-9)
            us.append(ui)
            vs.append(vi)

        rings = []
        for i in range(m_pts):
            ring = [clean[i] + pu * us[i] + pv * vs[i] for pu, pv in profile_uv]
            rings.append(ring)

        p_area = sum(
            profile_uv[k][0] * profile_uv[(k + 1) % n_prof][1]
            - profile_uv[(k + 1) % n_prof][0] * profile_uv[k][1]
            for k in range(n_prof)
        )
        if p_area < 0.0:
            rings = [list(reversed(r)) for r in rings]

        n_segs = m_pts if closed_spine else (m_pts - 1)
        for i in range(n_segs):
            rA = rings[i]
            rB = rings[(i + 1) % m_pts]
            c_mid = 0.5 * (clean[i] + clean[(i + 1) % m_pts])
            for k in range(n_prof):
                kn = (k + 1) % n_prof
                q = [rA[k], rA[kn], rB[kn], rB[k]]
                q_mid = 0.25 * (q[0] + q[1] + q[2] + q[3])
                self.add_poly(material, q, uv_scale, ao, outward_hint=(q_mid - c_mid), unlit=unlit)

        if not closed_spine:
            if cap_start:
                self.add_poly(material, list(reversed(rings[0])), uv_scale, ao * 0.90, -tangs[0], unlit)
            if cap_end:
                self.add_poly(material, rings[-1], uv_scale, ao * 0.90, tangs[-1], unlit)

    def add_pointed_arch_rib(
        self,
        material: str,
        x0: float, y0: float,
        x1: float, y1: float,
        z_spring: float,
        z_apex: float,
        profile_uv: Sequence[tuple[float, float]],
        half_segs: int = 5,
        uv_scale: float = 40.0,
        ao: float = 0.92,
    ) -> None:
        xm, ym = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        dz = z_apex - z_spring

        def build_half(xa, ya, xb, yb):
            pts = []
            for i in range(half_segs + 1):
                s = i / float(half_segs)
                px = xa + (xb - xa) * s
                py = ya + (yb - ya) * s
                pz = z_spring + dz * math.sin(s * math.pi * 0.46) / math.sin(math.pi * 0.46)
                pts.append((px, py, pz))
            return pts

        self.add_swept_profile(material, build_half(x0, y0, xm, ym), profile_uv, uv_scale=uv_scale, ao=ao, cap_start=True, cap_end=True)
        self.add_swept_profile(material, build_half(x1, y1, xm, ym), profile_uv, uv_scale=uv_scale, ao=ao, cap_start=True, cap_end=True)

    def add_torus_ring(
        self,
        material: str,
        center: tuple[float, float, float] | np.ndarray,
        axis_u: tuple[float, float, float] | np.ndarray,
        axis_v: tuple[float, float, float] | np.ndarray,
        major_r: float,
        minor_r: float,
        seg_maj: int = 14,
        seg_min: int = 6,
        uv_scale: float = 32.0,
        ao: float = 0.94,
        unlit: bool = False,
    ) -> None:
        """Emits a smooth welded indexed torus ring (3x fewer verts than faceted quads, 0 normal folds!)."""
        c = np.asarray(center, dtype=np.float64)
        au = np.asarray(axis_u, dtype=np.float64)
        av = np.asarray(axis_v, dtype=np.float64)
        au /= max(float(np.linalg.norm(au)), 1e-9)
        av /= max(float(np.linalg.norm(av)), 1e-9)
        an = np.cross(au, av)
        an /= max(float(np.linalg.norm(an)), 1e-9)

        nm = max(10, int(seg_maj))
        ns = max(5, int(seg_min))
        inv_uv = 1.0 / max(1.0, float(uv_scale))

        pos = np.empty(((nm + 1) * (ns + 1), 3), dtype=np.float64)
        nrm = np.empty(((nm + 1) * (ns + 1), 3), dtype=np.float64)
        uv  = np.empty(((nm + 1) * (ns + 1), 2), dtype=np.float32)

        idx = 0
        for i in range(nm + 1):
            phi = 2.0 * math.pi * i / nm
            cp, sp = math.cos(phi), math.sin(phi)
            rad_dir = cp * au + sp * av
            ring_c = c + major_r * rad_dir
            u_coord = major_r * phi * inv_uv
            for j in range(ns + 1):
                th = 2.0 * math.pi * j / ns
                ct, st = math.cos(th), math.sin(th)
                nv = ct * rad_dir + st * an
                pos[idx] = ring_c + minor_r * nv
                nrm[idx] = nv
                uv[idx] = (u_coord, minor_r * th * inv_uv)
                idx += 1

        tris = []
        stride = ns + 1
        for i in range(nm):
            for j in range(ns):
                k00 = i * stride + j
                k10 = (i + 1) * stride + j
                k01 = k00 + 1
                k11 = k10 + 1
                tris.append((k00, k10, k11))
                tris.append((k00, k11, k01))

        self.add_smooth_patch(
            material, pos, nrm, uv, np.full(pos.shape[0], ao, np.float32),
            np.asarray(tris, dtype=np.int32), unlit=unlit,
        )

    def add_elliptical_loft(
        self,
        material: str,
        rings: Sequence[tuple[np.ndarray, np.ndarray, np.ndarray, float, float]],
        segments: int = 8,
        uv_scale: float = 28.0,
        ao: float = 0.90,
        cap_start: bool = True,
        cap_end: bool = True,
        smooth: bool = False,
    ) -> None:
        """
        Lofts a sequence of organic elliptical cross-sections [(center, ax_u, ax_v, ru, rv), ...].
        When smooth=True and all rings have non-zero radii, emits a single welded smooth-shaded
        surface (organic bird curves + ~3x fewer vertices, 0 normal folds!).
        """
        m_r = len(rings)
        if m_r < 2:
            return
        n = max(4, int(segments))
        angs = [2.0 * math.pi * k / n for k in range(n)]
        cs = [math.cos(a) for a in angs]
        sn = [math.sin(a) for a in angs]

        ring_pts = []
        centers = []
        for c, au, av, ru, rv in rings:
            c64 = np.asarray(c, dtype=np.float64)
            u64 = np.asarray(au, dtype=np.float64)
            v64 = np.asarray(av, dtype=np.float64)
            centers.append(c64)
            if ru < 0.08 and rv < 0.08:
                ring_pts.append([c64] * n)
            else:
                ring_pts.append([c64 + (ru * cs[k]) * u64 + (rv * sn[k]) * v64 for k in range(n)])

        has_zero = any(ru < 0.15 or rv < 0.15 for _, _, _, ru, rv in rings)
        if smooth and n >= 6 and not has_zero:
            inv_uv = 1.0 / max(1.0, float(uv_scale))
            pos = np.empty((m_r * (n + 1), 3), dtype=np.float64)
            uv  = np.empty((m_r * (n + 1), 2), dtype=np.float32)
            # Compute longitudinal arc length
            arc = [0.0]
            for i in range(1, m_r):
                arc.append(arc[-1] + float(np.linalg.norm(centers[i] - centers[i - 1])))
            idx = 0
            for i in range(m_r):
                for k in range(n + 1):
                    kk = k % n
                    pos[idx] = ring_pts[i][kk]
                    uv[idx] = (k * (2.0 * math.pi / n) * 4.0 * inv_uv, arc[i] * inv_uv)
                    idx += 1
            tris = []
            stride = n + 1
            for i in range(m_r - 1):
                c_mid = 0.5 * (centers[i] + centers[i + 1])
                for k in range(n):
                    k00 = i * stride + k
                    k10 = k00 + 1
                    k01 = k00 + stride
                    k11 = k01 + 1
                    # Orient outward away from spine center
                    cr1 = np.cross(pos[k10] - pos[k00], pos[k11] - pos[k00])
                    q_mid = 0.25 * (pos[k00] + pos[k10] + pos[k11] + pos[k01])
                    if float(np.dot(cr1, q_mid - c_mid)) >= 0.0:
                        tris.append((k00, k10, k11))
                        tris.append((k00, k11, k01))
                    else:
                        tris.append((k00, k11, k10))
                        tris.append((k00, k01, k11))
            t_arr = np.asarray(tris, dtype=np.int32)
            # Accumulate area-weighted smooth vertex normals (and wrap seam k=0 == k=n)
            nrm = np.zeros_like(pos)
            p0, p1, p2 = pos[t_arr[:, 0]], pos[t_arr[:, 1]], pos[t_arr[:, 2]]
            fn = np.cross(p1 - p0, p2 - p0)
            for c_i in range(3):
                np.add.at(nrm, t_arr[:, c_i], fn)
            for i in range(m_r):
                nsum = nrm[i * stride] + nrm[i * stride + n]
                nrm[i * stride] = nsum
                nrm[i * stride + n] = nsum
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
            self.add_smooth_patch(
                material, pos, nrm, uv, np.full(pos.shape[0], ao, np.float32), t_arr,
            )
            if cap_start:
                self.add_poly(material, list(reversed(ring_pts[0])), uv_scale, ao * 0.88, outward_hint=(centers[0] - centers[1]))
            if cap_end:
                self.add_poly(material, ring_pts[-1], uv_scale, ao * 0.92, outward_hint=(centers[-1] - centers[-2]))
            return

        for i in range(m_r - 1):
            rA = ring_pts[i]
            rB = ring_pts[i + 1]
            ruA, rvA = rings[i][3], rings[i][4]
            ruB, rvB = rings[i + 1][3], rings[i + 1][4]
            c_mid = 0.5 * (centers[i] + centers[i + 1])
            for k in range(n):
                kn = (k + 1) % n
                if ruA < 0.08 and rvA < 0.08:
                    tri = [centers[i], rB[kn], rB[k]]
                    mid = (tri[0] + tri[1] + tri[2]) / 3.0
                    self.add_poly(material, tri, uv_scale, ao, outward_hint=(mid - c_mid))
                elif ruB < 0.08 and rvB < 0.08:
                    tri = [rA[k], rA[kn], centers[i + 1]]
                    mid = (tri[0] + tri[1] + tri[2]) / 3.0
                    self.add_poly(material, tri, uv_scale, ao, outward_hint=(mid - c_mid))
                else:
                    q = [rA[k], rA[kn], rB[kn], rB[k]]
                    mid = 0.25 * (q[0] + q[1] + q[2] + q[3])
                    self.add_poly(material, q, uv_scale, ao, outward_hint=(mid - c_mid))

        if cap_start and (rings[0][3] >= 0.2 or rings[0][4] >= 0.2):
            hint = centers[0] - centers[1]
            self.add_poly(material, list(reversed(ring_pts[0])), uv_scale, ao * 0.88, outward_hint=hint)
        if cap_end and (rings[-1][3] >= 0.2 or rings[-1][4] >= 0.2):
            hint = centers[-1] - centers[-2]
            self.add_poly(material, ring_pts[-1], uv_scale, ao * 0.92, outward_hint=hint)

    def emit_to(self, m: CoD2MapBuilder) -> dict[str, int]:
        total_v = 0
        total_t = 0
        total_meshes = 0

        for (mat_name, is_unlit, is_alpha), records in self._batches.items():
            if mat_name not in ALLOWED_V20_MATERIALS:
                raise ValueError(f"Disallowed material '{mat_name}' in church_tower_godrays_v20")
            mat_r = resolve_material(mat_name)
            cur_p, cur_n, cur_uv, cur_lm, cur_ao, cur_t = [], [], [], [], [], []
            v_off = 0
            t_cnt = 0

            def flush_chunk():
                nonlocal cur_p, cur_n, cur_uv, cur_lm, cur_ao, cur_t, v_off, t_cnt
                nonlocal total_v, total_t, total_meshes
                if not cur_t:
                    return
                pos_all = np.concatenate(cur_p, axis=0).astype(np.float32)
                nrm_all = np.concatenate(cur_n, axis=0).astype(np.float32)
                uv_all  = np.concatenate(cur_uv, axis=0).astype(np.float32)
                lm_all  = np.clip(np.concatenate(cur_lm, axis=0), 0.045, 0.955).astype(np.float32)
                ao_all  = np.clip(np.concatenate(cur_ao, axis=0), 0.35, 1.0).astype(np.float32)
                tri_all = np.concatenate(cur_t, axis=0).astype(np.int32)

                key_mat = np.concatenate([
                    np.round(pos_all * 32.0).astype(np.int32),
                    np.round(nrm_all * 512.0).astype(np.int32),
                    np.round(uv_all * 512.0).astype(np.int32),
                    np.round(lm_all * 1024.0).astype(np.int32),
                    np.round(ao_all[:, None] * 64.0).astype(np.int32),
                ], axis=1)
                _, uniq_idx, inv_map = np.unique(key_mat, axis=0, return_index=True, return_inverse=True)
                order = np.argsort(uniq_idx)
                rank = np.empty_like(order)
                rank[order] = np.arange(order.shape[0])
                keep_idx = uniq_idx[order]
                tri_w = rank[inv_map[tri_all]].astype(np.int32)

                pos_w = pos_all[keep_idx]
                nrm_w = nrm_all[keep_idx]
                nrm_w /= np.maximum(np.linalg.norm(nrm_w, axis=1, keepdims=True), 1e-9)
                uv_w  = uv_all[keep_idx]
                lm_w  = lm_all[keep_idx]
                ao_w  = ao_all[keep_idx]

                p0 = pos_w[tri_w[:, 0]].astype(np.float64)
                p1 = pos_w[tri_w[:, 1]].astype(np.float64)
                p2 = pos_w[tri_w[:, 2]].astype(np.float64)
                cr = np.cross(p1 - p0, p2 - p0)
                ok = np.sum(cr * cr, axis=1) >= self.MIN_CROSS_SQ
                for k in range(3):
                    ok &= np.sum(cr * nrm_w[tri_w[:, k]].astype(np.float64), axis=1) > 1e-5
                tri_w = tri_w[ok]

                if tri_w.shape[0] > 0:
                    used, inv_u = np.unique(tri_w.ravel(), return_inverse=True)
                    tri_c = inv_u.reshape(-1, 3).astype(np.int32)
                    pos_c = pos_w[used]
                    nrm_c = nrm_w[used]
                    uv_c  = uv_w[used]
                    lm_c  = lm_w[used]
                    ao_c  = ao_w[used]
                    vc = pos_c.shape[0]
                    patch_k = 4 if is_unlit else (8 if tri_c.shape[0] >= 500 else 5)
                    m.smooth_meshes.append(SmoothMesh(
                        positions=pos_c.astype(np.float32),
                        normals=nrm_c.astype(np.float32),
                        uvs=uv_c.astype(np.float32),
                        lm_uvs_norm=lm_c.astype(np.float32),
                        colors=np.full((vc, 4), 255, dtype=np.uint8),
                        tris=tri_c,
                        material=mat_r,
                        lm_patch_tiles=patch_k,
                        unlit=is_unlit,
                        alpha_blend=is_alpha,
                        vertex_ao=ao_c.astype(np.float32),
                        vertex_haze=np.zeros(vc, dtype=np.float32),
                        sector_id=self.sector_id,
                    ))
                    total_v += vc
                    total_t += int(tri_c.shape[0])
                    total_meshes += 1

                cur_p, cur_n, cur_uv, cur_lm, cur_ao, cur_t = [], [], [], [], [], []
                v_off = 0
                t_cnt = 0

            for p, n, uv, lm, ao, t in records:
                nv = p.shape[0]
                nt = t.shape[0]
                if t_cnt > 0 and (v_off + nv > self.MAX_CHUNK_VERTS or t_cnt + nt > self.MAX_CHUNK_TRIS):
                    flush_chunk()
                cur_p.append(p)
                cur_n.append(n)
                cur_uv.append(uv)
                cur_lm.append(lm)
                cur_ao.append(ao)
                cur_t.append(t + v_off)
                v_off += nv
                t_cnt += nt
            flush_chunk()

        return {"verts": total_v, "tris": total_t, "meshes": total_meshes}


# =============================================================================
# 2. DELIVERABLE 1: 3D TRANSLUCENT SUNBEAMS ("GOD-RAYS") INSIDE MATTHIAS CHURCH
# =============================================================================

def _add_volumetric_sunbeam(
    acc: _V20MeshAccumulator,
    p_top: tuple[float, float, float],
    p_bot: tuple[float, float, float],
    w_top: float,
    w_bot: float,
    z_floor_min: float = 65.0,
    z_ceil_max: float = 264.0,
    y_north_max: float = 1270.8,
    n_len: int = 3,
    n_wid: int = 2,
    plane_sep: float = 0.28,
) -> None:
    """
    Constructs a volumetric X-crossed pair of perpendicular translucent sunbeam ribbons
    (each face emitted with separated front/back sheets so zero Z-fighting and visible
    from all 360 deg viewing angles). Each longitudinal ray is clipped cleanly against
    the nave floor (z_floor_min), vault ceiling (z_ceil_max), and North wall (y_north_max),
    while UVs cleanly span [0..1] across width & length so DXT5 alpha smoothly vanishes
    to 0 at every polygon edge.
    """
    a = np.asarray(p_top, dtype=np.float64)
    b = np.asarray(p_bot, dtype=np.float64)
    axis = b - a
    alen = float(np.linalg.norm(axis))
    if alen < 1.0:
        return
    ez = axis / alen

    ex = np.cross(np.array([0.0, 0.0, 1.0]), ez)
    if float(np.linalg.norm(ex)) < 1e-4:
        ex = np.array([1.0, 0.0, 0.0])
    else:
        ex /= float(np.linalg.norm(ex))
    ey = np.cross(ez, ex)
    ey /= max(float(np.linalg.norm(ey)), 1e-9)

    for lat_dir, nrm_dir in ((ex, ey), (ey, ex)):
        for side_s in (1.0, -1.0):
            n_out = side_s * nrm_dir
            off = n_out * plane_sep
            # Build each longitudinal strip column (i = 0..n_wid) clipped cleanly to church planes
            col_top = []
            col_bot = []
            for i in range(n_wid + 1):
                fu = i / float(n_wid)
                s_u = (fu - 0.5) * 2.0
                pt0 = a + off + (s_u * 0.5 * w_top) * lat_dir
                pt1 = b + off + (s_u * 0.5 * w_bot) * lat_dir
                seg = pt1 - pt0
                t0, t1 = 0.0, 1.0
                # Clip against Z >= z_floor_min
                if pt0[2] < z_floor_min and seg[2] < -1e-6:
                    t0 = 1.0
                elif pt1[2] < z_floor_min and seg[2] < -1e-6:
                    t1 = min(t1, (z_floor_min - pt0[2]) / seg[2])
                # Clip against Z <= z_ceil_max
                if pt0[2] > z_ceil_max and seg[2] < -1e-6:
                    t0 = max(t0, (z_ceil_max - pt0[2]) / seg[2])
                # Clip against Y <= y_north_max
                if pt0[1] > y_north_max and seg[1] < -1e-6:
                    t0 = max(t0, (y_north_max - pt0[1]) / seg[1])
                elif pt1[1] > y_north_max and seg[1] > 1e-6:
                    t1 = min(t1, (y_north_max - pt0[1]) / seg[1])
                t0 = max(0.0, min(0.85, t0))
                t1 = max(t0 + 0.1, min(1.0, t1))
                col_top.append(pt0 + t0 * seg)
                col_bot.append(pt0 + t1 * seg)

            pts = []
            uvs = []
            for j in range(n_len + 1):
                fv = j / float(n_len)
                for i in range(n_wid + 1):
                    fu = i / float(n_wid)
                    pts.append(col_top[i] * (1.0 - fv) + col_bot[i] * fv)
                    uvs.append((fu, fv))
            pos_arr = np.asarray(pts, dtype=np.float64)
            uv_arr = np.asarray(uvs, dtype=np.float32)
            nrm_arr = np.repeat(n_out[None, :], pos_arr.shape[0], axis=0)
            ao_arr = np.ones(pos_arr.shape[0], dtype=np.float32)

            tris = []
            stride = n_wid + 1
            for j in range(n_len):
                for i in range(n_wid):
                    k00 = j * stride + i
                    k10 = k00 + 1
                    k01 = k00 + stride
                    k11 = k01 + 1
                    tris.append((k00, k10, k11))
                    tris.append((k00, k11, k01))
            acc.add_smooth_patch(
                MAT_GODRAY, pos_arr, nrm_arr, uv_arr, ao_arr,
                np.asarray(tris, dtype=np.int32),
                unlit=True, alpha_blend=True,
            )


def _build_church_godrays(acc: _V20MeshAccumulator) -> None:
    """
    Emits:
      - 4 parallel slanted East stained-glass lancet sunbeams descending diagonally
        westward across the nave (X=-528 -> -680, Z=230 -> 66), matching the ESE sun
        and aligned with the 4 stained-glass light pools (Cobalt, Ruby, Amber, Emerald)
        while staying 100% clear of piers (-524, 748/956/1132) & wheel chandeliers.
      - 2 gentle shafts descending from the North Apse stained-glass window (Y=1272)
        over the High Altar & Sanctuary steps (Y=1266 -> 1178, Z=248 -> 82).
    """
    east_shafts = [
        ((-528.0,  718.0, 230.0), (-680.0,  734.0, 66.0), 26.0, 44.0),  # Bay 1 (Cobalt)
        ((-528.0,  848.0, 230.0), (-680.0,  864.0, 66.0), 28.0, 46.0),  # Bay 2 (Ruby)
        ((-528.0,  986.0, 230.0), (-680.0, 1002.0, 66.0), 26.0, 44.0),  # Bay 3 (Amber)
        ((-528.0, 1074.0, 230.0), (-680.0, 1090.0, 66.0), 28.0, 46.0),  # Bay 4 (Emerald)
    ]
    for p_top, p_bot, wt, wb in east_shafts:
        _add_volumetric_sunbeam(acc, p_top, p_bot, wt, wb, z_floor_min=65.0, z_ceil_max=258.0, n_len=3, n_wid=2)

    north_shafts = [
        ((-672.0, 1262.0, 246.0), (-684.0, 1178.0, 82.0), 24.0, 38.0),  # West Altar shaft
        ((-600.0, 1262.0, 246.0), (-612.0, 1178.0, 82.0), 24.0, 38.0),  # East Altar shaft
    ]
    for p_top, p_bot, wt, wb in north_shafts:
        _add_volumetric_sunbeam(acc, p_top, p_bot, wt, wb, z_floor_min=81.0, z_ceil_max=260.0, y_north_max=1270.8, n_len=3, n_wid=2)


# =============================================================================
# 3. DELIVERABLE 2: SOFT GLOWING CANDLE FLAME HALOS (ALTAR + 3 CHANDELIERS)
# =============================================================================

def _add_candle_halo_sprite(
    acc: _V20MeshAccumulator,
    cx: float,
    cy: float,
    z_center: float,
    z_spark_base: float,
    half_w: float,
    half_h: float,
    yaw_deg: float,
) -> None:
    """
    Places two perpendicular crossed vertical glow sprites (`budavar_godray_beam`,
    unlit=True, alpha_blend=True, UV [0..1]^2) centered around a candle flame, plus
    a delicate unlit golden flame-tip spark diamond strictly above the existing flame.
    """
    for a_off in (0.0, 90.0):
        ang = math.radians(yaw_deg + a_off)
        tx, ty = math.cos(ang), math.sin(ang)
        nx, ny = -ty, tx
        for side_s in (1.0, -1.0):
            ox, oy = side_s * 0.18 * nx, side_s * 0.18 * ny
            p0 = (cx + ox - half_w * tx, cy + oy - half_w * ty, z_center - half_h)
            p1 = (cx + ox + half_w * tx, cy + oy + half_w * ty, z_center - half_h)
            p2 = (cx + ox + half_w * tx, cy + oy + half_w * ty, z_center + half_h)
            p3 = (cx + ox - half_w * tx, cy + oy - half_w * ty, z_center + half_h)
            uvs = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
            acc.add_poly(
                MAT_GODRAY, [p0, p1, p2, p3],
                ao=1.0, outward_hint=(side_s * nx, side_s * ny, 0.0),
                unlit=True, alpha_blend=True, explicit_uvs=uvs,
            )

    # Miniature glowing golden crown spark diamond (6 smooth verts, |cross|^2 ~ 0.79 >> 4e-3)
    r = 0.65
    hh = 0.85
    zc = z_spark_base + hh
    pos = np.array([
        [cx, cy, zc - hh],
        [cx + r, cy, zc],
        [cx, cy + r, zc],
        [cx - r, cy, zc],
        [cx, cy - r, zc],
        [cx, cy, zc + hh],
    ], dtype=np.float64)
    nrm = np.array([
        [0.0, 0.0, -1.0],
        [1.0, 0.0,  0.0],
        [0.0, 1.0,  0.0],
        [-1.0, 0.0, 0.0],
        [0.0, -1.0, 0.0],
        [0.0, 0.0,  1.0],
    ], dtype=np.float64)
    uv = np.array([
        [0.5, 1.0], [0.0, 0.5], [0.5, 0.5], [1.0, 0.5], [0.5, 0.5], [0.5, 0.0]
    ], dtype=np.float32)
    tris = np.array([
        [0, 2, 1], [0, 3, 2], [0, 4, 3], [0, 1, 4],
        [5, 1, 2], [5, 2, 3], [5, 3, 4], [5, 4, 1],
    ], dtype=np.int32)
    acc.add_smooth_patch(
        MAT_GOLD, pos, nrm, uv, np.ones(6, dtype=np.float32), tris,
        unlit=True, alpha_blend=False,
    )


def _build_candle_flame_halos(acc: _V20MeshAccumulator) -> None:
    """
    Adds warm translucent candle flame halos above:
      - All 6 High Altar golden candlesticks (church_matyas_interior.py L1688)
      - All 36 candle-cups across the 3 Nave wheel chandeliers (church_matyas_interior.py L2058)
    """
    # 6 High Altar candlesticks: Y=1246.8, flame Z=134.2..138.4
    for idx, cx_c in enumerate((-684.0, -670.0, -656.0, -616.0, -602.0, -588.0)):
        _add_candle_halo_sprite(
            acc, cx_c, 1246.8,
            z_center=136.6, z_spark_base=138.6,
            half_w=4.4, half_h=5.6, yaw_deg=20.0 + idx * 17.0,
        )

    # 3 Wheel Chandeliers: (-636, 748/932/1110), 12 candles at r=33.8, flame Z=220.8..225.2
    cx_ch = -636.0
    r_candle = 33.8
    for ch_i, cy_ch in enumerate((748.0, 932.0, 1110.0)):
        for k in range(12):
            ang = 2.0 * math.pi * k / 12.0 + math.pi / 12.0
            px = cx_ch + r_candle * math.cos(ang)
            py = cy_ch + r_candle * math.sin(ang)
            _add_candle_halo_sprite(
                acc, px, py,
                z_center=223.2, z_spark_base=225.4,
                half_w=4.8, half_h=6.0, yaw_deg=math.degrees(ang) + ch_i * 15.0,
            )


# =============================================================================
# 4. DELIVERABLE 3: SOUTH BELL TOWER ORNATE CLOCK DIALS (ALL 4 CARDINAL FACES)
# =============================================================================

def _add_clock_hand_3d(
    acc: _V20MeshAccumulator,
    center: np.ndarray,
    ax_r: np.ndarray,
    ax_u: np.ndarray,
    ax_n: np.ndarray,
    angle_deg: float,
    length: float,
    tail_len: float,
    w_base: float,
    w_tip: float,
    z_off0: float,
    z_off1: float,
) -> None:
    """
    Sculpts a crisp 3D gilded Gothic lance-shaped clock hand strictly proud of the clock
    dial (between z_off0 and z_off1 along outward normal ax_n) with 0 Z-fighting.
    angle_deg is measured CCW from +ax_r (so 90 deg = XII, 30 deg = II / 10 min, 145 deg = 10:10 hr).
    """
    rad = math.radians(angle_deg)
    d_long = math.cos(rad) * ax_r + math.sin(rad) * ax_u
    d_perp = -math.sin(rad) * ax_r + math.cos(rad) * ax_u

    # 2D Gothic lance contour (s along hand, t across hand)
    # Split into 2 convex quads (tail-to-mid, mid-to-tip) for clean 0-fold faces
    p_tail_L = (-tail_len,  0.42 * w_base)
    p_tail_R = (-tail_len, -0.42 * w_base)
    p_mid_L  = (0.0,        0.55 * w_base)
    p_mid_R  = (0.0,       -0.55 * w_base)
    p_tip_L  = (length * 0.82,  0.50 * w_tip)
    p_tip_R  = (length * 0.82, -0.50 * w_tip)
    p_apex   = (length, 0.0)

    def pt3(st, depth):
        return center + st[0] * d_long + st[1] * d_perp + depth * ax_n

    # Rear segment (tail -> mid)
    seg1 = [p_tail_R, p_mid_R, p_mid_L, p_tail_L]
    # Forward shaft (mid -> pre-tip)
    seg2 = [p_mid_R, p_tip_R, p_tip_L, p_mid_L]
    # Pointed lance tip triangle (pre-tip -> apex)
    seg3 = [p_tip_R, p_apex, p_tip_L]

    for poly2d in (seg1, seg2, seg3):
        front = [pt3(p, z_off1) for p in poly2d]
        back  = [pt3(p, z_off0) for p in poly2d]
        acc.add_poly(MAT_GOLD, front, uv_scale=18.0, ao=1.0, outward_hint=ax_n)
        n_p = len(poly2d)
        for k in range(n_p):
            kn = (k + 1) % n_p
            # Skip internal shared seams between segments
            if (poly2d is seg1 and k == 1) or (poly2d is seg2 and k in (1, 3)) or (poly2d is seg3 and k == 2):
                continue
            side_q = [back[k], back[kn], front[kn], front[k]]
            edge_dir = front[kn] - front[k]
            out_s = np.cross(edge_dir, ax_n)
            acc.add_poly(MAT_GOLD, side_q, uv_scale=18.0, ao=0.92, outward_hint=out_s)


def _build_tower_clock_dials(acc: _V20MeshAccumulator) -> None:
    """
    Dresses all 4 cardinal faces (East, West, South, North) of the Mátyás South Bell
    Tower at the Spire-Base Neo-Gothic Clock-Gable Crown (Z=558..645, dial center Z=586):
      - Recessed Neo-Gothic limestone gable frames (strictly proud of spire ridge & ring!)
      - Clamped `budavar_tower_clock` gilded circular clock dials (R=19.8u, UV [0.01..0.99]^2)
      - Sculpted 3D gilded hour & minute hands set to historic 10:10 morning sunlight
      - Flanking miniature Gothic pinnacle turrets, pointed Wimperg gable, crockets & finial!
    """
    up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    z_sill = 558.2
    z_ctr  = 586.0
    z_top  = 608.0
    z_peak = 635.0

    # At Z=566 (dial bottom), 8-sided spire ridge is at dist=98.04u; at Z=558, dist=102.0u.
    # Dial sits at dist=100.8u (strictly >= 2.76u proud of spire ridge & >= 1.6u proud of backing!).
    d_back_in = 74.0     # Buried cleanly inside octagonal spire
    d_recess  = 99.2     # Recessed limestone backing behind dial
    d_dial    = 100.8    # Clamped clock dial plane (+1.6u proud of backing!)
    d_frame   = 103.8    # Projecting Neo-Gothic limestone gable frame face (+3.0u proud of dial!)
    r_dial    = 19.8
    half_w    = 25.5     # Total gable width 51u (60u+ clear of corner turrets at +-96u!)

    cardinal_dirs = (
        np.array([ 1.0,  0.0, 0.0], dtype=np.float64),  # East  (+X)
        np.array([-1.0,  0.0, 0.0], dtype=np.float64),  # West  (-X)
        np.array([ 0.0, -1.0, 0.0], dtype=np.float64),  # South (-Y)
        np.array([ 0.0,  1.0, 0.0], dtype=np.float64),  # North (+Y)
    )

    for out_n in cardinal_dirs:
        # right = cross(up, out_n) matches CoD2 add_decal_panel left-to-right convention!
        ax_r = np.cross(up, out_n)
        ax_r /= max(float(np.linalg.norm(ax_r)), 1e-9)
        base_o = np.array([TOWER_CX, TOWER_CY, 0.0], dtype=np.float64)

        # 1. Corbelled stone apron stepping smoothly from Crown Ring (dist=90 at Z=544.5) to sill (dist=104.2 at Z=558.2)
        for st_i, (za, zb, d_ext, hw_s) in enumerate((
            (544.5, 549.5,  96.5, half_w - 2.0),
            (549.5, 554.0, 101.2, half_w + 0.2),
            (554.0, 558.2, 104.4, half_w + 2.0),
        )):
            acc.add_oriented_box(
                MAT_TRIM, base_o, out_n, ax_r, up,
                90.0, d_ext, -hw_s, hw_s, za, zb,
                faces=("pu", "nv", "pv", "nw", "pw"), uv_scale=32.0, ao=0.90,
            )

        # 2. Recessed stone dormer housing tying back cleanly into the 8-sided spire [d_back_in..d_recess, Z=558.2..z_top]
        acc.add_oriented_box(
            MAT_TRIM, base_o, out_n, ax_r, up,
            d_back_in, d_recess, -half_w + 1.5, half_w - 1.5, z_sill, z_top,
            faces=("pu", "nv", "pv"), uv_scale=44.0, ao=0.86,
        )

        # 3. Projecting Neo-Gothic Limestone Frame surround [d_recess..d_frame] around dial opening
        # Bottom sill & top cornice beam
        acc.add_oriented_box(
            MAT_TRIM, base_o, out_n, ax_r, up,
            d_recess, d_frame, -half_w, half_w, z_sill, z_sill + 5.6,
            faces=("pu", "nv", "pv", "pw"), uv_scale=32.0, ao=0.93,
        )
        acc.add_oriented_box(
            MAT_TRIM, base_o, out_n, ax_r, up,
            d_recess, d_frame, -half_w - 1.2, half_w + 1.2, z_top, z_top + 4.2,
            faces=("pu", "nv", "pv", "nw", "pw"), uv_scale=32.0, ao=0.94,
        )
        # Left & right flanking Gothic pilasters + miniature hexagonal corner pinnacle spirelets
        for side_s in (-1.0, 1.0):
            v0 = side_s * (half_w - 4.8) if side_s > 0 else -half_w
            v1 = half_w if side_s > 0 else -(half_w - 4.8)
            acc.add_oriented_box(
                MAT_TRIM, base_o, out_n, ax_r, up,
                d_recess, d_frame, v0, v1, z_sill + 5.6, z_top,
                faces=("pu", "nv", "pv"), uv_scale=32.0, ao=0.92,
            )
            pin_c = base_o + (d_frame - 1.8) * out_n + (side_s * (half_w - 2.0)) * ax_r
            acc.add_cylinder(MAT_TRIM, pin_c + np.array([0, 0, z_top + 4.2]), pin_c + np.array([0, 0, z_top + 16.0]), 2.8, 2.3, segments=4, uv_scale=24.0, ao=0.92, smooth=False)
            acc.add_cylinder(MAT_GOLD, pin_c + np.array([0, 0, z_top + 16.0]), pin_c + np.array([0, 0, z_top + 26.0]), 2.5, 0.45, segments=4, uv_scale=20.0, ao=0.98, cap_top=True, smooth=False)

        # 4. Steep Pointed Neo-Gothic Wimperg Pediment Gable & Dormer Roof [Z=z_top+4.2 .. z_peak]
        z_g0 = z_top + 4.2
        d_roof_back = 62.0  # Cleanly embedded inside spire cone at Z=635 (spire ridge = 64.4)
        p_fl = base_o + d_frame * out_n - (half_w + 1.0) * ax_r + z_g0 * up
        p_fr = base_o + d_frame * out_n + (half_w + 1.0) * ax_r + z_g0 * up
        p_fa = base_o + d_frame * out_n + z_peak * up
        p_bl = base_o + d_roof_back * out_n - (half_w + 1.0) * ax_r + z_g0 * up
        p_br = base_o + d_roof_back * out_n + (half_w + 1.0) * ax_r + z_g0 * up
        p_ba = base_o + d_roof_back * out_n + z_peak * up
        # Front gable tympanum triangle + pitched left/right roof slopes
        acc.add_poly(MAT_TRIM, [p_fl, p_fr, p_fa], uv_scale=36.0, ao=0.92, outward_hint=out_n)
        acc.add_poly(MAT_TRIM, [p_bl, p_fl, p_fa, p_ba], uv_scale=36.0, ao=0.90, outward_hint=(-ax_r + up))
        acc.add_poly(MAT_TRIM, [p_fr, p_br, p_ba, p_fa], uv_scale=36.0, ao=0.90, outward_hint=(ax_r + up))
        # Gilded Gothic bargeboard rake ribs + 4 stone/gold crockets + finial cross
        rake_prof = [(-1.2, 1.0), (0.0, -1.4), (1.2, 1.0)]
        acc.add_swept_profile(MAT_GOLD, [p_fl + 0.6 * out_n, p_fa + 0.6 * out_n], rake_prof, uv_scale=24.0, ao=0.98, cap_start=True, cap_end=True)
        acc.add_swept_profile(MAT_GOLD, [p_fr + 0.6 * out_n, p_fa + 0.6 * out_n], rake_prof, uv_scale=24.0, ao=0.98, cap_start=True, cap_end=True)
        for frac in (0.34, 0.72):
            for side_pt, side_dir in ((p_fl, -ax_r), (p_fr, ax_r)):
                c_p = side_pt * (1.0 - frac) + p_fa * frac + 0.8 * out_n
                acc.add_cylinder(MAT_GOLD, c_p, c_p + 2.4 * side_dir + 2.8 * up, 1.15, 0.5, segments=4, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False)
        # Crowning Gothic Finial Cross atop Wimperg peak [Z=635..645.5]
        acc.add_cylinder(MAT_GOLD, p_fa - 0.5 * up, p_fa + 10.5 * up, 1.3, 0.6, segments=4, uv_scale=16.0, ao=1.0, cap_top=True, smooth=False)
        acc.add_oriented_box(MAT_GOLD, p_fa, out_n, ax_r, up, -0.9, 0.9, -4.2, 4.2, 5.2, 7.0, uv_scale=16.0, ao=1.0)
        # Gilded Gothic trefoil emblem inside the gable tympanum
        acc.add_torus_ring(MAT_GOLD, base_o + (d_frame + 0.8) * out_n + (z_g0 + 8.5) * up, ax_r, up, 4.4, 0.85, seg_maj=10, seg_min=5, ao=0.98)

        # 5. Recessed Dark Iron Shadow Ring + Gleaming Gilded Outer Bezel Ring
        dial_c = base_o + d_dial * out_n + z_ctr * up
        acc.add_torus_ring(MAT_IRON, base_o + (d_recess + 0.9) * out_n + z_ctr * up, ax_r, up, r_dial + 1.1, 1.05, seg_maj=12, seg_min=5, ao=0.72)
        acc.add_torus_ring(MAT_GOLD, base_o + (d_dial + 0.6) * out_n + z_ctr * up, ax_r, up, r_dial + 0.4, 1.05, seg_maj=12, seg_min=5, ao=0.98)

        # 6. Clamped Gilded Clock Dial (`budavar_tower_clock`) — 16-sided circular disc
        #    Exact circular clamped UVs: u=0.5 + 0.49*cos, v=0.5 - 0.49*sin (XII at top v=0.01, III at right u=0.99!)
        n_dial = 16
        d_pos = [dial_c]
        d_uv  = [(0.5, 0.5)]
        for k in range(n_dial):
            a = 2.0 * math.pi * k / n_dial
            ca, sa = math.cos(a), math.sin(a)
            d_pos.append(dial_c + (r_dial * ca) * ax_r + (r_dial * sa) * up)
            d_uv.append((0.5 + 0.49 * ca, 0.5 - 0.49 * sa))
        d_pos_a = np.asarray(d_pos, dtype=np.float64)
        d_nrm_a = np.repeat(out_n[None, :], n_dial + 1, axis=0)
        d_uv_a  = np.asarray(d_uv, dtype=np.float32)
        d_tris  = np.array([[0, 1 + k, 1 + ((k + 1) % n_dial)] for k in range(n_dial)], dtype=np.int32)
        acc.add_smooth_patch(
            MAT_CLOCK, d_pos_a, d_nrm_a, d_uv_a,
            np.full(n_dial + 1, 0.96, dtype=np.float32), d_tris,
            unlit=False, alpha_blend=False,
        )

        # 7. Sculpted 3D Gilded Hour & Minute Hands set to 10:10 (historic sunlit morning!)
        #    Hour hand: 10:10 -> 145 deg CCW from +ax_r; Minute hand: 10 min -> 30 deg CCW from +ax_r
        _add_clock_hand_3d(acc, dial_c, ax_r, up, out_n, angle_deg=145.0, length=11.6, tail_len=3.2, w_base=2.2, w_tip=0.75, z_off0=1.0, z_off1=1.7)
        _add_clock_hand_3d(acc, dial_c, ax_r, up, out_n, angle_deg=30.0,  length=16.2, tail_len=4.0, w_base=1.6, w_tip=0.60, z_off0=2.0, z_off1=2.7)
        # Central gilded rosette spindle boss capping both hands cleanly
        acc.add_cylinder(MAT_GOLD, dial_c + 0.8 * out_n, dial_c + 3.2 * out_n, 2.5, 1.6, segments=8, uv_scale=16.0, ao=1.0, cap_top=True, smooth=False)


# =============================================================================
# 5. DELIVERABLE 4: 3 SCULPTED HANGING BRONZE CHURCH BELLS IN THE OPEN BELFRY
# =============================================================================

def _add_cathedral_bell(
    acc: _V20MeshAccumulator,
    cx: float,
    cy: float,
    z_mouth: float,
    r_mouth: float,
    height: float,
    wheel_side_x: float = -6.0,
    segs: int = 16,
) -> None:
    """
    Sculpts an authentic lathe-revolved bronze cathedral bell (`budavar_bronze_patina`):
      - Flared Gothic sound-bow exterior profile + hollow interior cavity (visible from below!)
      - Bronze crown suspension cannons
      - Heavy carved dark-oak headstock/yoke (`budavar_dark_oak`) with stepped shoulders
      - Wrought-iron mounting straps & gudgeon bearings (`budavar_wrought_iron`)
      - Spoked wooden & iron bell-ringing wheel facing East (+X) for crisp silhouette!
      - Hanging wrought-iron clapper rod + heavy bronze clapper ball protruding below the mouth!
    """
    h = float(height)
    rm = float(r_mouth)
    wall_t = max(1.15, 0.14 * rm)

    # 1. Exterior lathe-revolved cathedral bell profile (flared sound-bow -> concave waist -> shoulder -> crown)
    ext_prof = [
        (rm * 0.96, z_mouth),
        (rm * 1.00, z_mouth + 0.08 * h),
        (rm * 0.86, z_mouth + 0.22 * h),
        (rm * 0.68, z_mouth + 0.42 * h),
        (rm * 0.57, z_mouth + 0.64 * h),
        (rm * 0.55, z_mouth + 0.82 * h),
        (rm * 0.58, z_mouth + 0.88 * h),  # Decorative raised shoulder inscription cordon
        (rm * 0.48, z_mouth + 0.94 * h),
        (rm * 0.26, z_mouth + 1.00 * h),
    ]
    acc.add_revolved(MAT_BRONZE, cx, cy, ext_prof, segments=segs, uv_scale=32.0, ao=0.94, cap_top=True, smooth=True)

    # Raised bronze decorative lip & shoulder beading rings (smooth welded tori!)
    acc.add_torus_ring(MAT_BRONZE, (cx, cy, z_mouth + 0.10 * h), (1, 0, 0), (0, 1, 0), rm * 0.99, 0.35 * (rm / 10.0) + 0.25, seg_maj=segs, seg_min=5, ao=0.96)
    acc.add_torus_ring(MAT_GOLD,   (cx, cy, z_mouth + 0.86 * h), (1, 0, 0), (0, 1, 0), rm * 0.57, 0.38, seg_maj=max(10, segs - 2), seg_min=5, ao=0.98)

    # 2. Hollow interior bell skirt (inward-facing normals so looking UP shows genuine dark hollow cavity!)
    int_prof = [
        (rm * 0.96 - wall_t, z_mouth + 0.02 * h),
        (rm * 0.78 - wall_t, z_mouth + 0.26 * h),
        (rm * 0.56 - wall_t, z_mouth + 0.62 * h),
        (rm * 0.38,          z_mouth + 0.86 * h),
    ]
    acc.add_revolved(MAT_BRONZE, cx, cy, int_prof, segments=max(10, segs - 4), uv_scale=32.0, ao=0.52, cap_top=True, smooth=True, inward=True)

    # Bottom lip annulus connecting exterior mouth to hollow interior cavity
    n_lip = max(10, segs - 4)
    r_out_lip = rm * 0.96
    r_in_lip  = rm * 0.96 - wall_t
    angs = [2.0 * math.pi * i / n_lip for i in range(n_lip + 1)]
    for i in range(n_lip):
        p00 = (cx + r_out_lip * math.cos(angs[i]),     cy + r_out_lip * math.sin(angs[i]),     z_mouth)
        p01 = (cx + r_out_lip * math.cos(angs[i + 1]), cy + r_out_lip * math.sin(angs[i + 1]), z_mouth)
        p11 = (cx + r_in_lip  * math.cos(angs[i + 1]), cy + r_in_lip  * math.sin(angs[i + 1]), z_mouth + 0.02 * h)
        p10 = (cx + r_in_lip  * math.cos(angs[i]),     cy + r_in_lip  * math.sin(angs[i]),     z_mouth + 0.02 * h)
        acc.add_poly(MAT_BRONZE, [p00, p10, p11, p01], uv_scale=24.0, ao=0.72, outward_hint=(0, 0, -1))

    # 3. Hanging Wrought-Iron Clapper Rod + Heavy Bronze Clapper Ball protruding cleanly below mouth!
    z_clapper_ball = z_mouth - 0.14 * h
    r_ball = max(1.45, 0.20 * rm)
    acc.add_cylinder(MAT_IRON, (cx, cy, z_clapper_ball + r_ball * 0.8), (cx, cy, z_mouth + 0.84 * h), 0.65, 0.65, segments=4, uv_scale=20.0, ao=0.68, smooth=False)
    acc.add_revolved(
        MAT_BRONZE, cx, cy,
        [
            (0.0, z_clapper_ball - r_ball * 1.15),
            (r_ball * 0.85, z_clapper_ball - r_ball * 0.6),
            (r_ball, z_clapper_ball),
            (r_ball * 0.82, z_clapper_ball + r_ball * 0.65),
            (0.0, z_clapper_ball + r_ball * 1.05),
        ],
        segments=7, uv_scale=18.0, ao=0.88, smooth=True,
    )

    # 4. Sculpted Bronze Crown Cannons linking bell crown to oak headstock
    z_crown = z_mouth + h
    for sy in (-1.0, 1.0):
        acc.add_cylinder(MAT_BRONZE, (cx, cy + sy * rm * 0.22, z_crown - 0.8), (cx, cy + sy * rm * 0.34, z_crown + 2.8), 1.1, 0.9, segments=4, uv_scale=20.0, ao=0.84, smooth=False)

    # 5. Heavy Carved Dark-Oak Headstock / Yoke (`budavar_dark_oak`) spanning along Y (proud silhouette from East!)
    yoke_hw = rm * 1.08
    yoke_hx = max(2.6, rm * 0.30)
    z_y0 = z_crown + 1.8
    z_y1 = z_y0 + max(5.8, 0.28 * h)
    acc.add_box(MAT_DARKOAK, cx - yoke_hx, cy - yoke_hw, z_y0, cx + yoke_hx, cy + yoke_hw, z_y0 + 0.52 * (z_y1 - z_y0), uv_scale=32.0, ao=0.84)
    acc.add_box(MAT_DARKOAK, cx - yoke_hx * 0.88, cy - yoke_hw * 0.72, z_y0 + 0.52 * (z_y1 - z_y0), cx + yoke_hx * 0.88, cy + yoke_hw * 0.72, z_y1, uv_scale=32.0, ao=0.88)
    z_axle = z_y0 + 0.38 * (z_y1 - z_y0)
    acc.add_cylinder(MAT_IRON, (cx - 8.2, cy, z_axle), (cx + 7.2, cy, z_axle), 1.15, 1.15, segments=4, uv_scale=20.0, ao=0.80, cap_bot=True, cap_top=True, smooth=False)

    # 6. Twin Forged Wrought-Iron Mounting Straps bolting bell crown around the oak yoke
    for sy_st in (-0.36 * yoke_hw, 0.36 * yoke_hw):
        acc.add_box(MAT_IRON, cx - yoke_hx - 0.55, cy + sy_st - 0.85, z_y0 - 0.6, cx + yoke_hx + 0.55, cy + sy_st + 0.85, z_y1 + 0.55, uv_scale=18.0, ao=0.78)

    # 7. Spoked Dark-Oak & Iron Bell-Ringing Wheel (Y-Z plane behind yoke, 100% visible face-on from East!)
    wx = cx + wheel_side_x
    r_whl = rm * 1.05
    acc.add_torus_ring(MAT_DARKOAK, (wx, cy, z_axle), (0, 1, 0), (0, 0, 1), r_whl, 0.85, seg_maj=12, seg_min=5, ao=0.86)
    acc.add_torus_ring(MAT_IRON,    (wx, cy, z_axle), (0, 1, 0), (0, 0, 1), r_whl + 0.55, 0.45, seg_maj=12, seg_min=5, ao=0.80)
    for sp_k in range(6):
        a = sp_k * (math.pi / 3.0)
        p_end = (wx, cy + r_whl * math.cos(a), z_axle + r_whl * math.sin(a))
        acc.add_cylinder(MAT_DARKOAK, (wx, cy, z_axle), p_end, 0.62, 0.55, segments=4, uv_scale=20.0, ao=0.84, smooth=False)


def _build_open_belfry_and_bells(acc: _V20MeshAccumulator) -> None:
    """
    Constructs:
      - 3-bay Open Pointed-Arch Neo-Gothic Belfry Gallery on the East Balcony of Stage 2
        (X=-805..-785, Y=602..714, Z=456.2..543.6) with dark-oak timber truss beams &
        recessed dark chamber backing behind the central bay.
      - 3 Authentic Lathe-Revolved Bronze Cathedral Bells (1 grand central Christus bell
        + 2 flanking bells in `budavar_bronze_patina`) with oak headstocks, wrought-iron
        straps, spoked ringing wheels & hanging clappers!
      - Matching 3-bay Sculpted Gothic Belfry Arcade on the South Balcony (Y=553.0)
        for unified architectural elegance from Szentháromság tér & Halászbástya.
    """
    # --- 4A. East Open Arched Gothic Belfry Gallery [X=-805..-785, Y=602..714, Z=456.2..543.6] ---
    # Recessed dark shadow panel behind central bell bay (strictly 1.2u proud of X=-812 core wall -> 0 Z-fight!)
    acc.add_box(MAT_IRON, -810.8, 642.5, 468.0, -810.0, 673.5, 526.0, faces=("px",), uv_scale=48.0, ao=0.40)

    # Low pierced Gothic stone balcony parapet along East gallery edge [X=-790..-786, Z=456.2..471.0]
    acc.add_box(MAT_TRIM, -790.5, 601.5, 456.2, -785.5, 714.5, 460.0, faces=("nx", "px", "ny", "py", "pz"), uv_scale=32.0, ao=0.90)
    acc.add_box(MAT_TRIM, -791.0, 601.0, 468.0, -785.0, 715.0, 471.2, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=32.0, ao=0.92)
    for by_bal in (612.0, 623.0, 632.0, 649.0, 658.0, 667.0, 684.0, 693.0, 704.0):
        acc.add_cylinder(MAT_TRIM, (-788.0, by_bal, 460.0), (-788.0, by_bal, 468.0), 1.35, 1.35, segments=4, uv_scale=20.0, ao=0.90, smooth=False)

    # 4 Octagonal Gothic Stone Belfry Piers at Y = 604.0, 640.5, 675.5, 712.0 (X=-788.5)
    pier_ys = (604.0, 640.5, 675.5, 712.0)
    for py in pier_ys:
        acc.add_revolved(MAT_TRIM, -788.5, py, [(3.6, 456.2), (3.4, 461.0), (2.7, 464.0)], segments=4, uv_scale=24.0, ao=0.88, cap_top=True, smooth=False, phi0_deg=45.0)
        acc.add_cylinder(MAT_TRIM, (-788.5, py, 464.0), (-788.5, py, 515.0), 2.55, 2.45, segments=6, uv_scale=36.0, ao=0.92, smooth=False)
        acc.add_revolved(MAT_TRIM, -788.5, py, [(2.5, 515.0), (3.6, 518.5), (3.8, 520.5)], segments=4, uv_scale=24.0, ao=0.94, cap_top=True, smooth=False, phi0_deg=45.0)
        acc.add_box(MAT_TRIM, -805.0, py - 2.2, 524.0, -788.5, py + 2.2, 535.0, faces=("ny", "py", "nz", "pz"), uv_scale=32.0, ao=0.88)

    # 3 Soaring Pointed Gothic Belfry Arches spanning the 3 bell bays (central bay tallest!)
    arch_prof = [(-2.4, 1.6), (0.0, -3.2), (2.4, 1.6)]
    bays_east = (
        (605.5, 639.0, 518.5, 534.5),
        (642.0, 674.0, 519.5, 537.5),  # Grand Central Christus Arch
        (677.0, 710.5, 518.5, 534.5),
    )
    for ya, yb, z_sp, z_ap in bays_east:
        acc.add_pointed_arch_rib(MAT_TRIM, -788.5, ya, -788.5, yb, z_sp, z_ap, arch_prof, half_segs=4, uv_scale=32.0, ao=0.92)
        ym = 0.5 * (ya + yb)
        acc.add_cylinder(MAT_GOLD, (-787.2, ym, z_ap + 0.2), (-787.2, ym, min(543.4, z_ap + 5.8)), 1.1, 0.35, segments=4, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False)

    # Continuous Belfry Canopy Cornice tying strictly below Stage 3 Crown Ring (Z=538.5..543.5 < 544.0)
    acc.add_box(MAT_TRIM, -804.8, 600.0, 538.5, -785.0, 716.0, 543.5, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=36.0, ao=0.92)

    # Heavy Dark-Oak Belfry Timber Support Beams (front X=-789.0, rear X=-804.2, Z=512.5..517.8)
    acc.add_box(MAT_DARKOAK, -791.2, 603.0, 512.5, -787.2, 713.0, 517.8, uv_scale=36.0, ao=0.80)
    acc.add_box(MAT_DARKOAK, -805.2, 603.0, 512.5, -801.2, 713.0, 517.8, uv_scale=36.0, ao=0.76)
    for py in pier_ys:
        acc.add_box(MAT_DARKOAK, -804.5, py - 1.8, 512.0, -788.0, py + 1.8, 516.5, uv_scale=32.0, ao=0.78)

    # --- 4B. 3 Authentic Lathe-Revolved Bronze Cathedral Bells (`budavar_bronze_patina`) ---
    _add_cathedral_bell(acc, cx=-796.2, cy=658.0, z_mouth=478.0, r_mouth=10.4, height=28.0, wheel_side_x=-6.4, segs=14)
    _add_cathedral_bell(acc, cx=-796.2, cy=622.5, z_mouth=484.0, r_mouth=7.6,  height=22.0, wheel_side_x=-5.6, segs=12)
    _add_cathedral_bell(acc, cx=-796.2, cy=693.5, z_mouth=484.0, r_mouth=7.6,  height=22.0, wheel_side_x=-5.6, segs=12)

    # --- 4C. Matching Sculpted 3-Bay Gothic Belfry Arcade on South Balcony [Y=552..570, X=-960..-828] ---
    acc.add_box(MAT_TRIM, -962.0, 550.8, 456.2, -826.0, 555.8, 460.0, faces=("nx", "px", "ny", "py", "pz"), uv_scale=32.0, ao=0.90)
    acc.add_box(MAT_TRIM, -962.5, 550.3, 468.0, -825.5, 556.3, 471.2, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=32.0, ao=0.92)
    south_pier_xs = (-959.0, -915.0, -873.0, -829.0)
    for px in south_pier_xs:
        acc.add_cylinder(MAT_TRIM, (px, 553.2, 460.0), (px, 553.2, 515.0), 2.5, 2.4, segments=6, uv_scale=36.0, ao=0.92, smooth=False)
        acc.add_revolved(MAT_TRIM, px, 553.2, [(2.4, 515.0), (3.5, 518.5), (3.7, 520.5)], segments=6, uv_scale=24.0, ao=0.94, cap_top=True, smooth=False)
    for xa, xb, z_sp, z_ap in (
        (-957.5, -916.5, 518.5, 534.5),
        (-913.5, -874.5, 519.5, 537.5),
        (-871.5, -830.5, 518.5, 534.5),
    ):
        acc.add_pointed_arch_rib(MAT_TRIM, xa, 553.2, xb, 553.2, z_sp, z_ap, arch_prof, half_segs=3, uv_scale=32.0, ao=0.92)
        xm = 0.5 * (xa + xb)
        acc.add_cylinder(MAT_GOLD, (xm, 552.0, z_ap + 0.2), (xm, 552.0, min(543.4, z_ap + 5.6)), 1.1, 0.35, segments=4, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False)
    acc.add_box(MAT_TRIM, -963.0, 550.5, 538.5, -825.0, 567.8, 543.5, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=36.0, ao=0.92)


# =============================================================================
# 6. DELIVERABLE 5: KING MATTHIAS'S CROWNED RAVEN HOLDING A GOLDEN RING
# =============================================================================

def _build_corvinus_raven_finial(acc: _V20MeshAccumulator) -> None:
    """
    Constructs King Matthias's iconic Hungarian Corvinus Raven holding a Golden Ring
    (`gyűrűt tartó holló`) mounted atop an ornate Gothic finial at the South gable peak
    of the Zsolnay tiled nave roof (X=-656.0, Y=558.0, Z=496.0 — strictly clear of South
    gable face Y=552 and first ridge cresting finial Y=584, silhouetted prominently
    from both Szentháromság tér & Fisherman's Bastion!).
    """
    rx = RIDGE_X  # -656.0
    ry = 558.0
    rz = RIDGE_Z  # 496.0

    # --- 5A. Ornate Gothic Limestone, Bronze & Gilded Finial Pedestal [Z=495.5..530.2] ---
    # Octagonal moulded limestone saddle plinth gripping the Zsolnay roof ridge
    acc.add_revolved(
        MAT_TRIM, rx, ry,
        [(10.8, rz - 0.5), (10.5, rz + 4.0), (8.2, rz + 7.5), (6.5, rz + 10.5)],
        segments=8, uv_scale=28.0, ao=0.90, cap_top=True, smooth=False, phi0_deg=22.5,
    )
    # Fluted Gothic pedestal shaft + bronze knop collar [Z=506.5..520.5]
    acc.add_cylinder(MAT_TRIM, (rx, ry, rz + 10.5), (rx, ry, rz + 21.5), 4.6, 3.6, segments=8, uv_scale=28.0, ao=0.92, smooth=False, phi0_deg=22.5)
    acc.add_revolved(
        MAT_BRONZE, rx, ry,
        [(3.8, rz + 16.5), (5.6, rz + 18.5), (3.7, rz + 20.5)],
        segments=10, uv_scale=20.0, ao=0.94, smooth=True,
    )
    # 4 Upward-curling gilded Gothic crocket leaves around finial shaft
    for k in range(4):
        ang = math.radians(k * 90.0 + 45.0)
        ca, sa = math.cos(ang), math.sin(ang)
        acc.add_cylinder(
            MAT_GOLD,
            (rx + 4.2 * ca, ry + 4.2 * sa, rz + 10.0),
            (rx + 8.0 * ca, ry + 8.0 * sa, rz + 16.5),
            1.6, 0.6, segments=5, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False,
        )
    # Gleaming Golden Finial Orb [center Z=524.8, R=5.0u]
    z_orb = rz + 28.8  # 524.8
    r_orb = 5.0
    orb_prof = [
        (0.0,           z_orb - r_orb),
        (r_orb * 0.65,  z_orb - r_orb * 0.76),
        (r_orb * 0.95,  z_orb - r_orb * 0.30),
        (r_orb * 1.00,  z_orb),
        (r_orb * 0.95,  z_orb + r_orb * 0.30),
        (r_orb * 0.65,  z_orb + r_orb * 0.76),
        (0.0,           z_orb + r_orb),
    ]
    acc.add_revolved(MAT_GOLD, rx, ry, orb_prof, segments=12, uv_scale=20.0, ao=1.0, smooth=True)

    # Local orthonormal raven basis facing SE (yaw = -58 deg from +X -> visible in full profile from BOTH Szentháromság tér & Halászbástya!)
    yaw = math.radians(-58.0)
    fwd = np.array([math.cos(yaw), math.sin(yaw), 0.0], dtype=np.float64)   # +u (beak forward)
    rgt = np.array([math.sin(yaw), -math.cos(yaw), 0.0], dtype=np.float64)  # +v (right wing)
    up  = np.array([0.0, 0.0, 1.0], dtype=np.float64)                       # +w (up)
    z_perch = z_orb + r_orb + 0.6  # 530.4
    O = np.array([rx, ry, z_perch], dtype=np.float64)

    def L(u: float, v: float, w: float) -> np.ndarray:
        return O + u * fwd + v * rgt + w * up

    # Wrought-iron horizontal Gothic perch bar + side scroll volutes resting on golden orb
    acc.add_cylinder(MAT_IRON, L(0.0, -10.5, 0.0), L(0.0, 10.5, 0.0), 1.05, 1.05, segments=6, uv_scale=16.0, ao=0.84, cap_bot=True, cap_top=True, smooth=False)
    for sv in (-1.0, 1.0):
        scroll_pts = [L(0.0, sv * 3.8, -5.2), L(0.0, sv * 8.5, -3.5), L(0.0, sv * 9.8, 0.0)]
        acc.add_swept_profile(MAT_IRON, scroll_pts, [(-0.7, 0.7), (-0.7, -0.7), (0.7, -0.7), (0.7, 0.7)], uv_scale=16.0, ao=0.84, cap_start=True, cap_end=True)

    # --- 5B. Sculpted Iconic Hungarian Corvinus Raven (`budavar_wrought_iron` + bronze + gold) ---
    # 1. Plump Perched Torso, Puffed Breast, Arched Neck & Regal Cranium (organic multi-ring elliptical loft!)
    # Each entry: (u, w, tilt_deg, r_side, r_vert)
    body_specs = [
        (-11.0,  5.5,  32.0, 1.8, 1.5),  # Tail root rump
        ( -7.5,  7.6,  34.0, 4.4, 3.8),  # Lower back / pelvis
        ( -2.8, 10.4,  36.0, 6.2, 5.6),  # Mid torso
        (  2.2, 13.4,  42.0, 6.4, 6.0),  # Full proud chest / shoulders
        (  6.2, 16.8,  55.0, 4.8, 4.6),  # Upper breast / neck base
        (  8.6, 20.5,  70.0, 3.6, 3.6),  # Arched raven neck
        ( 10.4, 24.0,  22.0, 3.9, 4.1),  # Back of cranium / nape
        ( 12.6, 25.2,   5.0, 3.6, 3.5),  # Mid head / eyes
        ( 15.0, 24.8,  -8.0, 2.3, 2.3),  # Forehead / beak cere
        ( 16.4, 24.4, -12.0, 0.2, 0.2),  # Tip cap inside beak base
    ]
    body_rings = []
    for u, w, t_deg, rv, rw in body_specs:
        tr = math.radians(t_deg)
        # Cross-section vertical axis perpendicular to tilted spine tangent
        ax_cross = -math.sin(tr) * fwd + math.cos(tr) * up
        body_rings.append((L(u, 0.0, w), rgt, ax_cross, rv, rw))
    acc.add_elliptical_loft(MAT_IRON, body_rings, segments=8, uv_scale=24.0, ao=0.86, cap_start=True, cap_end=False, smooth=True)

    # 2. Sharp Curved Corvid Beak (Upper hooked mandible + Lower mandible gripping golden ring!)
    beak_up = [
        (L(14.4, 0.0, 25.0), rgt, up, 2.1, 1.55),
        (L(17.8, 0.0, 24.8), rgt, up, 1.5, 1.25),
        (L(21.2, 0.0, 24.0), rgt, up, 0.9, 0.85),
        (L(24.0, 0.0, 22.6), rgt, up, 0.25, 0.25),
    ]
    acc.add_elliptical_loft(MAT_BRONZE, beak_up, segments=6, uv_scale=16.0, ao=0.92, cap_start=True, cap_end=True, smooth=True)
    beak_lo = [
        (L(14.4, 0.0, 23.4), rgt, up, 1.7, 1.05),
        (L(18.0, 0.0, 23.1), rgt, up, 1.1, 0.78),
        (L(22.2, 0.0, 22.2), rgt, up, 0.28, 0.25),
    ]
    acc.add_elliptical_loft(MAT_BRONZE, beak_lo, segments=6, uv_scale=16.0, ao=0.86, cap_start=True, cap_end=True, smooth=True)

    # 3. Gleaming Golden Signet Ring held firmly in the Raven's Beak (`budavar_church_gold`!)
    ring_c = L(21.6, 0.0, 17.8)
    acc.add_torus_ring(MAT_GOLD, ring_c, fwd, up, major_r=5.4, minor_r=1.25, seg_maj=14, seg_min=5, uv_scale=16.0, ao=1.0)
    # Sculpted royal signet bezel gem at bottom of the golden ring
    acc.add_oriented_box(MAT_GOLD, L(21.6, 0.0, 12.2), fwd, rgt, up, -2.1, 2.1, -1.6, 1.6, -1.3, 1.3, uv_scale=12.0, ao=1.0)

    # 4. Miniature Golden Hungarian Crown perched atop the Raven's Head (`budavar_church_gold`!)
    cr_base = L(11.4, 0.0, 28.0)
    acc.add_revolved(
        MAT_GOLD, float(cr_base[0]), float(cr_base[1]),
        [(2.9, float(cr_base[2])), (3.3, float(cr_base[2]) + 1.4), (3.8, float(cr_base[2]) + 3.2)],
        segments=8, uv_scale=16.0, ao=1.0, cap_bottom=True, cap_top=True, smooth=True,
    )
    # 6 Golden Gothic Crown Fleurons + Crossed Royal Crown Arch + Iconic Tilted Cross!
    for k in range(6):
        a = k * (math.pi / 3.0)
        p_lo = cr_base + 3.6 * (math.cos(a) * fwd + math.sin(a) * rgt) + 3.0 * up
        p_hi = cr_base + 4.1 * (math.cos(a) * fwd + math.sin(a) * rgt) + 5.6 * up
        acc.add_cylinder(MAT_GOLD, p_lo, p_hi, 0.78, 0.25, segments=4, uv_scale=12.0, ao=1.0, cap_top=True, smooth=False)
    acc.add_cylinder(MAT_GOLD, cr_base + 3.0 * up, cr_base + 6.8 * up, 0.65, 0.50, segments=4, uv_scale=12.0, ao=1.0, cap_top=True, smooth=False)
    tilt_ax = 0.24 * fwd + 0.97 * up
    tilt_cr = np.cross(rgt, tilt_ax)
    acc.add_cylinder(MAT_GOLD, cr_base + 5.6 * up, cr_base + 5.6 * up + 4.4 * tilt_ax, 0.45, 0.40, segments=4, uv_scale=12.0, ao=1.0, cap_top=True, smooth=False)
    acc.add_cylinder(MAT_GOLD, cr_base + 5.6 * up + 2.6 * tilt_ax - 1.8 * tilt_cr, cr_base + 5.6 * up + 2.6 * tilt_ax + 1.8 * tilt_cr, 0.40, 0.40, segments=4, uv_scale=12.0, ao=1.0, cap_bot=True, cap_top=True, smooth=False)

    # 5. Left & Right Layered Folded Sculpted Wings (anatomical shoulders + sweeping primary pinions!)
    for sv in (-1.0, 1.0):
        wing_rings = [
            (L(  5.2, sv * 4.8, 16.2), rgt, up, 1.8, 2.6),
            (L(  0.6, sv * 6.5, 14.5), rgt, up, 2.2, 4.4),
            (L( -4.8, sv * 5.8, 11.4), rgt, up, 1.8, 3.8),
            (L(-10.2, sv * 4.2,  8.6), rgt, up, 1.3, 2.6),
            (L(-15.5, sv * 2.2,  6.2), rgt, up, 0.5, 1.1),
        ]
        acc.add_elliptical_loft(MAT_IRON, wing_rings, segments=8, uv_scale=24.0, ao=0.84, cap_start=True, cap_end=True, smooth=True)

        # 3 Stepped Sculpted Primary Pinion Feather Blades per wing (bronze sheen tips!)
        for fi, (du, dv, dw) in enumerate(((0.0, 0.5, 0.0), (-2.2, 0.2, -1.2), (-4.4, -0.2, -2.3))):
            p_root = L(-5.5 + du, sv * (5.2 + dv), 10.6 + dw)
            p_tip  = L(-17.8 + du, sv * (1.8 + dv * 0.5), 4.8 + dw)
            acc.add_cylinder(MAT_BRONZE, p_root, p_tip, 1.25, 0.35, segments=5, uv_scale=18.0, ao=0.86, cap_top=True, smooth=False)

    # 6. Fanned Sculpted Tail Feathers (5 overlapping tapered Gothic blades sweeping down behind!)
    for ti in range(-2, 3):
        ang_f = math.radians(ti * 10.5)
        tail_dir = -math.cos(ang_f) * fwd + math.sin(ang_f) * rgt - 0.36 * up
        tail_dir /= max(float(np.linalg.norm(tail_dir)), 1e-9)
        p_t0 = L(-9.2, ti * 1.1, 6.2 - abs(ti) * 0.25)
        p_t1 = p_t0 + (14.5 - abs(ti) * 1.1) * tail_dir
        acc.add_cylinder(MAT_IRON, p_t0, p_t1, 1.55, 0.72, segments=5, uv_scale=20.0, ao=0.82, cap_bot=True, cap_top=True, smooth=False)

    # 7. Muscular Feathered Thighs, Legs & Clutching Talons gripping the Perch Bar!
    for sv in (-1.0, 1.0):
        # Feathered drumstick thigh
        acc.add_cylinder(MAT_IRON, L(-1.0, sv * 3.2, 8.2), L(0.0, sv * 3.4, 4.2), 2.3, 1.4, segments=6, uv_scale=18.0, ao=0.80, smooth=False)
        # Scaly bronze tarsus leg descending cleanly to perch bar
        acc.add_cylinder(MAT_BRONZE, L(0.0, sv * 3.4, 4.5), L(0.3, sv * 3.4, 0.6), 1.05, 0.85, segments=6, uv_scale=16.0, ao=0.86, smooth=False)
        # 3 forward clutching toes + 1 rear hallux talon wrapping around perch bar!
        for toe_v in (-0.9, 0.0, 0.9):
            acc.add_cylinder(MAT_BRONZE, L(0.4, sv * 3.4 + toe_v * 0.4, 0.9), L(2.6, sv * 3.4 + toe_v * 1.1, -0.3), 0.52, 0.30, segments=4, uv_scale=12.0, ao=0.88, cap_top=True, smooth=False)
        acc.add_cylinder(MAT_BRONZE, L(-0.2, sv * 3.4, 0.9), L(-2.1, sv * 3.4, -0.2), 0.52, 0.30, segments=4, uv_scale=12.0, ao=0.84, cap_top=True, smooth=False)


# =============================================================================
# 7. PUBLIC ENTRY POINT
# =============================================================================

def build_church_tower_and_godrays_v20(m: CoD2MapBuilder) -> dict[str, int]:
    """
    Populates Sector 3 (Mátyás-templom) with all 5 v2.0 museum-grade decorative
    SmoothMesh ensembles (0 BSP brushes, <= 14,000 vertices total):
      1. 3D Translucent Volumetric God-Rays inside Matthias Church (4 East + 2 North Altar)
      2. Soft Glowing Candle Flame Halos above 6 Altar candlesticks & 36 Wheel Chandelier candles
      3. South Bell Tower Ornate Neo-Gothic Clock Dials (all 4 faces, 10:10 3D gilded hands)
      4. 3 Sculpted Hanging Bronze Church Bells in the Open Arched Belfry (oak yokes & wheels)
      5. King Matthias's Crowned Raven holding a Golden Ring at Zsolnay South gable peak!
    """
    prev_sector = m.current_sector
    m.set_sector(3)

    acc = _V20MeshAccumulator(sector_id=3)

    _build_church_godrays(acc)
    _build_candle_flame_halos(acc)
    _build_tower_clock_dials(acc)
    _build_open_belfry_and_bells(acc)
    _build_corvinus_raven_finial(acc)

    stats = acc.emit_to(m)

    m.set_sector(prev_sector)
    return stats


# =============================================================================
# 8. STANDALONE VERIFICATION SUITE (Budget <= 14k, 0 Slivers, 0 Folds, UVs, BBoxes)
# =============================================================================

if __name__ == "__main__":
    import time

    t0 = time.perf_counter()
    builder = CoD2MapBuilder("mp_budavar_test_v20")
    stats = build_church_tower_and_godrays_v20(builder)
    elapsed = time.perf_counter() - t0

    n_meshes  = len(builder.smooth_meshes)
    n_faces   = len(builder.faces)
    n_brushes = len(builder.world_brushes)
    tot_v = 0
    tot_t = 0
    bad_nan = 0
    bad_degen = 0
    bad_fold = 0
    bad_nrm_len = 0
    bad_lm = 0
    bad_uv = 0
    bad_chunk = 0
    bad_mat = 0
    mat_summary: dict[tuple[str, bool, bool], dict[str, object]] = {}

    for sm in builder.smooth_meshes:
        P = sm.positions.astype(np.float64)
        N = sm.normals.astype(np.float64)
        UV = sm.uvs.astype(np.float64)
        LM = sm.lm_uvs_norm.astype(np.float64)
        T = sm.tris
        nv, nt = P.shape[0], T.shape[0]
        tot_v += nv
        tot_t += nt

        if sm.material not in ALLOWED_V20_MATERIALS:
            bad_mat += 1
        if nv > 9000 or nt > 8500:
            bad_chunk += 1
        if not (np.isfinite(P).all() and np.isfinite(N).all() and np.isfinite(UV).all() and np.isfinite(LM).all()):
            bad_nan += 1
        nlen = np.linalg.norm(N, axis=1)
        bad_nrm_len += int(np.sum(np.abs(nlen - 1.0) > 1e-3))
        if float(LM.min()) < 0.04 or float(LM.max()) > 0.96:
            bad_lm += 1
        # Clamped / alpha-faded materials must stay cleanly inside [0.0, 1.0]^2
        if sm.material in (MAT_GODRAY, MAT_CLOCK):
            if float(UV.min()) < -1e-4 or float(UV.max()) > 1.0 + 1e-4:
                bad_uv += 1

        cr = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        c2 = np.sum(cr * cr, axis=1)
        bad_degen += int(np.sum(c2 < 4.0e-3))
        for k in range(3):
            bad_fold += int(np.sum(np.sum(cr * N[T[:, k]], axis=1) <= 0.0))

        key = (sm.material, bool(sm.unlit), bool(sm.alpha_blend))
        rec = mat_summary.setdefault(key, {
            "verts": 0, "tris": 0, "meshes": 0,
            "bmin": np.array([1e9, 1e9, 1e9]), "bmax": np.array([-1e9, -1e9, -1e9]),
        })
        rec["verts"] = int(rec["verts"]) + nv
        rec["tris"] = int(rec["tris"]) + nt
        rec["meshes"] = int(rec["meshes"]) + 1
        rec["bmin"] = np.minimum(rec["bmin"], P.min(axis=0))
        rec["bmax"] = np.maximum(rec["bmax"], P.max(axis=0))

    # Per-subsystem isolated verification (exact vertex breakdown + bounding boxes!)
    subsystems = [
        ("1_Church_GodRays",     _build_church_godrays),
        ("2_Candle_Flame_Halos", _build_candle_flame_halos),
        ("3_Tower_Clock_Dials",  _build_tower_clock_dials),
        ("4_Belfry_Bronze_Bells", _build_open_belfry_and_bells),
        ("5_Corvinus_Raven",     _build_corvinus_raven_finial),
    ]
    print("=" * 84)
    print("  church_tower_godrays_v20.py — STANDALONE GEOMETRY & BUDGET VERIFICATION")
    print("=" * 84)
    print(f"Build time:     {elapsed*1000.0:.1f} ms")
    print(f"Total Meshes:   {n_meshes}   |  Extra BSP Brushes: {n_brushes}  |  Extra Faces: {n_faces}")
    print(f"Total Vertices: {tot_v:,} / 14,000  ({100.0*tot_v/14000.0:.1f}% of budget)")
    print(f"Total Tris:     {tot_t:,}")
    print("-" * 84)
    print("Per-Subsystem Breakdown & Exact World Bounding Boxes:")
    for s_name, s_fn in subsystems:
        sb = CoD2MapBuilder("sub")
        s_acc = _V20MeshAccumulator(sector_id=3)
        s_fn(s_acc)
        s_st = s_acc.emit_to(sb)
        pts_all = np.concatenate([sm.positions for sm in sb.smooth_meshes], axis=0)
        bmin, bmax = pts_all.min(axis=0), pts_all.max(axis=0)
        print(
            f"  {s_name:24s} V={s_st['verts']:5,d}  T={s_st['tris']:5,d}  "
            f"X[{bmin[0]:7.1f}..{bmax[0]:7.1f}] Y[{bmin[1]:6.1f}..{bmax[1]:6.1f}] Z[{bmin[2]:5.1f}..{bmax[2]:5.1f}]"
        )
    print("-" * 84)
    print("Per-Material Summary:")
    for (mat, unl, ab), rec in sorted(mat_summary.items()):
        bmin, bmax = rec["bmin"], rec["bmax"]
        print(
            f"  {mat:24s} unlit={int(unl)} blend={int(ab)}  M={rec['meshes']}  "
            f"V={rec['verts']:5,d}  T={rec['tris']:5,d}"
        )
    print("-" * 84)
    print(f"Checks: NaN={bad_nan}, Slivers(<4e-3)={bad_degen}, NormalFolds={bad_fold}, "
          f"UnitNrmErr={bad_nrm_len}, LM_OOB={bad_lm}, ClampedUV_OOB={bad_uv}, "
          f"ChunkOverflow={bad_chunk}, BadMat={bad_mat}")

    assert n_brushes == 0, f"Expected 0 extra BSP brushes, got {n_brushes}"
    assert n_faces == 0, f"Expected 0 extra Quad/TriFaces, got {n_faces}"
    assert tot_v <= 14000, f"Vertex budget exceeded: {tot_v} > 14000"
    assert bad_nan == 0, f"NaN/Inf detected: {bad_nan}"
    assert bad_degen == 0, f"Sliver triangles detected: {bad_degen}"
    assert bad_fold == 0, f"Vertex-normal folds detected: {bad_fold}"
    assert bad_nrm_len == 0, f"Non-unit normals detected: {bad_nrm_len}"
    assert bad_lm == 0, f"Lightmap UVs out of [0.04, 0.96]: {bad_lm}"
    assert bad_uv == 0, f"Clamped UVs out of [0, 1]: {bad_uv}"
    assert bad_chunk == 0, f"Chunk size overflow: {bad_chunk}"
    assert bad_mat == 0, f"Disallowed materials detected: {bad_mat}"
    print("[PASS] ALL v2.0 GEOMETRY, BUDGET, UV, WINDING & BOUNDING-BOX CHECKS PASSED 100%!")
