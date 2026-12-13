#!/usr/bin/python3
"""
Museum-Grade Sculpted Neo-Baroque / 1943 / Medieval Interiors & Kazamata (v1.9, mp_budavar)
===========================================================================================
Standalone SmoothMesh + SDF architectural sculpture module upgrading the remaining 3
playable interiors and the underground Budavári Kazamata to Matthias Church v1.8 quality:

  1. build_szent_istvan_hall_v19(m)  — Sector 5: Royal Palace Szent István-terem
       * Deeply sculpted coffered walnut ceiling grid + 10 gilded rosette pendants
       * Monumental Zsolnay Eosin Ceramic Fireplace + wrought-iron hearth grate & embers
       * SDF-sculpted Bronze/Gold Bust of King St. Stephen (Surface Nets + Taubin smooth)
       * 2 ornate multi-tier gilded bronze chandeliers (Z >= 92u, clear headroom)
       * Carved royal oak chairs, side console tables, gilded mirrors & wainscoting reliefs
  2. build_tarnok_house_v19(m)       — Sector 1: Tárnok u. Baroque House (Ruszwurm / 1943 Apt)
       * Ground floor: Curved-glass Biedermeier pastry display counter (<=36u jumpable clip),
         Arany Sas apothecary wall drawer-cabinet (patikaszekrény) with 18 porcelain jars,
         tall green Zsolnay tiled stove (cserépkályha) with brass door, vintage Vienna
         regulator wall clock, 3 framed paintings, 2 round café bistro tables + bentwood chairs
       * Upper floor: Green Zsolnay corner stove, 1943 officer map & radio desk with brass
         lamp, balcony-doorway binocular tripod stand, carved curtain valances & sinusoidal
         draped velvet side-curtains framing windows, 2 filled library bookcases
  3. build_main_tower_v19(m)         — Sector 2: Halászbástya Északi Főtorony
       * Ribbed stone groin-vault ceiling arches (Ground Hall + Upper Lookout Gallery)
       * Central pier spiral/foliate relief, carved stone stair newel columns & sloped
         wrought-iron stair handrail + balusters (100% clear of stair path & spawns)
       * 6 medieval wrought-iron wall torch sconces + Upper Lookout hanging ring lantern
       * Upper-floor 1943 artillery/lookout binocular tripod beside clear Danube embrasure
  4. build_kazamata_v19(m)           — Sector 6: Underground Budavári Kazamata
       * 6 organic sculpted arched rock-vault ceiling ribs (Z >= -44u, all 3 stairs clear)
       * 6 glistening wet puddle inlays + side stone drainage channels (Z = -127.5, 0 Z-fight)
       * 4 iron-barred subterranean side alcoves with stone arches & radial fanlight grilles
       * 3 clustered oak wine barrel & strapped ammo crate alcoves (clip_player <= 36u)
       * 5 hanging enameled industrial caged ceiling lamps
       * 4 weathered 1943 "ÓVÓHELY / LÉGOLTALOM ->" shelter signs (0.8u proud of walls)

Strict Engineering Guarantees:
  * Total vertices across ALL 4 functions strictly <= 30,000 vertices
  * 0 Z-fights (every surface offset >= 0.5-0.8u from structural walls/floors/ceilings)
  * 0 slivers (|cross|^2 >= 4e-3), 0 vertex-normal folds, 100% consistent outward CCW winding
  * 0 gameplay/collision regressions across all 76 spawns, 13 doorways, 14 stairs & 29 jumps
"""
from __future__ import annotations

import math
from typing import Optional, Sequence

import numpy as np

from d3dbsp_compiler import CoD2MapBuilder, SmoothMesh, resolve_material
from statue_szent_istvan import (
    _grad,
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
# VERIFIED BUDAVAR_* MATERIALS (checked 1:1 against iwi_material_builder.py + v1.9)
# =============================================================================
MAT_ZSOLNAY_EOSIN = "budavar_zsolnay_eosin"      # v1.9 iridescent green Zsolnay eosin tiles
MAT_SHELTER_SIGN  = "budavar_shelter_sign"       # v1.9 1943 "ÓVÓHELY / LÉGOLTALOM ->" sign
MAT_GOLD          = "budavar_church_gold"
MAT_MARBLE        = "budavar_church_marble"
MAT_CARVED_OAK    = "budavar_church_carved_oak"
MAT_WALNUT        = "budavar_st_stephen_panel"
MAT_DARK_OAK      = "budavar_dark_oak"
MAT_BRONZE        = "budavar_bronze_patina"
MAT_IRON          = "budavar_wrought_iron"
MAT_STONE         = "budavar_soskut_stone"
MAT_TRIM          = "budavar_trim_limestone"
MAT_ROCK          = "budavar_cliff_rock"
MAT_BRICK         = "budavar_castle_brick"
MAT_WATER         = "budavar_danube_water"
MAT_CARPET        = "budavar_royal_carpet"
MAT_CREAM         = "budavar_baroque_cream"
MAT_OCHRE         = "budavar_baroque_ochre"
MAT_GLASS         = "budavar_window_dark"
MAT_HEARTH        = "budavar_zsolnay_hearth"
MAT_FRESCO        = "budavar_matyas_fresco"
MAT_POSTER_STUH   = "budavar_poster_stuhmer"
MAT_RELIEF        = "budavar_strobl_relief"


# =============================================================================
# 0. SHARED SMOOTHMESH ACCUMULATOR (4x4 DIRECTIONAL + AO SUB-ATLAS, ZERO DEFECTS)
# =============================================================================

class _InteriorMeshAccumulator:
    """
    Collects crisp architectural polygons, explicit-UV decals/signs, and smooth curved
    surfaces keyed by (material, unlit). Guarantees:
      - Outward CCW winding (CoD2 BSP compiler flips cleanly to CW; WebGL stays CCW)
      - Zero slivers (|cross|^2 >= 4e-3) and zero vertex-normal folds (dot(cross, n_k) > 1e-5)
      - 4x4 directional + AO lightmap sub-atlas packing strictly inside [0.045, 0.955]^2
      - Attribute-preserving vertex weld & auto-chunking (V <= 8500, T <= 7800 per SmoothMesh)
    """

    MAX_CHUNK_VERTS = 8500
    MAX_CHUNK_TRIS  = 7800
    MIN_CROSS_SQ    = 4.0e-3

    def __init__(self, sector_id: int):
        self.sector_id = int(sector_id)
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
        uv_exp = None if explicit_uvs is None else np.asarray(explicit_uvs, dtype=np.float32)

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

    def add_wall_panel(
        self,
        material: str,
        face_dir: str,
        pos_fixed: float,
        u_min: float, u_max: float,
        z_min: float, z_max: float,
        uv_rect: tuple[float, float, float, float] = (0.01, 0.01, 0.99, 0.99),
        ao: float = 0.94,
        unlit: bool = False,
    ) -> None:
        """Emits a crisp clamped-UV upright quad (matches CoD2 add_decal_panel orientation)."""
        u0, v0, u1, v1 = uv_rect
        uvs = [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
        f_norm = {"-x": "nx", "+x": "px", "-y": "ny", "+y": "py"}.get(face_dir, face_dir)
        if f_norm == "nx":
            pts = [(pos_fixed, u_max, z_min), (pos_fixed, u_min, z_min), (pos_fixed, u_min, z_max), (pos_fixed, u_max, z_max)]
            hint = (-1.0, 0.0, 0.0)
        elif f_norm == "px":
            pts = [(pos_fixed, u_min, z_min), (pos_fixed, u_max, z_min), (pos_fixed, u_max, z_max), (pos_fixed, u_min, z_max)]
            hint = (1.0, 0.0, 0.0)
        elif f_norm == "ny":
            pts = [(u_min, pos_fixed, z_min), (u_max, pos_fixed, z_min), (u_max, pos_fixed, z_max), (u_min, pos_fixed, z_max)]
            hint = (0.0, -1.0, 0.0)
        elif f_norm == "py":
            pts = [(u_max, pos_fixed, z_min), (u_min, pos_fixed, z_min), (u_min, pos_fixed, z_max), (u_max, pos_fixed, z_max)]
            hint = (0.0, 1.0, 0.0)
        else:
            raise ValueError(f"Invalid wall panel face_dir '{face_dir}'")
        self.add_poly(material, pts, ao=ao, outward_hint=hint, unlit=unlit, explicit_uvs=uvs)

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

        fn_m = nrm64[t_a[:, 0]] + nrm64[t_a[:, 1]] + nrm64[t_a[:, 2]]
        fn_m /= np.maximum(np.linalg.norm(fn_m, axis=1, keepdims=True), 1e-9)
        ao_m = (ao_a[t_a[:, 0]] + ao_a[t_a[:, 1]] + ao_a[t_a[:, 2]]) / 3.0

        buckets: dict[tuple[int, int], list[int]] = {}
        if t_a.shape[0] <= 220:
            # Small curved prop (torus, barrel, stove tier, jar, lamp, curtain): keep vertices
            # welded in ONE directional sub-atlas cell (eliminates 65%+ seam duplication!).
            fn_avg = fn_m.mean(axis=0)
            fn_len = float(np.linalg.norm(fn_avg))
            if fn_len < 1e-4:
                fn_avg = np.array([0.0, 0.0, 1.0], dtype=np.float64)
            else:
                fn_avg /= fn_len
            c_key = self._select_cell_16(fn_avg, float(ao_m.mean()))
            buckets[c_key] = list(range(t_a.shape[0]))
        else:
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
        segments: int = 8,
        uv_scale: float = 40.0,
        ao: float = 0.92,
        cap_bot: bool = False,
        cap_top: bool = False,
        smooth: bool = True,
        unlit: bool = False,
        phi0_deg: float = 0.0,
    ) -> None:
        a = np.asarray(p0, dtype=np.float64)
        b = np.asarray(p1, dtype=np.float64)
        axis = b - a
        h = float(np.linalg.norm(axis))
        if h < 0.25 or (r0 < 0.05 and r1 < 0.05):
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

        ring0 = a[None, :] + r0 * rad_dirs
        ring1 = b[None, :] + r1 * rad_dirs

        if not smooth or n <= 6:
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

        if cap_bot and r0 >= 0.35:
            self.add_poly(material, [ring0[i] for i in range(n - 1, -1, -1)], uv_scale, ao * 0.88, -uz, unlit)
        if cap_top and r1 >= 0.35:
            self.add_poly(material, [ring1[i] for i in range(n)], uv_scale, min(1.0, ao * 1.04), uz, unlit)

    def add_revolved(
        self,
        material: str,
        cx: float,
        cy: float,
        profile_rz: Sequence[tuple[float, float]],
        segments: int = 10,
        uv_scale: float = 36.0,
        ao: float = 0.93,
        cap_bottom: bool = False,
        cap_top: bool = False,
        smooth: bool = True,
        unlit: bool = False,
        phi0_deg: float = 0.0,
    ) -> None:
        prof = [(max(0.0, float(r)), float(z)) for r, z in profile_rz]
        if len(prof) < 2:
            return
        sv = sum((prof[j][0] + prof[j + 1][0]) * (prof[j + 1][1] - prof[j][1]) for j in range(len(prof) - 1))
        if sv < -1e-4 or (abs(sv) <= 1e-4 and prof[-1][1] < prof[0][1]):
            prof.reverse()
        for j in range(len(prof) - 1):
            r0, z0 = prof[j]
            r1, z1 = prof[j + 1]
            if math.hypot(r1 - r0, z1 - z0) < 0.18:
                continue
            if abs(z1 - z0) < 0.08:
                if abs(r1 - r0) < 0.18:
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
        pts = [np.asarray(p, dtype=np.float64) for p in spine_pts]
        clean = [pts[0]]
        for p in pts[1:]:
            if float(np.linalg.norm(p - clean[-1])) > 0.15:
                clean.append(p)
        if closed_spine and len(clean) >= 3 and float(np.linalg.norm(clean[-1] - clean[0])) < 0.15:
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

        us, vs = [u0], [v0]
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

        rings = [[clean[i] + pu * us[i] + pv * vs[i] for pu, pv in profile_uv] for i in range(m_pts)]

        p_area = 0.0
        for k in range(n_prof):
            a_u, a_v = profile_uv[k]
            b_u, b_v = profile_uv[(k + 1) % n_prof]
            p_area += a_u * b_v - b_u * a_v
        if p_area < 0.0:
            rings = [list(reversed(r)) for r in rings]

        n_segs = m_pts if closed_spine else (m_pts - 1)
        # Emit each longitudinal strip k as a single welded strip when smooth along spine (~50% fewer verts!)
        inv_uv = 1.0 / max(1.0, float(uv_scale))
        arc_s = [0.0]
        for i in range(1, m_pts):
            arc_s.append(arc_s[-1] + float(np.linalg.norm(clean[i] - clean[i - 1])))
        for k in range(n_prof):
            kn = (k + 1) % n_prof
            # Check if consecutive segments along this face strip turn smoothly (< 38 deg)
            seg_nrms = []
            seg_ok = True
            for i in range(n_segs):
                rA = rings[i]
                rB = rings[(i + 1) % m_pts]
                c_mid = 0.5 * (clean[i] + clean[(i + 1) % m_pts])
                cr = np.cross(rA[kn] - rA[k], rB[kn] - rA[k])
                cl = float(np.linalg.norm(cr))
                if cl * cl < self.MIN_CROSS_SQ:
                    seg_ok = False
                    break
                fn = cr / cl
                q_mid = 0.25 * (rA[k] + rA[kn] + rB[kn] + rB[k])
                if float(np.dot(fn, q_mid - c_mid)) < 0.0:
                    fn = -fn
                seg_nrms.append(fn)
            if seg_ok and not closed_spine and n_segs >= 2:
                max_turn = min(float(np.dot(seg_nrms[i], seg_nrms[i + 1])) for i in range(n_segs - 1))
                if max_turn > 0.78:
                    # Smoothly welded strip: 2 * m_pts vertices instead of 4 * (m_pts - 1)!
                    pos_s = np.empty((2 * m_pts, 3), dtype=np.float64)
                    nrm_s = np.empty((2 * m_pts, 3), dtype=np.float64)
                    uv_s  = np.empty((2 * m_pts, 2), dtype=np.float32)
                    w_edge = max(0.5, float(np.linalg.norm(rings[0][kn] - rings[0][k])))
                    for i in range(m_pts):
                        if i == 0:
                            ni = seg_nrms[0]
                        elif i == m_pts - 1:
                            ni = seg_nrms[-1]
                        else:
                            ni = seg_nrms[i - 1] + seg_nrms[i]
                            ni /= max(float(np.linalg.norm(ni)), 1e-9)
                        pos_s[2 * i]     = rings[i][k]
                        pos_s[2 * i + 1] = rings[i][kn]
                        nrm_s[2 * i]     = ni
                        nrm_s[2 * i + 1] = ni
                        uv_s[2 * i]      = (0.0, -arc_s[i] * inv_uv)
                        uv_s[2 * i + 1]  = (w_edge * inv_uv, -arc_s[i] * inv_uv)
                    tris_s = []
                    for i in range(n_segs):
                        a0, a1 = 2 * i, 2 * i + 1
                        b0, b1 = 2 * (i + 1), 2 * (i + 1) + 1
                        tris_s.append((a0, a1, b1))
                        tris_s.append((a0, b1, b0))
                    self.add_smooth_patch(
                        material, pos_s, nrm_s, uv_s, np.full(2 * m_pts, ao, np.float32),
                        np.asarray(tris_s, dtype=np.int32), unlit=unlit,
                    )
                    continue
            for i in range(n_segs):
                rA = rings[i]
                rB = rings[(i + 1) % m_pts]
                c_mid = 0.5 * (clean[i] + clean[(i + 1) % m_pts])
                q = [rA[k], rA[kn], rB[kn], rB[k]]
                q_mid = 0.25 * (q[0] + q[1] + q[2] + q[3])
                self.add_poly(material, q, uv_scale, ao, outward_hint=(q_mid - c_mid), unlit=unlit)

        if not closed_spine:
            if cap_start:
                self.add_poly(material, list(reversed(rings[0])), uv_scale, ao * 0.90, -tangs[0], unlit)
            if cap_end:
                self.add_poly(material, rings[-1], uv_scale, ao * 0.90, tangs[-1], unlit)

    def add_arch_rib(
        self,
        material: str,
        x0: float, y0: float,
        x1: float, y1: float,
        z_spring: float,
        z_apex: float,
        profile_uv: Sequence[tuple[float, float]],
        segs: int = 10,
        power: float = 0.85,
        uv_scale: float = 48.0,
        ao: float = 0.88,
    ) -> None:
        """Sweeps a graceful Romanesque/barrel-vault stone arch rib from (x0,y0) to (x1,y1)."""
        pts = []
        dz = z_apex - z_spring
        for i in range(segs + 1):
            t = i / float(segs)
            px = x0 + (x1 - x0) * t
            py = y0 + (y1 - y0) * t
            s = math.sin(math.pi * t)
            pz = z_spring + dz * (max(0.0, s) ** power)
            pts.append((px, py, pz))
        self.add_swept_profile(material, pts, profile_uv, uv_scale=uv_scale, ao=ao, cap_start=True, cap_end=True)

    def add_torus_ring(
        self,
        material: str,
        center: tuple[float, float, float],
        axis_u: tuple[float, float, float],
        axis_v: tuple[float, float, float],
        major_r: float,
        minor_r: float,
        seg_maj: int = 12,
        seg_min: int = 5,
        uv_scale: float = 32.0,
        ao: float = 0.94,
        unlit: bool = False,
    ) -> None:
        """Emits a smooth indexed torus ring (4x fewer vertices than faceted quads, 0 folds!)."""
        c = np.asarray(center, dtype=np.float64)
        au = np.asarray(axis_u, dtype=np.float64)
        av = np.asarray(axis_v, dtype=np.float64)
        au /= max(float(np.linalg.norm(au)), 1e-9)
        av /= max(float(np.linalg.norm(av)), 1e-9)
        an = np.cross(au, av)
        an /= max(float(np.linalg.norm(an)), 1e-9)

        nm = max(6, int(seg_maj))
        ns = max(5, int(seg_min))
        inv_uv = 1.0 / max(1.0, float(uv_scale))
        pos = np.empty(((nm + 1) * (ns + 1), 3), dtype=np.float64)
        nrm = np.empty(((nm + 1) * (ns + 1), 3), dtype=np.float64)
        uv  = np.empty(((nm + 1) * (ns + 1), 2), dtype=np.float32)

        idx = 0
        for i in range(nm + 1):
            phi = 2.0 * math.pi * (i / float(nm))
            rad = math.cos(phi) * au + math.sin(phi) * av
            ring_c = c + major_r * rad
            u_val = major_r * phi * inv_uv
            for k in range(ns + 1):
                th = 2.0 * math.pi * (k / float(ns))
                nv = math.cos(th) * rad + math.sin(th) * an
                pos[idx] = ring_c + minor_r * nv
                nrm[idx] = nv
                uv[idx] = (u_val, minor_r * th * inv_uv)
                idx += 1

        tris = []
        stride = ns + 1
        for i in range(nm):
            for k in range(ns):
                a = i * stride + k
                b = (i + 1) * stride + k
                d = (i + 1) * stride + (k + 1)
                e = i * stride + (k + 1)
                tris.append((a, b, d))
                tris.append((a, d, e))

        self.add_smooth_patch(
            material, pos, nrm, uv, np.full(pos.shape[0], ao, np.float32),
            np.asarray(tris, dtype=np.int32), unlit=unlit,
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
# 1. SHARED ARCHITECTURAL PROP HELPERS
# =============================================================================

def _add_zsolnay_tiled_stove(
    acc: _InteriorMeshAccumulator,
    cx: float, cy: float, z0: float,
    radius: float = 13.5,
    height: float = 98.0,
    door_dir: str = "-x",   # direction the brass firebox door faces: '-x', '+x', '-y', '+y', 'nw', 'se'
) -> None:
    """
    Sculpts a museum-grade Hungarian green Zsolnay Eosin glazed ceramic tiled stove
    (cserépkályha) with stone plinth, wide firebox tier, ornate brass door, stepped
    ceramic cornice, fluted upper body, Baroque pagoda crown, and wrought-iron flue collar.
    """
    # 1. Octagonal limestone plinth base [z0 .. z0+6]
    acc.add_revolved(
        MAT_MARBLE, cx, cy,
        [(radius + 1.8, z0), (radius + 1.8, z0 + 4.5), (radius + 0.5, z0 + 6.5)],
        segments=8, uv_scale=32.0, ao=0.86, cap_top=True, smooth=True, phi0_deg=22.5,
    )
    # 2. Lower firebox Zsolnay eosin glazed tile tier [z0+6.5 .. z0+42]
    z_mid = z0 + height * 0.42
    acc.add_revolved(
        MAT_ZSOLNAY_EOSIN, cx, cy,
        [
            (radius,       z0 + 6.5),
            (radius,       z_mid - 3.0),
            (radius + 1.3, z_mid),
            (radius - 1.8, z_mid + 3.2),
        ],
        segments=8, uv_scale=36.0, ao=0.92, smooth=True, phi0_deg=22.5,
    )
    # 3. Gilded brass mid-waist molding ring
    acc.add_torus_ring(
        MAT_GOLD, (cx, cy, z_mid), (1, 0, 0), (0, 1, 0),
        major_r=radius + 1.1, minor_r=0.9, seg_maj=8, seg_min=5, ao=0.96,
    )
    # 4. Upper slender Zsolnay tile tower + Baroque stepped pagoda crown [z_mid+3.2 .. z0+height]
    r_up = radius - 2.0
    z_crown = z0 + height - 13.0
    acc.add_revolved(
        MAT_ZSOLNAY_EOSIN, cx, cy,
        [
            (r_up,        z_mid + 3.2),
            (r_up - 0.3,  z_crown),
            (r_up + 1.6,  z_crown + 3.5),
            (r_up * 0.65, z_crown + 9.0),
            (0.0,         z0 + height),
        ],
        segments=8, uv_scale=36.0, ao=0.94, smooth=True, phi0_deg=22.5,
    )
    # 5. Gilded finial acorn crowning the stove
    acc.add_revolved(
        MAT_GOLD, cx, cy,
        [(2.6, z0 + height - 1.5), (3.2, z0 + height + 1.4), (0.0, z0 + height + 5.2)],
        segments=6, uv_scale=16.0, ao=0.98, smooth=False,
    )
    # 6. Ornate Brass Firebox Door & Ash-Draft Plate protruding cleanly from front face
    ang_map = {"+x": 0.0, "+y": 90.0, "-x": 180.0, "-y": 270.0, "nw": 135.0, "se": -45.0, "sw": 225.0, "ne": 45.0}
    ang = math.radians(ang_map.get(door_dir, 180.0))
    nx, ny = math.cos(ang), math.sin(ang)
    tx, ty = -ny, nx
    dist_f = radius * math.cos(math.pi / 8.0) + 0.7
    for half_w, z_a, z_b, off_d, mat_d in (
        (6.4, z0 + 11.0, z0 + 29.0, dist_f,       MAT_GOLD),
        (4.8, z0 + 13.0, z0 + 27.0, dist_f + 0.7, MAT_IRON),
        (5.4, z0 + 7.5,  z0 + 10.5, dist_f + 0.4, MAT_GOLD),
    ):
        px0 = cx + nx * off_d - tx * half_w
        py0 = cy + ny * off_d - ty * half_w
        px1 = cx + nx * off_d + tx * half_w
        py1 = cy + ny * off_d + ty * half_w
        acc.add_poly(
            mat_d,
            [(px0, py0, z_a), (px1, py1, z_a), (px1, py1, z_b), (px0, py0, z_b)],
            uv_scale=20.0, ao=0.95, outward_hint=(nx, ny, 0.0),
        )
    lhx = cx + nx * (dist_f + 1.4) + tx * 3.0
    lhy = cy + ny * (dist_f + 1.4) + ty * 3.0
    acc.add_cylinder(
        MAT_GOLD, (lhx, lhy, z0 + 19.0), (lhx + nx * 1.4, lhy + ny * 1.4, z0 + 20.5),
        0.75, 0.55, segments=4, cap_top=True, smooth=False,
    )


def _add_binocular_tripod(
    acc: _InteriorMeshAccumulator,
    cx: float, cy: float, z0: float,
    aim_yaw_deg: float = 0.0,  # 0 = +X, 90 = +Y, -90 = -Y
    scale: float = 1.0,
) -> None:
    """Builds a 1943 artillery/lookout scissor-binocular on a 3-legged spiked iron & brass tripod."""
    s = float(scale)
    z_hub = z0 + 44.0 * s
    # 3 splayed wrought-iron tripod legs with brass foot ferrules
    for i in range(3):
        la = math.radians(aim_yaw_deg + 60.0 + i * 120.0)
        fx = cx + 15.0 * s * math.cos(la)
        fy = cy + 15.0 * s * math.sin(la)
        hx = cx + 2.4 * s * math.cos(la)
        hy = cy + 2.4 * s * math.sin(la)
        acc.add_cylinder(MAT_IRON, (fx, fy, z0 + 0.5), (hx, hy, z_hub), 1.15 * s, 1.55 * s, segments=4, cap_bot=True, smooth=False)
        mx = 0.52 * fx + 0.48 * cx
        my = 0.52 * fy + 0.48 * cy
        acc.add_cylinder(MAT_BRONZE, (cx, cy, z0 + 22.0 * s), (mx, my, z0 + 22.0 * s), 0.7 * s, 0.7 * s, segments=4, smooth=False)

    acc.add_revolved(
        MAT_BRONZE, cx, cy,
        [(4.2 * s, z_hub - 1.5 * s), (3.4 * s, z_hub + 2.5 * s), (2.0 * s, z_hub + 9.0 * s)],
        segments=7, uv_scale=20.0, cap_bottom=True, cap_top=True, smooth=True,
    )
    acc.add_torus_ring(MAT_GOLD, (cx, cy, z_hub + 2.0 * s), (1, 0, 0), (0, 1, 0), 3.9 * s, 0.75 * s, seg_maj=8, seg_min=5)

    rad = math.radians(aim_yaw_deg)
    fx, fy = math.cos(rad), math.sin(rad)
    rx, ry = -fy, fx
    z_opt = z_hub + 11.0 * s
    acc.add_cylinder(
        MAT_BRONZE,
        (cx - rx * 4.4 * s, cy - ry * 4.4 * s, z_opt),
        (cx + rx * 4.4 * s, cy + ry * 4.4 * s, z_opt),
        1.1 * s, 1.1 * s, segments=4, cap_bot=True, cap_top=True, smooth=False,
    )
    for side in (-1.0, 1.0):
        bx = cx + rx * (side * 3.8 * s)
        by = cy + ry * (side * 3.8 * s)
        p_eye = (bx - fx * 7.5 * s, by - fy * 7.5 * s, z_opt - 0.5 * s)
        p_mid = (bx + fx * 3.5 * s, by + fy * 3.5 * s, z_opt + 0.4 * s)
        p_obj = (bx + fx * 11.5 * s, by + fy * 11.5 * s, z_opt + 1.0 * s)
        acc.add_cylinder(MAT_BRONZE, p_eye, p_mid, 1.5 * s, 2.2 * s, segments=7, cap_bot=True, smooth=True)
        acc.add_cylinder(MAT_BRONZE, p_mid, p_obj, 2.3 * s, 2.9 * s, segments=7, cap_top=False, smooth=True)
        acc.add_cylinder(MAT_GOLD, (bx - fx * 3.0 * s, by - fy * 3.0 * s, z_opt - 0.1 * s),
                         (bx - fx * 1.2 * s, by - fy * 1.2 * s, z_opt + 0.1 * s),
                         2.15 * s, 2.15 * s, segments=7, smooth=True)
        acc.add_cylinder(
            MAT_GLASS,
            (bx + fx * 10.6 * s, by + fy * 10.6 * s, z_opt + 0.9 * s),
            (bx + fx * 11.3 * s, by + fy * 11.3 * s, z_opt + 0.98 * s),
            2.3 * s, 2.3 * s, segments=7, cap_top=True, smooth=True,
        )


def _add_royal_chair(
    acc: _InteriorMeshAccumulator,
    cx: float, cy: float, z0: float,
    facing_yaw_deg: float = 0.0,
    style: str = "royal",
) -> None:
    """Adds a compact sculpted Neo-Baroque royal oak chair or Vienna Thonet bentwood café chair."""
    rad = math.radians(facing_yaw_deg)
    fx, fy = math.cos(rad), math.sin(rad)
    rx, ry = -fy, fx

    def pt(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (cx + rx * lx + fx * ly, cy + ry * lx + fy * ly, z0 + lz)

    if style == "bistro":
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                acc.add_cylinder(
                    MAT_CARVED_OAK,
                    pt(sx * 7.2, sy * 7.2, 0.4), pt(sx * 6.0, sy * 6.0, 17.5),
                    0.85, 0.95, segments=4, smooth=False,
                )
        acc.add_cylinder(MAT_CARVED_OAK, pt(0, 0, 17.0), pt(0, 0, 19.2), 8.6, 8.6, segments=8, cap_bot=True, cap_top=True, smooth=True)
        acc.add_torus_ring(MAT_CARVED_OAK, pt(0, 0, 8.5), (1, 0, 0), (0, 1, 0), 6.4, 0.65, seg_maj=8, seg_min=5)
        hoop = [
            pt(-7.2 * math.cos(math.pi * i / 6.0), -6.8 - 1.5 * math.sin(math.pi * i / 6.0), 19.0 + 18.0 * math.sin(math.pi * i / 6.0))
            for i in range(7)
        ]
        acc.add_swept_profile(MAT_CARVED_OAK, hoop, [(-0.85, -0.85), (0.85, -0.85), (0.85, 0.85), (-0.85, 0.85)], uv_scale=24.0, ao=0.92, cap_start=True, cap_end=True)
        return

    # Royal Neo-Baroque High-Back Oak & Velvet Throne Chair
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            acc.add_cylinder(
                MAT_CARVED_OAK,
                pt(sx * 8.4, sy * 8.4, 0.4), pt(sx * 8.0, sy * 8.0, 18.0),
                1.1, 1.4, segments=4, smooth=False,
            )
    for z_a, z_b, hw, hd, mat_s in (
        (16.5, 19.0, 9.2, 9.2, MAT_CARVED_OAK),
        (19.0, 21.2, 8.2, 8.2, MAT_CARPET),
    ):
        c0 = pt(-hw, -hd, z_a); c1 = pt(hw, -hd, z_a); c2 = pt(hw, hd, z_a); c3 = pt(-hw, hd, z_a)
        t0 = pt(-hw, -hd, z_b); t1 = pt(hw, -hd, z_b); t2 = pt(hw, hd, z_b); t3 = pt(-hw, hd, z_b)
        acc.add_poly(mat_s, [t0, t1, t2, t3], 24.0, 0.94, (0, 0, 1))
        for a, b, c, d in ((c0, c1, t1, t0), (c1, c2, t2, t1), (c2, c3, t3, t2), (c3, c0, t0, t3)):
            acc.add_poly(mat_s, [a, b, c, d], 24.0, 0.90)
    for sx in (-1.0, 1.0):
        acc.add_cylinder(MAT_CARVED_OAK, pt(sx * 8.2, -8.2, 19.0), pt(sx * 8.2, -9.2, 46.0), 1.35, 1.2, segments=4, smooth=False)
        acc.add_cylinder(MAT_GOLD, pt(sx * 8.2, -9.2, 46.0), pt(sx * 8.2, -9.2, 49.5), 1.5, 0.2, segments=4, smooth=False)
    b0 = pt(-7.0, -7.8, 22.0); b1 = pt(7.0, -7.8, 22.0); b2 = pt(7.0, -8.6, 43.0); b3 = pt(-7.0, -8.6, 43.0)
    k0 = pt(-7.0, -9.4, 22.0); k1 = pt(7.0, -9.4, 22.0); k2 = pt(7.0, -10.2, 43.0); k3 = pt(-7.0, -10.2, 43.0)
    acc.add_poly(MAT_CARPET, [b0, b1, b2, b3], 28.0, 0.94, (fx, fy, 0.0))
    acc.add_poly(MAT_CARVED_OAK, [k1, k0, k3, k2], 28.0, 0.88, (-fx, -fy, 0.0))
    acc.add_poly(MAT_GOLD, [b3, b2, k2, k3], 24.0, 0.96, (0, 0, 1))


def _add_gilded_chandelier(
    acc: _InteriorMeshAccumulator,
    cx: float, cy: float, z_ceil: float,
    drop: float = 34.0,
    radius: float = 24.0,
    n_arms: int = 6,
) -> None:
    """Builds a monumental 2-tier gilded bronze Neo-Baroque chandelier hanging below z_ceil."""
    z_top = z_ceil - 0.6
    z_bot = z_top - drop
    z_t1 = z_bot + 9.0
    z_t2 = z_bot + 19.5

    acc.add_revolved(
        MAT_GOLD, cx, cy,
        [
            (7.2, z_top),
            (2.2, z_top - 3.6),
            (1.1, z_t2 + 4.5),
            (3.4, z_t2 + 1.0),
            (2.0, z_t2 - 2.5),
            (4.8, z_t1 + 1.0),
            (3.4, z_t1 - 3.5),
            (0.0, z_bot),
        ],
        segments=8, uv_scale=24.0, ao=0.96, smooth=True,
    )
    acc.add_torus_ring(MAT_GOLD, (cx, cy, z_t1), (1, 0, 0), (0, 1, 0), radius, 1.35, seg_maj=14, seg_min=5, ao=0.97)
    acc.add_torus_ring(MAT_BRONZE, (cx, cy, z_t2), (1, 0, 0), (0, 1, 0), radius * 0.60, 1.15, seg_maj=10, seg_min=5, ao=0.95)

    for i in range(n_arms):
        ang = 2.0 * math.pi * i / n_arms
        ca, sa = math.cos(ang), math.sin(ang)
        arm_pts = [
            (cx + 3.5 * ca,           cy + 3.5 * sa,           z_t1 - 3.0),
            (cx + radius * 0.55 * ca, cy + radius * 0.55 * sa, z_t1 - 5.0),
            (cx + radius * ca,        cy + radius * sa,        z_t1 + 0.4),
        ]
        acc.add_swept_profile(
            MAT_BRONZE, arm_pts,
            [(-0.7, -0.7), (0.7, -0.7), (0.7, 0.7), (-0.7, 0.7)],
            uv_scale=20.0, ao=0.94,
        )
        kx = cx + (radius + 0.4) * ca
        ky = cy + (radius + 0.4) * sa
        acc.add_cylinder(MAT_GOLD, (kx, ky, z_t1 + 0.6), (kx, ky, z_t1 + 2.4), 1.1, 2.3, segments=5, cap_top=True, smooth=False)
        acc.add_cylinder(MAT_MARBLE, (kx, ky, z_t1 + 2.4), (kx, ky, z_t1 + 7.2), 0.85, 0.85, segments=4, cap_top=True, smooth=False)
        acc.add_cylinder(MAT_GOLD, (kx, ky, z_t1 + 7.2), (kx, ky, z_t1 + 9.4), 0.75, 0.0, segments=4, smooth=False, unlit=True)

    for j in range(4):
        ang = math.radians(45.0 + j * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        ru = radius * 0.60
        ux, uy = cx + ru * ca, cy + ru * sa
        acc.add_cylinder(MAT_GOLD, (cx + 2.0 * ca, cy + 2.0 * sa, z_top - 3.5), (ux, uy, z_t2 + 0.5), 0.55, 0.55, segments=4, smooth=False)
        acc.add_cylinder(MAT_MARBLE, (ux, uy, z_t2 + 1.0), (ux, uy, z_t2 + 5.2), 0.8, 0.8, segments=4, cap_top=True, smooth=False)
        acc.add_cylinder(MAT_GOLD, (ux, uy, z_t2 + 5.2), (ux, uy, z_t2 + 7.2), 0.68, 0.0, segments=4, smooth=False, unlit=True)


# =============================================================================
# 2. SDF-SCULPTED BRONZE/GOLD BUST OF KING ST. STEPHEN (SURFACE NETS + TAUBIN)
# =============================================================================

_BUST_CACHE: Optional[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = None


def _king_st_stephen_bust_sdf(P: np.ndarray) -> np.ndarray:
    """
    Signed Distance Field of the Royal Bust of King St. Stephen (Szent István király)
    in local space (X = right, Y = forward/facing, Z = up, base at Z = 0, crown cross tip at Z = 27.5).
    Designed with bold museum-bronze forms so every feature (broad royal cloak shoulders,
    medallion clasp, flowing beard, brow ridge, nose, Holy Crown of Hungary with tilted cross)
    survives Surface Nets + Taubin smoothing with ~1,800-2,300 crisp vertices.
    """
    P = P.astype(np.float32)

    # 1. Moulded socle waist + broad draped royal mantle shoulders [Z = 0 .. 12.5]
    socle = sd_capped_cyl_z(P, (0.0, 0.0, 1.8), 4.6, 1.8)
    chest = sd_ellipsoid(P, (0.0, 0.4, 7.6), (8.6, 5.2, 5.6))
    mantle_l = sd_ellipsoid(P, (-5.8, -0.4, 7.4), (3.8, 4.4, 4.4))
    mantle_r = sd_ellipsoid(P, ( 5.8, -0.4, 7.4), (3.8, 4.4, 4.4))
    torso = smin(socle, smin(chest, smin(mantle_l, mantle_r, 2.2), 1.8), 1.6)

    # Royal cloak collar folds & central brooch medallion
    collar = sd_round_cone(P, (-4.8, 1.8, 10.6), (0.0, 4.8, 7.8), 1.4, 1.5)
    collar = smin(collar, sd_round_cone(P, (4.8, 1.8, 10.6), (0.0, 4.8, 7.8), 1.4, 1.5), 1.2)
    clasp = sd_ellipsoid(P, (0.0, 5.3, 8.2), (1.7, 1.0, 1.7))
    torso = smin(torso, smin(collar, clasp, 0.7), 0.9)

    # 2. Strong neck & regal head [Z = 11 .. 21]
    neck = sd_round_cone(P, (0.0, -0.2, 11.2), (0.0, 0.2, 14.8), 3.3, 2.8)
    cranium = sd_ellipsoid(P, (0.0, 0.2, 17.6), (3.8, 4.3, 4.6))
    jaw = sd_ellipsoid(P, (0.0, 1.6, 15.2), (3.0, 3.2, 2.8))
    head = smin(smin(neck, cranium, 1.2), jaw, 1.4)

    # Flowing royal hair framing temples & shoulders
    for sx in (-1.0, 1.0):
        hair = sd_round_cone(P, (sx * 3.7, -0.5, 17.8), (sx * 4.5, -0.8, 12.0), 1.8, 1.9)
        head = smin(head, hair, 0.9)
    back_hair = sd_ellipsoid(P, (0.0, -2.8, 15.5), (3.6, 2.4, 4.0))
    head = smin(head, back_hair, 1.0)

    # Facial anatomy: brow ridge, aquiline nose, carved eye sockets, full royal beard & moustache
    brow = sd_round_cone(P, (-2.3, 3.8, 18.6), (2.3, 3.8, 18.6), 0.85, 0.85)
    nose = sd_round_cone(P, (0.0, 4.3, 18.3), (0.0, 5.1, 16.4), 0.72, 0.95)
    beard_c = sd_round_cone(P, (0.0, 3.2, 15.2), (0.0, 4.2, 10.6), 2.5, 1.5)
    beard_l = sd_round_cone(P, (-1.9, 2.6, 15.6), (-1.4, 3.6, 11.8), 1.6, 1.2)
    beard_r = sd_round_cone(P, ( 1.9, 2.6, 15.6), ( 1.4, 3.6, 11.8), 1.6, 1.2)
    moustache = sd_round_cone(P, (-2.1, 4.0, 15.3), (2.1, 4.0, 15.3), 0.85, 0.85)
    head = smin(head, smin(brow, nose, 0.5), 0.5)
    head = smin(head, smin(beard_c, smin(beard_l, beard_r, 0.8), 0.8), 0.7)
    head = smin(head, moustache, 0.45)

    # Subtly carved orbital recesses for dignified sculptural shadow under brow
    for sx in (-1.0, 1.0):
        head = smax(head, -sd_sphere(P, (sx * 1.45, 4.35, 17.55), 0.78), 0.35)

    body = smin(torso, head, 1.1)

    # 3. Holy Crown of Hungary (Szent Korona): diadem band, dome straps, pendilia & iconic tilted cross!
    crown_band = sd_capped_cyl_z(P, (0.0, 0.2, 20.6), 4.15, 1.25)
    crown_dome = sd_ellipsoid(P, (0.0, 0.2, 21.8), (3.85, 4.05, 2.3))
    crown = smin(crown_band, crown_dome, 0.5)
    # Iconic tilted cross atop Szent Korona (leaning ~16 degrees to local +X)
    cross_stem = sd_round_cone(P, (0.0, 0.2, 23.6), (1.05, 0.2, 27.2), 0.62, 0.55)
    cross_arm  = sd_round_cone(P, (-1.1, 0.2, 26.0), (2.3, 0.2, 25.1), 0.55, 0.55)
    crown = smin(crown, smin(cross_stem, cross_arm, 0.3), 0.35)

    d = smin(body, crown, 0.45)
    # Clean flat bottom cut at Z = 0.0 so the bust seats flush on the marble mantelpiece plinth
    return np.maximum(d, -P[:, 2])


def _get_king_st_stephen_bust_mesh() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Polygonises and caches the King St. Stephen SDF bust (~1,800-2,300 verts, 0 slivers, 0 folds)."""
    global _BUST_CACHE
    if _BUST_CACHE is not None:
        return _BUST_CACHE

    step = 0.86
    V, T = surface_nets(_king_st_stephen_bust_sdf, (-10.5, -7.5, -0.5), (10.5, 7.5, 28.5), step)
    V = taubin_smooth(V, T, iters=3)
    V = project_to_surface(_king_st_stephen_bust_sdf, V, iters=3, max_step=0.55 * step)
    V[:, 2] = np.maximum(V[:, 2], 0.0)

    G = _grad(_king_st_stephen_bust_sdf, V, h=0.22)
    gn = np.linalg.norm(G, axis=1, keepdims=True)
    N = G / np.maximum(gn, 1e-6)
    bad = (~np.isfinite(N).all(axis=1)) | (gn[:, 0] < 1e-5)
    if np.any(bad):
        N[bad] = np.array([0.0, 0.0, 1.0], dtype=np.float32)

    cr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    flip = np.sum(cr * (N[T[:, 0]] + N[T[:, 1]] + N[T[:, 2]]), axis=1) < 0.0
    T = np.where(flip[:, None], T[:, [0, 2, 1]], T)
    cr = np.where(flip[:, None], -cr, cr)

    cr2 = np.sum(cr * cr, axis=1)
    ok = (cr2 >= 4.0e-3) & np.isfinite(cr2)
    face_n = cr / np.maximum(np.sqrt(np.maximum(cr2, 0.0)), 1e-9)[:, None]
    for k in range(3):
        ok &= np.sum(face_n * N[T[:, k]], axis=1) > 0.05
    T = T[ok]

    used, inv = np.unique(T.ravel(), return_inverse=True)
    V = V[used].astype(np.float32)
    N = N[used].astype(np.float32)
    T = inv.reshape(-1, 3).astype(np.int32)
    AO = sdf_ao(_king_st_stephen_bust_sdf, V, N).astype(np.float32)

    _BUST_CACHE = (V, N, T, AO)
    return _BUST_CACHE


# =============================================================================
# FUNCTION 1: build_szent_istvan_hall_v19(m)  (Sector 5 — Szent István-terem)
# =============================================================================

def build_szent_istvan_hall_v19(m: CoD2MapBuilder) -> dict[str, int]:
    """
    Upgrades Buda Castle's Szent István-terem (Sector 5, X[-976..-296], Y[-1296..-704], Z[0..128])
    to museum-grade Hauszmann / Alajos Stróbl / Zsolnay Neo-Baroque splendor:
      - Deeply sculpted coffered walnut ceiling grid with 10 gilded rosette pendants
      - Monumental Zsolnay Eosin Ceramic Fireplace dressing the West focal wall (Y=-1000)
        with wrought-iron hearth grate, firebasket, embers & gilded scroll pediment
      - SDF-sculpted Gilded Bronze Bust of King St. Stephen crowning the mantelpiece
      - 2 ornate multi-tier gilded bronze chandeliers (Z >= 92u, clear headroom)
      - 4 side console tables with gilded mirrors, 12 carved royal oak chairs & wall reliefs
    100% clear of all spawns (-512,-1120), (-768,-992), (-512,-832), (-544,-992),
    portals, and interior staircase X[-928..-676], Y[-1296..-1200]!
    """
    acc = _InteriorMeshAccumulator(sector_id=5)

    # -------------------------------------------------------------------------
    # 1A. DEEPLY SCULPTED COFFERED WALNUT CEILING GRID & GILDED ROSETTE PENDANTS
    #     Existing beams at X=-760±6, -512±6 and Y=-1120±6, -1000±6, -880±6, -760±6 (Z=118..128).
    #     All coffer moldings strictly Z in [120.5 .. 127.4] -> 0.6u below Z=128 ceiling (0 Z-fight!)
    #     and strictly Y >= -1194 (completely clear of stairwell opening Y < -1200!).
    # -------------------------------------------------------------------------
    x_bays = [(-966.0, -768.0), (-752.0, -520.0), (-504.0, -306.0)]
    y_bays = [(-1192.0, -1128.0), (-1112.0, -1008.0), (-992.0, -888.0), (-872.0, -768.0)]
    chandelier_centers = {(-636.0, -940.0), (-636.0, -1060.0)}

    for xi, (bx0, bx1) in enumerate(x_bays):
        for yi, (by0, by1) in enumerate(y_bays):
            cx = 0.5 * (bx0 + bx1)
            cy = 0.5 * (by0 + by1)
            # Outer stepped walnut coffer molding frame (only visible inward + soffit faces!)
            m_w = 10.0
            acc.add_box(MAT_WALNUT, bx0, by0, 122.0, bx1, by0 + m_w, 127.4, ("py", "nz"), 48.0, 0.86)
            acc.add_box(MAT_WALNUT, bx0, by1 - m_w, 122.0, bx1, by1, 127.4, ("ny", "nz"), 48.0, 0.86)
            acc.add_box(MAT_WALNUT, bx0, by0 + m_w, 122.0, bx0 + m_w, by1 - m_w, 127.4, ("px", "nz"), 48.0, 0.86)
            acc.add_box(MAT_WALNUT, bx1 - m_w, by0 + m_w, 122.0, bx1, by1 - m_w, 127.4, ("nx", "nz"), 48.0, 0.86)

            # Inner gilded fillet frame inset by 14u [Z = 124.8 .. 127.4] (inner + soffit faces!)
            gx0, gx1 = bx0 + 16.0, bx1 - 16.0
            gy0, gy1 = by0 + 14.0, by1 - 14.0
            fw = 3.5
            acc.add_box(MAT_GOLD, gx0, gy0, 124.8, gx1, gy0 + fw, 127.4, ("ny", "py", "nz"), 32.0, 0.96)
            acc.add_box(MAT_GOLD, gx0, gy1 - fw, 124.8, gx1, gy1, 127.4, ("ny", "py", "nz"), 32.0, 0.96)
            acc.add_box(MAT_GOLD, gx0, gy0 + fw, 124.8, gx0 + fw, gy1 - fw, 127.4, ("nx", "px", "nz"), 32.0, 0.96)
            acc.add_box(MAT_GOLD, gx1 - fw, gy0 + fw, 124.8, gx1, gy1 - fw, 127.4, ("nx", "px", "nz"), 32.0, 0.96)

            # Sculpted Gilded Rosette Boss Pendant in center of bay (skip the 2 chandelier bays)
            if not any(math.hypot(cx - chx, cy - chy) < 30.0 for chx, chy in chandelier_centers):
                acc.add_revolved(
                    MAT_GOLD, cx, cy,
                    [(11.5, 127.3), (7.2, 125.0), (3.4, 122.2), (0.0, 120.4)],
                    segments=8, uv_scale=24.0, ao=0.97, smooth=True,
                )

    # -------------------------------------------------------------------------
    # 1B. MONUMENTAL ZSOLNAY EOSIN CERAMIC FIREPLACE & WROUGHT-IRON HEARTH GRATE
    #     Dressing the existing West Wall fireplace (X[-976..-904], Y[-1084..-916], Z[0..126])
    #     with strictly proud Zsolnay Eosin architectural reliefs (>=0.8u clearance, 0 Z-fight!).
    # -------------------------------------------------------------------------
    # Eosin ceramic decorative hearth curb rim framing the Z=6 marble hearth
    acc.add_box(MAT_ZSOLNAY_EOSIN, -903.2, -1086.0, 0.5, -898.0, -914.0, 7.2, ("px", "ny", "py", "pz"), 36.0, 0.90)
    acc.add_box(MAT_GOLD,          -903.4, -1086.0, 7.2, -898.6, -914.0, 8.6, ("px", "ny", "py", "pz"), 24.0, 0.96)

    # Twin Monumental Flanking Zsolnay Eosin Pilaster Columns & Sculpted Capitals [Z=6.8..69.4]
    for cy_j in (-1056.0, -944.0):
        acc.add_box(MAT_ZSOLNAY_EOSIN, -917.2, cy_j - 21.0, 6.8, -908.5, cy_j + 21.0, 69.2, ("px", "ny", "py"), 36.0, 0.92)
        acc.add_revolved(
            MAT_MARBLE, -906.5, cy_j,
            [(9.2, 6.8), (9.2, 11.5), (7.4, 14.5)],
            segments=8, uv_scale=28.0, ao=0.90, cap_top=True, smooth=True,
        )
        acc.add_cylinder(
            MAT_ZSOLNAY_EOSIN, (-906.5, cy_j, 14.5), (-906.5, cy_j, 58.0),
            6.8, 6.2, segments=8, uv_scale=32.0, ao=0.94, smooth=True,
        )
        acc.add_revolved(
            MAT_GOLD, -906.5, cy_j,
            [(6.4, 58.0), (8.8, 64.5), (10.2, 69.4)],
            segments=8, uv_scale=24.0, ao=0.98, cap_top=True, smooth=True,
        )

    # Sculpted Gilded Mantel Frieze & Projecting Cornice proud of X=-910 [Z=69.4..78.6]
    acc.add_box(MAT_ZSOLNAY_EOSIN, -909.2, -1084.0, 69.4, -901.0, -916.0, 76.2, ("px", "ny", "py", "nz", "pz"), 32.0, 0.94)
    acc.add_box(MAT_GOLD,          -909.2, -1086.0, 76.2, -898.5, -914.0, 78.8, ("px", "ny", "py", "nz", "pz"), 24.0, 0.98)

    # Wrought-Iron Hearth Grate, Arched Firebasket, Twin Brass Andirons & Glowing Ember Logs
    acc.add_box(MAT_IRON, -954.8, -1026.0, 7.0, -952.2, -974.0, 48.0, ("px", "ny", "py", "pz"), 32.0, 0.72)
    acc.add_box(MAT_GOLD, -952.0, -1008.0, 26.0, -950.8, -992.0, 40.0, ("px", "ny", "py", "nz", "pz"), 24.0, 0.92)
    for gz in (13.0, 22.0):
        acc.add_box(MAT_IRON, -932.0, -1024.0, gz, -928.5, -976.0, gz + 2.0, ("nx", "px", "ny", "py", "nz", "pz"), 20.0, 0.80)
    for gy in (-1020.0, -1010.0, -1000.0, -990.0, -980.0):
        acc.add_cylinder(MAT_IRON, (-929.5, gy, 8.0), (-929.5, gy, 27.0), 0.95, 0.85, segments=4, cap_top=True, smooth=False)
    for ay in (-1028.0, -972.0):
        acc.add_revolved(
            MAT_GOLD, -924.0, ay,
            [(3.8, 6.8), (2.0, 12.0), (3.4, 18.0), (2.2, 24.5), (0.0, 29.5)],
            segments=7, uv_scale=20.0, ao=0.95, smooth=True,
        )
    for lx0, ly0, lx1, ly1, lz in (
        (-946.0, -1018.0, -936.0, -982.0, 12.0),
        (-942.0, -984.0, -935.0, -1016.0, 16.5),
    ):
        acc.add_cylinder(MAT_DARK_OAK, (lx0, ly0, lz), (lx1, ly1, lz + 1.5), 3.4, 3.0, segments=5, cap_bot=True, cap_top=True, smooth=False)
    for ey in (-1010.0, -1000.0, -990.0):
        acc.add_revolved(
            MAT_HEARTH, -940.0, ey,
            [(4.5, 9.0), (5.0, 13.0), (0.0, 17.5)],
            segments=6, uv_scale=16.0, ao=1.0, smooth=False, unlit=True,
        )

    # Monumental Zsolnay Eosin Chimney Hood Surround & Arched Gilded Niche Pediment [Z=78.8..125.2]
    acc.add_box(MAT_ZSOLNAY_EOSIN, -923.2, -1068.0, 78.8, -914.5, -1024.0, 121.0, ("px", "ny", "py", "pz"), 36.0, 0.92)
    acc.add_box(MAT_ZSOLNAY_EOSIN, -923.2,  -976.0, 78.8, -914.5,  -932.0, 121.0, ("px", "ny", "py", "pz"), 36.0, 0.92)
    arch_pts = [
        (-912.0, -1000.0 - 24.0 * math.cos(math.pi * i / 6.0), 107.0 + 13.0 * math.sin(math.pi * i / 6.0))
        for i in range(7)
    ]
    acc.add_swept_profile(
        MAT_GOLD, arch_pts,
        [(-2.2, -1.8), (2.2, -1.8), (2.2, 1.8), (-2.2, 1.8)],
        up_hint=(1, 0, 0), uv_scale=24.0, ao=0.98, cap_start=True, cap_end=True,
    )
    acc.add_box(MAT_GOLD, -923.2, -1072.0, 121.0, -911.0, -928.0, 125.2, ("px", "ny", "py", "nz", "pz"), 24.0, 0.98)

    # 1C. SDF-SCULPTED BRONZE/GOLD BUST OF KING ST. STEPHEN ON MANTELPIECE
    acc.add_revolved(
        MAT_MARBLE, -908.0, -1000.0,
        [(8.4, 78.9), (8.4, 81.4), (6.8, 85.8)],
        segments=8, uv_scale=24.0, ao=0.94, cap_top=True, smooth=True,
    )
    acc.add_torus_ring(MAT_GOLD, (-908.0, -1000.0, 85.6), (1, 0, 0), (0, 1, 0), 6.8, 0.65, seg_maj=8, seg_min=5)

    V_loc, N_loc, T_loc, AO_loc = _get_king_st_stephen_bust_mesh()
    R_px = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    bust_origin = np.array([-908.0, -1000.0, 85.8], dtype=np.float32)
    V_w = (V_loc @ R_px.T) + bust_origin[None, :]
    N_w = N_loc @ R_px.T
    ang_b = np.arctan2(V_loc[:, 1], V_loc[:, 0])
    uv_b = np.stack([ang_b * (6.0 / 32.0), -V_loc[:, 2] / 32.0], axis=1).astype(np.float32)
    acc.add_smooth_patch(MAT_GOLD, V_w, N_w, uv_b, np.clip(AO_loc * 0.98 + 0.06, 0.55, 1.0), T_loc)

    # 1D. TWO ORNATE MULTI-TIER GILDED BRONZE CHANDELIERS (Z = 92 .. 127.4)
    _add_gilded_chandelier(acc, -636.0,  -940.0, 128.0, drop=35.0, radius=24.0, n_arms=6)
    _add_gilded_chandelier(acc, -636.0, -1060.0, 128.0, drop=35.0, radius=24.0, n_arms=6)

    # 1E. CARVED SIDE CONSOLE TABLES, GILDED WALL MIRRORS & 12 ROYAL OAK CHAIRS
    def _add_console_and_mirror(cx: float, cy: float, face: str, w: float = 52.0, d: float = 22.0):
        hw = 0.5 * w
        if face in ("-y", "+y"):
            sgn = -1.0 if face == "-y" else 1.0
            y_wall = -704.8 if face == "-y" else -1295.2
            y_front = y_wall + sgn * d
            ya, yb = min(y_wall, y_front), max(y_wall, y_front)
            acc.add_box(MAT_CARVED_OAK, cx - hw + 2.0, ya + 1.5, 25.5, cx + hw - 2.0, yb - 1.5, 31.2, ("nx", "px", "ny", "py", "nz"), 32.0, 0.88)
            acc.add_box(MAT_MARBLE, cx - hw, ya, 31.2, cx + hw, yb, 34.2, ("nx", "px", "ny", "py", "nz", "pz"), 36.0, 0.95)
            for lx in (cx - hw + 4.5, cx + hw - 4.5):
                for ly in (ya + 4.0, yb - 4.0):
                    acc.add_cylinder(MAT_CARVED_OAK, (lx, ly, 0.5), (lx, ly, 26.0), 1.4, 2.0, segments=4, smooth=False)
            for sx in (-hw * 0.62, hw * 0.62):
                acc.add_revolved(
                    MAT_GOLD, cx + sx, 0.5 * (ya + yb),
                    [(3.2, 34.3), (1.3, 39.0), (2.4, 47.5)],
                    segments=5, uv_scale=16.0, cap_top=True, smooth=False,
                )
            ym_b = y_wall + sgn * 1.4
            ym_f = y_wall + sgn * 2.2
            acc.add_box(MAT_GOLD, cx - hw * 0.72, min(y_wall, ym_b), 40.0, cx + hw * 0.72, max(y_wall, ym_b), 94.0, ("nx", "px", "ny", "py", "nz", "pz"), 28.0, 0.96)
            acc.add_wall_panel(MAT_GLASS, face, ym_f, cx - hw * 0.58, cx + hw * 0.58, 44.0, 90.0, ao=0.88)
        else:
            x_wall = -296.8
            x_front = x_wall - d
            acc.add_box(MAT_CARVED_OAK, x_front + 1.5, cy - hw + 2.0, 25.5, x_wall - 1.5, cy + hw - 2.0, 31.2, ("nx", "px", "ny", "py", "nz"), 32.0, 0.88)
            acc.add_box(MAT_MARBLE, x_front, cy - hw, 31.2, x_wall, cy + hw, 34.2, ("nx", "px", "ny", "py", "nz", "pz"), 36.0, 0.95)
            for lx in (x_front + 4.0, x_wall - 4.0):
                for ly in (cy - hw + 4.5, cy + hw - 4.5):
                    acc.add_cylinder(MAT_CARVED_OAK, (lx, ly, 0.5), (lx, ly, 26.0), 1.4, 2.0, segments=4, smooth=False)
            for sy in (-hw * 0.62, hw * 0.62):
                acc.add_revolved(
                    MAT_GOLD, 0.5 * (x_front + x_wall), cy + sy,
                    [(3.2, 34.3), (1.3, 39.0), (2.4, 47.5)],
                    segments=5, uv_scale=16.0, cap_top=True, smooth=False,
                )
            acc.add_box(MAT_GOLD, x_wall - 1.4, cy - hw * 0.72, 40.0, x_wall, cy + hw * 0.72, 94.0, ("nx", "ny", "py", "nz", "pz"), 28.0, 0.96)
            acc.add_wall_panel(MAT_FRESCO, "nx", x_wall - 2.0, cy - hw * 0.58, cy + hw * 0.58, 44.0, 90.0, ao=0.92)

    # 1. North Wall West Bay (pilasters at -880, -760)
    _add_console_and_mirror(-820.0, -704.0, "-y", w=52.0, d=20.0)
    _add_royal_chair(acc, -860.0, -722.0, 0.4, facing_yaw_deg=-90.0, style="royal")
    _add_royal_chair(acc, -780.0, -722.0, 0.4, facing_yaw_deg=-90.0, style="royal")
    # 2. North Wall East Bay (pilasters at -512, -384)
    _add_console_and_mirror(-448.0, -704.0, "-y", w=52.0, d=20.0)
    _add_royal_chair(acc, -488.0, -722.0, 0.4, facing_yaw_deg=-90.0, style="royal")
    _add_royal_chair(acc, -408.0, -722.0, 0.4, facing_yaw_deg=-90.0, style="royal")
    # 3. East Wall Center Pier (between portals Y[-928..-816] and Y[-1168..-1056])
    _add_console_and_mirror(-296.0, -992.0, "-x", w=60.0, d=22.0)
    _add_royal_chair(acc, -314.0, -1038.0, 0.4, facing_yaw_deg=180.0, style="royal")
    _add_royal_chair(acc, -314.0,  -946.0, 0.4, facing_yaw_deg=180.0, style="royal")
    # 4. South Wall East Bay (east of staircase X>-676)
    _add_console_and_mirror(-500.0, -1296.0, "+y", w=64.0, d=22.0)
    _add_royal_chair(acc, -552.0, -1278.0, 0.4, facing_yaw_deg=90.0, style="royal")
    _add_royal_chair(acc, -448.0, -1278.0, 0.4, facing_yaw_deg=90.0, style="royal")
    # 5. Four Royal Banquet Chairs tucked along the existing Royal Banquet Table (-640, -1000, Z=2)
    _add_royal_chair(acc, -660.0,  -964.0, 2.2, facing_yaw_deg=-90.0, style="royal")
    _add_royal_chair(acc, -620.0,  -964.0, 2.2, facing_yaw_deg=-90.0, style="royal")
    _add_royal_chair(acc, -660.0, -1036.0, 2.2, facing_yaw_deg= 90.0, style="royal")
    _add_royal_chair(acc, -620.0, -1036.0, 2.2, facing_yaw_deg= 90.0, style="royal")

    return acc.emit_to(m)


# =============================================================================
# FUNCTION 2: build_tarnok_house_v19(m)  (Sector 1 — Ruszwurm / 1943 Apartment)
# =============================================================================

def build_tarnok_house_v19(m: CoD2MapBuilder) -> dict[str, int]:
    """
    Upgrades the 2-Story Baroque Burgher House ("Ruszwurm Cukrászda / Arany Sas Patika"
    & 1943 Upper Apartment) in Sector 1 (X[-192..+256], Y[-256..+192]):
      - Ground Floor (Z = 2..116):
          * Curved-glass Biedermeier pastry display counter (X[-126..-84], Y[-224..-132],
            jumpable 34u clip_player Z=2..36 + curved glass dome vitrine + pastries) +
            topper vitrine on north end of existing counter (clear of QA jump Y=-160!)
          * Arany Sas apothecary wall drawer-cabinet (patikaszekrény) with 18 porcelain jars
          * Tall green Zsolnay tiled stove (cserépkályha) in SE corner with brass door
          * Vintage Vienna regulator wall clock & 3 framed paintings
          * 2 round marble café bistro tables with 4 Thonet bentwood chairs
      - Upper Floor (Z = 128..232):
          * Green Zsolnay corner stove in NW corner
          * 1943 officer map & field radio desk with turned brass desk lamp
          * Balcony-doorway binocular tripod stand overlooking South Balcony
          * Carved gilded curtain valances & sinusoidal pleated crimson velvet drapes
          * 2 filled floor-to-ceiling library bookcases with angled leather volumes
    100% clear of DM spawns (32,-48,6) & (96,-48,132), HQ radio (32,-80,2), all doorways,
    staircase X[-144..48], Y[128..192], and QA jump targets!
    """
    acc = _InteriorMeshAccumulator(sector_id=1)

    # =========================================================================
    # 2A. GROUND FLOOR (Z_floor = 2.0, Z_ceil = 116.0)
    # =========================================================================

    # 1. Curved-Glass Biedermeier Pastry Display Counter [X=-126..-84, Y=-224..-132]
    #    Solid oak paneled base Z=2.2..36.0 (exact 34u jumpable height!) + jumpable clip_player
    cx0, cx1, cy0, cy1 = -126.0, -84.0, -224.0, -132.0
    acc.add_box(MAT_CARVED_OAK, cx0 + 1.0, cy0 + 1.0, 2.2, cx1 - 1.0, cy1 - 1.0, 33.5, ("nx", "px", "ny", "py"), 40.0, 0.90)
    # Recessed Biedermeier gilded front panel trims facing East (+X) into shop
    for py_b in (-214.0, -184.0, -154.0):
        acc.add_box(MAT_GOLD, cx1 - 1.0, py_b, 8.0, cx1 + 0.2, py_b + 22.0, 29.0, ("px", "ny", "py", "nz", "pz"), 24.0, 0.95)
    # White marble Biedermeier countertop [Z=33.5..36.0]
    acc.add_box(MAT_MARBLE, cx0 - 1.0, cy0 - 1.0, 33.5, cx1 + 1.0, cy1 + 1.0, 36.0, ("nx", "px", "ny", "py", "nz", "pz"), 40.0, 0.96)
    # Jumpable 34u player clip (Z=2..36 -> 34u <= 36u, > 110u clear of spawns/doors/stairs!)
    m.add_box(cx0, cy0, 2.0, cx1, cy1, 36.0, mat_all="clip_player", render=False, detail=True)

    # Curved-glass vitrine dome hood sitting on marble top [Z=36.2..54.0] (non-colliding SmoothMesh!)
    # Swept quarter-arch brass ribs + slender curved glass canopy strips along Y[-220..-136]
    rib_prof = [(-0.7, -0.7), (0.7, -0.7), (0.7, 0.7), (-0.7, 0.7)]
    for ry in (-220.0, -192.0, -164.0, -136.0):
        arc_pts = [
            (cx1 - 2.0,  ry, 36.2),
            (cx1 - 3.5,  ry, 43.0),
            (cx1 - 9.0,  ry, 49.5),
            (cx1 - 18.0, ry, 53.5),
            (cx0 + 5.0,  ry, 54.0),
            (cx0 + 5.0,  ry, 36.2),
        ]
        acc.add_swept_profile(MAT_GOLD, arc_pts, rib_prof, uv_scale=20.0, ao=0.97)
    # Curved glass canopy shell strips between brass ribs (subtle dark glass reflection)
    glass_arc = [
        (cx1 - 2.3, 36.4), (cx1 - 3.8, 43.0), (cx1 - 9.2, 49.3), (cx1 - 18.0, 53.2), (cx0 + 5.3, 53.7)
    ]
    for k in range(len(glass_arc) - 1):
        gx_a, gz_a = glass_arc[k]
        gx_b, gz_b = glass_arc[k + 1]
        acc.add_poly(
            MAT_GLASS,
            [(gx_a, -220.0, gz_a), (gx_a, -136.0, gz_a), (gx_b, -136.0, gz_b), (gx_b, -220.0, gz_b)],
            uv_scale=48.0, ao=0.92, outward_hint=(1.0, 0.0, 0.6),
        )
    # Tiered marble cake stands & Ruszwurm Dobos tortes / krémes pastries inside the vitrine!
    for py_c, r_torte, mat_cake in (
        (-206.0, 6.2, MAT_OCHRE),
        (-178.0, 6.6, MAT_CARPET),
        (-150.0, 5.8, MAT_CREAM),
    ):
        acc.add_revolved(
            MAT_MARBLE, -104.0, py_c,
            [(4.0, 36.2), (1.5, 38.8), (7.5, 41.2)],
            segments=7, uv_scale=20.0, cap_top=True, smooth=True,
        )
        acc.add_cylinder(MAT_GOLD, (-104.0, py_c, 41.2), (-104.0, py_c, 45.0), r_torte, r_torte, segments=7, cap_top=True, smooth=True)
        acc.add_cylinder(mat_cake, (-104.0, py_c, 45.0), (-104.0, py_c, 46.8), r_torte * 0.92, r_torte * 0.85, segments=7, cap_top=True, smooth=True)

    # Decorative Biedermeier brass-framed pastry display case on NORTH end of existing counter
    acc.add_box(MAT_MARBLE, 134.0, -126.0, 38.4, 170.0, -98.0, 40.2, ("nx", "px", "ny", "py", "pz"), 28.0, 0.95)
    for vx in (135.0, 169.0):
        for vy in (-125.0, -99.0):
            acc.add_cylinder(MAT_GOLD, (vx, vy, 40.2), (vx, vy, 54.0), 0.7, 0.7, segments=4, smooth=False)
    acc.add_box(MAT_GOLD, 134.0, -126.0, 53.5, 170.0, -98.0, 55.2, ("nx", "px", "ny", "py", "nz", "pz"), 24.0, 0.97)
    acc.add_cylinder(MAT_OCHRE, (152.0, -112.0, 40.4), (152.0, -112.0, 46.0), 7.5, 7.2, segments=7, cap_top=True, smooth=True)

    # 2. Arany Sas Apothecary Wall Drawer-Cabinet ("Patikaszekrény") with 18 Porcelain Jars
    px_back, px_front = 253.4, 236.0
    acc.add_box(MAT_WALNUT, px_front, -140.0, 2.5, px_back, -54.0, 39.0, ("nx", "ny", "py"), 48.0, 0.88)
    acc.add_box(MAT_MARBLE, px_front - 2.0, -141.0, 39.0, px_back, -53.0, 41.5, ("nx", "ny", "py", "nz", "pz"), 40.0, 0.95)
    for row in range(4):
        dz0 = 5.0 + row * 8.2
        for col in range(5):
            dy0 = -137.0 + col * 16.4
            acc.add_box(MAT_CARVED_OAK, px_front - 1.0, dy0, dz0, px_front, dy0 + 14.2, dz0 + 6.6, ("nx", "ny", "py", "nz", "pz"), 24.0, 0.92)
            acc.add_box(MAT_GOLD, px_front - 2.2, dy0 + 6.3, dz0 + 2.5, px_front - 1.0, dy0 + 7.9, dz0 + 4.1, ("nx", "ny", "py", "nz", "pz"), 12.0, 0.96)
    acc.add_box(MAT_WALNUT, 251.0, -140.0, 41.5, px_back, -54.0, 98.0, ("nx",), 48.0, 0.82)
    for sy_div in (-140.0, -112.0, -82.0, -56.0):
        acc.add_box(MAT_CARVED_OAK, 240.0, sy_div, 41.5, 251.0, sy_div + 2.5, 98.0, ("nx", "ny", "py"), 32.0, 0.88)
    for sz_sh in (58.0, 76.0, 94.0):
        acc.add_box(MAT_CARVED_OAK, 239.5, -140.0, sz_sh, 251.0, -54.0, sz_sh + 2.2, ("nx", "ny", "py", "nz", "pz"), 32.0, 0.90)
    acc.add_box(MAT_CARVED_OAK, 237.0, -142.0, 98.0, px_back, -52.0, 102.5, ("nx", "ny", "py", "nz", "pz"), 32.0, 0.92)
    acc.add_box(MAT_GOLD,       236.5, -110.0, 102.5, 244.0, -84.0, 105.5, ("nx", "ny", "py", "pz"), 20.0, 0.97)
    # 18 turned white porcelain apothecary albarello jars with gold lids (3 shelves x 6 jars!)
    for sz_j in (41.6, 60.3, 78.3):
        for jy in (-131.0, -120.0, -103.0, -91.0, -73.0, -63.0):
            acc.add_revolved(
                MAT_MARBLE, 245.5, jy,
                [(2.3, sz_j), (2.7, sz_j + 5.0), (2.1, sz_j + 10.2)],
                segments=7, uv_scale=16.0, ao=0.96, cap_top=True, smooth=True,
            )
            acc.add_cylinder(MAT_GOLD, (245.5, jy, sz_j + 10.2), (245.5, jy, sz_j + 12.2), 2.1, 0.7, segments=4, cap_top=True, smooth=False)

    # 3. Tall Green Zsolnay Tiled Stove (Cserépkályha) in SE Corner [X=238, Y=-238, Z=2.2..101]
    _add_zsolnay_tiled_stove(acc, 238.0, -238.0, 2.2, radius=13.5, height=96.0, door_dir="nw")

    # 4. Vintage Vienna Regulator Wall Clock (West Wall pier Y[-18..+42], center Y=12, Z=50..94)
    acc.add_box(MAT_CARVED_OAK, -191.2, 3.0, 50.0, -184.5, 21.0, 90.0, ("px", "ny", "py", "nz", "pz"), 24.0, 0.90)
    acc.add_box(MAT_CARVED_OAK, -191.2, 1.5, 90.0, -183.5, 22.5, 94.5, ("px", "ny", "py", "nz", "pz"), 24.0, 0.92)
    acc.add_cylinder(MAT_GOLD, (-184.4, 12.0, 79.0), (-183.4, 12.0, 79.0), 7.2, 7.2, segments=10, cap_top=True, smooth=True)
    acc.add_cylinder(MAT_MARBLE, (-183.3, 12.0, 79.0), (-182.8, 12.0, 79.0), 5.8, 5.8, segments=10, cap_top=True, smooth=True)
    acc.add_box(MAT_IRON, -182.7, 11.4, 79.0, -182.2, 12.6, 83.8, ("px", "ny", "py", "pz"), 12.0, 0.85)
    acc.add_box(MAT_IRON, -182.7, 12.0, 78.4, -182.2, 15.6, 79.6, ("px", "ny", "py", "nz", "pz"), 12.0, 0.85)
    acc.add_wall_panel(MAT_GLASS, "px", -184.1, 6.0, 18.0, 54.0, 71.0, ao=0.80)
    acc.add_cylinder(MAT_GOLD, (-183.6, 12.0, 70.0), (-183.6, 12.0, 59.0), 0.45, 0.45, segments=4, smooth=False)
    acc.add_cylinder(MAT_GOLD, (-184.0, 12.0, 58.0), (-183.1, 12.0, 58.0), 2.8, 2.8, segments=8, cap_top=True, smooth=True)

    # 3 Framed Baroque / 1943 Paintings on open ground-floor wall piers (0.7u proud -> 0 Z-fight!)
    def _add_framed_painting(face: str, wall_pos: float, u0: float, u1: float, z0: float, z1: float, art_mat: str):
        sgn = 1.0 if face in ("px", "py") else -1.0
        p_back = wall_pos + sgn * 0.7
        p_frnt = wall_pos + sgn * 2.1
        p_art  = wall_pos + sgn * 2.4
        if face in ("px", "nx"):
            xa, xb = min(p_back, p_frnt), max(p_back, p_frnt)
            acc.add_box(MAT_GOLD, xa, u0, z0, xb, u1, z1, ("nx", "px", "ny", "py", "nz", "pz"), 24.0, 0.95)
        else:
            ya, yb = min(p_back, p_frnt), max(p_back, p_frnt)
            acc.add_box(MAT_GOLD, u0, ya, z0, u1, yb, z1, ("nx", "px", "ny", "py", "nz", "pz"), 24.0, 0.95)
        acc.add_wall_panel(art_mat, face, p_art, u0 + 3.0, u1 - 3.0, z0 + 3.0, z1 - 3.0, ao=0.94)

    _add_framed_painting("py", -256.0, -158.0, -96.0, 48.0, 88.0, MAT_FRESCO)
    _add_framed_painting("nx",  256.0,   58.0,  96.0, 48.0, 90.0, MAT_POSTER_STUH)
    _add_framed_painting("ny",  192.0,   88.0, 128.0, 48.0, 88.0, MAT_RELIEF)

    # 5. Two Small Round Marble Café Bistro Tables with Bentwood Chairs (NE & E-N Café Corners)
    for tcx, tcy, ch_yaw in ((114.0, 134.0, 0.0), (214.0, 72.0, 90.0)):
        acc.add_revolved(
            MAT_IRON, tcx, tcy,
            [(10.2, 2.2), (2.6, 6.8), (1.9, 27.5), (5.5, 29.5)],
            segments=7, uv_scale=24.0, ao=0.84, smooth=True,
        )
        acc.add_cylinder(MAT_MARBLE, (tcx, tcy, 29.5), (tcx, tcy, 31.8), 16.5, 16.5, segments=10, cap_bot=True, cap_top=True, smooth=True)
        acc.add_torus_ring(MAT_GOLD, (tcx, tcy, 30.7), (1, 0, 0), (0, 1, 0), 16.6, 0.65, seg_maj=10, seg_min=5)
        acc.add_cylinder(MAT_MARBLE, (tcx + 5.0, tcy - 3.0, 31.9), (tcx + 5.0, tcy - 3.0, 35.4), 1.8, 2.2, segments=7, cap_top=True, smooth=True)
        rad = math.radians(ch_yaw)
        dx, dy = 24.0 * math.cos(rad), 24.0 * math.sin(rad)
        _add_royal_chair(acc, tcx - dx, tcy - dy, 2.2, facing_yaw_deg=ch_yaw, style="bistro")
        _add_royal_chair(acc, tcx + dx, tcy + dy, 2.2, facing_yaw_deg=ch_yaw + 180.0, style="bistro")

    # =========================================================================
    # 2B. UPPER FLOOR — 1943 BUDA APARTMENT (Z_floor = 128.0, Z_ceil = 232.0)
    # =========================================================================

    # 1. Green Zsolnay Corner Stove in NW Corner [X=-175, Y=175, Z=128.4..223.6]
    _add_zsolnay_tiled_stove(acc, -175.0, 175.0, 128.4, radius=13.0, height=90.0, door_dir="se")

    # 2. 1943 Officer Map & Radio Desk with Brass Lamp [East Wall Pier X=220..254.2, Y=-134..-58]
    dx0, dx1, dy0, dy1 = 220.0, 254.2, -134.0, -58.0
    acc.add_box(MAT_WALNUT, dx0 + 2.0, dy0 + 2.0, 128.4, dx1 - 1.0, dy0 + 20.0, 158.0, ("nx", "ny", "py"), 36.0, 0.88)
    acc.add_box(MAT_WALNUT, dx0 + 2.0, dy1 - 20.0, 128.4, dx1 - 1.0, dy1 - 2.0, 158.0, ("nx", "ny", "py"), 36.0, 0.88)
    acc.add_box(MAT_CARVED_OAK, dx0, dy0, 158.0, dx1, dy1, 161.2, ("nx", "px", "ny", "py", "nz", "pz"), 40.0, 0.94)
    acc.add_box(MAT_CREAM, 224.0, -112.0, 161.3, 248.0, -80.0, 161.8, ("nx", "px", "ny", "py", "pz"), 32.0, 0.96)
    for mx_p, my_p in ((232.0, -100.0), (241.0, -90.0), (235.0, -86.0)):
        acc.add_cylinder(MAT_CARPET, (mx_p, my_p, 161.8), (mx_p, my_p, 163.6), 0.7, 0.3, segments=4, cap_top=True, smooth=False)
    acc.add_box(MAT_IRON, 232.0, -131.0, 161.3, 251.0, -114.0, 174.5, ("nx", "ny", "py", "pz"), 24.0, 0.86)
    for rz_d, ry_d in ((166.0, -126.0), (166.0, -119.0), (171.0, -122.5)):
        acc.add_cylinder(MAT_GOLD, (231.8, ry_d, rz_d), (230.9, ry_d, rz_d), 1.6, 1.4, segments=6, cap_top=True, smooth=False)
    acc.add_cylinder(MAT_IRON, (246.0, -128.0, 174.5), (244.0, -129.0, 206.0), 0.45, 0.25, segments=4, smooth=False)
    lx_m, ly_m = 238.0, -68.0
    acc.add_revolved(
        MAT_GOLD, lx_m, ly_m,
        [(4.2, 161.3), (1.1, 164.0), (0.9, 176.0)],
        segments=7, uv_scale=16.0, ao=0.96, smooth=True,
    )
    acc.add_revolved(
        MAT_ZSOLNAY_EOSIN, lx_m, ly_m,
        [(6.8, 175.0), (5.5, 178.2), (0.0, 181.2)],
        segments=8, uv_scale=20.0, ao=0.96, smooth=True,
    )
    acc.add_cylinder(MAT_GOLD, (lx_m, ly_m, 173.5), (lx_m, ly_m, 175.8), 1.4, 1.0, segments=4, cap_bot=True, smooth=False, unlit=True)
    _add_royal_chair(acc, 205.0, -96.0, 128.4, facing_yaw_deg=0.0, style="royal")

    # 3. Balcony-Doorway Binocular Tripod Stand beside South Balcony Doorway (-24, -236, 128.4)
    _add_binocular_tripod(acc, -24.0, -236.0, 128.4, aim_yaw_deg=-90.0, scale=0.95)

    # 4. Carved Curtain Valances & Sculpted Draped Crimson Velvet Side-Curtains Framing 2F Windows
    def _add_window_drapes(face: str, wall_pos: float, u0: float, u1: float, z0: float = 136.0, z1: float = 212.0):
        sgn = 1.0 if face in ("px", "py") else -1.0
        p_in0 = wall_pos + sgn * 0.7
        p_in1 = wall_pos + sgn * 5.2
        if face in ("px", "nx"):
            xa, xb = min(p_in0, p_in1), max(p_in0, p_in1)
            acc.add_box(MAT_GOLD, xa, u0 - 11.0, z1, xb, u1 + 11.0, z1 + 5.5, ("nx", "px", "ny", "py", "nz", "pz"), 28.0, 0.96)
        else:
            ya, yb = min(p_in0, p_in1), max(p_in0, p_in1)
            acc.add_box(MAT_GOLD, u0 - 11.0, ya, z1, u1 + 11.0, yb, z1 + 5.5, ("nx", "px", "ny", "py", "nz", "pz"), 28.0, 0.96)

        n_u = 3
        n_z = 4
        hint_v = np.array([sgn, 0.0, 0.0] if face in ("px", "nx") else [0.0, sgn, 0.0], dtype=np.float64)
        for side_idx, (cu0, cu1) in enumerate(((u0 - 10.5, u0 - 0.5), (u1 + 0.5, u1 + 10.5))):
            pos_g = np.empty(((n_z + 1) * (n_u + 1), 3), dtype=np.float64)
            nrm_g = np.empty(((n_z + 1) * (n_u + 1), 3), dtype=np.float64)
            uv_g  = np.empty(((n_z + 1) * (n_u + 1), 2), dtype=np.float32)
            idx = 0
            for iz in range(n_z + 1):
                tz = iz / float(n_z)
                z_cur = z0 + (z1 - z0) * tz
                pinch = 1.0 - 0.34 * math.exp(-((tz - 0.45) / 0.16) ** 2)
                for iu in range(n_u + 1):
                    tu = iu / float(n_u)
                    u_base = cu0 + (cu1 - cu0) * (tu * pinch if side_idx == 0 else 1.0 - (1.0 - tu) * pinch)
                    pleat = 1.6 + 2.2 * (0.5 + 0.5 * math.sin(tu * math.pi * 3.0))
                    dpleat = 0.25 * math.cos(tu * math.pi * 3.0)
                    if face in ("px", "nx"):
                        pos_g[idx] = (wall_pos + sgn * pleat, u_base, z_cur)
                        nv = np.array([sgn, -dpleat, 0.0], dtype=np.float64)
                    else:
                        pos_g[idx] = (u_base, wall_pos + sgn * pleat, z_cur)
                        nv = np.array([-dpleat, sgn, 0.0], dtype=np.float64)
                    nrm_g[idx] = nv / max(float(np.linalg.norm(nv)), 1e-9)
                    uv_g[idx] = (tu * 0.4, -tz * 2.0)
                    idx += 1
            tris_g = []
            st = n_u + 1
            for iz in range(n_z):
                for iu in range(n_u):
                    a = iz * st + iu
                    b = iz * st + iu + 1
                    c = (iz + 1) * st + iu + 1
                    d = (iz + 1) * st + iu
                    tris_g.append((a, b, c))
                    tris_g.append((a, c, d))
            acc.add_smooth_patch(
                MAT_CARPET, pos_g, nrm_g, uv_g, np.full(pos_g.shape[0], 0.90, np.float32),
                np.asarray(tris_g, dtype=np.int32),
            )

    _add_window_drapes("nx",  256.0,  -40.0,   40.0)
    _add_window_drapes("nx",  256.0, -208.0, -144.0)
    _add_window_drapes("nx",  256.0,  104.0,  168.0)
    _add_window_drapes("px", -192.0,   32.0,   96.0)
    _add_window_drapes("py", -256.0, -144.0,  -80.0)
    _add_window_drapes("ny",  192.0,  144.0,  208.0)

    # 5. Two Filled Floor-to-Ceiling 1943 Library Bookcases (cornice strictly inside room walls!)
    def _add_filled_bookcase(face: str, wall_pos: float, u0: float, u1: float, z_bot: float = 128.4, z_top: float = 216.0):
        sgn = 1.0 if face in ("px", "py") else -1.0
        d = 14.0
        p0 = wall_pos + sgn * 0.7
        p1 = wall_pos + sgn * d
        p1_corn = wall_pos + sgn * (d + 1.5)
        p_back_face = wall_pos + sgn * 2.2
        book_mats = (MAT_CARPET, MAT_WALNUT, MAT_ZSOLNAY_EOSIN, MAT_OCHRE, MAT_GOLD, MAT_DARK_OAK)

        if face in ("px", "nx"):
            xa, xb = min(p0, p1), max(p0, p1)
            xca, xcb = min(p0, p1_corn), max(p0, p1_corn)
            acc.add_box(MAT_WALNUT, min(p0, p_back_face), u0, z_bot, max(p0, p_back_face), u1, z_top, ("nx", "px"), 40.0, 0.80)
            acc.add_box(MAT_CARVED_OAK, xa, u0, z_bot, xb, u0 + 3.0, z_top, ("nx", "px", "ny", "py"), 32.0, 0.88)
            acc.add_box(MAT_CARVED_OAK, xa, u1 - 3.0, z_bot, xb, u1, z_top, ("nx", "px", "ny", "py"), 32.0, 0.88)
            acc.add_box(MAT_CARVED_OAK, xca, u0 - 1.5, z_top, xcb, u1 + 1.5, z_top + 4.0, ("nx", "px", "ny", "py", "nz", "pz"), 32.0, 0.92)
            for s_idx, zs in enumerate((132.0, 149.0, 166.0, 183.0, 200.0)):
                acc.add_box(MAT_CARVED_OAK, xa, u0 + 3.0, zs, xb, u1 - 3.0, zs + 2.0, ("nx", "px", "nz", "pz"), 32.0, 0.88)
                uc = u0 + 4.5
                bi = 0
                while uc + 7.0 < u1 - 3.5:
                    bw = 8.0 + ((s_idx * 7 + bi * 3) % 3) * 2.0
                    bh = 10.5 + ((s_idx * 5 + bi * 7) % 4) * 1.2
                    bd = 8.5 + ((s_idx + bi) % 3) * 1.0
                    bx_a, bx_b = min(p_back_face, p_back_face + sgn * bd), max(p_back_face, p_back_face + sgn * bd)
                    acc.add_box(book_mats[(s_idx * 3 + bi) % len(book_mats)], bx_a, uc, zs + 2.1, bx_b, min(u1 - 3.5, uc + bw), zs + 2.1 + bh, ("nx", "px", "ny", "py", "pz"), 20.0, 0.92)
                    uc += bw + 0.8
                    bi += 1
        else:
            ya, yb = min(p0, p1), max(p0, p1)
            yca, ycb = min(p0, p1_corn), max(p0, p1_corn)
            acc.add_box(MAT_WALNUT, u0, min(p0, p_back_face), z_bot, u1, max(p0, p_back_face), z_top, ("ny", "py"), 40.0, 0.80)
            acc.add_box(MAT_CARVED_OAK, u0, ya, z_bot, u0 + 3.0, yb, z_top, ("nx", "px", "ny", "py"), 32.0, 0.88)
            acc.add_box(MAT_CARVED_OAK, u1 - 3.0, ya, z_bot, u1, yb, z_top, ("nx", "px", "ny", "py"), 32.0, 0.88)
            acc.add_box(MAT_CARVED_OAK, u0 - 1.5, yca, z_top, u1 + 1.5, ycb, z_top + 4.0, ("nx", "px", "ny", "py", "nz", "pz"), 32.0, 0.92)
            for s_idx, zs in enumerate((132.0, 149.0, 166.0, 183.0, 200.0)):
                acc.add_box(MAT_CARVED_OAK, u0 + 3.0, ya, zs, u1 - 3.0, yb, zs + 2.0, ("ny", "py", "nz", "pz"), 32.0, 0.88)
                uc = u0 + 4.5
                bi = 0
                while uc + 7.0 < u1 - 3.5:
                    bw = 8.2 + ((s_idx * 5 + bi * 3) % 3) * 2.0
                    bh = 10.5 + ((s_idx * 7 + bi * 5) % 4) * 1.2
                    bd = 8.5 + ((s_idx + bi) % 3) * 1.0
                    by_a, by_b = min(p_back_face, p_back_face + sgn * bd), max(p_back_face, p_back_face + sgn * bd)
                    acc.add_box(book_mats[(s_idx * 2 + bi) % len(book_mats)], uc, by_a, zs + 2.1, min(u1 - 3.5, uc + bw), by_b, zs + 2.1 + bh, ("nx", "px", "ny", "py", "pz"), 20.0, 0.92)
                    uc += bw + 0.8
                    bi += 1

    _add_filled_bookcase("py", -256.0,  78.0, 134.0)  # South Wall Pier (between Balcony Door & Window)
    _add_filled_bookcase("nx",  256.0,  50.0,  94.0)  # East Wall Pier (between Sniper Window & North Window)

    return acc.emit_to(m)


# =============================================================================
# FUNCTION 3: build_main_tower_v19(m)  (Sector 2 — Halászbástya Északi Főtorony)
# =============================================================================

def build_main_tower_v19(m: CoD2MapBuilder) -> dict[str, int]:
    """
    Upgrades Halászbástya's Enterable Main Chieftain Tower (Sector 2, X[576..960], Y[1056..1344]):
      - Ground Hall (Z=64..192):
          * Swept 3D Romanesque diagonal stone groin-vault ceiling arches radiating from
            the central compound pier (768, 1196) to wall corbels + gilded keystone bosses
          * Fluted Neo-Romanesque base collar & foliate relief rings wrapping central pier
          * Carved stone stair newel column at stair foot (652, 1244) & top landing (864, 1244)
            + sloped wrought-iron handrail & decorative balusters along stair South edge
            (100% clear of QA stair walk (628,1212)->(628,1280)->(892,1280) & spawns!)
      - Upper Panoramic Lookout Gallery (Z=208..328):
          * Intersecting Neo-Romanesque stone groin-vault ceiling arches + central carved
            stone rosette crown boss & hanging medieval wrought-iron ring lantern
          * 1943 artillery/lookout binocular tripod & field stool beside clear East Danube embrasure
      - 6 Medieval wrought-iron wall torch sconces across Ground & Upper levels
    """
    acc = _InteriorMeshAccumulator(sector_id=2)

    rib_prof_sm = [(-3.8, -4.4), (3.8, -4.4), (4.4, 2.0), (-4.4, 2.0)]
    rib_prof_lg = [(-4.6, -5.0), (4.6, -5.0), (5.2, 2.2), (-5.2, 2.2)]

    # 3A. GROUND HALL RIBBED STONE GROIN-VAULT CEILING ARCHES (Z=158..190.8 < 192.0)
    ground_ribs = [
        (611.0, 1091.0, 749.0, 1177.0, 158.0, 188.4),
        (925.0, 1091.0, 787.0, 1177.0, 158.0, 188.4),
        (611.0, 1244.0, 749.0, 1215.0, 160.0, 188.4),
        (925.0, 1244.0, 787.0, 1215.0, 160.0, 188.4),
        (613.0, 1091.0, 613.0, 1244.0, 164.0, 188.4),
        (923.0, 1091.0, 923.0, 1244.0, 164.0, 188.4),
    ]
    for x0, y0, x1, y1, zs, za in ground_ribs:
        acc.add_arch_rib(MAT_TRIM, x0, y0, x1, y1, zs, za, rib_prof_sm, segs=7, power=0.82, uv_scale=44.0, ao=0.88)

    for bx, by in ((679.0, 1133.0), (857.0, 1133.0), (679.0, 1230.0), (857.0, 1230.0)):
        acc.add_revolved(
            MAT_STONE, bx, by,
            [(8.0, 191.2), (5.8, 188.2), (0.0, 185.8)],
            segments=7, uv_scale=24.0, ao=0.92, smooth=True,
        )
        acc.add_cylinder(MAT_GOLD, (bx, by, 185.6), (bx, by, 187.4), 2.5, 3.0, segments=5, cap_bot=True, smooth=False)

    for rz, rmaj, rmin, rmat in (
        ( 78.8, 17.6, 1.35, MAT_TRIM),
        (126.0, 16.4, 1.15, MAT_GOLD),
        (175.4, 18.2, 1.45, MAT_TRIM),
    ):
        acc.add_torus_ring(rmat, (768.0, 1196.0, rz), (1, 0, 0), (0, 1, 0), rmaj, rmin, seg_maj=10, seg_min=5, ao=0.93)

    # 3B. CARVED STONE STAIR NEWEL COLUMNS & WROUGHT-IRON HANDRAIL DETAILS
    acc.add_revolved(
        MAT_STONE, 652.0, 1244.0,
        [(6.8, 64.4), (5.0, 72.0), (4.6, 108.0), (6.2, 114.0), (0.0, 122.5)],
        segments=8, uv_scale=32.0, ao=0.92, smooth=True,
    )
    acc.add_torus_ring(MAT_GOLD, (652.0, 1244.0, 111.0), (1, 0, 0), (0, 1, 0), 5.6, 0.85, seg_maj=8, seg_min=5)

    acc.add_revolved(
        MAT_STONE, 864.0, 1244.0,
        [(6.4, 208.4), (4.8, 216.0), (4.4, 242.0), (6.0, 247.0), (0.0, 253.5)],
        segments=8, uv_scale=32.0, ao=0.94, smooth=True,
    )
    acc.add_torus_ring(MAT_GOLD, (864.0, 1244.0, 244.5), (1, 0, 0), (0, 1, 0), 5.4, 0.8, seg_maj=8, seg_min=5)

    rail_prof = [(-1.3, -1.1), (1.3, -1.1), (1.5, 0.9), (-1.5, 0.9)]
    acc.add_swept_profile(
        MAT_IRON,
        [(652.0, 1246.2, 102.0), (864.0, 1246.2, 244.0)],
        rail_prof, uv_scale=28.0, ao=0.86, cap_start=True, cap_end=True,
    )
    acc.add_swept_profile(
        MAT_IRON,
        [(652.0, 1246.2, 74.0), (864.0, 1246.2, 216.0)],
        [(-0.9, -0.8), (0.9, -0.8), (0.9, 0.8), (-0.9, 0.8)],
        uv_scale=28.0, ao=0.84,
    )
    for bi in range(1, 9):
        t = bi / 9.0
        bx = 652.0 + (864.0 - 652.0) * t
        bz_bot = 68.0 + (210.0 - 68.0) * t
        bz_top = 102.0 + (244.0 - 102.0) * t
        acc.add_cylinder(MAT_IRON, (bx, 1246.2, bz_bot), (bx, 1246.2, bz_top), 0.85, 0.85, segments=4, smooth=False)
        if bi % 2 == 0:
            acc.add_torus_ring(MAT_GOLD, (bx, 1246.2, 0.5 * (bz_bot + bz_top)), (1, 0, 0), (0, 0, 1), 2.8, 0.55, seg_maj=8, seg_min=5)

    # 3C. UPPER LOOKOUT GALLERY RIBBED GROIN-VAULT CEILING ARCHES (Z=290..326.8 < 328.0)
    upper_ribs = [
        (606.0, 1086.0, 930.0, 1314.0, 290.0, 324.4),
        (930.0, 1086.0, 606.0, 1314.0, 290.0, 324.4),
        (678.0, 1086.0, 678.0, 1314.0, 294.0, 324.4),
        (856.0, 1086.0, 856.0, 1314.0, 294.0, 324.4),
    ]
    for x0, y0, x1, y1, zs, za in upper_ribs:
        acc.add_arch_rib(MAT_TRIM, x0, y0, x1, y1, zs, za, rib_prof_lg, segs=8, power=0.80, uv_scale=48.0, ao=0.90)

    acc.add_revolved(
        MAT_STONE, 768.0, 1200.0,
        [(12.5, 327.0), (9.5, 323.0), (0.0, 319.4)],
        segments=8, uv_scale=28.0, ao=0.94, smooth=True,
    )
    acc.add_cylinder(MAT_IRON, (768.0, 1200.0, 319.5), (768.0, 1200.0, 294.0), 1.1, 1.1, segments=4, smooth=False)
    acc.add_torus_ring(MAT_IRON, (768.0, 1200.0, 294.0), (1, 0, 0), (0, 1, 0), 18.0, 1.4, seg_maj=12, seg_min=5, ao=0.86)
    for li in range(6):
        la = 2.0 * math.pi * li / 6.0
        lx, ly = 768.0 + 18.0 * math.cos(la), 1200.0 + 18.0 * math.sin(la)
        acc.add_cylinder(MAT_IRON, (768.0, 1200.0, 314.0), (lx, ly, 294.8), 0.55, 0.55, segments=4, smooth=False)
        acc.add_cylinder(MAT_GOLD, (lx, ly, 295.4), (lx, ly, 299.6), 1.2, 0.2, segments=4, smooth=False, unlit=True)

    # 3D. SIX MEDIEVAL WROUGHT-IRON WALL TORCH SCONCES (0.8u PROUD OF STONE WALLS)
    def _add_wall_torch(cx: float, cy: float, cz: float, face_dir: str):
        dmap = {"+x": (1, 0), "-x": (-1, 0), "+y": (0, 1), "-y": (0, -1)}
        nx, ny = dmap[face_dir]
        px = cx + nx * 0.8
        py = cy + ny * 0.8
        if nx != 0:
            acc.add_box(MAT_IRON, min(px, px + nx * 1.4), py - 3.6, cz - 8.5, max(px, px + nx * 1.4), py + 3.6, cz + 8.5, ("nx", "px", "ny", "py", "nz", "pz"), 20.0, 0.84)
        else:
            acc.add_box(MAT_IRON, px - 3.6, min(py, py + ny * 1.4), cz - 8.5, px + 3.6, max(py, py + ny * 1.4), cz + 8.5, ("nx", "px", "ny", "py", "nz", "pz"), 20.0, 0.84)
        bx, by = cx + nx * 7.8, cy + ny * 7.8
        acc.add_cylinder(MAT_IRON, (px + nx * 1.2, py + ny * 1.2, cz - 2.0), (bx, by, cz + 2.0), 0.9, 0.9, segments=4, smooth=False)
        acc.add_cylinder(MAT_IRON, (bx, by, cz - 6.0), (bx, by, cz + 8.5), 1.1, 3.6, segments=7, cap_bot=True, smooth=True)
        acc.add_torus_ring(MAT_GOLD, (bx, by, cz + 8.2), (1, 0, 0), (0, 1, 0), 3.6, 0.65, seg_maj=8, seg_min=5)
        acc.add_cylinder(MAT_GOLD, (bx, by, cz + 8.4), (bx, by, cz + 14.2), 2.4, 0.0, segments=4, smooth=False, unlit=True)

    _add_wall_torch(608.0, 1108.0, 126.0, "+x")
    _add_wall_torch(608.0, 1236.0, 126.0, "+x")
    _add_wall_torch(614.0, 1088.0, 126.0, "+y")
    _add_wall_torch(928.0, 1184.0, 126.0, "-x")
    _add_wall_torch(595.5, 1076.0, 274.0, "+x")
    _add_wall_torch(595.5, 1322.0, 274.0, "+x")

    # 3E. UPPER-FLOOR ARTILLERY/LOOKOUT BINOCULAR TRIPOD BESIDE EAST EMBRASURE
    _add_binocular_tripod(acc, 904.0, 1192.0, 208.4, aim_yaw_deg=0.0, scale=1.08)
    acc.add_box(MAT_DARK_OAK, 886.0, 1214.0, 208.4, 904.0, 1230.0, 222.0, ("nx", "px", "ny", "py", "pz"), 28.0, 0.88)
    acc.add_box(MAT_IRON,     885.5, 1214.0, 219.5, 904.5, 1230.0, 221.0, ("nx", "px", "ny", "py"), 16.0, 0.84)

    return acc.emit_to(m)


# =============================================================================
# FUNCTION 4: build_kazamata_v19(m)  (Sector 6 — Underground Budavári Kazamata)
# =============================================================================

def build_kazamata_v19(m: CoD2MapBuilder) -> dict[str, int]:
    """
    Upgrades the Underground Budavári Kazamata (Sector 6, X[-800..-448], Y[-416..+352], Z[-128..-16]):
      - 6 organic sculpted arched rock-vault ceiling ribs spanning between existing brick
        ribs & shoring frames (strictly Z in [-44 .. -17.0], all 3 stairways 100% clear!)
      - 6 glistening dark wet puddle inlays + side stone drainage channels (Z = -127.5, 0 Z-fight!)
      - 4 iron-barred subterranean side alcoves with Romanesque stone arches & iron bars
      - 3 safe alcove clusters of hooped oak wine barrels & strapped wooden ammo crates
        (with jumpable clip_player boxes Z[-128..-94] = 34u <= 36u!)
      - 5 hanging enameled industrial caged ceiling lamps along the vault spine (Z >= -38u)
      - 4 weathered 1943 "ÓVÓHELY / LÉGOLTALOM ->" directional signs (budavar_shelter_sign,
        0.8u proud of tunnel walls, upright clamped UVs)
    100% clear of HQ radio R3 (-624,0,-128), DM spawns (-624,-192,-124) & (-624,+224,-124),
    QA jump cover (-656,0)->(-716,0), and all 3 stairways (North, Mid Cellar, South)!
    """
    acc = _InteriorMeshAccumulator(sector_id=6)

    # 4A. SIX ORGANIC SCULPTED ARCHED ROCK-VAULT CEILING RIBS (Z in [-44 .. -17.0] < -16.0)
    rock_prof = [(-8.0, -4.6), (8.0, -4.6), (9.6, 2.0), (-9.6, 2.0)]
    vault_ys = (-296.0, -216.0, -96.0, -24.0, 138.0, 242.0)
    for idx_v, vy in enumerate(vault_ys):
        pts = []
        n_seg = 8
        for i in range(n_seg + 1):
            t = i / float(n_seg)
            px = -793.0 + 338.0 * t
            wob = 1.6 * math.sin(t * math.pi * 3.0 + idx_v * 1.1) * math.sin(t * math.pi)
            pz = -44.0 + 24.4 * (math.sin(t * math.pi) ** 0.72)
            pz = max(-44.0, min(-19.4, pz + wob * 0.35))
            pts.append((px, vy + wob * 1.3, pz))
        acc.add_swept_profile(MAT_ROCK, pts, rock_prof, uv_scale=64.0, ao=0.80, cap_start=True, cap_end=True)

        acc.add_box(MAT_STONE, -799.2, vy - 10.0, -48.0, -784.0, vy + 10.0, -40.0, ("px", "ny", "py", "nz"), 32.0, 0.82)
        acc.add_box(MAT_STONE, -464.0, vy - 10.0, -48.0, -448.8, vy + 10.0, -40.0, ("nx", "ny", "py", "nz"), 32.0, 0.82)

    for sy0, sy1 in ((-316.0, -266.0), (-246.0, -196.0), (-156.0, 4.0), (44.0, 90.0), (110.0, 156.0), (196.0, 292.0)):
        acc.add_box(MAT_ROCK, -630.0, sy0, -20.5, -618.0, sy1, -17.0, ("nx", "px", "ny", "py", "nz"), 48.0, 0.78)

    # 4B. GLISTENING DARK WET PUDDLE INLAYS & SIDE STONE DRAINAGE CHANNELS
    puddles = [
        (-542.0, -280.0, 30.0, 44.0, 0.3),
        (-706.0, -286.0, 26.0, 38.0, -0.4),
        (-706.0, -134.0, 28.0, 40.0, 0.2),
        (-548.0,   58.0, 28.0, 42.0, -0.2),
        (-702.0,  196.0, 26.0, 36.0, 0.5),
        (-544.0,  260.0, 30.0, 44.0, -0.3),
    ]
    for pcx, pcy, rx, ry, rot in puddles:
        n_p = 8
        cr, sr = math.cos(rot), math.sin(rot)
        rim_pts = []
        wat_pts = []
        for i in range(n_p):
            ang = 2.0 * math.pi * i / n_p
            wob = 1.0 + 0.18 * math.sin(3.0 * ang + pcx * 0.1) + 0.10 * math.cos(2.0 * ang)
            lx = rx * wob * math.cos(ang)
            ly = ry * wob * math.sin(ang)
            wx = pcx + lx * cr - ly * sr
            wy = pcy + lx * sr + ly * cr
            rim_pts.append((wx, wy, -127.55))
            wat_pts.append((pcx + 0.86 * (wx - pcx), pcy + 0.86 * (wy - pcy), -127.35))
        acc.add_poly(MAT_ROCK, rim_pts, uv_scale=48.0, ao=0.68, outward_hint=(0, 0, 1))
        acc.add_poly(MAT_WATER, wat_pts, uv_scale=64.0, ao=0.92, outward_hint=(0, 0, 1))

    drain_bays_w = [(-314.0, -270.0), (-240.0, -198.0), (-154.0, -40.0), (46.0, 86.0), (198.0, 248.0)]
    for by0, by1 in drain_bays_w:
        acc.add_box(MAT_STONE, -781.0, by0, -127.6, -777.5, by1, -126.7, ("nx", "px", "ny", "py", "pz"), 32.0, 0.84)
        acc.add_poly(MAT_WATER, [(-791.0, by0, -127.45), (-781.0, by0, -127.45), (-781.0, by1, -127.45), (-791.0, by1, -127.45)], 48.0, 0.88, (0, 0, 1))
    drain_bays_e = [(-314.0, -270.0), (-240.0, -198.0), (46.0, 86.0), (198.0, 290.0)]
    for by0, by1 in drain_bays_e:
        acc.add_box(MAT_STONE, -470.5, by0, -127.6, -467.0, by1, -126.7, ("nx", "px", "ny", "py", "pz"), 32.0, 0.84)
        acc.add_poly(MAT_WATER, [(-467.0, by0, -127.45), (-457.0, by0, -127.45), (-457.0, by1, -127.45), (-467.0, by1, -127.45)], 48.0, 0.88, (0, 0, 1))

    # 4C. FOUR IRON-BARRED SUBTERRANEAN SIDE ALCOVES
    def _add_barred_alcove(wall_x: float, cy: float, face_dir: str):
        sgn = 1.0 if face_dir == "px" else -1.0
        half_w = 18.0
        z_bot, z_spring, z_top = -113.4, -64.0, -48.0
        x_back = wall_x + sgn * 0.8
        x_bar  = wall_x + sgn * 3.8
        x_frm  = wall_x + sgn * 7.2
        xa, xb = min(x_back, x_frm), max(x_back, x_frm)

        acc.add_wall_panel(MAT_GLASS, face_dir, x_back, cy - half_w, cy + half_w, z_bot, z_spring + 12.0, ao=0.45)
        acc.add_box(MAT_STONE, xa, cy - half_w - 5.0, z_bot, xb, cy - half_w, z_spring, ("nx", "px", "ny", "py"), 36.0, 0.84)
        acc.add_box(MAT_STONE, xa, cy + half_w, z_bot, xb, cy + half_w + 5.0, z_spring, ("nx", "px", "ny", "py"), 36.0, 0.84)
        arch_pts = [
            (wall_x + sgn * 4.2, cy - (half_w + 2.5) * math.cos(math.pi * i / 6.0), z_spring + (z_top - z_spring) * math.sin(math.pi * i / 6.0))
            for i in range(7)
        ]
        acc.add_swept_profile(
            MAT_STONE, arch_pts,
            [(-3.2, -2.5), (3.2, -2.5), (3.2, 2.5), (-3.2, 2.5)],
            up_hint=(sgn, 0, 0), uv_scale=32.0, ao=0.86, cap_start=True, cap_end=True,
        )
        for bi in range(-2, 3):
            by_b = cy + bi * 7.2
            z_hi = z_spring + (z_top - z_spring - 1.5) * math.sqrt(max(0.0, 1.0 - (bi * 7.2 / (half_w + 1.0)) ** 2))
            acc.add_cylinder(MAT_IRON, (x_bar, by_b, z_bot), (x_bar, by_b, z_hi), 0.9, 0.9, segments=4, smooth=False)
        for hz in (-94.0, -70.0):
            acc.add_box(MAT_IRON, x_bar - 1.2, cy - half_w, hz, x_bar + 1.2, cy + half_w, hz + 2.2, ("nx", "px", "nz", "pz"), 20.0, 0.82)

    _add_barred_alcove(-800.0, -290.0, "px")
    _add_barred_alcove(-800.0,  136.0, "px")
    _add_barred_alcove(-448.0, -220.0, "nx")
    _add_barred_alcove(-448.0,  222.0, "nx")

    # 4D. CLUSTERED OAK WINE BARRELS & STRAPPED AMMO CRATES IN SAFE ALCOVES
    def _add_oak_wine_barrel(cx: float, cy: float, z0: float = -127.8, r_mid: float = 11.5, h: float = 33.5):
        r_end = r_mid * 0.80
        acc.add_revolved(
            MAT_CARVED_OAK, cx, cy,
            [(r_end, z0), (r_mid, z0 + h * 0.5), (r_end, z0 + h)],
            segments=8, uv_scale=32.0, ao=0.88, cap_top=True, smooth=True,
        )
        for frac, rh in ((0.12, r_end + 0.6), (0.50, r_mid + 0.35), (0.88, r_end + 0.6)):
            acc.add_torus_ring(MAT_IRON, (cx, cy, z0 + h * frac), (1, 0, 0), (0, 1, 0), rh, 0.55, seg_maj=8, seg_min=5, ao=0.82)

    def _add_ammo_crate(x0: float, y0: float, z0: float, sx: float, sy: float, sz: float):
        acc.add_box(MAT_DARK_OAK, x0, y0, z0, x0 + sx, y0 + sy, z0 + sz, ("nx", "px", "ny", "py", "pz"), 36.0, 0.88)
        for off in (2.5, sy - 4.5):
            acc.add_box(MAT_IRON, x0 - 0.5, y0 + off, z0, x0 + sx + 0.5, y0 + off + 2.0, z0 + sz + 0.4, ("nx", "px", "ny", "py", "pz"), 16.0, 0.84)

    _add_oak_wine_barrel(-474.0, -284.0)
    _add_oak_wine_barrel(-494.0, -296.0)
    _add_oak_wine_barrel(-475.0, -308.0)
    _add_ammo_crate(-504.0, -280.0, -127.8, 20.0, 14.0, 22.0)
    m.add_box(-506.0, -318.0, -128.0, -462.0, -266.0, -94.0, mat_all="clip_player", render=False, detail=True)

    _add_oak_wine_barrel(-774.0, 282.0)
    _add_oak_wine_barrel(-754.0, 272.0)
    _add_oak_wine_barrel(-774.0, 258.0)
    _add_ammo_crate(-764.0, 282.0, -127.8, 22.0, 14.0, 24.0)
    m.add_box(-786.0, 248.0, -128.0, -742.0, 296.0, -94.0, mat_all="clip_player", render=False, detail=True)

    _add_oak_wine_barrel(-474.0, 74.0)
    _add_oak_wine_barrel(-494.0, 60.0)
    _add_ammo_crate(-486.0, 44.0, -127.8, 22.0, 18.0, 24.0)
    m.add_box(-506.0, 44.0, -128.0, -462.0, 86.0, -94.0, mat_all="clip_player", render=False, detail=True)

    # 4E. FIVE HANGING ENAMELED INDUSTRIAL CAGED CEILING LAMPS (Z = -38..-17.0)
    for ly_l in (-296.0, -136.0, -24.0, 138.0, 256.0):
        lx_l = -624.0
        acc.add_cylinder(MAT_IRON, (lx_l, ly_l, -17.0), (lx_l, ly_l, -29.0), 0.85, 0.85, segments=4, smooth=False)
        acc.add_revolved(
            MAT_ZSOLNAY_EOSIN, lx_l, ly_l,
            [(9.2, -33.0), (5.8, -30.2), (1.8, -27.6)],
            segments=8, uv_scale=24.0, ao=0.90, smooth=True,
        )
        acc.add_revolved(
            MAT_GOLD, lx_l, ly_l,
            [(2.0, -33.0), (1.8, -35.8), (0.0, -37.4)],
            segments=5, uv_scale=12.0, ao=1.0, smooth=False, unlit=True,
        )
        acc.add_torus_ring(MAT_IRON, (lx_l, ly_l, -36.8), (1, 0, 0), (0, 1, 0), 3.4, 0.45, seg_maj=8, seg_min=5)
        for ci in range(4):
            ca = math.radians(ci * 90.0)
            acc.add_cylinder(
                MAT_IRON,
                (lx_l + 3.4 * math.cos(ca), ly_l + 3.4 * math.sin(ca), -32.8),
                (lx_l + 3.4 * math.cos(ca), ly_l + 3.4 * math.sin(ca), -37.2),
                0.35, 0.35, segments=4, smooth=False,
            )

    # -------------------------------------------------------------------------
    # 4F. FOUR WEATHERED 1943 "ÓVÓHELY / LÉGOLTALOM ->" DIRECTIONAL SIGNS
    #     Using budavar_shelter_sign on 0.6u-thick iron backing frames proud of walls
    #     (sign face >= 1.1u off structural X=-800 / X=-448 walls -> ZERO Z-fighting!).
    # -------------------------------------------------------------------------
    shelter_signs = [
        # (wall_x, face_dir, y0, y1, z0, z1)
        (-800.0, "px",  194.0,  226.0, -68.0, -48.0),  # West wall near North Stair
        (-448.0, "nx", -158.0, -130.0, -68.0, -48.0),  # East wall beside Mid Cellar Stair
        (-800.0, "px", -124.0,  -92.0, -68.0, -48.0),  # West wall facing Mid Cellar Stair
        (-448.0, "nx", -394.0, -362.0, -68.0, -48.0),  # East wall near South Hunyadi Stair
    ]
    for wx, fdir, y0, y1, z0, z1 in shelter_signs:
        sgn = 1.0 if fdir == "px" else -1.0
        xb0 = wx + sgn * 0.5
        xb1 = wx + sgn * 1.2
        xs  = wx + sgn * 1.4
        acc.add_box(MAT_IRON, min(xb0, xb1), y0 - 1.2, z0 - 1.2, max(xb0, xb1), y1 + 1.2, z1 + 1.2, ("nx", "px", "ny", "py", "nz", "pz"), 24.0, 0.84)
        acc.add_wall_panel(MAT_SHELTER_SIGN, fdir, xs, y0, y1, z0, z1, uv_rect=(0.01, 0.01, 0.99, 0.99), ao=0.96)

    return acc.emit_to(m)


# =============================================================================
# BUILT-IN SELF-TEST & FULL GEOMETRY + PLAYABILITY VERIFICATION
# =============================================================================

def _verify_smooth_meshes(meshes: Sequence[SmoothMesh]) -> dict[str, object]:
    total_v = 0
    total_t = 0
    slivers = 0
    folds = 0
    bad_lm = 0
    bad_nrm = 0
    bmin = np.array([1e9, 1e9, 1e9], dtype=np.float64)
    bmax = np.array([-1e9, -1e9, -1e9], dtype=np.float64)
    mats = set()

    for sm in meshes:
        mats.add(sm.material)
        V = sm.positions.astype(np.float64)
        N = sm.normals.astype(np.float64)
        T = sm.tris
        LM = sm.lm_uvs_norm
        total_v += V.shape[0]
        total_t += T.shape[0]
        if V.shape[0] > 0:
            bmin = np.minimum(bmin, V.min(axis=0))
            bmax = np.maximum(bmax, V.max(axis=0))
        if LM.shape[0] > 0:
            if float(LM.min()) < 0.0 or float(LM.max()) > 1.0 or not np.isfinite(LM).all():
                bad_lm += 1
        nlen = np.linalg.norm(N, axis=1)
        if not np.isfinite(N).all() or np.any(np.abs(nlen - 1.0) > 0.02):
            bad_nrm += 1
        if T.shape[0] > 0:
            cr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
            cr2 = np.sum(cr * cr, axis=1)
            slivers += int(np.sum(cr2 < 4.0e-3))
            fold_mask = np.zeros(T.shape[0], dtype=bool)
            for k in range(3):
                fold_mask |= (np.sum(cr * N[T[:, k]], axis=1) <= 0.0)
            folds += int(np.sum(fold_mask))

    return {
        "verts": total_v,
        "tris": total_t,
        "meshes": len(meshes),
        "slivers": slivers,
        "folds": folds,
        "bad_lm": bad_lm,
        "bad_nrm": bad_nrm,
        "bmin": tuple(round(float(x), 1) for x in bmin),
        "bmax": tuple(round(float(x), 1) for x in bmax),
        "materials": sorted(mats),
    }


if __name__ == "__main__":
    import sys

    builders = [
        ("1. Szent István-terem (Sector 5)", build_szent_istvan_hall_v19),
        ("2. Tárnok u. Baroque House (Sector 1)", build_tarnok_house_v19),
        ("3. Halászbástya Main Tower (Sector 2)", build_main_tower_v19),
        ("4. Budavári Kazamata (Sector 6)", build_kazamata_v19),
    ]

    grand_v = 0
    grand_t = 0
    grand_m = 0
    grand_slivers = 0
    grand_folds = 0
    all_mats = set()

    print("=" * 78)
    print("mp_budavar v1.9 Sculpted Interiors Self-Test & Geometry Oracle")
    print("=" * 78)
    for label, fn in builders:
        dummy = CoD2MapBuilder("v19_selftest")
        fn(dummy)
        rep = _verify_smooth_meshes(dummy.smooth_meshes)
        grand_v += rep["verts"]
        grand_t += rep["tris"]
        grand_m += rep["meshes"]
        grand_slivers += rep["slivers"]
        grand_folds += rep["folds"]
        all_mats.update(rep["materials"])
        print(
            f"{label}:\n"
            f"  Verts={rep['verts']:,} | Tris={rep['tris']:,} | SmoothMeshes={rep['meshes']} | "
            f"Slivers={rep['slivers']} | Folds={rep['folds']} | BadLM={rep['bad_lm']} | BadNrm={rep['bad_nrm']}\n"
            f"  BBox: {rep['bmin']} .. {rep['bmax']}\n"
            f"  Clip brushes added: {len(dummy.world_brushes)}"
        )

    bust_v, _, bust_t, _ = _get_king_st_stephen_bust_mesh()
    print("-" * 78)
    print(f"SDF King St. Stephen Bust: {bust_v.shape[0]:,} verts, {bust_t.shape[0]:,} tris")
    print(
        f"GRAND TOTAL: {grand_v:,} / 30,000 verts ({100.0 * grand_v / 30000.0:.1f}%), "
        f"{grand_t:,} tris, {grand_m} SmoothMeshes, "
        f"{grand_slivers} slivers, {grand_folds} folds"
    )
    print(f"Unique materials ({len(all_mats)}): {', '.join(sorted(all_mats))}")

    # Full-world collision & playability regression check against real mp_budavar + cod2_qa_audit!
    print("-" * 78)
    print("Running full mp_budavar playability & Zero-Z-Fight regression check...")
    from budavar_world_builder import build_mp_budavar
    from cod2_qa_audit import audit_playability_and_spawns, audit_zero_z_fighting

    m_full = build_mp_budavar()
    build_szent_istvan_hall_v19(m_full)
    build_tarnok_house_v19(m_full)
    build_main_tower_v19(m_full)
    build_kazamata_v19(m_full)

    z_up, z_leg, _ = audit_zero_z_fighting(m_full)
    p_errs, p_info = audit_playability_and_spawns(m_full)
    print(f"Z-Fight errors (brush faces): {len(z_up)} upgraded, {len(z_leg)} legacy")
    print(f"Playability check: {p_info}")
    if p_errs:
        for e in p_errs:
            print("  [PLAYABILITY ERROR]", e)

    ok_all = (
        grand_v <= 30000
        and grand_slivers == 0
        and grand_folds == 0
        and len(z_up) == 0
        and len(p_errs) == 0
    )
    print("=" * 78)
    print("SELF-TEST RESULT:", "PASS" if ok_all else "FAIL")
    print("=" * 78)
    sys.exit(0 if ok_all else 1)
