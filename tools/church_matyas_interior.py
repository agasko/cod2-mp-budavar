#!/usr/bin/python3
"""
Museum-Grade Sculpted Neo-Gothic Interior for Mátyás-templom (Sector 3, mp_budavar)
===================================================================================
Implements `build_matyas_church_interior_sculpted(m: CoD2MapBuilder) -> None` to
transform the interior of Matthias Church (Church of Our Lady of Buda, Frigyes Schulek
Neo-Gothic restoration) into a ~32,000-36,000 triangle sculpted Gothic cathedral using
100% CoD2 1.3-safe SmoothMesh geometry + vectorised Surface Nets SDF sacred statues.

Spatial Envelope & Mandatory Clearances (strictly verified against sector3_matyas_detail.py
and budavar_world_builder.py):
  - Interior Nave Box: X in [-952.0 .. -360.0], Y in [600.0 .. 1272.0], Z in [64.0 .. 288.0]
  - 6 Compound Piers:  X in (-748.0, -524.0) x Y in (748.0, 956.0, 1132.0)
  - 100% Unobstructed:
      * Mária-kapu East Doorway:     X[-360..-320], Y[784..912], Z[64..168]
      * South Vestry Doorway:        X[-492..-388], Y[560..600], Z[64..164]
      * Royal Oratory Staircase:     X[-948..-744], Y[600..668], Z[64..176] + landing [-952..-912]
      * Royal Oratory Gallery Floor: Z=176 (South Y[600..688], East X[-488..-360, Y=688..1136]);
        ALL vault ribs over the gallery & stair landing stay strictly Z >= 251.0!
      * East Oratory Sniper Windows: Y[624..712] & [996..1084], Z[210..268]
      * All Church Spawns:           (-640,1088,68), (-432,864,68), (-640,928,68), (-424,864,180)
      * Jumpable High Altar Mensa:   X[-698..-574], Y[1206..1252], Z=80..116 (front 36u open!)
      * Jumpable Oratory Balustrades (Z=211) & Nave Pews (Y=696, 816, 1020)

8 Sculpted Cathedral Subsystems:
  1. True 3D Ribbed Gothic Star/Groin Vaulted Ceiling + 15 Gilded Rosette Bosses
  2. Compound Gothic Pier Dressings, Marble Colonnettes, Wall Responds & Foliate Capitals
  3. Monumental Sculpted High Altar Reredos + Tabernacle + 6 Candlesticks + 5 SDF Sacred Statues
     (Madonna & Child, St. Stephen, St. Ladislaus, 2 Mirrored Adoration Angels)
  4. Carved Neo-Gothic Schulek Pulpit (Szószék) with Access Stair & Crocketed Spire Canopy
  5. Royal Gothic Sarcophagus of King Béla III & Queen Anne of Antioch (2 SDF Recumbent Effigies)
  6. Monumental Neo-Gothic Pipe Organ (Orgonakarzat) with 35 Gilded Pipes on South Oratory Wall
  7. 3 Monumental Wrought-Iron & Gilded Neo-Gothic Wheel Chandeliers with Glowing Candles
  8. 3D Curved Gothic Window Tracery & Pierced Rose Medallions + Poppyhead Pew Ends,
     Sanctuary Choir Stalls & Royal Crimson Carpet Runner
"""
from __future__ import annotations

import math
from typing import Optional, Sequence

import numpy as np

from d3dbsp_compiler import CoD2MapBuilder, SmoothMesh, resolve_material

# =============================================================================
# VERIFIED BUDAVAR_* MATERIALS
# =============================================================================
MAT_GOLD    = "budavar_church_gold"
MAT_MARBLE  = "budavar_church_marble"
MAT_OAK     = "budavar_church_carved_oak"
MAT_FRESCO  = "budavar_matyas_fresco"
MAT_GLASS   = "budavar_stained_glass"
MAT_STONE   = "budavar_soskut_stone"
MAT_TRIM    = "budavar_trim_limestone"
MAT_COL     = "budavar_column_fluted"
MAT_BRONZE  = "budavar_bronze_patina"
MAT_IRON    = "budavar_wrought_iron"
MAT_DARKOAK = "budavar_dark_oak"
MAT_CARPET  = "budavar_royal_carpet"

# Exact Interior Coordinates
X_WEST  = -952.0
X_P1    = -748.0
X_P2    = -524.0
X_EAST  = -360.0
X_NAVE  = -636.0

Y_SOUTH = 600.0
Y_P1    = 748.0
Y_P2    = 956.0
Y_P3    = 1132.0
Y_NORTH = 1272.0

Z_FLOOR = 64.0
Z_CEIL  = 288.0
Z_ORAT  = 176.0


# =============================================================================
# 1. PROCEDURAL SMOOTHMESH ACCUMULATOR (4x4 DIRECTIONAL+AO LIGHTMAP SUB-ATLAS)
# =============================================================================

class _CathedralMeshAccumulator:
    """
    Collects crisp architectural polygons & smooth curved surfaces keyed by (material, unlit),
    enforces outward CCW winding, non-degeneracy (|cross|^2 >= 4e-3), zero vertex-normal folds
    (dot(cross, n_k) > 0 for all k in 0,1,2), packs lightmap UVs into a 4x4 directional + AO
    sub-atlas strictly inside [0.045, 0.955]^2, welds identical vertices, and auto-chunks
    into SmoothMeshes with V <= 8600 (<= 9000) and T <= 7800 (<= 8500).
    """

    MAX_CHUNK_VERTS = 8600
    MAX_CHUNK_TRIS  = 7800
    MIN_CROSS_SQ    = 4.0e-3

    def __init__(self, sector_id: int = 3):
        self.sector_id = sector_id
        self._batches: dict[
            tuple[str, bool],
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
        step = 0.23  # 4 * 0.23 = 0.92 -> [0.04 .. 0.96]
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
        inv_sc = 1.0 / max(1.0, float(uv_scale))
        pu = arr @ t_vec
        pv = arr @ b_vec
        uvs = np.stack([pu * inv_sc, -pv * inv_sc], axis=1).astype(np.float32)

        ci, cj = self._select_cell_16(fn, float(np.mean(ao_arr)))
        u0, u1, v0, v1 = self._cell_bounds(ci, cj)
        du = max(1e-3, float(pu.max() - pu.min()))
        dv = max(1e-3, float(pv.max() - pv.min()))
        lu = u0 + ((pu - pu.min()) / du) * (u1 - u0)
        lv = v0 + ((pv - pv.min()) / dv) * (v1 - v0)
        lmuvs = np.stack([lu, lv], axis=1).astype(np.float32)

        nrms = np.repeat(fn[None, :].astype(np.float32), n_v, axis=0)
        self._batches.setdefault((material, bool(unlit)), []).append(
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
    ) -> None:
        """Adds an indexed smooth-shaded surface patch partitioned across the 4x4 sub-atlas."""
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

        # Vectorised cell assignment per triangle
        fn_m = nrm64[t_a[:, 0]] + nrm64[t_a[:, 1]] + nrm64[t_a[:, 2]]
        fn_m /= np.maximum(np.linalg.norm(fn_m, axis=1, keepdims=True), 1e-9)
        ao_m = (ao_a[t_a[:, 0]] + ao_a[t_a[:, 1]] + ao_a[t_a[:, 2]]) / 3.0

        buckets: dict[tuple[int, int], list[int]] = {}
        for ti in range(t_a.shape[0]):
            c_key = self._select_cell_16(fn_m[ti], float(ao_m[ti]))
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

            self._batches.setdefault((material, bool(unlit)), []).append(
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
    ) -> None:
        """Builds a smooth or faceted tapered cylinder/frustum between arbitrary 3D points p0 -> p1."""
        a = np.asarray(p0, dtype=np.float64)
        b = np.asarray(p1, dtype=np.float64)
        axis = b - a
        h = float(np.linalg.norm(axis))
        if h < 0.2 or (r0 < 0.05 and r1 < 0.05):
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
        rad_dirs = ca[:, None] * ux[None, :] + sa[:, None] * uy[None, :]  # (n+1, 3)

        dr = r1 - r0
        slope_len = math.hypot(h, dr)
        mr = h / max(slope_len, 1e-9)
        mz = -dr / max(slope_len, 1e-9)

        ring0 = a[None, :] + r0 * rad_dirs
        ring1 = b[None, :] + r1 * rad_dirs

        if not smooth or n <= 6:
            # Faceted Gothic polygon prism
            for i in range(n):
                if r0 < 0.05:
                    self.add_poly(material, [a, ring1[i + 1], ring1[i]], uv_scale, ao, rad_dirs[i] + rad_dirs[i + 1], unlit)
                elif r1 < 0.05:
                    self.add_poly(material, [ring0[i], ring0[i + 1], b], uv_scale, ao, rad_dirs[i] + rad_dirs[i + 1], unlit)
                else:
                    self.add_poly(material, [ring0[i], ring0[i + 1], ring1[i + 1], ring1[i]], uv_scale, ao, rad_dirs[i] + rad_dirs[i + 1], unlit)
        else:
            inv_uv = 1.0 / max(1.0, uv_scale)
            r_mid = max(2.0, 0.5 * (r0 + r1))
            if r0 < 0.05 or r1 < 0.05:
                # Smooth cone with clean per-triangle apex normals (no normal folding at tip!)
                for i in range(n):
                    mid_dir = rad_dirs[i] + rad_dirs[i + 1]
                    mid_dir /= max(float(np.linalg.norm(mid_dir)), 1e-9)
                    n_tip = mr * mid_dir + mz * uz
                    n_tip /= max(float(np.linalg.norm(n_tip)), 1e-9)
                    n_i = mr * rad_dirs[i] + mz * uz
                    n_j = mr * rad_dirs[i + 1] + mz * uz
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
                nrm_r = mr * rad_dirs + mz * uz[None, :]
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
                    tris.append((i0, i1, j1))
                    tris.append((i0, j1, j0))
                self.add_smooth_patch(
                    material, pos, nrm, uv, np.full(pos.shape[0], ao, np.float32),
                    np.asarray(tris, dtype=np.int32), unlit=unlit,
                )

        if cap_bot and r0 >= 0.3:
            self.add_poly(material, [ring0[i] for i in range(n - 1, -1, -1)], uv_scale, ao * 0.88, -uz, unlit)
        if cap_top and r1 >= 0.3:
            self.add_poly(material, [ring1[i] for i in range(n)], uv_scale, min(1.0, ao * 1.04), uz, unlit)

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
    ) -> None:
        """Revolves an (r, z) profile cleanly with 4x4 sub-atlas UVs and zero sliver/fold defects."""
        prof = [(max(0.0, float(r)), float(z)) for r, z in profile_rz]
        if len(prof) < 2:
            return
        # Ensure upward meridian orientation
        sv = sum((prof[j][0] + prof[j + 1][0]) * (prof[j + 1][1] - prof[j][1]) for j in range(len(prof) - 1))
        if sv < -1e-4 or (abs(sv) <= 1e-4 and prof[-1][1] < prof[0][1]):
            prof.reverse()
        for j in range(len(prof) - 1):
            r0, z0 = prof[j]
            r1, z1 = prof[j + 1]
            if math.hypot(r1 - r0, z1 - z0) < 0.15:
                continue
            if abs(z1 - z0) < 0.08:
                # Flat horizontal annulus step
                if abs(r1 - r0) < 0.15:
                    continue
                n = max(3, int(segments))
                ph0 = math.radians(phi0_deg)
                angs = np.linspace(ph0, ph0 + 2.0 * math.pi, n + 1)
                up_n = (0.0, 0.0, 1.0) if r1 < r0 else (0.0, 0.0, -1.0)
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
                    smooth=smooth, unlit=unlit, phi0_deg=phi0_deg,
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
        """
        Sweeps a closed 2D cross-section `profile_uv` [(u0, v0), ...] (in CCW order around
        +tangent) along 3D `spine_pts` using twist-free parallel-transport (Bishop) frames.
        Emits crisp faceted Gothic quads (guaranteed 0 normal folds!).
        """
        pts = [np.asarray(p, dtype=np.float64) for p in spine_pts]
        # Remove consecutive duplicates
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

        # Compute tangents at each spine node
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
            tl = float(np.linalg.norm(t))
            t = t / max(tl, 1e-9)
            tangs.append(t)

        # Initial orthonormal frame (U, V, T) with V aligned to up_hint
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
            # Parallel transport previous U orthogonal to new tangent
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

        # Build 3D cross-section rings
        rings = []
        for i in range(m_pts):
            ring = [clean[i] + pu * us[i] + pv * vs[i] for pu, pv in profile_uv]
            rings.append(ring)

        # Ensure profile_uv is CCW around +T (outward normals away from spine)
        p_area = 0.0
        for k in range(n_prof):
            a_u, a_v = profile_uv[k]
            b_u, b_v = profile_uv[(k + 1) % n_prof]
            p_area += a_u * b_v - b_u * a_v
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
        half_segs: int = 7,
        uv_scale: float = 48.0,
        ao: float = 0.90,
        gold_fillet: bool = False,
    ) -> None:
        """
        Sweeps a true two-half pointed Gothic arch rib from (x0, y0, z_spring) up to a crisp
        Gothic cusp at midpoint (xm, ym, z_apex) and down to (x1, y1, z_spring).
        """
        xm, ym = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        dz = z_apex - z_spring
        # Two smooth Gothic haunch curves meeting at pointed cusp
        def build_half(xa, ya, xb, yb):
            pts = []
            for i in range(half_segs + 1):
                s = i / float(half_segs)
                # Pointed Gothic profile: steep vertical spring, pointed crown meeting at ~42 deg
                px = xa + (xb - xa) * s
                py = ya + (yb - ya) * s
                pz = z_spring + dz * math.sin(s * math.pi * 0.46) / math.sin(math.pi * 0.46)
                pts.append((px, py, pz))
            return pts

        h1 = build_half(x0, y0, xm, ym)
        h2 = build_half(x1, y1, xm, ym)
        self.add_swept_profile(material, h1, profile_uv, uv_scale=uv_scale, ao=ao, cap_start=True, cap_end=True)
        self.add_swept_profile(material, h2, profile_uv, uv_scale=uv_scale, ao=ao, cap_start=True, cap_end=True)

        if gold_fillet:
            # Slender gilded intrados bead along bottom edge of rib
            v_min = min(p[1] for p in profile_uv)
            fillet = [(-1.3, v_min - 1.1), (1.3, v_min - 1.1), (1.0, v_min + 0.3), (-1.0, v_min + 0.3)]
            self.add_swept_profile(MAT_GOLD, h1, fillet, uv_scale=32.0, ao=0.98, cap_start=True, cap_end=True)
            self.add_swept_profile(MAT_GOLD, h2, fillet, uv_scale=32.0, ao=0.98, cap_start=True, cap_end=True)

    def add_torus_ring(
        self,
        material: str,
        center: tuple[float, float, float],
        axis_u: tuple[float, float, float],
        axis_v: tuple[float, float, float],
        major_r: float,
        minor_r: float,
        seg_maj: int = 20,
        seg_min: int = 6,
        uv_scale: float = 32.0,
        ao: float = 0.94,
        unlit: bool = False,
    ) -> None:
        """Sweeps a closed torus ring in the plane spanned by orthonormal (axis_u, axis_v)."""
        c = np.asarray(center, dtype=np.float64)
        au = np.asarray(axis_u, dtype=np.float64)
        av = np.asarray(axis_v, dtype=np.float64)
        au /= max(float(np.linalg.norm(au)), 1e-9)
        av /= max(float(np.linalg.norm(av)), 1e-9)
        an = np.cross(au, av)
        an /= max(float(np.linalg.norm(an)), 1e-9)

        spine = []
        for i in range(seg_maj):
            ang = 2.0 * math.pi * i / seg_maj
            spine.append(c + major_r * (math.cos(ang) * au + math.sin(ang) * av))
        prof = [
            (minor_r * math.cos(2.0 * math.pi * k / seg_min),
             minor_r * math.sin(2.0 * math.pi * k / seg_min))
            for k in range(seg_min)
        ]
        self.add_swept_profile(
            material, spine, prof, up_hint=tuple(an),
            uv_scale=uv_scale, ao=ao, closed_spine=True, unlit=unlit,
        )

    def emit_to(self, m: CoD2MapBuilder) -> dict[str, int]:
        """Welds identical vertices and flushes material batches into auto-chunked SmoothMeshes."""
        total_v = 0
        total_t = 0
        total_meshes = 0

        for (mat_name, is_unlit), records in self._batches.items():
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

                # Attribute-preserving vertex weld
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

                # Post-weld strict non-degeneracy & zero-fold verification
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
                    patch_k = 10 if tri_c.shape[0] >= 1200 else (8 if tri_c.shape[0] >= 300 else 5)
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
                        alpha_blend=False,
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
# 2. VECTORISED SDF + SURFACE NETS SCULPTING ENGINE (FOR SACRED STATUES)
# =============================================================================

def _len(v: np.ndarray) -> np.ndarray:
    return np.sqrt(np.sum(v * v, axis=-1))


def _sd_sphere(P: np.ndarray, c, r: float) -> np.ndarray:
    return _len(P - np.asarray(c, np.float32)) - float(r)


def _sd_ellipsoid(P: np.ndarray, c, r) -> np.ndarray:
    rv = np.asarray(r, np.float32)
    q = P - np.asarray(c, np.float32)
    k0 = _len(q / rv)
    k1 = _len(q / (rv * rv))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def _sd_round_cone(P: np.ndarray, a, b, ra: float, rb: float) -> np.ndarray:
    av = np.asarray(a, np.float32)
    bv = np.asarray(b, np.float32)
    ba = bv - av
    l2 = float(np.dot(ba, ba))
    pa = P - av
    t = np.clip((pa @ ba) / max(l2, 1e-9), 0.0, 1.0)
    r = ra + (rb - ra) * t
    return _len(pa - t[:, None] * ba[None, :]) - r


def _sd_round_box(P: np.ndarray, c, half, rad: float) -> np.ndarray:
    q = np.abs(P - np.asarray(c, np.float32)) - (np.asarray(half, np.float32) - rad)
    return _len(np.maximum(q, 0.0)) + np.minimum(np.max(q, axis=-1), 0.0) - rad


def _sd_capped_cyl_z(P: np.ndarray, c, r: float, h: float) -> np.ndarray:
    q = P - np.asarray(c, np.float32)
    d0 = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - r
    d1 = np.abs(q[:, 2]) - h
    return np.minimum(np.maximum(d0, d1), 0.0) + np.sqrt(np.maximum(d0, 0.0) ** 2 + np.maximum(d1, 0.0) ** 2)


def _sd_torus_y(P: np.ndarray, c, R: float, r: float) -> np.ndarray:
    """Torus lying in the XZ plane around center c (halo behind head facing +Y)."""
    q = P - np.asarray(c, np.float32)
    qx = np.sqrt(q[:, 0] ** 2 + q[:, 2] ** 2) - R
    return np.sqrt(qx ** 2 + q[:, 1] ** 2) - r


def _smin(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def _smax(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    return -_smin(-a, -b, k)


def _limb(P: np.ndarray, pts, radii, k: float = 0.8) -> np.ndarray:
    d = None
    for i in range(len(pts) - 1):
        s = _sd_round_cone(P, pts[i], pts[i + 1], radii[i], radii[i + 1])
        d = s if d is None else _smin(d, s, k)
    return d


def _sdf_grad(sdf, P: np.ndarray, h: float = 0.22) -> np.ndarray:
    ex = np.array([h, 0.0, 0.0], np.float32)
    ey = np.array([0.0, h, 0.0], np.float32)
    ez = np.array([0.0, 0.0, h], np.float32)
    return np.stack([
        sdf(P + ex) - sdf(P - ex),
        sdf(P + ey) - sdf(P - ey),
        sdf(P + ez) - sdf(P - ez),
    ], axis=1) / (2.0 * h)


def _surface_nets(sdf, bmin, bmax, step: float):
    bmin = np.asarray(bmin, np.float32)
    bmax = np.asarray(bmax, np.float32)
    n = np.ceil((bmax - bmin) / step).astype(int) + 1
    xs = [bmin[a] + np.arange(n[a], dtype=np.float32) * step for a in range(3)]
    G = np.stack(np.meshgrid(*xs, indexing="ij"), axis=-1).reshape(-1, 3)
    D = np.empty(G.shape[0], np.float32)
    CH = 250000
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
        msk = (d1 < 0) != (d2 < 0)
        t = np.where(msk, d1 / np.where(msk, d1 - d2, 1.0), 0.0)
        p1 = np.asarray(o1, np.float32)
        p2 = np.asarray(o2, np.float32)
        acc += msk[..., None] * (p1 + t[..., None] * (p2 - p1))
        num += msk

    idx = np.argwhere(active)
    verts = (idx.astype(np.float32) + acc[active] / np.maximum(num[active], 1.0)[:, None]) * step + bmin
    vid = -np.ones(cs, np.int64)
    vid[active] = np.arange(idx.shape[0])

    quads = []
    for ax in range(3):
        b, c = [a for a in range(3) if a != ax]
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[ax] = slice(0, n[ax] - 1)
        sl1[ax] = slice(1, n[ax])
        for a2 in (b, c):
            sl0[a2] = slice(1, n[a2] - 1)
            sl1[a2] = slice(1, n[a2] - 1)
        sc = np.argwhere(inside[tuple(sl0)] != inside[tuple(sl1)])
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
    d02 = np.sum((verts[Q[:, 0]] - verts[Q[:, 2]]) ** 2, axis=1)
    d13 = np.sum((verts[Q[:, 1]] - verts[Q[:, 3]]) ** 2, axis=1)
    use02 = d02 <= d13
    T = np.concatenate([
        np.where(use02[:, None], Q[:, [0, 1, 2]], Q[:, [0, 1, 3]]),
        np.where(use02[:, None], Q[:, [0, 2, 3]], Q[:, [1, 2, 3]]),
    ], axis=0)
    return verts, T


def _taubin_smooth(V: np.ndarray, T: np.ndarray, iters: int = 3, lam: float = 0.5, mu: float = -0.53) -> np.ndarray:
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], axis=0)
    E = np.concatenate([E, E[:, ::-1]], axis=0)
    deg = np.bincount(E[:, 0], minlength=V.shape[0]).astype(np.float32)
    for _ in range(iters):
        for f in (lam, mu):
            s = np.zeros_like(V)
            np.add.at(s, E[:, 0], V[E[:, 1]])
            V = V + f * (s / np.maximum(deg, 1.0)[:, None] - V)
    return V


def _project_to_surface(sdf, V: np.ndarray, iters: int = 3, max_step: float = 0.55) -> np.ndarray:
    V0 = V.copy()
    for _ in range(iters):
        d = sdf(V)
        g = _sdf_grad(sdf, V)
        gl2 = np.maximum(np.sum(g * g, axis=1), 1e-2)
        dv = (d / gl2)[:, None] * g
        ln = np.linalg.norm(dv, axis=1, keepdims=True)
        V = V - dv * np.minimum(1.0, max_step / np.maximum(ln, 1e-9))
    far = np.linalg.norm(V - V0, axis=1) > 2.0 * max_step
    V[far] = V0[far]
    return V


def _sdf_ao(sdf, V: np.ndarray, N: np.ndarray) -> np.ndarray:
    ao = np.ones(V.shape[0], np.float32)
    w = 0.50
    for dist in (0.9, 2.0, 4.2, 8.0):
        d = sdf(V + N * dist)
        ao -= w * np.clip((dist - d) / dist, 0.0, 1.0)
        w *= 0.5
    return np.clip(ao, 0.42, 1.0)


_SDF_MESH_CACHE: dict[tuple[str, float], tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}


def _build_sdf_cached(name: str, sdf_fn, bmin, bmax, step: float, clamp_z0: bool = True):
    key = (name, round(float(step), 3))
    if key in _SDF_MESH_CACHE:
        return _SDF_MESH_CACHE[key]
    V, T = _surface_nets(sdf_fn, bmin, bmax, step)
    V = _taubin_smooth(V, T, iters=3)
    V = _project_to_surface(sdf_fn, V, iters=3, max_step=0.58 * step)
    if clamp_z0:
        V[:, 2] = np.maximum(V[:, 2], 0.0)
    G = _sdf_grad(sdf_fn, V)
    N = G / np.maximum(np.linalg.norm(G, axis=1, keepdims=True), 1e-6)
    cr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    flip = np.sum(cr * (N[T[:, 0]] + N[T[:, 1]] + N[T[:, 2]]), axis=1) < 0.0
    T = np.where(flip[:, None], T[:, [0, 2, 1]], T)
    cr = np.where(flip[:, None], -cr, cr)
    ok = np.sum(cr * cr, axis=1) >= 4.0e-3
    for k in range(3):
        ok &= np.sum(cr * N[T[:, k]], axis=1) > 1e-5
    T = T[ok].astype(np.int32)
    AO = _sdf_ao(sdf_fn, V, N)
    _SDF_MESH_CACHE[key] = (V, N, T, AO)
    return V, N, T, AO


def _transform_sdf_instance(
    V: np.ndarray,
    N: np.ndarray,
    T: np.ndarray,
    AO: np.ndarray,
    origin: tuple[float, float, float],
    yaw_deg: float,
    mirror_x: bool = False,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Transforms an SDF sculpture into world space with exact winding reversal if det(R) < 0."""
    rad = math.radians(yaw_deg)
    cs, sn = math.cos(rad), math.sin(rad)
    R = np.array([
        [cs, -sn, 0.0],
        [sn,  cs, 0.0],
        [0.0, 0.0, 1.0],
    ], dtype=np.float32)
    T_use = T.copy()
    if mirror_x:
        M = np.diag(np.array([-1.0, 1.0, 1.0], dtype=np.float32))
        R = R @ M
        T_use = T_use[:, [0, 2, 1]]

    Vw = V @ R.T + np.asarray(origin, dtype=np.float32)
    Nw = N @ R.T
    Nw /= np.maximum(np.linalg.norm(Nw, axis=1, keepdims=True), 1e-6)
    cr = np.cross(Vw[T_use[:, 1]] - Vw[T_use[:, 0]], Vw[T_use[:, 2]] - Vw[T_use[:, 0]])
    ok = np.sum(cr * cr, axis=1) >= 4.0e-3
    for k in range(3):
        ok &= np.sum(cr * Nw[T_use[:, k]], axis=1) > 1e-5
    return Vw, Nw, T_use[ok].astype(np.int32), AO


def _emit_sdf_batch(
    m: CoD2MapBuilder,
    instances: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]],
    material: str,
    tex_scale: float = 28.0,
    sector_id: int = 3,
) -> dict[str, int]:
    """
    Combines multiple same-material world-space SDF statues into 6 dominant-normal SmoothMesh
    clusters (auto-chunked to V <= 8500, T <= 8000) with lm_uvs_norm strictly in [0.05, 0.95]^2.
    """
    if not instances:
        return {"verts": 0, "tris": 0, "meshes": 0}
    vs, ns, ts, aos = [], [], [], []
    v_off = 0
    for Vw, Nw, Tw, AOw in instances:
        if Tw.shape[0] == 0:
            continue
        vs.append(Vw)
        ns.append(Nw)
        ts.append(Tw + v_off)
        aos.append(AOw)
        v_off += Vw.shape[0]
    if not ts:
        return {"verts": 0, "tris": 0, "meshes": 0}

    V_all = np.concatenate(vs, axis=0)
    N_all = np.concatenate(ns, axis=0)
    T_all = np.concatenate(ts, axis=0).astype(np.int32)
    AO_all = np.concatenate(aos, axis=0)

    fn_avg = N_all[T_all[:, 0]] + N_all[T_all[:, 1]] + N_all[T_all[:, 2]]
    ax = np.argmax(np.abs(fn_avg), axis=1)
    sg = np.sign(fn_avg[np.arange(T_all.shape[0]), ax])
    cid = ax * 2 + (sg > 0)

    mat_r = resolve_material(material)
    tot_v, tot_t, tot_m = 0, 0, 0
    MAX_T = 7500
    for c in range(6):
        Tc_full = T_all[cid == c]
        if Tc_full.shape[0] == 0:
            continue
        for c0 in range(0, Tc_full.shape[0], MAX_T):
            Tc = Tc_full[c0:c0 + MAX_T]
            used, inv = np.unique(Tc.ravel(), return_inverse=True)
            Tl = inv.reshape(-1, 3).astype(np.int32)
            Pc = V_all[used]
            Nc = N_all[used]
            a = c // 2
            u_ax, v_ax = [k for k in range(3) if k != a]
            uv = np.stack([Pc[:, u_ax], -Pc[:, v_ax]], axis=1) / float(tex_scale)
            pu, pv = Pc[:, u_ax], Pc[:, v_ax]
            eu = max(1e-3, float(pu.max() - pu.min()))
            ev = max(1e-3, float(pv.max() - pv.min()))
            lu = 0.05 + 0.90 * (pu - pu.min()) / eu
            lv = 0.05 + 0.90 * (pv - pv.min()) / ev
            luv = np.stack([lu, lv], axis=1).astype(np.float32)
            K = int(np.clip(math.ceil(max(eu, ev) * 0.9 / 8.0), 4, 14))
            m.smooth_meshes.append(SmoothMesh(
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
                vertex_ao=AO_all[used].astype(np.float32),
                vertex_haze=np.zeros(Pc.shape[0], dtype=np.float32),
                sector_id=sector_id,
            ))
            tot_v += int(Pc.shape[0])
            tot_t += int(Tl.shape[0])
            tot_m += 1
    return {"verts": tot_v, "tris": tot_t, "meshes": tot_m}


# =============================================================================
# 3. 6 MUSEUM-GRADE SDF SACRED SCULPTURES (LOCAL +Y = FRONT, Z = 0 BASE)
# =============================================================================

def _sdf_madonna_child(P: np.ndarray) -> np.ndarray:
    """
    Nagyboldogasszony (Our Lady of Buda): 42u tall High-Gothic S-curve Madonna & Child.
    Crowned Virgin Mary in flowing fluted Gothic mantle holding the Christ Child on her left arm.
    """
    P = P.astype(np.float32)
    # Sculpted hexagonal plinth pad [z=0..2.2]
    base = _sd_capped_cyl_z(P, (0.0, 0.0, 1.0), 6.2, 1.2)
    # Flowing Gothic S-curve gown (gentle contrapposto hip sway to -X)
    gown_lo = _sd_round_cone(P, (-0.3, -0.3, 1.8), (-1.2, 0.2, 17.5), 6.0, 4.6)
    gown_hi = _sd_round_cone(P, (-1.2, 0.2, 17.5), (0.2, 0.1, 30.5), 4.6, 3.8)
    gown = _smin(gown_lo, gown_hi, 3.0)
    # Deep Gothic vertical drapery folds around skirt
    ang = np.arctan2(P[:, 0] + 0.5, P[:, 1] + 0.2)
    fold_mask = np.clip((26.0 - P[:, 2]) / 12.0, 0.0, 1.0) * np.clip((P[:, 2] - 1.5) / 4.0, 0.0, 1.0)
    gown = gown + (0.45 * np.sin(ang * 7.0) + 0.22 * np.cos(ang * 11.0)) * fold_mask
    # Draped mantle cascading from shoulders down back & hip
    mantle = _sd_round_cone(P, (0.0, -1.6, 30.0), (-0.8, -2.5, 4.5), 4.6, 6.4)
    mantle = _smax(mantle, P[:, 1] - 0.5, 1.0)
    body = _smin(_smin(base, gown, 1.0), mantle, 1.8)
    # Shoulders, chest & neck
    body = _smin(body, _sd_ellipsoid(P, (0.0, 0.4, 29.8), (4.6, 2.7, 3.2)), 1.6)
    body = _smin(body, _sd_round_cone(P, (0.1, 0.3, 31.8), (0.2, 0.6, 34.4), 1.45, 1.25), 0.9)
    # Veiled Virgin head (gently tilted toward Christ Child)
    head = _sd_ellipsoid(P, (0.3, 1.0, 36.4), (2.1, 2.4, 2.7))
    veil = _sd_round_cone(P, (0.2, -0.6, 37.8), (0.0, -1.2, 30.6), 2.5, 4.1)
    veil = _smax(veil, P[:, 1] - 0.8, 0.7)
    nose = _sd_round_cone(P, (0.3, 3.1, 36.8), (0.3, 3.5, 36.0), 0.38, 0.42)
    head = _smin(_smin(head, veil, 0.9), nose, 0.35)
    # Radiant Gothic Royal Crown [z=38.8..41.8]
    crown_band = _sd_capped_cyl_z(P, (0.3, 0.8, 39.2), 2.25, 0.85)
    crown = crown_band
    for k in range(6):
        ca = k * math.pi / 3.0
        crown = _smin(crown, _sd_round_cone(
            P, (0.3 + 2.0 * math.cos(ca), 0.8 + 2.0 * math.sin(ca), 39.8),
            (0.3 + 2.3 * math.cos(ca), 0.8 + 2.3 * math.sin(ca), 41.6), 0.55, 0.28
        ), 0.25)
    body = _smin(_smin(body, head, 0.8), crown, 0.35)
    # Right arm bent gracefully forward holding a royal sceptre/lily
    r_arm = _limb(P, [(4.0, 0.2, 29.8), (5.0, 1.8, 24.5), (3.8, 4.2, 26.2)], [1.45, 1.2, 1.05], 0.7)
    sceptre = _sd_round_cone(P, (4.0, 4.5, 22.5), (4.6, 5.2, 34.0), 0.55, 0.45)
    sceptre = _smin(sceptre, _sd_sphere(P, (4.6, 5.2, 34.4), 1.05), 0.35)
    body = _smin(_smin(body, r_arm, 0.9), sceptre, 0.35)
    # Left arm cradling the Christ Child at (-2.9, 3.1, 25.5..31.5)
    l_arm = _limb(P, [(-4.1, 0.2, 29.8), (-5.2, 1.8, 24.4), (-2.6, 4.4, 24.2)], [1.45, 1.2, 1.1], 0.7)
    body = _smin(body, l_arm, 0.9)
    # Christ Child (seated on Virgin's left arm, crowned/haloed, tiny blessing arm)
    c_body = _sd_ellipsoid(P, (-2.8, 3.4, 26.8), (1.85, 1.7, 2.7))
    c_legs = _sd_round_cone(P, (-2.8, 3.8, 24.6), (-1.4, 5.0, 22.6), 1.45, 1.15)
    c_head = _sd_sphere(P, (-2.6, 3.5, 30.6), 1.55)
    c_arm  = _sd_round_cone(P, (-1.4, 3.6, 28.4), (-0.4, 5.1, 29.2), 0.65, 0.55)
    child = _smin(_smin(_smin(c_body, c_legs, 0.7), c_head, 0.55), c_arm, 0.45)
    # Halo ring behind Madonna's head
    halo = _sd_torus_y(P, (0.3, -1.6, 36.8), 4.6, 0.55)
    d = _smin(_smin(body, child, 0.75), halo, 0.4)
    return np.maximum(d, -(P[:, 2] - 0.02)).astype(np.float32)


def _sdf_st_stephen(P: np.ndarray) -> np.ndarray:
    """
    Szent István király (36u tall standing royal statue): Holy Crown, long coronation
    mantle, Royal Orb (Országalma) in left hand, right hand gripping apostolic cross staff.
    """
    P = P.astype(np.float32)
    base = _sd_capped_cyl_z(P, (0.0, 0.0, 1.0), 5.6, 1.1)
    robe = _sd_round_cone(P, (0.0, 0.0, 1.5), (0.0, 0.0, 24.5), 5.2, 3.9)
    ang = np.arctan2(P[:, 0], P[:, 1] + 0.1)
    fmask = np.clip((21.0 - P[:, 2]) / 10.0, 0.0, 1.0) * np.clip((P[:, 2] - 1.5) / 3.0, 0.0, 1.0)
    robe = robe + 0.42 * np.sin(ang * 8.0) * fmask
    cape = _sd_round_cone(P, (0.0, -1.5, 25.5), (0.0, -2.6, 3.5), 4.6, 5.8)
    cape = _smax(cape, P[:, 1] - 0.4, 0.9)
    body = _smin(_smin(base, robe, 0.9), cape, 1.5)
    # Chest, broad shoulders, belt
    body = _smin(body, _sd_ellipsoid(P, (0.0, 0.3, 25.0), (4.7, 2.7, 3.3)), 1.5)
    body = _smin(body, _sd_capped_cyl_z(P, (0.0, 0.2, 18.8), 4.45, 0.65), 0.4)
    # Neck, bearded head & Holy Crown
    body = _smin(body, _sd_round_cone(P, (0.0, 0.2, 27.2), (0.0, 0.4, 29.4), 1.45, 1.25), 0.8)
    head = _sd_ellipsoid(P, (0.0, 0.7, 31.3), (2.0, 2.25, 2.55))
    beard = _sd_ellipsoid(P, (0.0, 2.1, 29.4), (1.5, 1.1, 1.8))
    head = _smin(head, beard, 0.7)
    crown = _sd_capped_cyl_z(P, (0.0, 0.6, 33.8), 2.15, 0.8)
    crown = _smin(crown, _sd_ellipsoid(P, (0.0, 0.6, 34.4), (2.1, 0.65, 1.7)), 0.3)
    crown = _smin(crown, _sd_ellipsoid(P, (0.0, 0.6, 34.4), (0.65, 2.1, 1.7)), 0.3)
    crown = _smin(crown, _sd_round_cone(P, (0.0, 0.6, 35.8), (0.35, 0.6, 37.3), 0.42, 0.34), 0.2)
    body = _smin(_smin(body, head, 0.7), crown, 0.35)
    # Left arm holding Royal Orb (Országalma) forward
    l_arm = _limb(P, [(-4.2, 0.1, 25.2), (-4.9, 1.6, 20.8), (-2.7, 4.0, 21.8)], [1.45, 1.2, 1.05], 0.7)
    orb = _sd_sphere(P, (-2.6, 4.7, 23.0), 1.45)
    orb = _smin(orb, _sd_round_cone(P, (-2.6, 4.7, 24.3), (-2.6, 4.7, 26.2), 0.38, 0.34), 0.2)
    # Right arm raised gripping the Apostolic Double-Cross Staff
    r_arm = _limb(P, [(4.2, 0.1, 25.2), (5.0, 1.8, 21.4), (4.4, 4.0, 23.8)], [1.45, 1.2, 1.05], 0.7)
    staff = _sd_round_cone(P, (4.6, 4.4, 1.2), (4.6, 4.4, 36.4), 0.62, 0.55)
    bar1 = _sd_round_cone(P, (2.2, 4.4, 32.0), (7.0, 4.4, 32.0), 0.52, 0.52)
    bar2 = _sd_round_cone(P, (3.0, 4.4, 34.5), (6.2, 4.4, 34.5), 0.48, 0.48)
    cross = _smin(_smin(staff, bar1, 0.25), bar2, 0.25)
    d = _smin(_smin(_smin(body, l_arm, 0.8), orb, 0.4), _smin(r_arm, cross, 0.4), 0.8)
    return np.maximum(d, -(P[:, 2] - 0.02)).astype(np.float32)


def _sdf_st_ladislaus(P: np.ndarray) -> np.ndarray:
    """
    Szent László király (36u tall chivalric knight-king): crowned bearded warrior in Gothic
    surcoat & cloak, heater shield at left side, iconic long medieval battle-axe (bárd) on right.
    """
    P = P.astype(np.float32)
    base = _sd_capped_cyl_z(P, (0.0, 0.0, 1.0), 5.6, 1.1)
    # Armored stance (legs visible under knee-length Gothic surcoat)
    l_leg = _sd_round_cone(P, (-1.8, 0.3, 1.4), (-1.5, 0.2, 14.5), 1.65, 1.85)
    r_leg = _sd_round_cone(P, (1.8, -0.3, 1.4), (1.5, 0.1, 14.5), 1.65, 1.85)
    surcoat = _sd_round_cone(P, (0.0, 0.1, 10.5), (0.0, 0.2, 24.5), 4.6, 3.9)
    cloak = _sd_round_cone(P, (0.0, -1.6, 25.8), (0.0, -2.7, 3.0), 4.7, 5.9)
    cloak = _smax(cloak, P[:, 1] - 0.2, 0.9)
    body = _smin(_smin(base, _smin(l_leg, r_leg, 0.7), 0.8), _smin(surcoat, cloak, 1.4), 1.2)
    body = _smin(body, _sd_ellipsoid(P, (0.0, 0.4, 25.0), (4.9, 2.8, 3.4)), 1.5)
    # Broad armored pauldrons
    for sx in (-1.0, 1.0):
        body = _smin(body, _sd_sphere(P, (sx * 4.5, 0.2, 26.2), 1.9), 0.7)
    # Head, flowing beard & Gothic crown
    body = _smin(body, _sd_round_cone(P, (0.0, 0.2, 27.2), (0.0, 0.4, 29.4), 1.45, 1.25), 0.8)
    head = _sd_ellipsoid(P, (0.0, 0.7, 31.3), (2.0, 2.25, 2.55))
    beard = _sd_ellipsoid(P, (0.0, 2.1, 29.3), (1.55, 1.15, 1.85))
    crown = _sd_capped_cyl_z(P, (0.0, 0.6, 33.8), 2.15, 0.85)
    for k in range(6):
        ca = k * math.pi / 3.0
        crown = _smin(crown, _sd_sphere(P, (2.1 * math.cos(ca), 0.6 + 2.1 * math.sin(ca), 34.7), 0.55), 0.2)
    body = _smin(_smin(body, _smin(head, beard, 0.65), 0.7), crown, 0.35)
    # Left arm resting on tall Gothic Heater Shield at (-4.3, 2.2, 11..22)
    l_arm = _limb(P, [(-4.4, 0.1, 25.2), (-5.2, 1.5, 20.6), (-4.0, 3.0, 19.6)], [1.45, 1.2, 1.05], 0.7)
    shield = _sd_round_box(P, (-4.2, 3.0, 14.5), (2.8, 1.05, 5.8), 0.85)
    # Right arm holding iconic St. Ladislaus Battle-Axe (bárd)
    r_arm = _limb(P, [(4.4, 0.1, 25.2), (5.2, 1.8, 21.4), (4.4, 4.1, 23.6)], [1.45, 1.2, 1.05], 0.7)
    haft = _sd_round_cone(P, (4.5, 4.4, 1.4), (4.5, 4.4, 34.8), 0.65, 0.60)
    blade = _sd_round_box(P, (6.4, 4.4, 31.8), (2.2, 0.85, 2.8), 0.55)
    axe = _smin(haft, blade, 0.35)
    d = _smin(_smin(_smin(body, l_arm, 0.8), shield, 0.5), _smin(r_arm, axe, 0.4), 0.8)
    return np.maximum(d, -(P[:, 2] - 0.02)).astype(np.float32)


def _sdf_adoration_angel(P: np.ndarray) -> np.ndarray:
    """
    Adoration Angel (32u tall, perched atop Sanctuary candelabra pillar):
    Flowing robed figure with clasped praying hands, serene bowed head with halo,
    and sweeping arched Gothic feathered wings folding gracefully behind.
    """
    P = P.astype(np.float32)
    base = _sd_capped_cyl_z(P, (0.0, 0.0, 0.9), 5.2, 1.0)
    # Flowing slender angel robe
    robe = _sd_round_cone(P, (0.0, -0.2, 1.4), (0.0, 0.2, 22.0), 4.9, 3.2)
    ang = np.arctan2(P[:, 0], P[:, 1] + 0.1)
    robe = robe + 0.35 * np.sin(ang * 7.0) * np.clip((18.0 - P[:, 2]) / 8.0, 0.0, 1.0)
    body = _smin(base, robe, 0.9)
    body = _smin(body, _sd_ellipsoid(P, (0.0, 0.4, 22.0), (3.8, 2.4, 2.9)), 1.3)
    # Neck & slightly bowed head with wavy hair & sculpted halo
    body = _smin(body, _sd_round_cone(P, (0.0, 0.4, 24.0), (0.0, 0.9, 26.0), 1.25, 1.05), 0.7)
    head = _sd_ellipsoid(P, (0.0, 1.3, 27.6), (1.85, 2.1, 2.35))
    hair = _sd_ellipsoid(P, (0.0, 0.2, 27.4), (2.2, 2.0, 2.2))
    halo = _sd_torus_y(P, (0.0, -1.0, 28.4), 3.6, 0.52)
    body = _smin(_smin(body, _smin(head, hair, 0.7), 0.7), halo, 0.35)
    # Both arms brought forward, hands clasped in adoration at chest
    for sx in (-1.0, 1.0):
        arm = _limb(P, [(sx * 3.4, 0.3, 22.4), (sx * 3.8, 2.2, 18.8), (sx * 0.7, 4.1, 20.6)], [1.25, 1.05, 0.95], 0.65)
        body = _smin(body, arm, 0.7)
    hands = _sd_ellipsoid(P, (0.0, 4.4, 21.4), (1.15, 1.1, 1.5))
    body = _smin(body, hands, 0.5)
    # Sweeping arched Gothic folded wings (high arched shoulder + long tapering feather pinions)
    wings = None
    for sx in (-1.0, 1.0):
        w_arch = _limb(
            P,
            [(sx * 1.8, -1.5, 21.5), (sx * 4.8, -3.5, 27.8), (sx * 7.2, -5.2, 31.2),
             (sx * 7.6, -6.2, 24.0), (sx * 5.8, -5.6, 13.5), (sx * 3.8, -4.6, 6.0)],
            [1.4, 1.75, 1.45, 1.9, 1.65, 1.0],
            k=1.3,
        )
        # Inner feathered web filling between wing arch and back
        w_web = _sd_round_cone(P, (sx * 4.0, -3.8, 25.0), (sx * 3.4, -3.6, 11.5), 2.3, 1.7)
        w = _smin(w_arch, w_web, 1.5)
        wings = w if wings is None else _smin(wings, w, 0.8)
    d = _smin(body, wings, 1.0)
    return np.maximum(d, -(P[:, 2] - 0.02)).astype(np.float32)


def _sdf_bela_iii_effigy(P: np.ndarray) -> np.ndarray:
    """
    Recumbent Gothic stone effigy of King Béla III lying on his back (+Z up, head toward +Y,
    feet toward -Y, length ~74u, width ~20u, height ~15u above z=0 tomb slab).
    """
    P = P.astype(np.float32)
    # Carved cushion pillow under crowned head (y = +29)
    pillow = _sd_round_box(P, (0.0, 29.0, 2.4), (7.6, 6.2, 2.4), 1.4)
    # Sculpted sleeping lion footrest under royal feet (y = -32)
    lion = _sd_ellipsoid(P, (0.0, -32.5, 3.6), (5.8, 4.2, 3.6))
    # Recumbent royal torso, hips & long draped mantle
    torso = _sd_ellipsoid(P, (0.0, 10.5, 5.2), (6.8, 12.5, 4.8))
    hips  = _sd_ellipsoid(P, (0.0, -3.5, 4.8), (6.4, 9.0, 4.4))
    legs  = _sd_round_cone(P, (0.0, -8.0, 4.4), (0.0, -28.0, 3.8), 6.2, 4.8)
    # Longitudinal drapery folds running down the supine robe
    folds = 0.45 * np.sin(P[:, 0] * 1.15) * np.clip((4.0 - P[:, 1]) / 12.0, 0.0, 1.0)
    legs = legs + folds
    body = _smin(_smin(torso, hips, 3.0), legs, 2.8)
    # Feet protruding at bottom
    for sx in (-1.0, 1.0):
        body = _smin(body, _sd_ellipsoid(P, (sx * 2.5, -28.5, 6.2), (1.8, 2.3, 3.2)), 0.9)
    # Head, beard & royal crown resting on pillow
    neck = _sd_round_cone(P, (0.0, 21.5, 5.6), (0.0, 24.5, 6.2), 2.3, 2.1)
    head = _sd_ellipsoid(P, (0.0, 28.0, 7.6), (3.1, 3.9, 3.4))
    beard = _sd_ellipsoid(P, (0.0, 25.0, 9.2), (2.2, 2.1, 1.6))
    crown = _sd_round_box(P, (0.0, 31.8, 7.6), (3.4, 1.6, 3.4), 0.7)
    body = _smin(_smin(_smin(body, neck, 1.2), _smin(head, beard, 0.9), 0.9), crown, 0.5)
    # Arms folded over chest holding royal broadsword down center of body
    for sx in (-1.0, 1.0):
        arm = _limb(P, [(sx * 6.5, 17.5, 5.4), (sx * 7.8, 8.5, 6.0), (sx * 1.8, 11.2, 10.2)], [2.1, 1.85, 1.55], 1.1)
        body = _smin(body, arm, 1.0)
    # Broadsword pommel, crossguard & long blade down midline
    sword_blade = _sd_round_cone(P, (0.0, 10.5, 10.4), (0.0, -23.5, 8.6), 1.15, 0.75)
    sword_guard = _sd_round_cone(P, (-4.4, 13.8, 10.5), (4.4, 13.8, 10.5), 0.85, 0.85)
    sword_hilt  = _sd_round_cone(P, (0.0, 13.8, 10.5), (0.0, 18.8, 10.5), 0.75, 1.1)
    sword = _smin(_smin(sword_blade, sword_guard, 0.35), sword_hilt, 0.35)
    d = _smin(_smin(_smin(pillow, lion, 1.0), body, 1.2), sword, 0.5)
    return np.maximum(d, -(P[:, 2] - 0.02)).astype(np.float32)


def _sdf_queen_anne_effigy(P: np.ndarray) -> np.ndarray:
    """
    Recumbent Gothic stone effigy of Queen Anne of Antioch lying beside Béla III
    (length ~70u, veiled crown, hands folded in prayer, gracefully pleated Gothic gown).
    """
    P = P.astype(np.float32)
    pillow = _sd_round_box(P, (0.0, 27.5, 2.2), (7.0, 5.8, 2.2), 1.3)
    foot_pad = _sd_round_box(P, (0.0, -30.5, 2.4), (5.0, 3.2, 2.4), 1.2)
    torso = _sd_ellipsoid(P, (0.0, 9.5, 4.7), (5.6, 11.5, 4.2))
    gown  = _sd_round_cone(P, (0.0, -1.0, 4.3), (0.0, -27.5, 3.6), 6.2, 5.2)
    gown  = gown + 0.48 * np.sin(P[:, 0] * 1.25) * np.clip((3.0 - P[:, 1]) / 10.0, 0.0, 1.0)
    body  = _smin(torso, gown, 3.0)
    for sx in (-1.0, 1.0):
        body = _smin(body, _sd_ellipsoid(P, (sx * 2.0, -27.2, 5.6), (1.5, 2.0, 2.6)), 0.8)
    # Veiled & crowned royal head
    neck = _sd_round_cone(P, (0.0, 20.0, 5.0), (0.0, 23.0, 5.6), 1.9, 1.75)
    head = _sd_ellipsoid(P, (0.0, 26.8, 7.0), (2.8, 3.6, 3.1))
    veil = _sd_round_box(P, (0.0, 25.5, 4.8), (4.4, 5.2, 2.6), 1.4)
    crown = _sd_round_box(P, (0.0, 30.2, 7.1), (3.0, 1.4, 3.0), 0.6)
    body = _smin(_smin(_smin(body, neck, 1.0), _smin(head, veil, 1.1), 0.9), crown, 0.45)
    # Arms & hands folded high in prayer over heart
    for sx in (-1.0, 1.0):
        arm = _limb(P, [(sx * 5.2, 16.0, 4.8), (sx * 6.4, 7.8, 5.6), (sx * 1.1, 11.0, 9.6)], [1.75, 1.55, 1.3], 1.0)
        body = _smin(body, arm, 0.9)
    hands = _sd_ellipsoid(P, (0.0, 11.6, 10.8), (1.5, 1.9, 2.0))
    d = _smin(_smin(_smin(pillow, foot_pad, 1.0), body, 1.1), hands, 0.6)
    return np.maximum(d, -(P[:, 2] - 0.02)).astype(np.float32)


# =============================================================================
# 4. SUBSYSTEM 1: TRUE 3D RIBBED GOTHIC STAR/GROIN VAULTED CEILING + BOSSES
# =============================================================================

def _build_ribbed_star_vault(acc: _CathedralMeshAccumulator) -> None:
    """
    Constructs sweeping 3D pointed Gothic transverse arches, longitudinal arcade arches,
    diagonal cross-vault ribs, central Nave star-vault (lierne) ribs, and 15 sculpted
    gilded Gothic floral rosette ceiling bosses across all 3 aisles x 4 bays.
    STRICT HEADROOM GUARANTEE:
      - Over South & East Oratory Gallery (Z=176) and Oratory stair landing: ALL ribs Z >= 251.5!
      - In Central Nave Bays 1..3 and West Aisle Bays 1..3 (floor Z=64): grand sweep down to Z=220!
    """
    # Crisp Gothic moulded rib profiles (4-sided primary arches, 3-sided authentic keel diagonals/liernes!)
    prof_primary = [(-4.8, 1.0), (-2.6, -5.2), (2.6, -5.2), (4.8, 1.0)]
    prof_diag    = [(-3.4, 0.8), (0.0, -4.2), (3.4, 0.8)]
    prof_lierne  = [(-2.2, 0.6), (0.0, -3.0), (2.2, 0.6)]

    z_apex = 284.8  # Strictly below Z=288 ceiling slab (0 Z-fight!)
    y_lines = [Y_SOUTH, Y_P1, Y_P2, Y_P3, Y_NORTH]
    x_lines = [X_WEST, X_P1, X_P2, X_EAST]

    # --- 1A. Transverse Pointed Gothic Arches across the 3 pier rows (Y = 748, 956, 1132) ---
    for yi, py in enumerate((Y_P1, Y_P2, Y_P3)):
        z_sp_w = 224.0 if yi == 0 else 258.0
        acc.add_pointed_arch_rib(MAT_TRIM, X_WEST + 4.0, py, X_P1 - 14.0, py, z_sp_w, z_apex, prof_primary, half_segs=4, ao=0.88, gold_fillet=False)
        acc.add_pointed_arch_rib(MAT_TRIM, X_P1 + 14.0, py, X_P2 - 14.0, py, 222.0, z_apex, prof_primary, half_segs=5, ao=0.90, gold_fillet=True)
        # East Aisle transverse arch over Oratory Gallery: STRICTLY Z >= 256!
        acc.add_pointed_arch_rib(MAT_TRIM, X_P2 + 14.0, py, X_EAST - 4.0, py, 258.0, z_apex, prof_primary, half_segs=3, ao=0.90, gold_fillet=False)

    # --- 1B. Longitudinal Nave Arcade Pointed Arches along X=-748 & X=-524 ---
    for bi in range(4):
        ya, yb = y_lines[bi], y_lines[bi + 1]
        y_off0 = 6.0 if bi == 0 else 14.0
        y_off1 = 6.0 if bi == 3 else 14.0
        z_sp_l = 258.0 if bi == 0 else 222.0
        for px in (X_P1, X_P2):
            acc.add_pointed_arch_rib(MAT_TRIM, px, ya + y_off0, px, yb - y_off1, z_sp_l, z_apex, prof_primary, half_segs=4, ao=0.90, gold_fillet=True)

    # --- 1C. Diagonal Cross-Vault Ribs (X-pattern in all 12 bays) & Star-Vault Liernes ---
    boss_centers: list[tuple[float, float, float, float]] = []
    for bi in range(4):
        ya, yb = y_lines[bi], y_lines[bi + 1]
        ym = 0.5 * (ya + yb)
        for ai in range(3):
            xa, xb = x_lines[ai], x_lines[ai + 1]
            xm = 0.5 * (xa + xb)

            is_oratory_bay = (bi == 0) or (ai == 2)
            is_west_win_bay = (ai == 0)
            z_sp = 258.0 if is_oratory_bay else (256.0 if is_west_win_bay else 224.0)

            dx0 = 10.0 if ai > 0 else 5.0
            dx1 = 10.0 if ai < 2 else 5.0
            dy0 = 10.0 if bi > 0 else 5.0
            dy1 = 10.0 if bi < 3 else 5.0

            acc.add_pointed_arch_rib(MAT_TRIM, xa + dx0, ya + dy0, xb - dx1, yb - dy1, z_sp, z_apex, prof_diag, half_segs=4, ao=0.86)
            acc.add_pointed_arch_rib(MAT_TRIM, xa + dx0, yb - dy1, xb - dx1, ya + dy0, z_sp, z_apex, prof_diag, half_segs=4, ao=0.86)

            if ai == 1:
                z_ridge = 284.2
                star_pts = [
                    ((xm, ym, z_ridge), (xm, ya + 6.0, z_ridge)),
                    ((xm, ym, z_ridge), (xm, yb - 6.0, z_ridge)),
                    ((xm, ym, z_ridge), (xa + 12.0, ym, z_ridge)),
                    ((xm, ym, z_ridge), (xb - 12.0, ym, z_ridge)),
                ]
                for pA, pB in star_pts:
                    acc.add_swept_profile(MAT_GOLD, [pA, pB], prof_lierne, uv_scale=32.0, ao=0.96, cap_start=True, cap_end=True)
                rx, ry = 0.24 * (xb - xa), 0.24 * (yb - ya)
                loz = [
                    (xm, ym - ry, z_ridge - 0.5),
                    (xm + rx, ym, z_ridge - 0.5),
                    (xm, ym + ry, z_ridge - 0.5),
                    (xm - rx, ym, z_ridge - 0.5),
                ]
                acc.add_swept_profile(MAT_TRIM, loz, prof_lierne, uv_scale=32.0, ao=0.90, closed_spine=True)
                boss_centers.append((xm, ym, z_apex, 12.5))
            else:
                boss_centers.append((xm, ym, z_apex, 9.0))

    for py in (Y_P1, Y_P2, Y_P3):
        boss_centers.append((X_NAVE, py, z_apex, 10.0))

    # --- 1D. 15 Sculpted Gilded Gothic Floral Rosette Ceiling Bosses ---
    for bx, by, bz, br in boss_centers:
        prof_boss = [
            (0.0, bz - 8.2),
            (br * 0.42, bz - 5.6),
            (br * 1.00, bz - 1.6),
            (br * 0.90, bz + 1.4),
        ]
        acc.add_revolved(MAT_GOLD, bx, by, prof_boss, segments=8, uv_scale=28.0, ao=0.98, cap_top=False, smooth=False)
        for k in range(6):
            ang = k * (math.pi / 3.0)
            px = bx + br * 0.64 * math.cos(ang)
            py = by + br * 0.64 * math.sin(ang)
            acc.add_cylinder(
                MAT_GOLD, (bx + br * 0.24 * math.cos(ang), by + br * 0.24 * math.sin(ang), bz - 4.8),
                (px, py, bz - 2.6), br * 0.22, br * 0.14,
                segments=3, uv_scale=24.0, ao=0.96, cap_top=True, smooth=False,
            )


# =============================================================================
# 5. SUBSYSTEM 2: COMPOUND GOTHIC PIER DRESSINGS, WALL RESPONDS & CAPITALS
# =============================================================================

def _add_foliate_capital(acc: _CathedralMeshAccumulator, cx: float, cy: float, z0: float, z1: float, r_base: float, r_top: float, n_crockets: int = 6) -> None:
    """Flared octagonal Gothic capital bell + projecting gilded crocket leaves + moulded abacus."""
    z_bell = z0 + 0.66 * (z1 - z0)
    prof_bell = [(r_base * 0.98, z0), (r_top * 0.98, z_bell)]
    acc.add_revolved(MAT_TRIM, cx, cy, prof_bell, segments=8, uv_scale=32.0, ao=0.90, cap_bottom=True, smooth=False, phi0_deg=22.5)
    prof_abacus = [(r_top * 0.96, z_bell), (r_top * 1.12, z1)]
    acc.add_revolved(MAT_GOLD, cx, cy, prof_abacus, segments=8, uv_scale=32.0, ao=0.96, cap_top=False, smooth=False, phi0_deg=22.5)
    for k in range(n_crockets):
        ang = math.radians(k * (360.0 / n_crockets) + 22.5)
        ca, sa = math.cos(ang), math.sin(ang)
        p_lo = (cx + r_base * 0.92 * ca, cy + r_base * 0.92 * sa, z0 + 3.0)
        p_hi = (cx + r_top * 1.04 * ca, cy + r_top * 1.04 * sa, z_bell - 1.5)
        acc.add_cylinder(MAT_GOLD, p_lo, p_hi, 1.5, 2.3, segments=3, uv_scale=24.0, ao=0.98, cap_top=True, smooth=False)


def _build_compound_piers_and_responds(acc: _CathedralMeshAccumulator) -> None:
    """
    Wraps all 6 clustered Nave piers with 4 smooth 8-sided burgundy marble colonnettes,
    4 corner fluted nook-shafts, moulded attic bases, gilded annulet ring-bands, and
    flared foliate Gothic crocket capitals — strictly proud of existing pier boxes (0 Z-fights!).
    Adds matching wall responds & upper corbels on solid perimeter wall bays while keeping
    the East & South Royal Oratory walkways and staircase landing 100% unobstructed.
    """
    # --- 2A. 6 Compound Nave Piers ---
    for px in (X_P1, X_P2):
        for py in (Y_P1, Y_P2, Y_P3):
            for dx, dy in ((-14.2, 0.0), (14.2, 0.0), (0.0, -14.2), (0.0, 14.2)):
                sx, sy = px + dx, py + dy
                acc.add_revolved(
                    MAT_TRIM, sx, sy,
                    [(5.6, 78.2), (4.6, 85.5)],
                    segments=6, uv_scale=28.0, ao=0.88, smooth=False,
                )
                acc.add_cylinder(
                    MAT_MARBLE, (sx, sy, 85.5), (sx, sy, 252.0), 4.6, 4.5,
                    segments=8, uv_scale=48.0, ao=0.92, smooth=True,
                )
                acc.add_revolved(
                    MAT_GOLD, sx, sy,
                    [(4.6, 148.0), (5.7, 150.5), (4.6, 153.0)],
                    segments=6, uv_scale=24.0, ao=0.98, smooth=False,
                )

            for sx_s in (-1.0, 1.0):
                for sy_s in (-1.0, 1.0):
                    nx, ny = px + sx_s * 12.6, py + sy_s * 12.6
                    acc.add_cylinder(
                        MAT_COL, (nx, ny, 78.2), (nx, ny, 252.0), 2.6, 2.5,
                        segments=4, uv_scale=40.0, ao=0.82, smooth=False,
                    )

            acc.add_box(MAT_GOLD, px - 13.0, py - 13.0, 148.5, px + 13.0, py + 13.0, 152.5,
                        faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=32.0, ao=0.95)
            _add_foliate_capital(acc, px, py, 252.0, 286.8, r_base=18.2, r_top=23.2, n_crockets=6)

    # --- 2B. Perimeter Wall-Respond Triple Colonnettes (Strictly on Solid Wall Bays!) ---
    def add_wall_respond(wx: float, wy: float, nx_d: float, ny_d: float, z0: float, z1: float):
        tx, ty = -ny_d, nx_d
        cx_c = wx + nx_d * 4.4
        cy_c = wy + ny_d * 4.4
        acc.add_cylinder(MAT_MARBLE, (cx_c, cy_c, z0 + 5.0), (cx_c, cy_c, z1 - 16.0), 3.3, 3.2, segments=6, uv_scale=44.0, ao=0.88, smooth=False)
        for side in (-1.0, 1.0):
            fx = wx + nx_d * 2.8 + tx * side * 4.8
            fy = wy + ny_d * 2.8 + ty * side * 4.8
            acc.add_cylinder(MAT_COL, (fx, fy, z0 + 5.0), (fx, fy, z1 - 16.0), 1.8, 1.7, segments=4, uv_scale=36.0, ao=0.84, smooth=False)
        acc.add_revolved(MAT_TRIM, cx_c, cy_c, [(4.6, z0), (3.4, z0 + 5.2)], segments=6, uv_scale=28.0, ao=0.86, cap_top=True, smooth=False)
        if z1 - z0 > 90.0:
            za = 0.5 * (z0 + z1)
            acc.add_revolved(MAT_GOLD, cx_c, cy_c, [(3.3, za), (4.2, za + 2.0), (3.3, za + 4.0)], segments=6, uv_scale=24.0, ao=0.96, smooth=False)
        _add_foliate_capital(acc, cx_c, cy_c, z1 - 16.0, z1, r_base=4.6, r_top=7.4, n_crockets=4)

    def add_upper_corbel(wx: float, wy: float, nx_d: float, ny_d: float, z_bot: float = 256.0, z_top: float = 285.0):
        cx_c = wx + nx_d * 5.0
        cy_c = wy + ny_d * 5.0
        prof = [(2.0, z_bot), (5.0, z_bot + 12.0), (7.8, z_top)]
        acc.add_revolved(MAT_GOLD, cx_c, cy_c, prof, segments=6, uv_scale=28.0, ao=0.94, cap_bottom=True, smooth=False)

    # West Wall (X=-952, inward +X)
    add_wall_respond(X_WEST, 748.0, 1.0, 0.0, 64.0, 278.0)
    add_wall_respond(X_WEST, 816.0, 1.0, 0.0, 64.0, 278.0)
    add_wall_respond(X_WEST, 1040.0, 1.0, 0.0, 64.0, 278.0)
    add_wall_respond(X_WEST, 1228.0, 1.0, 0.0, 64.0, 278.0)
    add_upper_corbel(X_WEST, 956.0, 1.0, 0.0, 260.5, 285.0)
    add_upper_corbel(X_WEST, 1132.0, 1.0, 0.0, 260.5, 285.0)

    # East Wall (X=-360, inward -X): full responds below Z=164 gallery; sculpted upper corbels Z>=253 above gallery
    # -> leaves 100% full width of East Oratory walkway & sniper window sightlines unobstructed!
    for ey in (748.0, 956.0, 1132.0):
        add_wall_respond(X_EAST, ey, -1.0, 0.0, 64.0, 163.5)
        add_upper_corbel(X_EAST, ey, -1.0, 0.0, 253.0, 284.5)

    # North Apse Wall (Y=1272, inward -Y)
    for nx_p in (X_P1, X_P2):
        add_wall_respond(nx_p, Y_NORTH, 0.0, -1.0, 64.0, 278.0)

    # South Wall (Y=600, inward +Y): upper corbels strictly Z>=253 -> 100% clear of Oratory stairs & South walkway!
    for sx_p in (X_P1, X_P2):
        add_upper_corbel(sx_p, Y_SOUTH, 0.0, 1.0, 253.0, 284.5)


# =============================================================================
# 6. SUBSYSTEM 3: MONUMENTAL HIGH ALTAR REREDOS + 5 SDF SACRED STATUES
# =============================================================================

def _add_gothic_baldachin_canopy(
    acc: _CathedralMeshAccumulator,
    cx: float,
    y_front: float,
    y_back: float,
    z_base: float,
    z_arch: float,
    z_spire: float,
    half_w: float,
) -> None:
    """
    Sculpts a soaring pierced Neo-Gothic triptych canopy: marble niche backing, 4 fluted
    gilded colonnettes, pointed trefoil wimperg gable, corner pinnacles & crocketed spirelet!
    """
    # Deep burgundy marble niche backing slab (makes gilded statues gleam!)
    acc.add_box(MAT_MARBLE, cx - half_w + 1.5, y_back - 3.5, z_base, cx + half_w - 1.5, y_back, z_arch + 8.0,
                faces=("nx", "px", "ny", "pz"), uv_scale=40.0, ao=0.72)
    # Gilded niche frame border proud of marble backing
    acc.add_box(MAT_GOLD, cx - half_w + 0.5, y_back - 4.2, z_base, cx - half_w + 2.2, y_back - 3.4, z_arch + 6.0,
                faces=("nx", "px", "ny"), uv_scale=24.0, ao=0.92)
    acc.add_box(MAT_GOLD, cx + half_w - 2.2, y_back - 4.2, z_base, cx + half_w - 0.5, y_back - 3.4, z_arch + 6.0,
                faces=("nx", "px", "ny"), uv_scale=24.0, ao=0.92)

    # 4 slender gilded corner colonnettes supporting the baldachin canopy
    for sx in (-1.0, 1.0):
        px = cx + sx * (half_w - 1.5)
        for py in (y_front + 1.5, y_back - 2.0):
            acc.add_cylinder(MAT_GOLD, (px, py, z_base), (px, py, z_arch), 1.45, 1.35, segments=8, uv_scale=28.0, ao=0.96, smooth=True)
            acc.add_revolved(MAT_GOLD, px, py, [(2.1, z_base), (2.0, z_base + 2.5), (1.5, z_base + 4.0)], segments=8, uv_scale=20.0, ao=0.94, smooth=False)
            acc.add_revolved(MAT_GOLD, px, py, [(1.5, z_arch - 2.5), (2.3, z_arch), (2.5, z_arch + 2.0)], segments=8, uv_scale=20.0, ao=0.98, cap_top=True, smooth=False)

    # Front pointed Gothic canopy arch + steep wimperg gable (open pierced underneath!)
    prof_g = [(-1.6, 0.8), (-1.8, -1.0), (0.0, -2.4), (1.8, -1.0), (1.6, 0.8)]
    z_gable_top = z_arch + 0.44 * (z_spire - z_arch)
    acc.add_pointed_arch_rib(MAT_GOLD, cx - half_w + 1.5, y_front + 1.8, cx + half_w - 1.5, y_front + 1.8, z_arch - 4.0, z_arch + 11.0, prof_g, half_segs=5, ao=0.96)
    # Steep triangular wimperg gable ribs rising above the pointed arch
    acc.add_swept_profile(MAT_GOLD, [(cx - half_w, y_front + 1.2, z_arch + 1.0), (cx, y_front + 1.2, z_gable_top)], prof_g, uv_scale=24.0, ao=0.98, cap_start=True, cap_end=True)
    acc.add_swept_profile(MAT_GOLD, [(cx + half_w, y_front + 1.2, z_arch + 1.0), (cx, y_front + 1.2, z_gable_top)], prof_g, uv_scale=24.0, ao=0.98, cap_start=True, cap_end=True)

    # Pierced hexagonal lantern drum & soaring crocketed Gothic spirelet
    y_mid = 0.5 * (y_front + y_back)
    z_lan_bot = z_arch + 9.0
    z_lan_top = z_gable_top + 4.0
    r_lan = min(half_w * 0.58, 8.2)
    acc.add_cylinder(MAT_TRIM, (cx, y_mid, z_lan_bot), (cx, y_mid, z_lan_top), r_lan, r_lan * 0.88, segments=6, uv_scale=32.0, ao=0.90, cap_bot=True, cap_top=True, smooth=False)
    # Tapered crocketed hexagonal Gothic spire
    acc.add_cylinder(MAT_GOLD, (cx, y_mid, z_lan_top), (cx, y_mid, z_spire - 6.0), r_lan * 0.82, 1.1, segments=6, uv_scale=28.0, ao=0.98, smooth=False)
    # Sculpted spire crocket tiers + crowning floral finial cross
    for frac in (0.28, 0.58, 0.82):
        zc = z_lan_top + frac * (z_spire - 6.0 - z_lan_top)
        rc = r_lan * 0.82 * (1.0 - frac) + 1.1 * frac
        for k in range(6):
            ang = k * (math.pi / 3.0)
            acc.add_cylinder(
                MAT_GOLD,
                (cx + rc * math.cos(ang), y_mid + rc * math.sin(ang), zc),
                (cx + (rc + 2.2) * math.cos(ang), y_mid + (rc + 2.2) * math.sin(ang), zc + 1.8),
                1.0, 0.5, segments=5, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False,
            )
    # Finial shaft & miniature cross
    acc.add_cylinder(MAT_GOLD, (cx, y_mid, z_spire - 6.5), (cx, y_mid, z_spire + 2.0), 0.9, 0.5, segments=6, uv_scale=16.0, ao=1.0, cap_top=True, smooth=False)
    acc.add_box(MAT_GOLD, cx - 3.2, y_mid - 0.7, z_spire - 2.2, cx + 3.2, y_mid + 0.7, z_spire - 0.8, uv_scale=16.0, ao=1.0)

    # Flanking slender corner pinnacles rising beside the gable
    for sx in (-1.0, 1.0):
        px = cx + sx * (half_w - 1.2)
        acc.add_cylinder(MAT_TRIM, (px, y_front + 1.5, z_arch + 2.0), (px, y_front + 1.5, z_gable_top - 4.0), 2.1, 1.7, segments=6, uv_scale=24.0, ao=0.92, smooth=False)
        acc.add_cylinder(MAT_GOLD, (px, y_front + 1.5, z_gable_top - 4.0), (px, y_front + 1.5, z_gable_top + 10.0), 1.8, 0.4, segments=6, uv_scale=20.0, ao=0.98, cap_top=True, smooth=False)


def _build_high_altar_reredos_and_statues(m: CoD2MapBuilder, acc: _CathedralMeshAccumulator) -> dict[str, int]:
    """
    Constructs the gilded High Altar antependium, Tabernacle, 6 revolved liturgical candlesticks,
    monumental 3-canopy Neo-Gothic Triptych Reredos, candelabra pillar wraps, and all 5 SDF
    sacred statues (Madonna & Child, St. Stephen, St. Ladislaus, 2 Mirrored Adoration Angels).
    """
    # --- 3A. Gilded Antependium Relief Arcade on front of High Altar Mensa [Y=1207.4..1209.6, Z=82..109] ---
    # Strictly proud of existing altar base (Y=1210) and recessed beneath overhanging mensa slab (Y=1206, Z=110)!
    acc.add_box(MAT_MARBLE, -688.0, 1208.4, 81.0, -584.0, 1209.6, 109.2, faces=("nx", "px", "ny", "pz"), uv_scale=40.0, ao=0.80)
    acc.add_box(MAT_GOLD, -689.0, 1207.6, 81.0, -583.0, 1208.8, 84.0, faces=("nx", "px", "ny", "pz"), uv_scale=24.0, ao=0.96)
    acc.add_box(MAT_GOLD, -689.0, 1207.6, 106.5, -583.0, 1208.8, 109.2, faces=("nx", "px", "ny", "nz"), uv_scale=24.0, ao=0.96)
    # 5 gilded blind Gothic arcade bays across front antependium
    xs_ant = np.linspace(-686.0, -586.0, 6)
    for ax in xs_ant:
        acc.add_cylinder(MAT_GOLD, (float(ax), 1207.8, 84.0), (float(ax), 1207.8, 106.5), 1.15, 1.15, segments=8, uv_scale=20.0, ao=0.96, smooth=True)
    for bi in range(5):
        xm = 0.5 * (float(xs_ant[bi]) + float(xs_ant[bi + 1]))
        acc.add_pointed_arch_rib(
            MAT_GOLD, float(xs_ant[bi]) + 0.6, 1207.8, float(xs_ant[bi + 1]) - 0.6, 1207.8,
            99.0, 106.0, [(-0.9, 0.7), (-0.9, -0.9), (0.9, -0.9), (0.9, 0.7)], half_segs=4, ao=0.96,
        )
        # Central gilded cross medallion in bay 2, diamond rosettes in flanking bays
        if bi == 2:
            acc.add_box(MAT_GOLD, xm - 1.2, 1207.0, 88.5, xm + 1.2, 1208.5, 102.0, faces=("nx", "px", "ny", "nz", "pz"), uv_scale=16.0, ao=1.0)
            acc.add_box(MAT_GOLD, xm - 5.0, 1207.0, 95.5, xm + 5.0, 1208.5, 97.8, faces=("nx", "px", "ny", "nz", "pz"), uv_scale=16.0, ao=1.0)
        else:
            acc.add_torus_ring(MAT_GOLD, (xm, 1207.9, 95.0), (1, 0, 0), (0, 0, 1), 3.6, 0.75, seg_maj=10, seg_min=5, ao=0.95)

    # --- 3B. Ornate Gilded Gothic Tabernacle + 6 Revolved Liturgical Candlesticks [Y=1244..1252, Z=116..144] ---
    # Strictly on rear 9u ledge so front 36u of High Altar Mensa (Y=1206..1242, Z=116) remains 100% jumpable!
    acc.add_box(MAT_MARBLE, -646.0, 1243.5, 116.2, -626.0, 1252.0, 131.0, faces=("nx", "px", "ny", "pz"), uv_scale=28.0, ao=0.86)
    acc.add_box(MAT_GOLD, -647.5, 1242.8, 116.2, -624.5, 1252.0, 118.8, faces=("nx", "px", "ny", "pz"), uv_scale=24.0, ao=0.96)
    acc.add_box(MAT_GOLD, -647.5, 1242.8, 129.5, -624.5, 1252.0, 132.2, faces=("nx", "px", "ny", "nz", "pz"), uv_scale=24.0, ao=0.98)
    # Tabernacle gilded arched double door + miniature hexagonal spirelet
    acc.add_box(MAT_GOLD, -642.5, 1242.6, 118.8, -629.5, 1243.6, 129.5, faces=("nx", "px", "ny"), uv_scale=20.0, ao=0.98)
    acc.add_cylinder(MAT_GOLD, (-636.0, 1247.5, 132.2), (-636.0, 1247.5, 144.0), 6.2, 0.7, segments=6, uv_scale=24.0, ao=0.98, cap_top=True, smooth=False)

    # 6 Revolved Gilded Candlesticks flanking the Tabernacle
    for cx_c in (-684.0, -670.0, -656.0, -616.0, -602.0, -588.0):
        cy_c = 1246.8
        # Turned candlestick base + knop stem + drip pan
        acc.add_revolved(
            MAT_GOLD, cx_c, cy_c,
            [(3.0, 116.2), (2.4, 118.0), (1.1, 119.5), (1.7, 122.2), (1.0, 124.8), (2.6, 126.8), (1.3, 127.6)],
            segments=10, uv_scale=20.0, ao=0.98, cap_top=True, smooth=True,
        )
        # Ivory wax candle taper
        acc.add_cylinder(MAT_TRIM, (cx_c, cy_c, 127.6), (cx_c, cy_c, 134.2), 1.05, 0.95, segments=8, uv_scale=16.0, ao=0.96, cap_top=True, smooth=True)
        # Glowing teardrop candle flame (unlit=True!)
        acc.add_revolved(
            MAT_GOLD, cx_c, cy_c,
            [(0.0, 134.2), (0.95, 135.4), (0.75, 136.8), (0.0, 138.4)],
            segments=8, uv_scale=12.0, ao=1.0, smooth=True, unlit=True,
        )

    # --- 3C. Monumental 3-Canopy Sculpted Neo-Gothic Reredos [X=-690..-582, Y=1252..1270, Z=80..260] ---
    # Marble predella base with gilded stepped cornice [Z=80..136]
    acc.add_box(MAT_MARBLE, -690.0, 1252.2, 80.2, -582.0, 1270.0, 132.5, faces=("nx", "px", "ny", "pz"), uv_scale=48.0, ao=0.82)
    acc.add_box(MAT_GOLD, -692.0, 1250.8, 132.5, -580.0, 1270.0, 136.0, faces=("nx", "px", "ny", "nz", "pz"), uv_scale=32.0, ao=0.96)
    acc.add_box(MAT_TRIM, -692.0, 1250.8, 80.2, -580.0, 1270.0, 86.0, faces=("nx", "px", "ny", "pz"), uv_scale=32.0, ao=0.88)
    # Decorative gilded predella blind arcade [Z=118..132] visible above the altar mensa
    for px_p in np.linspace(-686.0, -586.0, 9):
        acc.add_cylinder(MAT_GOLD, (float(px_p), 1251.5, 118.0), (float(px_p), 1251.5, 132.5), 0.95, 0.95, segments=6, uv_scale=20.0, ao=0.94, smooth=False)

    # 3 Soaring Pierced Gothic Baldachin Canopies (Left St. Stephen, Central Madonna, Right St. Ladislaus)
    _add_gothic_baldachin_canopy(acc, -668.0, 1251.0, 1269.5, 136.0, 178.0, 228.0, half_w=16.5)
    _add_gothic_baldachin_canopy(acc, -636.0, 1250.5, 1269.5, 136.0, 186.0, 259.0, half_w=17.5)
    _add_gothic_baldachin_canopy(acc, -604.0, 1251.0, 1269.5, 136.0, 178.0, 228.0, half_w=16.5)

    # Invisible player-clip behind High Altar Mensa for the reredos body (strictly Y >= 1252!)
    m.add_box(-690.0, 1252.0, 80.0, -582.0, 1271.5, 256.0, mat_all="clip_player", render=False, detail=True)

    # --- 3D. Ornate Octagonal Wraps for Flanking Sanctuary Candelabra Pillars (-718, 1228) & (-554, 1228) ---
    # Existing boxes are cand_x +/- 6, 1228 +/- 6, Z=80..132 -> enclose with r=8.8u marble octagonal shaft (0 Z-fight!)
    for cand_x in (-718.0, -554.0):
        acc.add_revolved(
            MAT_TRIM, cand_x, 1228.0,
            [(10.8, 80.2), (10.5, 84.0), (9.0, 87.5)],
            segments=8, uv_scale=28.0, ao=0.88, cap_top=True, smooth=False, phi0_deg=22.5,
        )
        acc.add_cylinder(
            MAT_MARBLE, (cand_x, 1228.0, 87.5), (cand_x, 1228.0, 123.0), 8.8, 8.6,
            segments=8, uv_scale=40.0, ao=0.90, smooth=False, phi0_deg=22.5,
        )
        _add_foliate_capital(acc, cand_x, 1228.0, 123.0, 131.8, r_base=8.8, r_top=10.8)

    # --- 3E. 5 SDF-SCULPTED SACRED STATUES (combined into 1 clean 6-cluster gilded batch!) ---
    gold_statues = []

    def add_sdf_gold(name, fn, bmin, bmax, step, origin, yaw_deg, mirror_x=False):
        V, N, T, AO = _build_sdf_cached(name, fn, bmin, bmax, step)
        gold_statues.append(_transform_sdf_instance(V, N, T, AO, origin, yaw_deg, mirror_x=mirror_x))

    # 1. Central Madonna & Child (Nagyboldogasszony) facing -Y (yaw=180)
    add_sdf_gold("madonna_child", _sdf_madonna_child, (-8.5, -7.5, -1.0), (8.5, 8.5, 43.0), 1.50, (-636.0, 1257.5, 136.0), 180.0)
    # 2. Left Niche: St. Stephen (Szent István) facing -Y
    add_sdf_gold("st_stephen", _sdf_st_stephen, (-7.8, -7.2, -1.0), (8.8, 7.6, 39.0), 1.58, (-668.0, 1257.5, 136.0), 180.0)
    # 3. Right Niche: St. Ladislaus (Szent László) facing -Y
    add_sdf_gold("st_ladislaus", _sdf_st_ladislaus, (-8.6, -7.2, -1.0), (9.8, 7.6, 37.2), 1.58, (-604.0, 1257.5, 136.0), 180.0)
    # 4 & 5. Flanking Adoration Angels (cached once, mirrored on East pillar with index reversal!)
    add_sdf_gold("adoration_angel", _sdf_adoration_angel, (-10.2, -9.2, -1.0), (10.2, 7.2, 33.8), 1.60, (-718.0, 1228.0, 132.0), -130.0, mirror_x=False)
    add_sdf_gold("adoration_angel", _sdf_adoration_angel, (-10.2, -9.2, -1.0), (10.2, 7.2, 33.8), 1.60, (-554.0, 1228.0, 132.0),  130.0, mirror_x=True)

    return _emit_sdf_batch(m, gold_statues, MAT_GOLD, tex_scale=28.0, sector_id=m.current_sector)


# =============================================================================
# 7. SUBSYSTEM 4: CARVED NEO-GOTHIC SCHULEK PULPIT (SZÓSZÉK) AT NW PIER
# =============================================================================

def _build_schulek_pulpit(m: CoD2MapBuilder, acc: _CathedralMeshAccumulator) -> None:
    """
    Constructs the octagonal carved limestone & gilded marble Schulek Pulpit anchored to NW
    Pier (-748, 956), facing +X into the Nave:
      - Chalice center (-722, 956), outer rim X = -698 (58u clear of spawn (-640, 928)!)
      - Octagonal sculpted stem & flared ribbed bowl (Z=64..120)
      - Octagonal Gothic tracery parapet with gilded apostle reliefs & reading desk (Z=120..154)
      - Curving miniature access stair behind the pier (-X side, Z=64..120)
      - Soaring octagonal crocketed spire sounding-board canopy (hangvető, Z=186..256)
    """
    cx, cy = -722.0, 956.0

    # --- 4A. Stepped Base, Clustered Stem & Flared Ribbed Chalice Bowl [Z=64..120] ---
    acc.add_revolved(
        MAT_STONE, cx, cy,
        [(15.5, 64.0), (15.0, 68.5), (12.5, 72.5), (10.0, 76.0)],
        segments=8, uv_scale=36.0, ao=0.86, cap_top=True, smooth=False, phi0_deg=22.5,
    )
    # Clustered marble stem core + 8 engaged miniature colonnettes [Z=76..98]
    acc.add_cylinder(MAT_TRIM, (cx, cy, 76.0), (cx, cy, 98.0), 7.8, 8.2, segments=8, uv_scale=36.0, ao=0.84, smooth=False, phi0_deg=22.5)
    for k in range(8):
        ang = math.radians(k * 45.0)
        sx, sy = cx + 8.6 * math.cos(ang), cy + 8.6 * math.sin(ang)
        acc.add_cylinder(MAT_MARBLE, (sx, sy, 74.0), (sx, sy, 99.0), 1.65, 1.65, segments=8, uv_scale=28.0, ao=0.90, smooth=True)
    # Flared octagonal pulpit chalice funnel [Z=98..120]
    acc.add_revolved(
        MAT_TRIM, cx, cy,
        [(9.2, 98.0), (12.8, 104.0), (17.5, 111.0), (22.6, 118.0), (24.0, 120.0)],
        segments=8, uv_scale=40.0, ao=0.88, cap_top=True, smooth=False, phi0_deg=22.5,
    )
    # 8 gilded curved structural chalice ribs cradling the octagonal bowl
    for k in range(8):
        ang = math.radians(k * 45.0 + 22.5)
        ca, sa = math.cos(ang), math.sin(ang)
        spine = [
            (cx + 9.0 * ca, cy + 9.0 * sa, 97.5),
            (cx + 15.2 * ca, cy + 15.2 * sa, 106.0),
            (cx + 23.6 * ca, cy + 23.6 * sa, 119.5),
        ]
        acc.add_swept_profile(MAT_GOLD, spine, [(-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0), (1.0, 1.0)], uv_scale=24.0, ao=0.96, cap_start=True, cap_end=True)

    # --- 4B. Octagonal Gothic Tracery Parapet [Z=120..154] + Miniature Apostle Reliefs ---
    r_out = 22.8
    r_in  = 19.2
    z_p0, z_p1 = 120.0, 152.0
    # 8 octagonal side panels (leaving West panel k=4 open for stair entry!)
    for k in range(8):
        a0 = math.radians(k * 45.0 - 22.5)
        a1 = math.radians(k * 45.0 + 22.5)
        am = 0.5 * (a0 + a1)
        # Corner pinnacle post at vertex a0
        px, py = cx + (r_out + 0.6) * math.cos(a0), cy + (r_out + 0.6) * math.sin(a0)
        acc.add_cylinder(MAT_GOLD, (px, py, z_p0), (px, py, z_p1 + 4.0), 1.6, 1.4, segments=6, uv_scale=20.0, ao=0.96, smooth=False)
        acc.add_cylinder(MAT_GOLD, (px, py, z_p1 + 4.0), (px, py, z_p1 + 10.0), 1.4, 0.35, segments=6, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False)

        if k == 4:  # West entry side connecting to stair behind pier
            continue
        # Outer & inner wall panel quads + top handrail coping
        o0 = np.array([cx + r_out * math.cos(a0), cy + r_out * math.sin(a0), z_p0])
        o1 = np.array([cx + r_out * math.cos(a1), cy + r_out * math.sin(a1), z_p0])
        o2 = np.array([cx + r_out * math.cos(a1), cy + r_out * math.sin(a1), z_p1])
        o3 = np.array([cx + r_out * math.cos(a0), cy + r_out * math.sin(a0), z_p1])
        i0 = np.array([cx + r_in * math.cos(a0), cy + r_in * math.sin(a0), z_p0])
        i1 = np.array([cx + r_in * math.cos(a1), cy + r_in * math.sin(a1), z_p0])
        i2 = np.array([cx + r_in * math.cos(a1), cy + r_in * math.sin(a1), z_p1])
        i3 = np.array([cx + r_in * math.cos(a0), cy + r_in * math.sin(a0), z_p1])
        out_n = (math.cos(am), math.sin(am), 0.0)
        acc.add_poly(MAT_TRIM, [o0, o1, o2, o3], uv_scale=36.0, ao=0.92, outward_hint=out_n)
        acc.add_poly(MAT_OAK,  [i1, i0, i3, i2], uv_scale=36.0, ao=0.80, outward_hint=(-out_n[0], -out_n[1], 0.0))
        acc.add_poly(MAT_GOLD, [o3, o2, i2, i3], uv_scale=28.0, ao=0.98, outward_hint=(0.0, 0.0, 1.0))

        # Sculpted miniature gilded Gothic arch & apostle relief silhouette on each exterior panel
        pm = np.array([cx + (r_out + 0.8) * math.cos(am), cy + (r_out + 0.8) * math.sin(am), 0.0])
        acc.add_pointed_arch_rib(
            MAT_GOLD,
            cx + (r_out + 0.4) * math.cos(a0 + 0.08), cy + (r_out + 0.4) * math.sin(a0 + 0.08),
            cx + (r_out + 0.4) * math.cos(a1 - 0.08), cy + (r_out + 0.4) * math.sin(a1 - 0.08),
            z_p0 + 18.0, z_p1 - 3.0, [(-0.7, 0.7), (-0.7, -0.7), (0.7, -0.7), (0.7, 0.7)], half_segs=4, ao=0.98,
        )
        # Miniature relief apostle figure (robed body + sculpted head)
        acc.add_cylinder(MAT_GOLD, (pm[0], pm[1], z_p0 + 5.0), (pm[0], pm[1], z_p0 + 18.0), 2.1, 1.4, segments=8, uv_scale=20.0, ao=0.96, cap_bot=True, smooth=True)
        acc.add_revolved(MAT_GOLD, float(pm[0]), float(pm[1]), [(0.0, z_p0 + 18.0), (1.3, z_p0 + 19.6), (1.2, z_p0 + 21.2), (0.0, z_p0 + 22.4)], segments=8, uv_scale=16.0, ao=1.0, smooth=True)

    # Reading desk lectern projecting on +X face (k=0)
    acc.add_box(MAT_OAK, cx + r_out - 1.0, cy - 8.5, z_p1 - 1.0, cx + r_out + 5.5, cy + 8.5, z_p1 + 3.0, uv_scale=24.0, ao=0.94)
    acc.add_box(MAT_GOLD, cx + r_out + 0.5, cy - 6.0, z_p1 + 3.0, cx + r_out + 4.8, cy + 6.0, z_p1 + 5.2, uv_scale=16.0, ao=1.0)

    # --- 4C. Curving Miniature Gothic Access Stair Wrapping Behind NW Pier (-X side) ---
    # 7 steps spiraling around (-748, 956) from South-West (-766, 932, Z=64) to North-West (-746, 956, Z=120)
    n_st = 7
    for si in range(n_st):
        t0 = si / float(n_st)
        t1 = (si + 1) / float(n_st)
        ang0 = math.radians(235.0 - t0 * 110.0)
        ang1 = math.radians(235.0 - t1 * 110.0)
        zb = 64.0 + si * 8.0
        zt = zb + 8.0
        r_i, r_o = 20.0, 32.0
        # Stepped wedge block around pier (-748, 956)
        p_in0  = (-748.0 + r_i * math.cos(ang0), 956.0 + r_i * math.sin(ang0))
        p_out0 = (-748.0 + r_o * math.cos(ang0), 956.0 + r_o * math.sin(ang0))
        p_out1 = (-748.0 + r_o * math.cos(ang1), 956.0 + r_o * math.sin(ang1))
        p_in1  = (-748.0 + r_i * math.cos(ang1), 956.0 + r_i * math.sin(ang1))
        # Tread top + riser + outer cheek
        acc.add_poly(MAT_STONE, [(p_in0[0], p_in0[1], zt), (p_out0[0], p_out0[1], zt), (p_out1[0], p_out1[1], zt), (p_in1[0], p_in1[1], zt)], 36.0, 0.90, (0, 0, 1))
        acc.add_poly(MAT_TRIM,  [(p_in0[0], p_in0[1], zb), (p_out0[0], p_out0[1], zb), (p_out0[0], p_out0[1], zt), (p_in0[0], p_in0[1], zt)], 36.0, 0.85)
        acc.add_poly(MAT_TRIM,  [(p_out0[0], p_out0[1], 64.0), (p_out1[0], p_out1[1], 64.0), (p_out1[0], p_out1[1], zt + 22.0), (p_out0[0], p_out0[1], zt + 22.0)], 36.0, 0.88)

    # --- 4D. Soaring Octagonal Crocketed Spire Sounding-Board Canopy (Hangvető, Z=186..256) ---
    z_can0 = 186.0
    # Carved oak octagonal sounding-board soffit + gilded cornice ring [Z=186..196]
    acc.add_revolved(
        MAT_OAK, cx, cy,
        [(0.0, z_can0 + 2.5), (22.0, z_can0), (26.5, z_can0 + 3.0), (26.5, z_can0 + 8.5), (23.0, z_can0 + 10.5)],
        segments=8, uv_scale=40.0, ao=0.86, cap_top=True, smooth=False, phi0_deg=22.5,
    )
    # Gilded sunburst dove medallion on underside of sounding board
    acc.add_revolved(MAT_GOLD, cx, cy, [(0.0, z_can0 - 1.5), (6.5, z_can0 + 0.5), (9.5, z_can0 + 1.8)], segments=12, uv_scale=20.0, ao=1.0, smooth=True)
    # 8 Gothic canopy gablets & corner pinnacle spirelets [Z=194..220]
    for k in range(8):
        ang = math.radians(k * 45.0 + 22.5)
        px, py = cx + 25.0 * math.cos(ang), cy + 25.0 * math.sin(ang)
        acc.add_cylinder(MAT_GOLD, (px, py, z_can0 + 6.0), (px, py, z_can0 + 20.0), 1.9, 1.5, segments=6, uv_scale=20.0, ao=0.96, smooth=False)
        acc.add_cylinder(MAT_GOLD, (px, py, z_can0 + 20.0), (px, py, z_can0 + 30.0), 1.6, 0.35, segments=6, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False)
    # Tapered octagonal crocketed Gothic spire rising to Z=252 + crowning finial cross Z=258
    acc.add_cylinder(MAT_TRIM, (cx, cy, z_can0 + 10.5), (cx, cy, 214.0), 18.5, 13.5, segments=8, uv_scale=36.0, ao=0.92, cap_top=True, smooth=False, phi0_deg=22.5)
    acc.add_cylinder(MAT_GOLD, (cx, cy, 214.0), (cx, cy, 250.0), 12.8, 1.4, segments=8, uv_scale=32.0, ao=0.98, smooth=False, phi0_deg=22.5)
    for frac in (0.25, 0.55, 0.80):
        zc = 214.0 + frac * 36.0
        rc = 12.8 * (1.0 - frac) + 1.4 * frac
        for k in range(8):
            ang = math.radians(k * 45.0 + 22.5)
            acc.add_cylinder(
                MAT_GOLD,
                (cx + rc * math.cos(ang), cy + rc * math.sin(ang), zc),
                (cx + (rc + 2.4) * math.cos(ang), cy + (rc + 2.4) * math.sin(ang), zc + 2.0),
                1.1, 0.5, segments=5, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False,
            )
    acc.add_cylinder(MAT_GOLD, (cx, cy, 249.5), (cx, cy, 258.5), 1.0, 0.5, segments=6, uv_scale=16.0, ao=1.0, cap_top=True, smooth=False)
    acc.add_box(MAT_GOLD, cx - 3.6, cy - 0.8, 253.8, cx + 3.6, cy + 0.8, 255.4, uv_scale=16.0, ao=1.0)

    # Invisible player-clip around lower pulpit pedestal & chalice so players don't clip inside
    m.add_box(-742.0, 934.0, 64.0, -700.0, 978.0, 154.0, mat_all="clip_player", render=False, detail=True)


# =============================================================================
# 8. SUBSYSTEM 5: ROYAL GOTHIC SARCOPHAGUS OF KING BÉLA III & QUEEN ANNE
# =============================================================================

def _build_royal_sarcophagus(m: CoD2MapBuilder, acc: _CathedralMeshAccumulator) -> dict[str, int]:
    """
    Constructs the ornate Neo-Gothic royal chest tomb of King Béla III & Queen Anne of Antioch
    in the West Aisle side chapel (X=-946..-884, Y=772..866, Z=64..112), strictly clear of
    West windows (Y=668..740 & 892..964), stairs (Y<=668), and all spawns:
      - +32u jumpable chest tomb (Z=64..96) with blind pointed Gothic arcading, colonnettes &
        gilded heraldic shields on all 4 sides
      - 2 SDF-sculpted recumbent royal limestone effigies (Z=96..111)
    """
    x0, x1 = -946.0, -884.0
    y0, y1 = 772.0, 866.0

    # Stepped limestone base plinth [Z=64..70] + rich burgundy marble tomb chest [Z=70..92]
    acc.add_box(MAT_STONE,  x0 - 2.0, y0 - 2.0, 64.0, x1 + 2.0, y1 + 2.0, 70.0, faces=("nx", "px", "ny", "py", "pz"), uv_scale=44.0, ao=0.88)
    acc.add_box(MAT_MARBLE, x0 + 2.0, y0 + 2.0, 70.0, x1 - 2.0, y1 - 2.0, 92.0, faces=("nx", "px", "ny", "py"), uv_scale=44.0, ao=0.84)
    # Moulded overhanging limestone ledger slab [Z=92..96]
    acc.add_box(MAT_TRIM,   x0, y0, 92.0, x1, y1, 96.0, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=44.0, ao=0.94)

    # Blind pointed Gothic arcading & colonnettes along East (-886) & West (-944) long faces (5 bays)
    prof_arc = [(-0.85, 0.7), (0.0, -0.9), (0.85, 0.7)]
    ys_b = np.linspace(y0 + 5.0, y1 - 5.0, 6)
    for fx, out_s in ((x1 - 1.2, 1.0), (x0 + 1.2, -1.0)):
        for by in ys_b:
            acc.add_cylinder(MAT_TRIM, (fx, float(by), 70.0), (fx, float(by), 92.0), 1.3, 1.25, segments=6, uv_scale=24.0, ao=0.92, smooth=False)
        for bi in range(5):
            ya, yb = float(ys_b[bi]), float(ys_b[bi + 1])
            ym = 0.5 * (ya + yb)
            acc.add_pointed_arch_rib(MAT_TRIM, fx, ya + 0.7, fx, yb - 0.7, 84.0, 91.0, prof_arc, half_segs=3, ao=0.92)
            sx0 = fx - 0.4 if out_s > 0 else fx - 1.2
            sx1 = fx + 1.2 if out_s > 0 else fx + 0.4
            acc.add_box(MAT_GOLD, sx0, ym - 3.6, 75.0, sx1, ym + 3.6, 84.5, uv_scale=18.0, ao=0.96)

    # Blind pointed Gothic arcading along South (774) & North (864) short ends (3 bays)
    xs_b = np.linspace(x0 + 5.0, x1 - 5.0, 4)
    for fy, out_s in ((y0 + 1.2, -1.0), (y1 - 1.2, 1.0)):
        for bx in xs_b:
            acc.add_cylinder(MAT_TRIM, (float(bx), fy, 70.0), (float(bx), fy, 92.0), 1.3, 1.25, segments=6, uv_scale=24.0, ao=0.92, smooth=False)
        for bi in range(3):
            xa, xb = float(xs_b[bi]), float(xs_b[bi + 1])
            xm = 0.5 * (xa + xb)
            acc.add_pointed_arch_rib(MAT_TRIM, xa + 0.7, fy, xb - 0.7, fy, 84.0, 91.0, prof_arc, half_segs=3, ao=0.92)
            sy0 = fy - 1.2 if out_s < 0 else fy - 0.4
            sy1 = fy + 0.4 if out_s < 0 else fy + 1.2
            acc.add_box(MAT_GOLD, xm - 3.6, sy0, 75.0, xm + 3.6, sy1, 84.5, uv_scale=18.0, ao=0.96)

    for cx_k in (x0 + 2.5, x1 - 2.5):
        for cy_k in (y0 + 2.5, y1 - 2.5):
            acc.add_cylinder(MAT_GOLD, (cx_k, cy_k, 96.0), (cx_k, cy_k, 102.0), 1.6, 0.5, segments=5, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False)

    # Invisible +32u jumpable player-clip for the sarcophagus chest [Z=64..96]
    m.add_box(x0, y0, 64.0, x1, y1, 96.0, mat_all="clip_player", render=False, detail=True)

    # 2 SDF-Sculpted Recumbent Royal Effigies (combined into 1 clean 6-cluster limestone batch!)
    V_b, N_b, T_b, AO_b = _build_sdf_cached("bela_iii_effigy", _sdf_bela_iii_effigy, (-11.0, -38.0, -1.0), (11.0, 38.0, 15.0), 1.95)
    V_a, N_a, T_a, AO_a = _build_sdf_cached("queen_anne_effigy", _sdf_queen_anne_effigy, (-10.0, -36.0, -1.0), (10.0, 36.0, 14.0), 1.95)
    effigies = [
        _transform_sdf_instance(V_b, N_b, T_b, AO_b, (-901.5, 819.0, 96.0), 0.0),
        _transform_sdf_instance(V_a, N_a, T_a, AO_a, (-928.5, 819.0, 96.0), 0.0),
    ]
    return _emit_sdf_batch(m, effigies, MAT_TRIM, tex_scale=32.0, sector_id=m.current_sector)


# =============================================================================
# 9. SUBSYSTEM 6: MONUMENTAL NEO-GOTHIC PIPE ORGAN (SOUTH ORATORY WALL)
# =============================================================================

def _build_pipe_organ(m: CoD2MapBuilder, acc: _CathedralMeshAccumulator) -> None:
    """
    Constructs the monumental Neo-Gothic Pipe Organ (Orgonakarzat) flush against the South
    Royal Oratory wall (X=-718..-554, Y=600.5..614.0, Z=176..278), leaving a full 58u-wide
    walkable gallery aisle (Y=614..672) and full clearance for the Oratory stairs at X=-742..-716!
    Features carved oak Gothic casework, organist console, 5 pipe-towers/flats with pointed
    gables & pinnacles, and 35 gleaming cylindrical gilded organ pipes of graduated heights.
    """
    # --- 6A. Lower Carved Oak Pedestal Base & Organist Console [Z=176..212] ---
    acc.add_box(MAT_OAK, -718.0, 600.5, 176.2, -554.0, 611.5, 210.0, faces=("nx", "px", "py", "pz"), uv_scale=48.0, ao=0.84)
    # Moulded projecting oak & gold pipe-chest cornice [Z=207..212]
    acc.add_box(MAT_OAK,  -719.5, 600.5, 207.0, -552.5, 613.5, 211.0, faces=("nx", "px", "py", "nz", "pz"), uv_scale=36.0, ao=0.90)
    acc.add_box(MAT_GOLD, -720.0, 612.8, 208.5, -552.0, 613.9, 210.2, faces=("nx", "px", "py", "nz", "pz"), uv_scale=24.0, ao=0.98)
    # Central Organist Console alcove with 3 tiered keyboard manuals [X=-656..-616, Y=611.5..613.9, Z=190..205]
    acc.add_box(MAT_OAK,  -656.0, 611.5, 176.2, -616.0, 613.9, 194.0, faces=("nx", "px", "py", "pz"), uv_scale=32.0, ao=0.88)
    for ki in range(3):
        kz = 194.0 + ki * 2.4
        acc.add_box(MAT_TRIM, -650.0, 611.5, kz, -622.0, 613.6 - ki * 0.45, kz + 1.5, faces=("nx", "px", "py", "pz"), uv_scale=16.0, ao=0.96)

    # --- 6B. 5 Gothic Pipe-Towers & Flats + 35 Cylindrical Gilded Organ Pipes [Z=211..278] ---
    # 5 compartments symmetrically centered around X_NAVE=-636.0:
    # (x0, x1, z_cornice, z_gable_peak, n_pipes, r_pipe, shape)
    compartments = [
        (-718.0, -686.0, 256.0, 272.0, 7, 1.85, "tower"),  # Outer West Tower
        (-686.0, -656.0, 244.0, 252.0, 7, 1.50, "flat"),   # Inner West Flat
        (-656.0, -616.0, 262.0, 278.0, 7, 2.05, "tower"),  # Grand Central Tower
        (-616.0, -586.0, 244.0, 252.0, 7, 1.50, "flat"),   # Inner East Flat
        (-586.0, -554.0, 256.0, 272.0, 7, 1.85, "tower"),  # Outer East Tower
    ]
    # Dark recessed oak soundboard backing behind all pipes [Y=600.5..607.5]
    for x0, x1, zc, zp, n_p, rp, ctype in compartments:
        acc.add_box(MAT_DARKOAK, x0, 600.5, 211.0, x1, 607.5, zc, faces=("nx", "px", "py", "pz"), uv_scale=48.0, ao=0.62)
        # Carved oak framing pilaster posts on left & right of each compartment
        for px in (x0, x1):
            acc.add_box(MAT_OAK, px - 2.0, 607.5, 211.0, px + 2.0, 613.5, zc + 3.0, faces=("nx", "px", "py", "pz"), uv_scale=32.0, ao=0.88)
        # Pointed Gothic cornice gable & carved oak pipe-shade tracery
        xm = 0.5 * (x0 + x1)
        prof_og = [(-1.5, 0.9), (-1.5, -1.2), (1.5, -1.2), (1.5, 0.9)]
        acc.add_swept_profile(MAT_OAK, [(x0 - 1.2, 612.2, zc), (xm, 612.2, zp)], prof_og, uv_scale=28.0, ao=0.92, cap_start=True, cap_end=True)
        acc.add_swept_profile(MAT_OAK, [(x1 + 1.2, 612.2, zc), (xm, 612.2, zp)], prof_og, uv_scale=28.0, ao=0.92, cap_start=True, cap_end=True)
        # Gilded finial spirelet atop each compartment gable
        acc.add_cylinder(MAT_GOLD, (xm, 612.2, zp - 1.0), (xm, 612.2, zp + 7.5), 1.3, 0.35, segments=6, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False)
        # Pointed Gothic gilded pipe-shade arch directly below cornice
        acc.add_pointed_arch_rib(MAT_GOLD, x0 + 2.0, 612.0, x1 - 2.0, 612.0, zc - 10.0, zc - 1.0, [(-0.9, 0.8), (-0.9, -0.9), (0.9, -0.9), (0.9, 0.8)], half_segs=4, ao=0.96)

        # Graduated Cylindrical Gilded Organ Pipes (7 per bay = 35 pipes total!)
        pxs = np.linspace(x0 + 4.4, x1 - 4.4, n_p)
        for pi, px_p in enumerate(pxs):
            t_sym = abs((pi - 0.5 * (n_p - 1)) / max(1.0, 0.5 * (n_p - 1)))  # 0 at center, 1 at edges
            if ctype == "tower":
                # Tallest pipe at center of tower (authentic V-crown!)
                pipe_top = zc - 3.5 - t_sym * 10.5
                y_pipe = 611.2 - t_sym * 1.4
            else:
                # Shortest pipe at center of flat (authentic inverted-V Gothic flat!)
                pipe_top = zc - 12.0 + t_sym * 9.0
                y_pipe = 609.8
            r_cur = rp * (1.0 - 0.14 * t_sym)
            # Conical foot mouth [Z=211..218] + gleaming cylindrical resonator tube [Z=218..pipe_top]
            acc.add_cylinder(MAT_GOLD, (float(px_p), y_pipe, 211.0), (float(px_p), y_pipe, 218.0), r_cur * 0.45, r_cur, segments=8, uv_scale=24.0, ao=0.90, smooth=True)
            acc.add_cylinder(MAT_GOLD, (float(px_p), y_pipe, 218.0), (float(px_p), y_pipe, pipe_top), r_cur, r_cur, segments=8, uv_scale=36.0, ao=0.97, cap_top=True, smooth=True)

    # 6 Tall Crocketed Oak & Gold Organ Case Pinnacles dividing the 5 compartments
    for px_pin, z_pin in ((-718.0, 260.0), (-686.0, 260.0), (-656.0, 266.0), (-616.0, 266.0), (-586.0, 260.0), (-554.0, 260.0)):
        acc.add_cylinder(MAT_GOLD, (px_pin, 612.2, z_pin), (px_pin, 612.2, z_pin + 14.0), 1.6, 0.4, segments=6, uv_scale=20.0, ao=0.98, cap_top=True, smooth=False)

    # Invisible player-clip strictly around organ depth Y[600..614] -> leaves 58u walkway Y[614..672]!
    m.add_box(-718.0, 600.0, 176.0, -554.0, 614.0, 278.0, mat_all="clip_player", render=False, detail=True)


# =============================================================================
# 10. SUBSYSTEM 7: 3 MONUMENTAL WROUGHT-IRON & GILDED WHEEL CHANDELIERS
# =============================================================================

def _build_wheel_chandeliers(acc: _CathedralMeshAccumulator) -> None:
    """
    Constructs 3 monumental Neo-Gothic wheel chandeliers along the Nave axis at
    (-636, 748), (-636, 932), (-636, 1110), hanging from Z=286 down to Z=202 (138u clear
    above Z=64 floor, completely clear of all pews & spawns!):
      - Forged wrought-iron suspension rod + decorative bosses + 6 radial tension rods
      - 16-sided pierced gilded crown hoop (R=32u) with battlemented filigree posts
      - 12 miniature Gothic turret candle-cups with cream wax candles & warm unlit flames!
    """
    for cy_ch in (748.0, 932.0, 1110.0):
        cx_ch = X_NAVE
        z_hoop = 208.0
        r_hoop = 32.0

        # Ceiling rosette escutcheon + wrought-iron suspension stem [Z=202..286]
        acc.add_revolved(MAT_GOLD, cx_ch, cy_ch, [(0.0, 281.0), (5.5, 283.0), (7.5, 286.0)], segments=8, uv_scale=20.0, ao=0.96, smooth=False)
        acc.add_cylinder(MAT_IRON, (cx_ch, cy_ch, 206.0), (cx_ch, cy_ch, 283.0), 1.45, 1.45, segments=6, uv_scale=24.0, ao=0.82, smooth=False)
        acc.add_revolved(MAT_GOLD, cx_ch, cy_ch, [(0.0, 199.0), (4.2, 205.5), (2.2, 209.5)], segments=8, uv_scale=18.0, ao=0.98, smooth=False)
        acc.add_revolved(MAT_GOLD, cx_ch, cy_ch, [(1.6, 245.5), (4.2, 249.5), (1.6, 253.5)], segments=8, uv_scale=18.0, ao=0.96, smooth=False)

        # 6 Forged wrought-iron radial tension rods + horizontal inner spokes
        for k in range(6):
            ang = math.radians(k * 60.0)
            px = cx_ch + (r_hoop - 1.2) * math.cos(ang)
            py = cy_ch + (r_hoop - 1.2) * math.sin(ang)
            acc.add_cylinder(MAT_IRON, (cx_ch, cy_ch, 249.5), (px, py, z_hoop + 4.0), 0.95, 0.95, segments=4, uv_scale=20.0, ao=0.84, smooth=False)
            acc.add_cylinder(MAT_IRON, (cx_ch, cy_ch, z_hoop), (px, py, z_hoop), 0.90, 0.90, segments=4, uv_scale=20.0, ao=0.84, smooth=False)

        # 16-sided Gilded Pierced Crown Hoop (upper & lower torus rings + 12 gothic filigree posts)
        acc.add_torus_ring(MAT_GOLD, (cx_ch, cy_ch, z_hoop - 2.6), (1, 0, 0), (0, 1, 0), r_hoop, 1.35, seg_maj=16, seg_min=3, ao=0.96)
        acc.add_torus_ring(MAT_GOLD, (cx_ch, cy_ch, z_hoop + 3.4), (1, 0, 0), (0, 1, 0), r_hoop, 1.25, seg_maj=16, seg_min=3, ao=0.98)
        for k in range(12):
            ang = 2.0 * math.pi * k / 12.0
            px = cx_ch + r_hoop * math.cos(ang)
            py = cy_ch + r_hoop * math.sin(ang)
            acc.add_cylinder(MAT_GOLD, (px, py, z_hoop - 3.5), (px, py, z_hoop + 5.2), 1.05, 0.85, segments=3, uv_scale=16.0, ao=0.96, cap_top=True, smooth=False)

        # 12 Miniature Gothic Turret Candle-Cups + Cream Wax Candles + Glowing Unlit Flames
        for k in range(12):
            ang = 2.0 * math.pi * k / 12.0 + math.pi / 12.0
            px = cx_ch + (r_hoop + 1.8) * math.cos(ang)
            py = cy_ch + (r_hoop + 1.8) * math.sin(ang)
            acc.add_revolved(MAT_GOLD, px, py, [(1.1, z_hoop + 2.0), (2.9, z_hoop + 5.5)], segments=5, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False)
            acc.add_cylinder(MAT_TRIM, (px, py, z_hoop + 5.5), (px, py, z_hoop + 12.8), 1.05, 0.95, segments=5, uv_scale=16.0, ao=0.96, cap_top=True, smooth=False)
            acc.add_revolved(MAT_GOLD, px, py, [(0.0, z_hoop + 12.8), (0.95, z_hoop + 14.5), (0.0, z_hoop + 17.2)], segments=5, uv_scale=12.0, ao=1.0, smooth=False, unlit=True)


# =============================================================================
# 11. SUBSYSTEM 8: 3D WINDOW TRACERY & ROSE MEDALLIONS + PEW ENDS + CHOIR STALLS + CARPET
# =============================================================================

def _build_window_tracery_pews_and_carpet(acc: _CathedralMeshAccumulator) -> None:
    """
    Constructs:
      8A. 3D Curved Gothic Window Tracery, Pointed Lancet Sub-Arches & Pierced Rose Medallions
          inside all 3 West stained-glass windows and the monumental North Apse window
          (strictly offset from existing glass & mullions -> 0 Z-fights!).
      8B. Ornate Carved Oak Neo-Gothic Poppyhead Pew Ends wrapping the 3 Nave pews (non-colliding,
          preserving exact +36u jumpability & clear of all spawns!) + 2 Sanctuary Choir Stall banks.
      8C. Royal Crimson Carpet Nave Runner with gilded border leading up to the High Altar.
    """
    # --- 8A. 3D Curved Gothic Tracery inside the 3 West Windows [X=-952, Z=116..260] ---
    prof_win = [(-1.3, 1.0), (0.0, -1.4), (1.3, 1.0)]
    prof_sub = [(-1.0, 0.8), (0.0, -1.1), (1.0, 0.8)]

    for wy0, wy1 in ((668.0, 740.0), (892.0, 964.0), (1116.0, 1188.0)):
        ym = 0.5 * (wy0 + wy1)
        span = wy1 - wy0
        m1 = wy0 + span / 3.0
        m2 = wy0 + 2.0 * span / 3.0

        for jy in (wy0 + 1.2, wy1 - 1.2):
            acc.add_cylinder(MAT_TRIM, (-951.2, jy, 119.0), (-951.2, jy, 246.0), 1.9, 1.8, segments=5, uv_scale=28.0, ao=0.90, smooth=False)
        acc.add_pointed_arch_rib(MAT_TRIM, -951.4, wy0 + 1.0, -951.4, wy1 - 1.0, 232.0, 265.0, prof_win, half_segs=4, ao=0.92, gold_fillet=True)

        for by0, by1 in ((wy0 + 2.0, m1 - 3.0), (m1 + 3.0, m2 - 3.0), (m2 + 3.0, wy1 - 2.0)):
            acc.add_pointed_arch_rib(MAT_TRIM, -962.5, by0, -962.5, by1, 206.0, 224.0, prof_sub, half_segs=3, ao=0.88)
            acc.add_pointed_arch_rib(MAT_TRIM, -962.5, by0, -962.5, by1, 174.0, 187.5, prof_sub, half_segs=3, ao=0.86)

        acc.add_torus_ring(MAT_TRIM, (-954.8, ym, 232.0), (0, 1, 0), (0, 0, 1), 11.5, 1.15, seg_maj=12, seg_min=3, ao=0.92)
        acc.add_torus_ring(MAT_GOLD, (-954.8, ym, 232.0), (0, 1, 0), (0, 0, 1), 4.2,  0.85, seg_maj=8,  seg_min=3, ao=0.98)
        for k in range(8):
            ang = k * (math.pi / 4.0)
            p_in  = (-954.8, ym + 4.2 * math.cos(ang), 232.0 + 4.2 * math.sin(ang))
            p_out = (-954.8, ym + 11.2 * math.cos(ang), 232.0 + 11.2 * math.sin(ang))
            acc.add_cylinder(MAT_TRIM, p_in, p_out, 0.75, 0.75, segments=3, uv_scale=16.0, ao=0.90, smooth=False)

    # --- 8B. Monumental North Apse Window Tracery & Grand 12-Spoke Rose Window [Y=1272, X=-720..-552, Z=120..268] ---
    ax0, ax1 = -720.0, -552.0
    axm = 0.5 * (ax0 + ax1)
    aspan = ax1 - ax0
    amxs = [ax0 + aspan * 0.25, ax0 + aspan * 0.50, ax0 + aspan * 0.75]

    for jx in (ax0 + 1.5, ax1 - 1.5):
        acc.add_cylinder(MAT_TRIM, (jx, 1271.2, 123.0), (jx, 1271.2, 252.0), 2.4, 2.3, segments=5, uv_scale=32.0, ao=0.90, smooth=False)
    acc.add_pointed_arch_rib(MAT_TRIM, ax0 + 1.2, 1271.2, ax1 - 1.2, 1271.2, 230.0, 274.5, prof_win, half_segs=5, ao=0.92, gold_fillet=True)

    ap_bays = [(ax0 + 2.5, amxs[0] - 3.0), (amxs[0] + 3.0, amxs[1] - 3.0), (amxs[1] + 3.0, amxs[2] - 3.0), (amxs[2] + 3.0, ax1 - 2.5)]
    for bx0, bx1 in ap_bays:
        acc.add_pointed_arch_rib(MAT_TRIM, bx0, 1281.5, bx1, 1281.5, 192.0, 218.0, prof_sub, half_segs=3, ao=0.88)

    # Grand Pierced 12-Spoke Circular Gothic Rose Window Medallion [Y=1274.2, X=-636, Z=226, R=24u]
    acc.add_torus_ring(MAT_TRIM, (axm, 1274.2, 226.0), (1, 0, 0), (0, 0, 1), 24.0, 1.55, seg_maj=16, seg_min=3, ao=0.92)
    acc.add_torus_ring(MAT_GOLD, (axm, 1274.2, 226.0), (1, 0, 0), (0, 0, 1), 11.0, 1.15, seg_maj=12, seg_min=3, ao=0.98)
    acc.add_torus_ring(MAT_GOLD, (axm, 1274.2, 226.0), (1, 0, 0), (0, 0, 1), 3.6,  0.90, seg_maj=8,  seg_min=3, ao=1.0)
    for k in range(12):
        ang = k * (math.pi / 6.0)
        p_in  = (axm + 3.6 * math.cos(ang), 1274.2, 226.0 + 3.6 * math.sin(ang))
        p_out = (axm + 23.6 * math.cos(ang), 1274.2, 226.0 + 23.6 * math.sin(ang))
        acc.add_cylinder(MAT_TRIM, p_in, p_out, 0.85, 0.85, segments=3, uv_scale=20.0, ao=0.90, smooth=False)

    # --- 8C. Ornate Carved Oak Neo-Gothic Poppyhead Pew Ends (wrapping the 3 Nave Pews) ---
    # Existing pews: cx=-636, cy in (696, 816, 1020), end boards X[-692..-687] & [-585..-580], Y[cy-14..cy+14], Z[64..100]
    # Purely decorative SmoothMesh wrap 0.3u proud outside ends -> 0 Z-fight, preserves exact +36u jumpability!
    for pew_y in (696.0, 816.0, 1020.0):
        for ex0, ex1, side_f in ((-695.2, -692.3, "nx"), (-579.7, -576.8, "px")):
            ec_x = 0.5 * (ex0 + ex1)
            # Carved linenfold oak bench-end standard [Z=64..100]
            acc.add_box(MAT_OAK, ex0, pew_y - 14.2, 64.0, ex1, pew_y + 14.2, 100.0, faces=("nx", "px", "ny", "py", "pz"), uv_scale=32.0, ao=0.88)
            # Gilded blind Gothic pointed panel relief on outer face
            out_x = ex0 - 0.3 if side_f == "nx" else ex1 + 0.3
            acc.add_pointed_arch_rib(MAT_GOLD, out_x, pew_y - 10.5, out_x, pew_y + 10.5, 84.0, 96.5, [(-0.6, 0.6), (-0.6, -0.6), (0.6, -0.6), (0.6, 0.6)], half_segs=4, ao=0.95)
            # Sculpted Gothic Poppyhead / Fleur-de-lis Finial crowning the rear backrest end [Z=100..109]
            acc.add_revolved(
                MAT_OAK, ec_x, pew_y + 10.5,
                [(2.2, 100.0), (1.3, 102.5), (2.7, 105.5), (1.9, 107.8), (0.0, 110.2)],
                segments=8, uv_scale=16.0, ao=0.92, smooth=True,
            )

    # --- 8D. Carved Neo-Gothic Sanctuary Choir Stalls on NW & NE Side Walls ---
    # NW Bank: X[-951..-922], Y[1196..1260] (strictly North of West window 3 Y=1188 & far from spawns!)
    # NE Bank: X[-390..-361], Y[1156..1252] (strictly North of East Oratory Y=1136 & far from spawns!)
    def add_choir_stall_bank(x_wall: float, inward_dir: float, y0: float, y1: float, n_stalls: int):
        d_seat = 22.0
        xa = min(x_wall + inward_dir * 1.0, x_wall + inward_dir * d_seat)
        xb = max(x_wall + inward_dir * 1.0, x_wall + inward_dir * d_seat)
        x_back0 = min(x_wall + inward_dir * 0.6, x_wall + inward_dir * 5.0)
        x_back1 = max(x_wall + inward_dir * 0.6, x_wall + inward_dir * 5.0)
        # Stepped oak floor platform + high carved linenfold dorsal paneling [Z=64..148]
        acc.add_box(MAT_OAK, xa, y0, 64.0, xb, y1, 68.5, faces=("nx", "px", "ny", "py", "pz"), uv_scale=44.0, ao=0.86)
        acc.add_box(MAT_OAK, x_back0, y0, 68.5, x_back1, y1, 148.0, faces=("nx", "px", "ny", "py", "pz"), uv_scale=44.0, ao=0.82)
        # Overhanging Gothic canopy cornice [Z=148..156]
        acc.add_box(MAT_OAK, xa, y0 - 1.5, 148.0, xb, y1 + 1.5, 155.0, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=36.0, ao=0.90)
        acc.add_box(MAT_GOLD, x_wall + inward_dir * (d_seat - 0.5) - 1.0, y0 - 1.5, 151.0,
                    x_wall + inward_dir * (d_seat - 0.5) + 1.0, y1 + 1.5, 153.5, uv_scale=20.0, ao=0.98)
        # Individual carved stall seats, armrests & gilded canopy pinnacles
        ys_s = np.linspace(y0, y1, n_stalls + 1)
        x_front = x_wall + inward_dir * (d_seat - 2.0)
        acc.add_box(MAT_OAK, min(x_wall + inward_dir * 5.0, x_front), y0 + 1.5, 82.0,
                    max(x_wall + inward_dir * 5.0, x_front), y1 - 1.5, 85.0, faces=("nx", "px", "nz", "pz"), uv_scale=36.0, ao=0.88)
        for ys_div in ys_s:
            acc.add_box(MAT_OAK, xa, float(ys_div) - 1.5, 68.5, xb, float(ys_div) + 1.5, 98.0, uv_scale=28.0, ao=0.88)
            acc.add_cylinder(MAT_GOLD, (x_front, float(ys_div), 155.0), (x_front, float(ys_div), 165.0), 1.3, 0.35, segments=6, uv_scale=16.0, ao=0.98, cap_top=True, smooth=False)

    add_choir_stall_bank(X_WEST,  1.0, 1196.0, 1260.0, 3)
    add_choir_stall_bank(X_EAST, -1.0, 1156.0, 1252.0, 4)

    # --- 8E. Royal Crimson Carpet Nave Runner with Gilded Fringed Border ---
    # Passes cleanly beneath open pew seats (Z=64.5 vs pew bottom Z=79.0) -> 0 Z-fights!
    # Main Nave runner [X=-664..-608, Y=640..1158, Z=64.45..64.95]
    acc.add_box(MAT_CARPET, -660.0, 640.0, 64.45, -612.0, 1158.0, 64.95, faces=("ny", "py", "pz"), uv_scale=64.0, ao=0.94)
    acc.add_box(MAT_GOLD,   -664.0, 640.0, 64.45, -660.0, 1158.0, 64.95, faces=("nx", "ny", "py", "pz"), uv_scale=32.0, ao=0.98)
    acc.add_box(MAT_GOLD,   -612.0, 640.0, 64.45, -608.0, 1158.0, 64.95, faces=("px", "ny", "py", "pz"), uv_scale=32.0, ao=0.98)
    # Sanctuary Step 1 [Z=72.45..72.95] & Step 2 [Z=80.45..80.95] altar carpet leading right to High Altar
    acc.add_box(MAT_CARPET, -664.0, 1160.2, 72.45, -608.0, 1175.8, 72.95, faces=("nx", "px", "ny", "pz"), uv_scale=64.0, ao=0.95)
    acc.add_box(MAT_CARPET, -672.0, 1176.2, 80.45, -600.0, 1205.5, 80.95, faces=("nx", "px", "ny", "pz"), uv_scale=64.0, ao=0.96)
    acc.add_box(MAT_GOLD,   -675.0, 1176.2, 80.45, -672.0, 1205.5, 80.95, faces=("nx", "ny", "pz"), uv_scale=32.0, ao=0.98)
    acc.add_box(MAT_GOLD,   -600.0, 1176.2, 80.45, -597.0, 1205.5, 80.95, faces=("px", "ny", "pz"), uv_scale=32.0, ao=0.98)


# =============================================================================
# 12. PUBLIC ENTRY POINT
# =============================================================================

def build_matyas_church_interior_sculpted(m: CoD2MapBuilder) -> None:
    """
    Populates Sector 3 (Mátyás-templom) with museum-grade Neo-Gothic vaulted ceilings,
    compound pier dressings, sculpted High Altar Reredos + 5 SDF sacred statues, Schulek
    Pulpit, Royal Sarcophagus of King Béla III & Queen Anne (2 SDF effigies), South Oratory
    Pipe Organ, 3 Monumental Wheel Chandeliers, 3D Window Tracery & Rose Medallions,
    Poppyhead Pew Ends, Sanctuary Choir Stalls & Royal Carpet Runner.
    """
    prev_sector = m.current_sector
    m.set_sector(3)

    acc = _CathedralMeshAccumulator(sector_id=3)

    _build_ribbed_star_vault(acc)
    _build_compound_piers_and_responds(acc)
    _build_high_altar_reredos_and_statues(m, acc)
    _build_schulek_pulpit(m, acc)
    _build_royal_sarcophagus(m, acc)
    _build_pipe_organ(m, acc)
    _build_wheel_chandeliers(acc)
    _build_window_tracery_pews_and_carpet(acc)

    acc.emit_to(m)

    # Rich warm cathedral interior candlelight pools (High Altar Madonna, Royal Sarcophagus, South Organ)
    m.add_point_light((-636.0, 1236.0, 178.0), (1.0, 0.86, 0.56), 300.0)
    m.add_point_light((-900.0,  820.0, 162.0), (1.0, 0.84, 0.60), 260.0)
    m.add_point_light((-636.0,  652.0, 236.0), (1.0, 0.85, 0.62), 280.0)

    m.set_sector(prev_sector)


# =============================================================================
# 13. STANDALONE VERIFICATION SUITE (Geometry, Windings, Clearances, Spawns)
# =============================================================================

if __name__ == "__main__":
    import time

    t0 = time.perf_counter()
    builder = CoD2MapBuilder("mp_budavar_test_church")
    build_matyas_church_interior_sculpted(builder)
    elapsed = time.perf_counter() - t0

    n_meshes = len(builder.smooth_meshes)
    n_faces  = len(builder.faces)
    n_brushes = len(builder.world_brushes)
    tot_v = 0
    tot_t = 0
    bad_nan = 0
    bad_degen = 0
    bad_fold = 0
    bad_lm = 0
    bad_chunk = 0
    oratory_rib_violations = 0

    for idx, sm in enumerate(builder.smooth_meshes):
        P = sm.positions.astype(np.float64)
        N = sm.normals.astype(np.float64)
        UV = sm.uvs
        LM = sm.lm_uvs_norm
        T = sm.tris
        nv, nt = P.shape[0], T.shape[0]
        tot_v += nv
        tot_t += nt
        if nv > 9000 or nt > 8500:
            bad_chunk += 1
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(N)) and np.all(np.isfinite(UV)) and np.all(np.isfinite(LM))):
            bad_nan += 1
        if float(LM.min()) < 0.02 or float(LM.max()) > 0.98:
            bad_lm += 1

        cr = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        csq = np.sum(cr * cr, axis=1)
        bad_degen += int(np.sum(csq < 4.0e-3))
        for k in range(3):
            bad_fold += int(np.sum(np.sum(cr * N[T[:, k]], axis=1) <= 0.0))

        # Check Royal Oratory walking headroom (Z=176..249):
        # East gallery X[-472..-362], Y[688..1130] & South gallery X[-742..-362], Y[626..670]
        in_east_walk = (P[:, 0] > -472.0) & (P[:, 0] < -364.0) & (P[:, 1] > 688.0) & (P[:, 1] < 1130.0) & (P[:, 2] > 176.5) & (P[:, 2] < 249.5)
        in_south_walk = (P[:, 0] > -742.0) & (P[:, 0] < -364.0) & (P[:, 1] > 626.0) & (P[:, 1] < 670.0) & (P[:, 2] > 176.5) & (P[:, 2] < 249.5)
        oratory_rib_violations += int(np.sum(in_east_walk) + np.sum(in_south_walk))

    # Check ALL mandatory playable clearance volumes (doorways, stairs, Oratory, sniper windows, altar front, spawns!)
    clear_boxes = [
        ("Maria-kapu Doorway",      (-360.0, 784.0,  64.0), (-320.0, 912.0, 168.0)),
        ("South Vestry Doorway",    (-492.0, 560.0,  64.0), (-388.0, 600.0, 164.0)),
        ("Oratory Staircase+Land",  (-950.0, 601.0,  64.5), (-745.0, 667.0, 248.0)),
        ("Oratory East Walkway",    (-472.0, 688.0, 176.5), (-364.0, 1130.0, 249.5)),
        ("Oratory South Walkway",   (-742.0, 625.0, 176.5), (-364.0,  670.0, 249.5)),
        ("Oratory Sniper Win S",    (-363.0, 624.0, 210.0), (-320.0,  712.0, 268.0)),
        ("Oratory Sniper Win N",    (-363.0, 996.0, 210.0), (-320.0, 1084.0, 268.0)),
        ("High Altar Mensa Front",  (-698.0, 1206.0, 116.5), (-574.0, 1241.0, 188.0)),
        ("Spawn (-640,1088,68)",    (-658.0, 1070.0,  66.0), (-622.0, 1106.0, 140.0)),
        ("Spawn (-432,864,68)",     (-450.0,  846.0,  66.0), (-414.0,  882.0, 140.0)),
        ("Spawn (-640,928,68)",     (-658.0,  910.0,  66.0), (-622.0,  946.0, 140.0)),
        ("Spawn (-424,864,180)",    (-442.0,  846.0, 178.0), (-406.0,  882.0, 250.0)),
    ]
    clear_hits = 0
    for label, cmin, cmax in clear_boxes:
        for wb in builder.world_brushes:
            if (wb.mins[0] < cmax[0] and wb.maxs[0] > cmin[0] and
                wb.mins[1] < cmax[1] and wb.maxs[1] > cmin[1] and
                wb.mins[2] < cmax[2] and wb.maxs[2] > cmin[2]):
                print(f"[CLEAR CLIP HIT] {label} hits clip {wb.mins}..{wb.maxs}")
                clear_hits += 1
        for sm in builder.smooth_meshes:
            P = sm.positions
            hit = ((P[:, 0] > cmin[0]) & (P[:, 0] < cmax[0]) &
                   (P[:, 1] > cmin[1]) & (P[:, 1] < cmax[1]) &
                   (P[:, 2] > cmin[2]) & (P[:, 2] < cmax[2]))
            if np.any(hit):
                print(f"[CLEAR MESH HIT] {label} hits {sm.material} ({int(np.sum(hit))} verts)")
                clear_hits += 1

    print("=" * 72)
    print(f"MATYAS CHURCH SCULPTED INTERIOR AUDIT ({elapsed:.2f}s)")
    print(f"  SmoothMeshes: {n_meshes} | Vertices: {tot_v:,} | Triangles: {tot_t:,}")
    print(f"  m.faces emitted: {n_faces} (MUST BE 0) | clip_player brushes: {n_brushes}")
    print(f"  NaN/Inf: {bad_nan} | Degenerate (<4e-3): {bad_degen} | Normal folds: {bad_fold}")
    print(f"  LM out of [0.02,0.98]: {bad_lm} | Oversized chunks: {bad_chunk}")
    print(f"  Oratory Z[176.5..249.5] walkway intrusions: {oratory_rib_violations}")
    print(f"  All 12 mandatory clearance/spawn intrusions: {clear_hits}")
    print("=" * 72)

    assert n_faces == 0
    assert bad_nan == 0 and bad_degen == 0 and bad_fold == 0
    assert bad_lm == 0 and bad_chunk == 0
    assert oratory_rib_violations == 0 and clear_hits == 0
    print("ALL STANDALONE CHECKS PASSED 100%!")
