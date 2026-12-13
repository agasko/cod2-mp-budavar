#!/usr/bin/python3
"""
1943 Budapest Living City Exterior Detailing Module for mp_budavar (CoD2 1.3)
=============================================================================
Exports `build_exterior_1943_living_city(m: CoD2MapBuilder) -> dict[str, int]`
bringing Sectors 1-5 exteriors to life with historically grounded 1943 Buda Castle
vegetation, street furniture, architectural weathering, and refined Flak 88 details.

STRICT ENGINEERING GUARANTEES:
- Total SmoothMesh vertices STRICTLY <= 32,000 across the entire module.
- 100% consistent outward CCW winding (converted to CW in LUMP_DRAWINDICES by compiler).
- Zero slivers (|cross|^2 >= 5.0e-3 > 4.0e-3), zero vertex-normal folds.
- Zero Z-fighting: all wall/floor attachments offset >= 0.45-1.0u proud of existing
  structural/detail geometry (bottom faces omitted on flat ground decals/manholes).
- Zero gameplay/collision regressions:
    * All foliage canopies (Z >= floor + 94u), vines, awnings, signs, window boxes,
      gutters, manholes, wheel-guards, window tape, moss strips, soot rings, and
      Flak 88 micro-details are collide=False SmoothMeshes.
    * All new solid clip_player boxes (4 tree trunks, 1 Litfassaule, 10 streetlamps)
      are strictly >= 56u clear of EVERY spawn, doorway, stair path, HQ radio,
      CTF flag, existing prop_streetlamp_off, and all 29 jump-ledge probes!
- ONLY verified budavar_* materials (existing iwi_material_builder.py assets + the
  8 new v1.9 materials).

DELIVERABLES:
  1. Organic 3D Vegetation (Sectors 1-5):
     - 4 sculpted Buda Chestnut & Linden trees (gnarled root-flared trunks, bifurcating
       branches, multi-lobe organic foliage crowns, stone tree-pit curbs)
     - 16 cascading Virginia creeper (vadszolo) vine drapes on Fisherman's Bastion,
       Turul Terrace ramparts, Habsburg Gate piers & Palace Courtyard facades
     - 13 carved oak geranium window boxes (muskatlis ablakladak) on Tarnok u. Baroque
       windows + 8 Neo-Baroque carved stone flower urn-planters
  2. Authentic 1943 Buda Street Furniture & Architecture:
     - 10 custom 3D wrought-iron Buda gas streetlamps (fluted cast-iron base, tapered
       column, twin S-scroll arms, hexagonal glazed lantern cage + warm unlit mantle
       + copper-patina hood + brass finial), strictly disjoint from prop_streetlamp_off
     - Iconic cylindrical Budapest Hirdetooszlop (Litfassaule) at Tarnok u. /
       Szentharomsag ter junction with seamless cylindrical poster UVs, copper dome & finial
     - 3 vintage striped cafe awnings (scalloped valance + iron rods), ornate wrought-iron
       hanging Ruszwurm shop signs & 2 air-raid shelter enamel plaques
     - Patinated copper rain gutters & swan-neck downspouts, 9 cast-iron manhole covers,
       10 carved stone gateway wheel-guards (kerekvetok), 8 air-raid criss-cross anti-shatter
       window tapes, rampart moss/weathering base strips & charred Kubelwagen soot ring
  3. Refined Flak 88 Details (Hunyadi Courtyard at (416, -640, 0)):
     - Swept angled steel gun shield cheek wings, brow cowl, rivets & sight hood
     - Tapered cylindrical barrel sleeve + perforated 4-baffle Flak 88 muzzle brake
     - Twin gleaming brass recoil recuperator cylinders, breech block & gunner seat
     - 3 slatted wicker/oak 88mm ammo baskets + 14 scattered gleaming brass shell casings
"""
from __future__ import annotations

import math
from typing import Optional, Sequence

import numpy as np

from d3dbsp_compiler import CoD2MapBuilder, SmoothMesh, resolve_material

# =============================================================================
# VERIFIED BUDAVAR_* MATERIALS (existing iwi_material_builder + 8 new v1.9)
# =============================================================================
# New v1.9 living-city materials
MAT_IVY         = "budavar_foliage_ivy"
MAT_BARK        = "budavar_foliage_bark"
MAT_GERANIUM    = "budavar_geranium_box"
MAT_RUSZWURM    = "budavar_ruszwurm_sign"
MAT_LITFAS      = "budavar_litfas_poster"
MAT_AWNING      = "budavar_awning_stripe"
MAT_EOSIN       = "budavar_zsolnay_eosin"
MAT_SHELTER     = "budavar_shelter_sign"

# Existing verified materials from iwi_material_builder.py
MAT_IRON        = "budavar_wrought_iron"
MAT_BRONZE      = "budavar_bronze_patina"
MAT_COPPER      = "budavar_copper_slate"
MAT_GOLD        = "budavar_church_gold"
MAT_OAK         = "budavar_church_carved_oak"
MAT_DARK_OAK    = "budavar_dark_oak"
MAT_STONE       = "budavar_soskut_stone"
MAT_TRIM        = "budavar_trim_limestone"
MAT_CREAM       = "budavar_baroque_cream"
MAT_GRASS       = "budavar_park_grass"
MAT_SOOT_ROCK   = "budavar_cliff_rock"
MAT_GLASS_DARK  = "budavar_window_dark"

VERIFIED_LIVING_CITY_MATS = {
    MAT_IVY, MAT_BARK, MAT_GERANIUM, MAT_RUSZWURM, MAT_LITFAS, MAT_AWNING,
    MAT_EOSIN, MAT_SHELTER, MAT_IRON, MAT_BRONZE, MAT_COPPER, MAT_GOLD,
    MAT_OAK, MAT_DARK_OAK, MAT_STONE, MAT_TRIM, MAT_CREAM, MAT_GRASS,
    MAT_SOOT_ROCK, MAT_GLASS_DARK,
}


# =============================================================================
# 1. PROCEDURAL SMOOTHMESH ACCUMULATOR (4x4 DIRECTIONAL + AO SUB-ATLAS)
# =============================================================================

class _ExteriorMeshAccumulator:
    """
    Accumulates organic & micro-architectural 3D geometry keyed by (material, unlit),
    enforcing outward CCW winding, non-degeneracy (|cross|^2 >= 5e-3), zero vertex-normal
    folds, 4x4 directional + AO lightmap UV sub-atlas in [0.045, 0.955]^2, attribute-
    preserving vertex welding, and auto-chunking (V <= 8200, T <= 7600) for CoD2 1.3.
    """

    MAX_CHUNK_VERTS = 8200
    MAX_CHUNK_TRIS  = 7600
    MIN_CROSS_SQ    = 5.0e-3

    def __init__(self, sector_id: int = 1):
        self.sector_id = sector_id
        self._batches: dict[
            tuple[str, bool],
            list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]],
        ] = {}

    @staticmethod
    def _select_cell_6(fn: np.ndarray, ao_mean: float) -> tuple[int, int]:
        """Maps surface normal + AO to a 3x2 (6-cluster) lightmap sub-atlas (Skill Rule 11)."""
        nx, ny, nz = float(fn[0]), float(fn[1]), float(fn[2])
        if ao_mean < 0.64:
            return (2, 1)  # Deep shaded cavity / underside / soot
        if nz > 0.62:
            return (0, 1)  # Upper sunlit hemisphere (+Z)
        if nz < -0.52:
            return (1, 1)  # Underside / soffit (-Z)
        # 4 Cardinal horizontal quadrants (+X/+Y -> sunlit, -X/+Y, -X/-Y, +X/-Y)
        if abs(nx) >= abs(ny):
            return (0, 0) if nx >= 0.0 else (1, 0)
        return (2, 0) if ny >= 0.0 else (1, 1)

    @staticmethod
    def _cell_bounds(ci: int, cj: int) -> tuple[float, float, float, float]:
        # 3 columns (ci in 0..2) x 2 rows (cj in 0..1) inside [0.04, 0.96]^2
        step_u = 0.92 / 3.0
        step_v = 0.92 / 2.0
        pad = 0.025
        return (
            0.04 + ci * step_u + pad,
            0.04 + (ci + 1) * step_u - pad,
            0.04 + cj * step_v + pad,
            0.04 + (cj + 1) * step_v - pad,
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
        color_rgb: tuple[int, int, int] | Sequence[tuple[int, int, int]] = (255, 255, 255),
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
        if isinstance(color_rgb[0], (int, float)):
            col_arr = np.repeat(
                np.array([[int(color_rgb[0]), int(color_rgb[1]), int(color_rgb[2]), 255]], dtype=np.uint8),
                n_v, axis=0,
            )
        else:
            col_arr = np.array([[int(c[0]), int(c[1]), int(c[2]), 255] for c in color_rgb], dtype=np.uint8)
        uv_in = np.asarray(explicit_uvs, dtype=np.float32) if explicit_uvs is not None else None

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
                col_arr = col_arr[::-1].copy()
                if uv_in is not None:
                    uv_in = uv_in[::-1].copy()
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
        if uv_in is not None:
            uvs = uv_in
        else:
            inv_sc = 1.0 / max(1.0, float(uv_scale))
            uvs = np.stack([pu * inv_sc, -pv * inv_sc], axis=1).astype(np.float32)

        ci, cj = self._select_cell_6(fn, float(np.mean(ao_arr)))
        u0, u1, v0, v1 = self._cell_bounds(ci, cj)
        du = max(1e-3, float(pu.max() - pu.min()))
        dv = max(1e-3, float(pv.max() - pv.min()))
        lu = u0 + ((pu - pu.min()) / du) * (u1 - u0)
        lv = v0 + ((pv - pv.min()) / dv) * (v1 - v0)
        lmuvs = np.stack([lu, lv], axis=1).astype(np.float32)

        nrms = np.repeat(fn[None, :].astype(np.float32), n_v, axis=0)
        self._batches.setdefault((material, bool(unlit)), []).append(
            (arr.astype(np.float32), nrms, uvs, lmuvs, ao_arr, col_arr, np.asarray(valid_tris, dtype=np.int32))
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
        colors: Optional[np.ndarray] = None,
    ) -> None:
        if tris.shape[0] == 0:
            return
        pos64 = np.asarray(positions, dtype=np.float64)
        nrm64 = np.asarray(normals, dtype=np.float64)
        nrm64 = nrm64 / np.maximum(np.linalg.norm(nrm64, axis=1, keepdims=True), 1e-9)
        uv_a = np.asarray(uvs, dtype=np.float32)
        ao_a = np.asarray(ao, dtype=np.float32)
        col_a = (
            np.asarray(colors, dtype=np.uint8)
            if colors is not None
            else np.full((pos64.shape[0], 4), 255, dtype=np.uint8)
        )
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
            ok &= np.sum(cr * nrm64[t_a[:, k]], axis=1) > 1e-4
        t_a = t_a[ok]
        if t_a.shape[0] == 0:
            return

        fn_m = nrm64[t_a[:, 0]] + nrm64[t_a[:, 1]] + nrm64[t_a[:, 2]]
        fn_m /= np.maximum(np.linalg.norm(fn_m, axis=1, keepdims=True), 1e-9)
        ao_m = (ao_a[t_a[:, 0]] + ao_a[t_a[:, 1]] + ao_a[t_a[:, 2]]) / 3.0

        buckets: dict[tuple[int, int], list[int]] = {}
        for ti in range(t_a.shape[0]):
            c_key = self._select_cell_6(fn_m[ti], float(ao_m[ti]))
            buckets.setdefault(c_key, []).append(ti)

        for (ci, cj), t_list in buckets.items():
            sub_t = t_a[np.asarray(t_list, dtype=np.int32)]
            used, inv = np.unique(sub_t.ravel(), return_inverse=True)
            sub_tl = inv.reshape(-1, 3).astype(np.int32)
            sub_p = pos64[used]
            sub_n = nrm64[used].astype(np.float32)
            sub_uv = uv_a[used]
            sub_ao = ao_a[used]
            sub_col = col_a[used]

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
                (sub_p.astype(np.float32), sub_n, sub_uv, sub_lm, sub_ao, sub_col, sub_tl)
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
        color_rgb: tuple[int, int, int] = (255, 255, 255),
    ) -> None:
        if x1 <= x0 + 0.05 or y1 <= y0 + 0.05 or z1 <= z0 + 0.05:
            return
        fset = set(faces)
        if "nx" in fset:
            self.add_poly(material, [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], uv_scale, ao, (-1, 0, 0), unlit, color_rgb=color_rgb)
        if "px" in fset:
            self.add_poly(material, [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], uv_scale, ao, (1, 0, 0), unlit, color_rgb=color_rgb)
        if "ny" in fset:
            self.add_poly(material, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], uv_scale, ao, (0, -1, 0), unlit, color_rgb=color_rgb)
        if "py" in fset:
            self.add_poly(material, [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], uv_scale, ao, (0, 1, 0), unlit, color_rgb=color_rgb)
        if "nz" in fset:
            self.add_poly(material, [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], uv_scale, ao * 0.88, (0, 0, -1), unlit, color_rgb=color_rgb)
        if "pz" in fset:
            self.add_poly(material, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], uv_scale, min(1.0, ao * 1.04), (0, 0, 1), unlit, color_rgb=color_rgb)

    def add_cylinder(
        self,
        material: str,
        p0: tuple[float, float, float] | np.ndarray,
        p1: tuple[float, float, float] | np.ndarray,
        r0: float,
        r1: float,
        segments: int = 10,
        uv_scale: float = 48.0,
        ao: float = 0.92,
        cap_bot: bool = False,
        cap_top: bool = False,
        smooth: bool = True,
        unlit: bool = False,
        phi0_deg: float = 0.0,
        wrap_u_once: bool = False,
        v_range: Optional[tuple[float, float]] = None,
        color_rgb: tuple[int, int, int] = (255, 255, 255),
    ) -> None:
        """Tapered cylinder/frustum between p0 -> p1. wrap_u_once maps u in [0,1] seamlessly around circumference."""
        a = np.asarray(p0, dtype=np.float64)
        b = np.asarray(p1, dtype=np.float64)
        axis = b - a
        h = float(np.linalg.norm(axis))
        if h < 0.25 or (r0 < 0.15 and r1 < 0.15):
            return
        uz = axis / h
        ref = np.array([0.0, 0.0, 1.0]) if abs(uz[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        ux = np.cross(ref, uz)
        ux /= max(float(np.linalg.norm(ux)), 1e-9)
        uy = np.cross(uz, ux)

        n = max(4, int(segments))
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

        if not smooth or n < 6:
            v_bot, v_top = v_range if v_range is not None else (h / max(1.0, uv_scale), 0.0)
            circ = 2.0 * math.pi * max(0.5 * (r0 + r1), 1.0)
            u_span = 1.0 if wrap_u_once else (circ / max(1.0, uv_scale))
            for i in range(n):
                u_a = u_span * (i / n)
                u_b = u_span * ((i + 1) / n)
                out_h = 0.5 * (rad_dirs[i] + rad_dirs[i + 1])
                if r0 < 0.15:
                    self.add_poly(material, [a, ring1[i + 1], ring1[i]], uv_scale, ao, out_h, unlit,
                                  explicit_uvs=[(0.5 * (u_a + u_b), v_bot), (u_b, v_top), (u_a, v_top)], color_rgb=color_rgb)
                elif r1 < 0.15:
                    self.add_poly(material, [ring0[i], ring0[i + 1], b], uv_scale, ao, out_h, unlit,
                                  explicit_uvs=[(u_a, v_bot), (u_b, v_bot), (0.5 * (u_a + u_b), v_top)], color_rgb=color_rgb)
                else:
                    self.add_poly(material, [ring0[i], ring0[i + 1], ring1[i + 1], ring1[i]], uv_scale, ao, out_h, unlit,
                                  explicit_uvs=[(u_a, v_bot), (u_b, v_bot), (u_b, v_top), (u_a, v_top)], color_rgb=color_rgb)
        else:
            nrm_ring = mr * rad_dirs + mz * uz[None, :]
            nrm_ring /= np.maximum(np.linalg.norm(nrm_ring, axis=1, keepdims=True), 1e-9)
            circ = 2.0 * math.pi * max(0.5 * (r0 + r1), 1.0)
            u_span = 1.0 if wrap_u_once else (circ / max(1.0, uv_scale))
            u_vals = np.linspace(0.0, u_span, n + 1, dtype=np.float32)
            v_bot, v_top = v_range if v_range is not None else (h / max(1.0, uv_scale), 0.0)

            pos = np.vstack([ring0, ring1]).astype(np.float64)
            nrm = np.vstack([nrm_ring, nrm_ring]).astype(np.float64)
            uvs = np.vstack([
                np.stack([u_vals, np.full(n + 1, v_bot, dtype=np.float32)], axis=1),
                np.stack([u_vals, np.full(n + 1, v_top, dtype=np.float32)], axis=1),
            ])
            ao_v = np.full(pos.shape[0], float(ao), dtype=np.float32)
            cols = np.repeat(np.array([[color_rgb[0], color_rgb[1], color_rgb[2], 255]], dtype=np.uint8), pos.shape[0], axis=0)
            tris = []
            for i in range(n):
                i0, i1 = i, i + 1
                j0, j1 = (n + 1) + i, (n + 1) + i + 1
                if r0 >= 0.15:
                    tris.append((i0, i1, j1))
                if r1 >= 0.15:
                    tris.append((i0, j1, j0))
            if tris:
                self.add_smooth_patch(material, pos, nrm, uvs, ao_v, np.asarray(tris, dtype=np.int32), unlit=unlit, colors=cols)

        if cap_bot and r0 >= 0.35:
            self.add_poly(material, list(reversed(ring0[:-1])), uv_scale, ao * 0.86, -uz, unlit, color_rgb=color_rgb)
        if cap_top and r1 >= 0.35:
            self.add_poly(material, list(ring1[:-1]), uv_scale, min(1.0, ao * 1.04), uz, unlit, color_rgb=color_rgb)

    def add_lathe(
        self,
        material: str,
        cx: float, cy: float,
        profile_rz: Sequence[tuple[float, float]],
        segments: int = 10,
        uv_scale: float = 40.0,
        ao: float = 0.92,
        cap_bottom: bool = False,
        cap_top: bool = False,
        smooth: bool = True,
        unlit: bool = False,
        phi0_deg: float = 0.0,
        color_rgb: tuple[int, int, int] = (255, 255, 255),
    ) -> None:
        prof = list(profile_rz)
        n_prof = len(prof)
        if n_prof < 2:
            return

        if smooth and segments >= 6:
            # Split into continuous smooth runs whenever a sharp ledge/creased corner occurs (>50 deg)
            n = int(segments)
            ph0 = math.radians(phi0_deg)
            angs = np.linspace(ph0, ph0 + 2.0 * math.pi, n + 1)
            ca, sa = np.cos(angs), np.sin(angs)
            rad_xy = np.stack([ca, sa, np.zeros_like(ca)], axis=1)  # (n+1, 3)

            # Build per-segment radial/vertical normals
            seg_n = []
            for j in range(n_prof - 1):
                dr = prof[j + 1][0] - prof[j][0]
                dz = prof[j + 1][1] - prof[j][1]
                ln = math.hypot(dr, dz)
                if ln < 0.15:
                    seg_n.append(None)
                else:
                    # Outward normal in (r, z) plane: (dz/ln, -dr/ln)
                    seg_n.append((dz / ln, -dr / ln))

            # Group consecutive smooth-compatible segments into unified multi-ring patches
            runs: list[list[int]] = []
            cur_run: list[int] = []
            for j in range(n_prof - 1):
                sn = seg_n[j]
                if sn is None:
                    if cur_run:
                        runs.append(cur_run)
                        cur_run = []
                    continue
                if not cur_run:
                    cur_run = [j]
                else:
                    prev_sn = seg_n[cur_run[-1]]
                    dot_s = prev_sn[0] * sn[0] + prev_sn[1] * sn[1]
                    if dot_s >= 0.62:  # <= ~51 deg crease -> weld smoothly!
                        cur_run.append(j)
                    else:
                        runs.append(cur_run)
                        cur_run = [j]
            if cur_run:
                runs.append(cur_run)

            for run in runs:
                ring_indices = [run[0]] + [s + 1 for s in run]
                m_rings = len(ring_indices)
                pos_rows = []
                nrm_rows = []
                uv_rows = []
                v_acc = 0.0
                for ri_loc, p_idx in enumerate(ring_indices):
                    r_v, z_v = prof[p_idx]
                    if ri_loc > 0:
                        pr, pz = prof[ring_indices[ri_loc - 1]]
                        v_acc += math.hypot(r_v - pr, z_v - pz) / max(1.0, uv_scale)
                    ring_p = np.column_stack([
                        cx + r_v * ca,
                        cy + r_v * sa,
                        np.full(n + 1, z_v, dtype=np.float64),
                    ])
                    # Average adjacent segment normals within this run
                    nr_s, nz_s = 0.0, 0.0
                    if ri_loc > 0:
                        sn_prev = seg_n[run[ri_loc - 1]]
                        nr_s += sn_prev[0]
                        nz_s += sn_prev[1]
                    if ri_loc < m_rings - 1:
                        sn_next = seg_n[run[ri_loc]]
                        nr_s += sn_next[0]
                        nz_s += sn_next[1]
                    nln = max(1e-9, math.hypot(nr_s, nz_s))
                    nr_s /= nln
                    nz_s /= nln
                    ring_n = nr_s * rad_xy + np.array([0.0, 0.0, nz_s])[None, :]
                    circ = 2.0 * math.pi * max(r_v, 1.0)
                    u_vals = np.linspace(0.0, circ / max(1.0, uv_scale), n + 1, dtype=np.float32)
                    ring_uv = np.stack([u_vals, np.full(n + 1, -v_acc, dtype=np.float32)], axis=1)
                    pos_rows.append(ring_p)
                    nrm_rows.append(ring_n)
                    uv_rows.append(ring_uv)

                pos_all = np.vstack(pos_rows)
                nrm_all = np.vstack(nrm_rows)
                uv_all = np.vstack(uv_rows)
                stride = n + 1
                tris = []
                for r_loc in range(m_rings - 1):
                    r0_v = prof[ring_indices[r_loc]][0]
                    r1_v = prof[ring_indices[r_loc + 1]][0]
                    base0 = r_loc * stride
                    base1 = (r_loc + 1) * stride
                    for i in range(n):
                        if r0_v >= 0.15:
                            tris.append((base0 + i, base0 + i + 1, base1 + i + 1))
                        if r1_v >= 0.15:
                            tris.append((base0 + i, base1 + i + 1, base1 + i))
                if tris:
                    ao_v = np.full(pos_all.shape[0], float(ao), dtype=np.float32)
                    cols = np.repeat(np.array([[color_rgb[0], color_rgb[1], color_rgb[2], 255]], dtype=np.uint8), pos_all.shape[0], axis=0)
                    self.add_smooth_patch(material, pos_all, nrm_all, uv_all, ao_v, np.asarray(tris, dtype=np.int32), unlit=unlit, colors=cols)

            if cap_bottom and prof[0][0] >= 0.35:
                r0, z0 = prof[0]
                pts_b = [(cx + r0 * ca[i], cy + r0 * sa[i], z0) for i in range(n - 1, -1, -1)]
                self.add_poly(material, pts_b, uv_scale, ao * 0.86, (0.0, 0.0, -1.0), unlit, color_rgb=color_rgb)
            if cap_top and prof[-1][0] >= 0.35:
                r1, z1 = prof[-1]
                pts_t = [(cx + r1 * ca[i], cy + r1 * sa[i], z1) for i in range(n)]
                self.add_poly(material, pts_t, uv_scale, min(1.0, ao * 1.04), (0.0, 0.0, 1.0), unlit, color_rgb=color_rgb)
            return

        # Faceted fallback for polygonal (<=5 seg) or crisp-edge lathes
        for j in range(n_prof - 1):
            r0, z0 = prof[j]
            r1, z1 = prof[j + 1]
            if math.hypot(r1 - r0, z1 - z0) < 0.2:
                continue
            if abs(z1 - z0) < 0.12:
                if abs(r1 - r0) < 0.2:
                    continue
                n = max(4, int(segments))
                ph0 = math.radians(phi0_deg)
                angs = np.linspace(ph0, ph0 + 2.0 * math.pi, n + 1)
                up_n = (0.0, 0.0, 1.0) if r1 < r0 else (0.0, 0.0, -1.0)
                for i in range(n):
                    p00 = (cx + r0 * math.cos(angs[i]), cy + r0 * math.sin(angs[i]), z0)
                    p01 = (cx + r0 * math.cos(angs[i + 1]), cy + r0 * math.sin(angs[i + 1]), z0)
                    p11 = (cx + r1 * math.cos(angs[i + 1]), cy + r1 * math.sin(angs[i + 1]), z1)
                    p10 = (cx + r1 * math.cos(angs[i]), cy + r1 * math.sin(angs[i]), z1)
                    if r0 < 0.15:
                        self.add_poly(material, [(cx, cy, z0), p10, p11], uv_scale, ao, up_n, unlit, color_rgb=color_rgb)
                    elif r1 < 0.15:
                        self.add_poly(material, [p00, p01, (cx, cy, z1)], uv_scale, ao, up_n, unlit, color_rgb=color_rgb)
                    else:
                        self.add_poly(material, [p00, p01, p11, p10], uv_scale, ao, up_n, unlit, color_rgb=color_rgb)
            else:
                self.add_cylinder(
                    material, (cx, cy, z0), (cx, cy, z1), r0, r1,
                    segments=segments, uv_scale=uv_scale, ao=ao,
                    cap_bot=(cap_bottom and j == 0),
                    cap_top=(cap_top and j == n_prof - 2),
                    smooth=False, unlit=unlit, phi0_deg=phi0_deg,
                    color_rgb=color_rgb,
                )

    def add_swept_tube(
        self,
        material: str,
        spine_pts: Sequence[tuple[float, float, float] | np.ndarray],
        radii: Sequence[float],
        segments: int = 6,
        uv_scale: float = 32.0,
        ao: float = 0.90,
        cap_start: bool = False,
        cap_end: bool = False,
        up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
        color_rgb: tuple[int, int, int] = (255, 255, 255),
    ) -> None:
        """Sweeps a smooth-welded tapered circular tube along a 3D spine with twist-free Bishop frames."""
        pts = [np.asarray(p, dtype=np.float64) for p in spine_pts]
        rads = [float(r) for r in radii]
        if len(pts) < 2 or len(pts) != len(rads):
            return
        m_pts = len(pts)
        n = max(4, int(segments))

        tangs = []
        for i in range(m_pts):
            if i == 0:
                t = pts[1] - pts[0]
            elif i == m_pts - 1:
                t = pts[-1] - pts[-2]
            else:
                d1 = pts[i] - pts[i - 1]
                d2 = pts[i + 1] - pts[i]
                d1 /= max(float(np.linalg.norm(d1)), 1e-9)
                d2 /= max(float(np.linalg.norm(d2)), 1e-9)
                t = d1 + d2
            t /= max(float(np.linalg.norm(t)), 1e-9)
            tangs.append(t)

        uh = np.asarray(up_hint, dtype=np.float64)
        if abs(float(np.dot(tangs[0], uh))) > 0.95:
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

        angs = np.linspace(0.0, 2.0 * math.pi, n + 1)
        ca, sa = np.cos(angs), np.sin(angs)
        pos_rows = []
        nrm_rows = []
        uv_rows = []
        v_acc = 0.0
        for i in range(m_pts):
            if i > 0:
                v_acc += float(np.linalg.norm(pts[i] - pts[i - 1])) / max(1.0, uv_scale)
            rdir = ca[:, None] * us[i][None, :] + sa[:, None] * vs[i][None, :]
            pos_rows.append(pts[i][None, :] + rads[i] * rdir)
            nrm_rows.append(rdir)
            circ = 2.0 * math.pi * max(rads[i], 1.0)
            u_vals = np.linspace(0.0, circ / max(1.0, uv_scale), n + 1, dtype=np.float32)
            uv_rows.append(np.stack([u_vals, np.full(n + 1, -v_acc, dtype=np.float32)], axis=1))

        pos_all = np.vstack(pos_rows)
        nrm_all = np.vstack(nrm_rows)
        uv_all = np.vstack(uv_rows)
        stride = n + 1
        tris = []
        for i in range(m_pts - 1):
            b0 = i * stride
            b1 = (i + 1) * stride
            for k in range(n):
                tris.append((b0 + k, b0 + k + 1, b1 + k + 1))
                tris.append((b0 + k, b1 + k + 1, b1 + k))
        tri_arr = np.asarray(tris, dtype=np.int32)

        # Orient CCW outward and verify smooth normals have zero folds
        p0, p1, p2 = pos_all[tri_arr[:, 0]], pos_all[tri_arr[:, 1]], pos_all[tri_arr[:, 2]]
        cr = np.cross(p1 - p0, p2 - p0)
        navg = nrm_all[tri_arr[:, 0]] + nrm_all[tri_arr[:, 1]] + nrm_all[tri_arr[:, 2]]
        flip = np.sum(cr * navg, axis=1) < 0.0
        if np.any(flip):
            tri_arr[flip, 1], tri_arr[flip, 2] = tri_arr[flip, 2].copy(), tri_arr[flip, 1].copy()
            cr[flip] = -cr[flip]
        has_fold = any(np.any(np.sum(cr * nrm_all[tri_arr[:, k]], axis=1) <= 1e-4) for k in range(3))

        if not has_fold:
            ao_v = np.full(pos_all.shape[0], float(ao), dtype=np.float32)
            cols = np.repeat(np.array([[color_rgb[0], color_rgb[1], color_rgb[2], 255]], dtype=np.uint8), pos_all.shape[0], axis=0)
            self.add_smooth_patch(material, pos_all, nrm_all, uv_all, ao_v, tri_arr, colors=cols)
        else:
            # Safe faceted fallback for tightly kinked segments
            for i in range(m_pts - 1):
                c_mid = 0.5 * (pts[i] + pts[i + 1])
                r0 = pos_rows[i]
                r1 = pos_rows[i + 1]
                for k in range(n):
                    q = [r0[k], r0[k + 1], r1[k + 1], r1[k]]
                    q_mid = 0.25 * (q[0] + q[1] + q[2] + q[3])
                    self.add_poly(material, q, uv_scale, ao, q_mid - c_mid, color_rgb=color_rgb)

        if cap_start and rads[0] >= 0.45:
            self.add_poly(material, list(reversed(pos_rows[0][:-1])), uv_scale, ao * 0.88, -tangs[0], color_rgb=color_rgb)
        if cap_end and rads[-1] >= 0.45:
            self.add_poly(material, list(pos_rows[-1][:-1]), uv_scale, ao * 0.92, tangs[-1], color_rgb=color_rgb)

    def add_organic_lobe(
        self,
        material: str,
        center: tuple[float, float, float],
        radii: tuple[float, float, float],
        seed: float = 0.0,
        bump: float = 0.10,
        ao_top: float = 0.98,
        ao_bot: float = 0.60,
        uv_scale: float = 42.0,
        subdiv: int = 1,
        color_top: tuple[int, int, int] = (255, 255, 255),
        color_bot: tuple[int, int, int] = (212, 220, 206),
        flatten_axis: Optional[tuple[int, float]] = None,
    ) -> None:
        """
        Builds a sculpted organic bumpy icosphere lobe (subdiv=0 -> 12v/20t, subdiv=1 -> 42v/80t)
        with outward area-weighted smooth normals and sunlit-top / shaded-bottom AO gradient.
        """
        phi = (1.0 + math.sqrt(5.0)) * 0.5
        base_v = np.array([
            [-1,  phi, 0], [ 1,  phi, 0], [-1, -phi, 0], [ 1, -phi, 0],
            [ 0, -1,  phi], [ 0,  1,  phi], [ 0, -1, -phi], [ 0,  1, -phi],
            [ phi, 0, -1], [ phi, 0,  1], [-phi, 0, -1], [-phi, 0,  1],
        ], dtype=np.float64)
        base_v /= np.linalg.norm(base_v, axis=1, keepdims=True)
        tris = np.array([
            [0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11],
            [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
            [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9],
            [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1],
        ], dtype=np.int32)

        verts = base_v
        for _ in range(subdiv):
            v_list = verts.tolist()
            mid_cache: dict[tuple[int, int], int] = {}

            def mid_idx(a: int, b: int) -> int:
                key = (a, b) if a < b else (b, a)
                if key in mid_cache:
                    return mid_cache[key]
                mv = verts[a] + verts[b]
                mv /= np.linalg.norm(mv)
                idx = len(v_list)
                v_list.append(mv.tolist())
                mid_cache[key] = idx
                return idx

            new_t = []
            for a, b, c in tris:
                ab = mid_idx(int(a), int(b))
                bc = mid_idx(int(b), int(c))
                ca = mid_idx(int(c), int(a))
                new_t.extend([[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]])
            verts = np.asarray(v_list, dtype=np.float64)
            tris = np.asarray(new_t, dtype=np.int32)

        dx, dy, dz = verts[:, 0], verts[:, 1], verts[:, 2]
        b_eff = min(float(bump), 0.10)
        disp = 1.0 + b_eff * (
            0.55 * np.sin(2.6 * dx + 2.1 * dy + seed)
            + 0.45 * np.cos(2.8 * dy - 2.4 * dz + seed * 1.7)
        )
        rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
        local = np.stack([dx * rx * disp, dy * ry * disp, dz * rz * disp], axis=1)

        if flatten_axis is not None:
            ax, sgn = flatten_axis
            if sgn > 0:
                local[:, ax] = np.where(local[:, ax] > 0.0, local[:, ax] * 0.35, local[:, ax])
            else:
                local[:, ax] = np.where(local[:, ax] < 0.0, local[:, ax] * 0.35, local[:, ax])

        cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
        pos = local + np.array([cx, cy, cz], dtype=np.float64)[None, :]

        p0, p1, p2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
        fn = np.cross(p1 - p0, p2 - p0)
        t_cen = (p0 + p1 + p2) / 3.0 - np.array([cx, cy, cz])[None, :]
        flip = np.sum(fn * t_cen, axis=1) < 0.0
        if np.any(flip):
            tris[flip, 1], tris[flip, 2] = tris[flip, 2].copy(), tris[flip, 1].copy()
            fn[flip] = -fn[flip]

        vn = np.zeros_like(pos)
        for k in range(3):
            np.add.at(vn, tris[:, k], fn)
        vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)

        inv_sc = 1.0 / max(1.0, float(uv_scale))
        u = (pos[:, 0] + pos[:, 1] * 0.6) * inv_sc
        v = (-pos[:, 2] + pos[:, 1] * 0.4) * inv_sc
        uvs = np.stack([u, v], axis=1).astype(np.float32)

        t_h = np.clip(0.5 + 0.5 * dz, 0.0, 1.0)
        ao_v = (ao_bot + (ao_top - ao_bot) * t_h).astype(np.float32)
        c0 = np.array(color_bot, dtype=np.float32)
        c1 = np.array(color_top, dtype=np.float32)
        rgb = np.clip(np.round(c0[None, :] + (c1 - c0)[None, :] * t_h[:, None]), 0, 255).astype(np.uint8)
        cols = np.concatenate([rgb, np.full((pos.shape[0], 1), 255, dtype=np.uint8)], axis=1)

        cr = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
        has_fold = any(np.any(np.sum(cr * vn[tris[:, k]], axis=1) <= 1e-4) for k in range(3))
        if not has_fold:
            self.add_smooth_patch(material, pos, vn, uvs, ao_v, tris, colors=cols)
        else:
            for tri in tris:
                tri_pts = [pos[tri[0]], pos[tri[1]], pos[tri[2]]]
                t_ao = float(np.mean(ao_v[tri]))
                c_m = tuple(int(x) for x in np.mean(rgb[tri], axis=0))
                self.add_poly(material, tri_pts, uv_scale, t_ao, outward_hint=(pos[tri[0]] - np.array([cx, cy, cz])), color_rgb=c_m)

    def emit_to(self, m: CoD2MapBuilder) -> dict[str, int]:
        total_v = 0
        total_t = 0
        total_meshes = 0

        for (mat_name, is_unlit), records in self._batches.items():
            mat_r = resolve_material(mat_name)
            cur_p, cur_n, cur_uv, cur_lm, cur_ao, cur_col, cur_t = [], [], [], [], [], [], []
            v_off = 0
            t_cnt = 0

            def flush_chunk():
                nonlocal cur_p, cur_n, cur_uv, cur_lm, cur_ao, cur_col, cur_t, v_off, t_cnt
                nonlocal total_v, total_t, total_meshes
                if not cur_t:
                    return
                pos_all = np.concatenate(cur_p, axis=0).astype(np.float32)
                nrm_all = np.concatenate(cur_n, axis=0).astype(np.float32)
                uv_all  = np.concatenate(cur_uv, axis=0).astype(np.float32)
                lm_all  = np.clip(np.concatenate(cur_lm, axis=0), 0.045, 0.955).astype(np.float32)
                ao_all  = np.clip(np.concatenate(cur_ao, axis=0), 0.35, 1.0).astype(np.float32)
                col_all = np.concatenate(cur_col, axis=0).astype(np.uint8)
                tri_all = np.concatenate(cur_t, axis=0).astype(np.int32)

                key_mat = np.concatenate([
                    np.round(pos_all * 32.0).astype(np.int32),
                    np.round(nrm_all * 512.0).astype(np.int32),
                    np.round(uv_all * 512.0).astype(np.int32),
                    np.round(lm_all * 1024.0).astype(np.int32),
                    np.round(ao_all[:, None] * 64.0).astype(np.int32),
                    col_all[:, :3].astype(np.int32),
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
                col_w = col_all[keep_idx]

                # Post-weld strict non-degeneracy & zero-fold check
                p0 = pos_w[tri_w[:, 0]].astype(np.float64)
                p1 = pos_w[tri_w[:, 1]].astype(np.float64)
                p2 = pos_w[tri_w[:, 2]].astype(np.float64)
                cr = np.cross(p1 - p0, p2 - p0)
                ok = np.sum(cr * cr, axis=1) >= self.MIN_CROSS_SQ
                for k in range(3):
                    ok &= np.sum(cr * nrm_w[tri_w[:, k]].astype(np.float64), axis=1) > 1e-4
                tri_w = tri_w[ok]

                if tri_w.shape[0] > 0:
                    used, inv_u = np.unique(tri_w.ravel(), return_inverse=True)
                    tri_c = inv_u.reshape(-1, 3).astype(np.int32)
                    pos_c = pos_w[used]
                    nrm_c = nrm_w[used]
                    uv_c  = uv_w[used]
                    lm_c  = lm_w[used]
                    ao_c  = ao_w[used]
                    col_c = col_w[used]
                    vc = pos_c.shape[0]
                    patch_k = 10 if tri_c.shape[0] >= 1200 else (8 if tri_c.shape[0] >= 300 else 5)
                    m.smooth_meshes.append(SmoothMesh(
                        positions=pos_c.astype(np.float32),
                        normals=nrm_c.astype(np.float32),
                        uvs=uv_c.astype(np.float32),
                        lm_uvs_norm=lm_c.astype(np.float32),
                        colors=col_c.astype(np.uint8),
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

                cur_p, cur_n, cur_uv, cur_lm, cur_ao, cur_col, cur_t = [], [], [], [], [], [], []
                v_off = 0
                t_cnt = 0

            for p, n, uv, lm, ao, col, t in records:
                nv = p.shape[0]
                nt = t.shape[0]
                if t_cnt > 0 and (v_off + nv > self.MAX_CHUNK_VERTS or t_cnt + nt > self.MAX_CHUNK_TRIS):
                    flush_chunk()
                cur_p.append(p)
                cur_n.append(n)
                cur_uv.append(uv)
                cur_lm.append(lm)
                cur_ao.append(ao)
                cur_col.append(col)
                cur_t.append(t + v_off)
                v_off += nv
                t_cnt += nt
            flush_chunk()

        return {"verts": total_v, "tris": total_t, "meshes": total_meshes}


# =============================================================================
# 2. DELIVERABLE 1: ORGANIC 3D VEGETATION (TREES, IVY, GERANIUMS & URNS)
# =============================================================================

# Verified clear coordinates (>= 56u from every spawn, doorway, stair, jump, lamp)
TREE_SPECS = [
    # (name, x, y, z_floor, species, scale, yaw_deg, seed)
    ("Bastion_Chestnut",  -160.0,  710.0, 64.0, "chestnut", 1.04,  25.0, 1.1),
    ("Tarnok_Linden",     -510.0,  224.0,  0.0, "linden",   0.98, 110.0, 2.7),
    ("Hunyadi_Chestnut",  -112.0, -960.0,  0.0, "chestnut", 1.06, 205.0, 4.3),
    ("Rampart_Linden",     840.0, -240.0, 40.0, "linden",   0.92, 315.0, 6.2),
]


def _add_buda_tree(
    acc: _ExteriorMeshAccumulator,
    m: CoD2MapBuilder,
    cx: float, cy: float, z0: float,
    species: str = "chestnut",
    scale: float = 1.0,
    yaw_deg: float = 0.0,
    seed: float = 1.0,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """
    Sculpts a Buda Horse Chestnut (gesztenyefa) or Linden (harsfa) tree:
    - Carved stone tree-pit curb ring at street/plaza level (collide=False)
    - Gnarled root-flared curved trunk + 5 protruding surface root buttresses (budavar_foliage_bark)
    - 5 primary + 6 secondary bifurcating branches spreading above Z >= z0 + 92u
    - 10 layered organic multi-lobe rounded foliage crown clusters (budavar_foliage_ivy),
      strictly keeping lowest canopy Z >= z0 + 94u so players walk & jump freely underneath!
    - Narrow trunk clip_player box ONLY (returns its AABB for audit tracking).
    """
    yaw = math.radians(yaw_deg)
    cyaw, syaw = math.cos(yaw), math.sin(yaw)

    def rot_xy(dx: float, dy: float) -> tuple[float, float]:
        return (cx + dx * cyaw - dy * syaw, cy + dx * syaw + dy * cyaw)

    # 1. Carved Soskut stone tree-pit curb ring (r_in=15, r_out=20, Z=z0+0.4..z0+5.5)
    n_curb = 10
    for i in range(n_curb):
        a0 = 2.0 * math.pi * i / n_curb
        a1 = 2.0 * math.pi * (i + 1) / n_curb
        ri, ro = 15.0 * scale, 20.5 * scale
        z_b, z_t = z0 + 0.4, z0 + 5.2
        pi0 = (cx + ri * math.cos(a0), cy + ri * math.sin(a0))
        pi1 = (cx + ri * math.cos(a1), cy + ri * math.sin(a1))
        po0 = (cx + ro * math.cos(a0), cy + ro * math.sin(a0))
        po1 = (cx + ro * math.cos(a1), cy + ro * math.sin(a1))
        # Outer curb wall, top coping, inner rim
        acc.add_poly(MAT_STONE, [(po0[0], po0[1], z_b), (po1[0], po1[1], z_b), (po1[0], po1[1], z_t), (po0[0], po0[1], z_t)],
                     uv_scale=32.0, ao=0.86, outward_hint=(math.cos(0.5 * (a0 + a1)), math.sin(0.5 * (a0 + a1)), 0.0))
        acc.add_poly(MAT_TRIM, [(po0[0], po0[1], z_t), (po1[0], po1[1], z_t), (pi1[0], pi1[1], z_t), (pi0[0], pi0[1], z_t)],
                     uv_scale=32.0, ao=0.95, outward_hint=(0.0, 0.0, 1.0))
    # Dark soil bed inside tree pit (Z = z0 + 1.2, top-only)
    soil_pts = [(cx + 15.2 * scale * math.cos(2.0 * math.pi * i / n_curb),
                 cy + 15.2 * scale * math.sin(2.0 * math.pi * i / n_curb), z0 + 1.2) for i in range(n_curb)]
    acc.add_poly(MAT_BARK, soil_pts, uv_scale=32.0, ao=0.58, outward_hint=(0.0, 0.0, 1.0), color_rgb=(125, 112, 98))

    # 2. Gnarled root-flared curved trunk (Z = z0+0.6 .. z0+114*scale)
    trunk_h = 112.0 * scale
    trunk_spine = [
        (cx, cy, z0 + 0.6),
        (*rot_xy(1.6 * scale, -0.8 * scale), z0 + 18.0 * scale),
        (*rot_xy(2.8 * scale,  1.2 * scale), z0 + 44.0 * scale),
        (*rot_xy(1.2 * scale,  2.4 * scale), z0 + 74.0 * scale),
        (*rot_xy(-1.0 * scale, 1.4 * scale), z0 + 98.0 * scale),
        (*rot_xy(0.0, 0.0), z0 + trunk_h),
    ]
    trunk_rads = [13.5 * scale, 9.8 * scale, 8.2 * scale, 7.2 * scale, 6.2 * scale, 4.8 * scale]
    acc.add_swept_tube(MAT_BARK, trunk_spine, trunk_rads, segments=8, uv_scale=36.0, ao=0.84, cap_end=True)

    # 5 Sculpted gnarled surface root buttresses gripping the earth inside the tree pit
    for ri_idx in range(5):
        ang = yaw + ri_idx * (2.0 * math.pi / 5.0) + 0.25 * math.sin(seed + ri_idx)
        ca, sa = math.cos(ang), math.sin(ang)
        r_spine = [
            (cx + ca * 5.0 * scale,  cy + sa * 5.0 * scale,  z0 + 22.0 * scale),
            (cx + ca * 10.5 * scale, cy + sa * 10.5 * scale, z0 + 8.5 * scale),
            (cx + ca * 14.8 * scale, cy + sa * 14.8 * scale, z0 + 2.0),
        ]
        acc.add_swept_tube(MAT_BARK, r_spine, [3.6 * scale, 2.8 * scale, 1.6 * scale], segments=5, uv_scale=28.0, ao=0.72, cap_end=True)

    # 3. 5 Primary & 5 Secondary Bifurcating Branches (all rising above Z >= z0 + 94u)
    crown_z0 = z0 + max(94.0, 96.0 * scale)
    branch_tips = []
    for bi in range(5):
        ang = yaw + bi * (2.0 * math.pi / 5.0) + 0.18 * math.cos(seed * 1.3 + bi)
        ca, sa = math.cos(ang), math.sin(ang)
        z_start = z0 + (88.0 + (bi % 2) * 10.0) * scale
        reach = (42.0 + (bi % 3) * 8.0) * scale
        z_mid = crown_z0 + (22.0 + (bi % 2) * 8.0) * scale
        z_end = crown_z0 + (48.0 + (bi % 3) * 11.0) * scale
        p_s = (cx + ca * 3.5 * scale, cy + sa * 3.5 * scale, z_start)
        p_m = (cx + ca * reach * 0.56, cy + sa * reach * 0.56, z_mid)
        p_e = (cx + ca * reach, cy + sa * reach, z_end)
        acc.add_swept_tube(MAT_BARK, [p_s, p_m, p_e], [4.2 * scale, 2.8 * scale, 1.5 * scale], segments=6, uv_scale=28.0, ao=0.78, cap_end=True)
        branch_tips.append(p_e)

        # Secondary forked sub-branch angling tangentially upward
        ang2 = ang + (0.48 if bi % 2 == 0 else -0.48)
        p_fork = (p_m[0] + math.cos(ang2) * 26.0 * scale, p_m[1] + math.sin(ang2) * 26.0 * scale, z_end + 14.0 * scale)
        acc.add_swept_tube(MAT_BARK, [p_m, p_fork], [2.4 * scale, 1.2 * scale], segments=5, uv_scale=24.0, ao=0.76, cap_end=True)
        branch_tips.append(p_fork)

    # 4. Multi-Lobe Organic Rounded Foliage Crown (10 sculpted overlapping leaf-dome lobes, Z_min >= z0 + 94u!)
    if species == "chestnut":
        c_top = (242, 250, 224)
        c_bot = (176, 194, 162)
    else:
        # Warm golden-lime Budapest Linden (harsfa)
        c_top = (252, 255, 222)
        c_bot = (188, 204, 164)

    # 5 outer ring lobes anchored to primary branch tips
    for bi in range(5):
        tx, ty, tz = branch_tips[bi * 2]
        rz_l = 27.0 * scale
        # Guarantee absolute clearance: tz - rz_l * 1.14 >= z0 + 94.0
        tz_safe = max(tz, z0 + 94.0 + rz_l * 1.16)
        acc.add_organic_lobe(
            MAT_IVY, (tx, ty, tz_safe),
            (36.0 * scale, 34.0 * scale, rz_l),
            seed=seed + bi * 1.7, bump=0.14,
            ao_top=0.98, ao_bot=0.60, uv_scale=44.0, subdiv=1,
            color_top=c_top, color_bot=c_bot,
        )
    # 4 upper mid-crown lobes
    for ui in range(4):
        ang = yaw + 0.4 + ui * (0.5 * math.pi)
        ux = cx + math.cos(ang) * 24.0 * scale
        uy = cy + math.sin(ang) * 24.0 * scale
        uz = crown_z0 + (78.0 + (ui % 2) * 9.0) * scale
        acc.add_organic_lobe(
            MAT_IVY, (ux, uy, uz),
            (34.0 * scale, 32.0 * scale, 26.0 * scale),
            seed=seed + 10.0 + ui * 2.1, bump=0.13,
            ao_top=1.00, ao_bot=0.68, uv_scale=44.0, subdiv=1,
            color_top=c_top, color_bot=c_bot,
        )
    # 1 lofty crown apex dome
    acc.add_organic_lobe(
        MAT_IVY, (cx, cy, crown_z0 + 102.0 * scale),
        (36.0 * scale, 35.0 * scale, 26.0 * scale),
        seed=seed + 23.0, bump=0.12,
        ao_top=1.00, ao_bot=0.76, uv_scale=44.0, subdiv=1,
        color_top=c_top, color_bot=c_bot,
    )

    # 5. Narrow Trunk Clip ONLY (non-colliding canopies!)
    clip_r = 10.5
    mins = (cx - clip_r, cy - clip_r, z0)
    maxs = (cx + clip_r, cy + clip_r, z0 + 92.0)
    m.add_box(*mins, *maxs, mat_all="clip_player", render=False, detail=True)
    return mins, maxs


def _add_ivy_cascade(
    acc: _ExteriorMeshAccumulator,
    wall_face: str,      # 'nx', 'px', 'ny', 'py'
    wall_coord: float,   # Exterior wall plane (we offset >= 0.9u proud!)
    u_center: float,     # Center coordinate along wall (Y for nx/px, X for ny/py)
    z_top: float,
    z_bot: float,
    width: float,
    seed: float = 0.0,
) -> None:
    """
    Sculpts a graceful cascading Virginia creeper (vadszolo) vine curtain draping down a
    stone wall: sinuous bark vine stems + 5-7 overlapping flat-backed organic leaf cushions
    strictly proud of `wall_coord` by >= 0.9u (collide=False, zero Z-fighting).
    """
    sgn = 1.0 if wall_face in ("px", "py") else -1.0
    is_x_wall = wall_face in ("nx", "px")
    flat_ax = (0, -sgn) if is_x_wall else (1, -sgn)

    def to_world(u: float, depth_off: float, z: float) -> tuple[float, float, float]:
        w = wall_coord + sgn * depth_off
        return (w, u, z) if is_x_wall else (u, w, z)

    # 2 Sinuous clinging vine stems (depth_off = 1.4u proud of wall)
    drop_h = max(16.0, z_top - z_bot)
    for si, du_s in enumerate((-0.24 * width, 0.22 * width)):
        spine = []
        rads = []
        n_seg = 5
        for k in range(n_seg):
            t = k / float(n_seg - 1)
            zz = z_top - t * drop_h * (0.95 if si == 0 else 0.78)
            uu = u_center + du_s * (1.0 - 0.35 * t) + 3.5 * math.sin(t * 5.2 + seed + si * 2.1)
            spine.append(to_world(uu, 1.5, zz))
            rads.append(1.25 - 0.55 * t)
        acc.add_swept_tube(MAT_BARK, spine, rads, segments=4, uv_scale=24.0, ao=0.72, cap_end=True)

    # 6 Overlapping sculpted leaf-cluster cushions (subdiv=0 -> 12v/20t each -> lush & ultra-lean!)
    n_clusters = 6 if drop_h >= 42.0 else 4
    for ci in range(n_clusters):
        t = (ci + 0.35) / float(n_clusters)
        zz = z_top - t * drop_h * 0.88
        spread = (0.38 * width) * (1.0 - 0.55 * t)
        uu = u_center + spread * math.sin(ci * 2.3 + seed)
        rad_u = max(5.5, (0.34 * width) * (1.0 - 0.42 * t))
        rad_z = max(6.5, (drop_h / n_clusters) * 0.78)
        rad_d = 3.2
        # Place lobe center at depth_off = 2.6u; flattened back reaches wall_coord + sgn*(2.6 - 3.2*0.25*1.15) >= +1.6u!
        center = to_world(uu, 2.8, zz)
        radii = (rad_d, rad_u, rad_z) if is_x_wall else (rad_u, rad_d, rad_z)
        # Subtle warm autumn-tinge on lower trailing tips (1943 late-summer Buda creeper)
        c_top = (228, 242, 206) if t < 0.65 else (238, 212, 186)
        c_bot = (164, 184, 150) if t < 0.65 else (184, 152, 134)
        acc.add_organic_lobe(
            MAT_IVY, center, radii,
            seed=seed + ci * 1.9, bump=0.14,
            ao_top=0.92, ao_bot=0.62, uv_scale=28.0, subdiv=0,
            color_top=c_top, color_bot=c_bot,
            flatten_axis=flat_ax,
        )


def _add_geranium_window_box(
    acc: _ExteriorMeshAccumulator,
    wall_face: str,     # 'px', 'nx', 'py', 'ny'
    wall_coord: float,  # Exterior structural wall plane
    u0: float, u1: float,
    z_sill: float,      # Top of existing window sill (we start box at z_sill + 0.5u!)
    seed: float = 0.0,
) -> None:
    """
    Carved oak geranium window planter box (muskatlis ablaklada) resting cleanly 0.5u above
    sill & 1.0u proud of wall, with iron support brackets and 3 overflowing sculpted geranium
    floral clusters in budavar_geranium_box (collide=False).
    """
    sgn = 1.0 if wall_face in ("px", "py") else -1.0
    is_x = wall_face in ("nx", "px")
    um = 0.5 * (u0 + u1)
    hw = min(0.46 * (u1 - u0), 26.0)
    ua, ub = um - hw, um + hw

    # Box sits strictly outside wall_coord + 1.0..10.0 and above z_sill + 0.5..9.5
    d0, d1 = wall_coord + sgn * 1.0, wall_coord + sgn * 10.0
    da, db = min(d0, d1), max(d0, d1)
    zb, zt = z_sill + 0.5, z_sill + 9.2

    if is_x:
        # Carved oak trough body + proud rim molding
        acc.add_box(MAT_OAK, da, ua, zb, db, ub, zt - 1.5, uv_scale=24.0, ao=0.86)
        acc.add_box(MAT_DARK_OAK, da - 0.6, ua - 1.0, zt - 1.5, db + 0.6, ub + 1.0, zt, uv_scale=24.0, ao=0.92)
        # Twin wrought-iron brackets underneath
        for bu in (ua + 5.0, ub - 5.0):
            acc.add_box(MAT_IRON, da, bu - 1.2, zb - 5.0, db - 1.5 if sgn > 0 else db, bu + 1.2, zb, uv_scale=16.0, ao=0.72)
    else:
        acc.add_box(MAT_OAK, ua, da, zb, ub, db, zt - 1.5, uv_scale=24.0, ao=0.86)
        acc.add_box(MAT_DARK_OAK, ua - 1.0, da - 0.6, zt - 1.5, ub + 1.0, db + 0.6, zt, uv_scale=24.0, ao=0.92)
        for bu in (ua + 5.0, ub - 5.0):
            acc.add_box(MAT_IRON, bu - 1.2, da, zb - 5.0, bu + 1.2, db - 1.5 if sgn > 0 else db, zb, uv_scale=16.0, ao=0.72)

    # 3 Sculpted overflowing red-and-green Buda geranium floral mounds (subdiv=0)
    dm = 0.5 * (da + db) + sgn * 0.8
    for idx, frac in enumerate((-0.58, 0.0, 0.58)):
        fu = um + frac * hw
        fz = zt + 2.8 + (1.2 if idx == 1 else 0.0)
        cen = (dm, fu, fz) if is_x else (fu, dm, fz)
        rad = (5.4, hw * 0.44, 5.2) if is_x else (hw * 0.44, 5.4, 5.2)
        acc.add_organic_lobe(
            MAT_GERANIUM, cen, rad,
            seed=seed + idx * 2.1, bump=0.15,
            ao_top=1.0, ao_bot=0.70, uv_scale=20.0, subdiv=0,
            color_top=(255, 246, 242), color_bot=(210, 200, 192),
        )


def _add_stone_flower_urn(
    acc: _ExteriorMeshAccumulator,
    cx: float, cy: float, z0: float,
    seed: float = 0.0,
) -> None:
    """
    Carved Neo-Baroque Soskut limestone flower urn-planter with Zsolnay eosin accent collar
    and lush sculpted geranium bloom dome (collide=False, hugging plaza/courtyard corners).
    """
    # Octagonal/10-sided classical urn profile from z0+0.35 up to z0+34
    prof = [
        (11.0, z0 + 0.35), (11.0, z0 + 4.0), (8.5, z0 + 6.5),
        (5.5, z0 + 10.0), (5.0, z0 + 16.0), (7.5, z0 + 19.5),
        (13.0, z0 + 25.0), (14.2, z0 + 30.5), (12.2, z0 + 33.5), (10.5, z0 + 33.5),
    ]
    acc.add_lathe(MAT_STONE, cx, cy, prof, segments=10, uv_scale=32.0, ao=0.90, cap_top=False, smooth=True)
    # Zsolnay glazed eosin ceramic accent band around urn belly
    acc.add_cylinder(MAT_EOSIN, (cx, cy, z0 + 24.5), (cx, cy, z0 + 28.5), 13.3, 14.1, segments=10, uv_scale=20.0, ao=0.96)
    # Lush sculpted geranium floral crown bursting from the urn bowl
    acc.add_organic_lobe(
        MAT_GERANIUM, (cx, cy, z0 + 37.5), (12.5, 12.5, 9.5),
        seed=seed, bump=0.14, ao_top=1.0, ao_bot=0.68, uv_scale=22.0, subdiv=1,
        color_top=(255, 246, 242), color_bot=(206, 198, 190),
    )


def _build_vegetation(acc: _ExteriorMeshAccumulator, m: CoD2MapBuilder, clip_records: list):
    # 1A. Four Sculpted Buda Chestnut & Linden Trees
    for name, tx, ty, tz, sp, sc, yaw, sd in TREE_SPECS:
        mins, maxs = _add_buda_tree(acc, m, tx, ty, tz, species=sp, scale=sc, yaw_deg=yaw, seed=sd)
        clip_records.append((name, mins, maxs))

    # 1B. 16 Cascading Ivy / Virginia Creeper (vadszolo) Vine Drapes (proud >= 0.9u)
    ivy_specs = [
        # Fisherman's Bastion South Retaining Wall (existing wall Y=536..544) -> proud at Y=535.5 facing -Y
        ("ny", 535.5,  118.0,  62.0,  16.0, 26.0, 1.1),
        ("ny", 535.5,  186.0,  62.0,  20.0, 24.0, 2.3),
        ("ny", 535.5,  652.0,  62.0,  14.0, 28.0, 3.5),
        ("ny", 535.5,  738.0,  62.0,  18.0, 24.0, 4.7),
        # Fisherman's Bastion Danube Cloister West Arcade Arch Spandrels (existing X=792..796) -> proud at X=791.0 facing -X
        ("nx", 791.0,  605.0, 194.0, 150.0, 26.0, 5.2),
        ("nx", 791.0,  703.0, 194.0, 146.0, 28.0, 6.4),
        ("nx", 791.0,  900.0, 194.0, 148.0, 26.0, 7.6),
        ("nx", 791.0,  996.0, 194.0, 152.0, 24.0, 8.8),
        # Turul Terrace West & South Retaining Walls (existing X=662..672, Y=-458..-448)
        ("nx", 661.0, -372.0,  40.0,   8.0, 26.0, 9.1),
        ("nx", 661.0, -242.0,  40.0,  10.0, 24.0, 10.3),
        ("nx", 661.0,   92.0,  40.0,   8.0, 26.0, 11.5),
        ("ny", -459.0, 730.0,  40.0,  10.0, 26.0, 12.7),
        # Habsburg Gate outer piers & East Palace Pavilion / Matthias Fountain stone walls
        ("ny", -481.0, -452.0, 168.0, 64.0, 28.0, 13.4),
        ("ny", -481.0,  620.0, 178.0, 72.0, 26.0, 14.6),
        ("nx",  633.0, -1032.0, 134.0, 46.0, 26.0, 15.8),
        ("nx",  633.0,  -716.0, 134.0, 44.0, 24.0, 16.9),
    ]
    for w_face, w_coord, u_c, z_t, z_b, wid, sd in ivy_specs:
        _add_ivy_cascade(acc, w_face, w_coord, u_c, z_t, z_b, wid, seed=sd)

    # 1C. 13 Geranium Window Boxes on Tarnok u. Baroque House & Western Townhouses
    geranium_boxes = [
        # Central Baroque House East facade (X=288; glazed non-combat windows only!)
        ("px",  288.0, -208.0, -144.0,  42.0, 1.0),
        ("px",  288.0, -208.0, -144.0, 162.0, 2.0),
        ("px",  288.0,  104.0,  168.0, 162.0, 3.0),
        # Central Baroque House North & South glazed windows (Y=224 & Y=-288)
        ("py",  224.0,  136.0,  200.0,  42.0, 4.0),
        ("ny", -288.0,  136.0,  200.0,  42.0, 5.0),
        ("py",  224.0,  144.0,  208.0, 162.0, 6.0),
        ("ny", -288.0,  144.0,  208.0, 162.0, 7.0),
        # Western Baroque Townhouse Row W1, W2, W3 2F East windows (X=-768)
        ("px", -768.0, -368.0, -312.0, 156.0, 8.0),
        ("px", -768.0, -248.0, -192.0, 156.0, 9.0),
        ("px", -768.0, -136.0,  -96.0, 162.0, 10.0),
        ("px", -768.0,   32.0,   72.0, 162.0, 11.0),
        ("px", -768.0,  136.0,  192.0, 152.0, 12.0),
        ("px", -768.0,  256.0,  312.0, 152.0, 13.0),
    ]
    for w_face, w_coord, u0, u1, zs, sd in geranium_boxes:
        _add_geranium_window_box(acc, w_face, w_coord, u0, u1, zs, seed=sd)

    # 8 Carved Stone Flower Urn-Planters at Szentharomsag ter & Hunyadi Courtyard Entrances
    urn_positions = [
        # Szentharomsag ter flanking staircase top landings (clear of stairs & balustrades)
        (-204.0,  578.0, 64.0, 1.5),
        (  76.0,  578.0, 64.0, 2.5),
        ( 238.0,  572.0, 64.0, 3.5),
        ( 594.0,  572.0, 64.0, 4.5),
        # Hunyadi Courtyard flanking Matthias Fountain & Habsburg Gate south piers
        ( 530.0, -1016.0, 0.0, 5.5),
        ( 530.0,  -744.0, 0.0, 6.5),
        (-140.0,  -506.0, 0.0, 7.5),
        ( 204.0,  -506.0, 0.0, 8.5),
    ]
    for ux, uy, uz, sd in urn_positions:
        _add_stone_flower_urn(acc, ux, uy, uz, seed=sd)


# =============================================================================
# 3. DELIVERABLE 2: 1943 BUDA STREET FURNITURE & ARCHITECTURAL WEATHERING
# =============================================================================

# 10 Scenic Custom Wrought-Iron Buda Gas Streetlamp Positions
# (Strictly disjoint from all 8 existing prop_streetlamp_off and >= 56u from all spawns/stairs/jumps!)
CUSTOM_LAMP_SPECS = [
    ("Lamp01_Tarnok_W_S",  -716.0, -320.0,  6.0,   0.0),
    ("Lamp02_Tarnok_W_M",  -716.0,   64.0,  6.0,   0.0),
    ("Lamp03_Tarnok_W_N",  -716.0,  240.0,  6.0,   0.0),
    ("Lamp04_Tarnok_E_N",   566.0,  172.0,  6.0, 180.0),
    ("Lamp05_Tarnok_E_S",   566.0, -340.0,  6.0, 180.0),
    ("Lamp06_Church_E",    -236.0,  770.0, 64.0,   0.0),
    ("Lamp07_Bastion_NE",   510.0, 1088.0, 64.0, 225.0),
    ("Lamp08_Bastion_NW",   -60.0, 1244.0, 64.0, 270.0),
    ("Lamp09_Hunyadi_NW",  -136.0, -636.0,  0.0,  45.0),
    ("Lamp10_Hunyadi_E",    510.0, -720.0,  0.0, 180.0),
]


def _add_buda_gas_streetlamp(
    acc: _ExteriorMeshAccumulator,
    m: CoD2MapBuilder,
    cx: float, cy: float, z0: float,
    yaw_deg: float = 0.0,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """
    Custom 3D 1943 Budapest Castle District wrought-iron gas streetlamp (SmoothMesh):
    - Stepped stone footing + fluted cast-iron base pedestal & torus rings
    - Tapered octagonal cast-iron column + ladder crossbar + twin curved S-scroll arms
    - Hexagonal glazed lantern cage (6 corner ribs, base/crown rings)
    - Warm glowing inner gas mantle (budavar_church_gold, unlit=True)
    - Stepped hexagonal copper-patina lantern hood + turned brass finial
    """
    yaw = math.radians(yaw_deg)
    ux, uy = math.cos(yaw), math.sin(yaw)

    # 1. Stepped Soskut stone footing plinth (z0+0.35 .. z0+10)
    acc.add_lathe(
        MAT_STONE, cx, cy,
        [(10.2, z0 + 0.35), (10.2, z0 + 6.0), (8.6, z0 + 10.0)],
        segments=6, uv_scale=28.0, ao=0.88, cap_top=True, smooth=True, phi0_deg=30.0,
    )
    # 2. Fluted cast-iron base pedestal, torus collars & tapered column (z0+10 .. z0+132)
    iron_prof = [
        (7.4, z0 + 10.0), (7.0, z0 + 14.0), (5.6, z0 + 26.0),
        (6.2, z0 + 29.0), (4.4, z0 + 35.0), (2.9, z0 + 116.0),
        (4.0, z0 + 120.0), (2.9, z0 + 124.0), (4.4, z0 + 132.0),
    ]
    acc.add_lathe(MAT_IRON, cx, cy, iron_prof, segments=6, uv_scale=32.0, ao=0.82, smooth=True)

    # 3. Ladder rest crossbar at z0 + 106 (projecting +/- 10u along yaw axis)
    z_bar = z0 + 106.0
    p_l = (cx - ux * 10.0, cy - uy * 10.0, z_bar)
    p_r = (cx + ux * 10.0, cy + uy * 10.0, z_bar)
    acc.add_cylinder(MAT_IRON, p_l, p_r, 1.1, 1.1, segments=4, uv_scale=16.0, ao=0.80, cap_bot=False, cap_top=False, smooth=False)

    # 4. Twin ornate curved wrought-iron S-scroll arms bracing the lantern cradle (z0+114..z0+134)
    for sgn in (-1.0, 1.0):
        arm = [
            (cx + sgn * ux * 3.0,  cy + sgn * uy * 3.0,  z0 + 112.0),
            (cx + sgn * ux * 11.5, cy + sgn * uy * 11.5, z0 + 119.0),
            (cx + sgn * ux * 11.5, cy + sgn * uy * 11.5, z0 + 129.0),
            (cx + sgn * ux * 6.5,  cy + sgn * uy * 6.5,  z0 + 134.0),
        ]
        acc.add_swept_tube(MAT_IRON, arm, [1.15, 1.0, 0.95, 1.05], segments=4, uv_scale=16.0, ao=0.82, cap_end=False)

    # 5. Hexagonal Glazed Lantern Cage (z0+132 .. z0+157): base ring, 6 corner ribs, crown ring
    z_lb, z_lt = z0 + 132.0, z0 + 157.0
    r_lb, r_lt = 6.2, 9.2
    acc.add_cylinder(MAT_IRON, (cx, cy, z_lb), (cx, cy, z_lb + 2.2), r_lb, r_lb + 0.8, segments=6, uv_scale=20.0, ao=0.84, cap_bot=True, smooth=True)
    acc.add_cylinder(MAT_IRON, (cx, cy, z_lt - 2.0), (cx, cy, z_lt), r_lt, r_lt + 1.0, segments=6, uv_scale=20.0, ao=0.88, smooth=True)
    for k in range(6):
        ang = k * (math.pi / 3.0)
        ca, sa = math.cos(ang), math.sin(ang)
        acc.add_cylinder(
            MAT_IRON,
            (cx + ca * r_lb, cy + sa * r_lb, z_lb + 1.8),
            (cx + ca * r_lt, cy + sa * r_lt, z_lt - 1.5),
            0.85, 0.85, segments=4, uv_scale=16.0, ao=0.82, smooth=False,
        )

    # 6. Warm Glowing Inner Gas Mantle & Frosted Lantern Core (budavar_church_gold, unlit=True)
    acc.add_lathe(
        MAT_GOLD, cx, cy,
        [(3.2, z_lb + 3.0), (5.5, z_lb + 10.0), (6.0, z_lt - 6.0), (4.2, z_lt - 2.0)],
        segments=6, uv_scale=20.0, ao=1.0, cap_bottom=True, cap_top=True, smooth=True, unlit=True,
        color_rgb=(255, 238, 185),
    )

    # 7. Stepped Hexagonal Copper-Patina Lantern Hood + Turned Brass Finial (z0+157..z0+175)
    acc.add_lathe(
        MAT_COPPER, cx, cy,
        [(r_lt + 1.6, z_lt), (r_lt * 0.72, z_lt + 6.0), (3.4, z_lt + 11.5), (1.8, z_lt + 13.0)],
        segments=6, uv_scale=24.0, ao=0.94, cap_bottom=True, cap_top=False, smooth=True,
    )
    acc.add_lathe(
        MAT_GOLD, cx, cy,
        [(1.8, z_lt + 13.0), (2.6, z_lt + 15.0), (0.5, z_lt + 19.0)],
        segments=6, uv_scale=16.0, ao=0.98, cap_top=False, smooth=True,
    )

    # 8. Narrow column clip_player
    mins = (cx - 7.5, cy - 7.5, z0)
    maxs = (cx + 7.5, cy + 7.5, z0 + 132.0)
    m.add_box(*mins, *maxs, mat_all="clip_player", render=False, detail=True)
    return mins, maxs


def _add_budapest_litfassaule(
    acc: _ExteriorMeshAccumulator,
    m: CoD2MapBuilder,
    cx: float = 145.0, cy: float = 330.0, z0: float = 0.0,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """
    Iconic 1943 Cylindrical Budapest Hirdetooszlop (Litfassaule) at Tarnok utca / Szentharomsag ter:
    - 2-tier stepped Soskut stone plinth (Z=0.35..14)
    - Cast-iron molded base collar (Z=14..18)
    - 20-sided cylindrical poster drum (Z=18..106) in `budavar_litfas_poster` with SEAMLESS
      cylindrical UVs (u in [0,1] left-to-right around circumference, v=0 top -> v=1 bottom)
    - Ornate bronze/iron cornice crown + 16 decorative dentil bosses (Z=106..118)
    - Stepped bell-shaped copper-patina dome (Z=118..148) + turned brass spire finial (Z=148..164)
    """
    # 1. Stepped circular Soskut stone plinth
    acc.add_lathe(
        MAT_STONE, cx, cy,
        [(25.5, z0 + 0.35), (25.5, z0 + 6.5), (23.0, z0 + 7.0), (23.0, z0 + 13.5), (21.5, z0 + 14.2)],
        segments=16, uv_scale=36.0, ao=0.90, smooth=True,
    )
    # 2. Cast-iron molded base collar
    acc.add_lathe(
        MAT_IRON, cx, cy,
        [(22.0, z0 + 14.2), (22.0, z0 + 16.5), (20.4, z0 + 18.2)],
        segments=16, uv_scale=28.0, ao=0.84, smooth=True,
    )
    # 3. Seamless Cylindrical Poster Drum (budavar_litfas_poster, u in [0, 1], v: 0 top -> 1 bottom)
    acc.add_cylinder(
        MAT_LITFAS,
        (cx, cy, z0 + 18.0), (cx, cy, z0 + 106.0),
        20.0, 20.0,
        segments=20, uv_scale=64.0, ao=0.94,
        smooth=True, wrap_u_once=True, v_range=(1.0, 0.0),
    )
    # 4. Ornate Cast-Iron & Bronze Cornice Crown + 12 decorative cornice brackets
    acc.add_lathe(
        MAT_IRON, cx, cy,
        [(20.4, z0 + 106.0), (22.2, z0 + 108.5), (22.2, z0 + 112.0), (24.8, z0 + 115.5), (25.4, z0 + 118.0), (23.5, z0 + 118.5)],
        segments=16, uv_scale=28.0, ao=0.86, smooth=True,
    )
    acc.add_cylinder(MAT_BRONZE, (cx, cy, z0 + 108.8), (cx, cy, z0 + 111.8), 22.6, 22.6, segments=16, uv_scale=24.0, ao=0.92, smooth=True)
    for k in range(12):
        ang = 2.0 * math.pi * k / 12.0
        bx = cx + math.cos(ang) * 23.0
        by = cy + math.sin(ang) * 23.0
        acc.add_box(MAT_BRONZE, bx - 1.5, by - 1.5, z0 + 112.0, bx + 1.5, by + 1.5, z0 + 115.2, uv_scale=16.0, ao=0.88)

    # 5. Stepped Fluted Copper-Patina Bell Dome (Z=118.5..148)
    acc.add_lathe(
        MAT_COPPER, cx, cy,
        [
            (23.8, z0 + 118.5), (22.0, z0 + 124.0), (18.5, z0 + 130.0),
            (13.5, z0 + 136.0), (7.8, z0 + 142.0), (4.2, z0 + 147.0), (3.5, z0 + 148.5),
        ],
        segments=16, uv_scale=36.0, ao=0.94, smooth=True,
    )
    # 6. Turned Brass Finial Spire (Z=148.5..165)
    acc.add_lathe(
        MAT_GOLD, cx, cy,
        [(3.8, z0 + 148.5), (4.5, z0 + 151.0), (2.2, z0 + 153.5), (3.4, z0 + 156.5), (1.2, z0 + 159.5), (0.4, z0 + 165.0)],
        segments=10, uv_scale=16.0, ao=0.98, smooth=True,
    )

    mins = (cx - 22.0, cy - 22.0, z0)
    maxs = (cx + 22.0, cy + 22.0, z0 + 148.0)
    m.add_box(*mins, *maxs, mat_all="clip_player", render=False, detail=True)
    return mins, maxs


def _add_striped_cafe_awning(
    acc: _ExteriorMeshAccumulator,
    wall_face: str,      # 'px' (East-facing wall)
    x_wall: float,
    y0: float, y1: float,
    z_top: float,        # Wall mount height
    z_front: float,      # Front eave height
    proj: float = 34.0,  # Outward projection
) -> None:
    """
    Vintage 1943 Budapest striped cafe awning (budavar_awning_stripe):
    - Sloped striped canopy (double-sided for underside view!)
    - Sculpted scalloped front valance drop (5u wavy cloth skirt)
    - Triangular side gussets + wrought-iron wall rail & twin angled iron support arms
    All offset >= 0.8u proud of wall_face (collide=False, zero Z-fighting).
    """
    sgn = 1.0 if wall_face == "px" else -1.0
    x_in = x_wall + sgn * 0.8
    x_out = x_wall + sgn * (0.8 + proj)
    width = y1 - y0
    u_tiles = max(2.0, round(width / 24.0))

    # 1. Wrought-iron wall header bar & front roller rod
    xa, xb = min(x_in, x_in + sgn * 2.0), max(x_in, x_in + sgn * 2.0)
    acc.add_box(MAT_IRON, xa, y0 - 1.5, z_top - 1.5, xb, y1 + 1.5, z_top + 1.5, uv_scale=16.0, ao=0.80)
    acc.add_cylinder(MAT_IRON, (x_out, y0 - 1.0, z_front), (x_out, y1 + 1.0, z_front), 1.0, 1.0, segments=6, uv_scale=16.0, ao=0.82, cap_bot=True, cap_top=True, smooth=False)

    # 2. Sloped Striped Canopy (subdivided into 6 bays along Y for crisp lighting & scalloped valance!)
    n_bays = 6
    for i in range(n_bays):
        ya = y0 + width * (i / n_bays)
        yb = y0 + width * ((i + 1) / n_bays)
        ym = 0.5 * (ya + yb)
        ua = u_tiles * (i / n_bays)
        ub = u_tiles * ((i + 1) / n_bays)
        um = 0.5 * (ua + ub)
        # Upper cloth face (+Z/+X normal) & underside cloth face (-Z/-X normal, offset 0.5u below)
        top_quad = [(x_in, ya, z_top), (x_out, ya, z_front), (x_out, yb, z_front), (x_in, yb, z_top)]
        top_uvs = [(ua, 0.0), (ua, 0.82), (ub, 0.82), (ub, 0.0)]
        acc.add_poly(MAT_AWNING, top_quad, ao=0.96, outward_hint=(sgn * 0.4, 0.0, 0.9), explicit_uvs=top_uvs)

        bot_quad = [(x_in, yb, z_top - 0.6), (x_out, yb, z_front - 0.6), (x_out, ya, z_front - 0.6), (x_in, ya, z_top - 0.6)]
        bot_uvs = [(ub, 0.0), (ub, 0.82), (ua, 0.82), (ua, 0.0)]
        acc.add_poly(MAT_AWNING, bot_quad, ao=0.68, outward_hint=(-sgn * 0.4, 0.0, -0.9), explicit_uvs=bot_uvs)

        # Scalloped front valance (5-point arched wave per bay, front & back separated by 0.6u)
        z_drop_edge = z_front - 4.2
        z_drop_mid = z_front - 7.0
        for s_face, x_v, ao_v in ((sgn, x_out + sgn * 0.3, 0.94), (-sgn, x_out - sgn * 0.3, 0.66)):
            v_pts_l = [(x_v, ya, z_front), (x_v, ya, z_drop_edge), (x_v, ym, z_drop_mid), (x_v, ym, z_front)]
            v_uv_l  = [(ua, 0.82), (ua, 0.95), (um, 1.0), (um, 0.82)]
            v_pts_r = [(x_v, ym, z_front), (x_v, ym, z_drop_mid), (x_v, yb, z_drop_edge), (x_v, yb, z_front)]
            v_uv_r  = [(um, 0.82), (um, 1.0), (ub, 0.95), (ub, 0.82)]
            acc.add_poly(MAT_AWNING, v_pts_l, ao=ao_v, outward_hint=(s_face, 0.0, 0.0), explicit_uvs=v_uv_l)
            acc.add_poly(MAT_AWNING, v_pts_r, ao=ao_v, outward_hint=(s_face, 0.0, 0.0), explicit_uvs=v_uv_r)

    # 3. Triangular Cloth Side Valance Gussets & Curved Wrought-Iron Support Arms
    for ys, ny_out in ((y0, -1.0), (y1, 1.0)):
        gus_out = [(x_in, ys + ny_out * 0.3, z_top), (x_out, ys + ny_out * 0.3, z_front), (x_in, ys + ny_out * 0.3, z_front)]
        acc.add_poly(MAT_AWNING, gus_out, ao=0.88, outward_hint=(0.0, ny_out, 0.0), explicit_uvs=[(0.0, 0.0), (1.0, 0.8), (0.0, 0.8)])
        gus_in = [(x_in, ys - ny_out * 0.3, z_top), (x_in, ys - ny_out * 0.3, z_front), (x_out, ys - ny_out * 0.3, z_front)]
        acc.add_poly(MAT_AWNING, gus_in, ao=0.66, outward_hint=(0.0, -ny_out, 0.0), explicit_uvs=[(0.0, 0.0), (0.0, 0.8), (1.0, 0.8)])
        # Diagonal wrought-iron brace rod from wall (z_front - 14) to front roller rod
        arm_y = ys - ny_out * 2.0
        acc.add_cylinder(
            MAT_IRON,
            (x_in, arm_y, z_front - 14.0),
            (x_out, arm_y, z_front - 0.5),
            0.95, 0.95, segments=5, uv_scale=16.0, ao=0.80, cap_bot=True, cap_top=True, smooth=False,
        )


def _add_hanging_ruszwurm_sign(
    acc: _ExteriorMeshAccumulator,
    x_wall: float,
    y_center: float,
    z_bot: float,
    proj_dir: float = 1.0,  # +1 for East wall, -1 for West-side East-facing wall
    mat_sign: str = MAT_RUSZWURM,
) -> None:
    """
    Ornate 1943 Budapest wrought-iron hanging shop sign projecting perpendicular to wall:
    - Wall backplate + horizontal wrought-iron arm + curved upper/lower S-scrolls + finial
    - Twin iron suspension rings + double-sided iron-framed signboard displaying `mat_sign`
      with crisp right-side-up [0,1]^2 UVs on both +Y and -Y faces (collide=False).
    """
    x0 = x_wall + proj_dir * 0.8
    x_end = x_wall + proj_dir * 34.0
    z_arm = z_bot + 21.0

    # Wall backplate
    xa, xb = min(x0, x0 + proj_dir * 1.8), max(x0, x0 + proj_dir * 1.8)
    acc.add_box(MAT_IRON, xa, y_center - 2.5, z_bot + 4.0, xb, y_center + 2.5, z_arm + 9.0, uv_scale=16.0, ao=0.82)
    # Horizontal wrought-iron crossbar + finial
    acc.add_cylinder(MAT_IRON, (x0, y_center, z_arm), (x_end, y_center, z_arm), 1.05, 0.95, segments=6, uv_scale=16.0, ao=0.84, cap_top=True, smooth=False)
    # Upper S-scroll brace
    scroll_u = [
        (x0 + proj_dir * 1.2,  y_center, z_arm + 8.0),
        (x0 + proj_dir * 10.0, y_center, z_arm + 7.2),
        (x0 + proj_dir * 18.0, y_center, z_arm + 2.0),
        (x0 + proj_dir * 26.0, y_center, z_arm + 0.5),
    ]
    acc.add_swept_tube(MAT_IRON, scroll_u, [0.95, 0.9, 0.85, 0.8], segments=4, uv_scale=16.0, ao=0.84, cap_end=True)
    # Lower scroll knee brace
    scroll_l = [
        (x0 + proj_dir * 1.2, y_center, z_bot + 6.0),
        (x0 + proj_dir * 5.5, y_center, z_bot + 13.0),
        (x0 + proj_dir * 8.5, y_center, z_arm - 0.5),
    ]
    acc.add_swept_tube(MAT_IRON, scroll_l, [0.95, 0.85, 0.8], segments=4, uv_scale=16.0, ao=0.80, cap_end=True)

    # Double-sided framed signboard (width 22u, height 16u) suspended from crossbar
    sx0 = x0 + proj_dir * 8.0
    sx1 = x0 + proj_dir * 30.0
    sxa, sxb = min(sx0, sx1), max(sx0, sx1)
    sz0, sz1 = z_bot + 1.5, z_bot + 17.5
    # Suspension hanger links
    for hx in (sxa + 3.5, sxb - 3.5):
        acc.add_cylinder(MAT_IRON, (hx, y_center, sz1), (hx, y_center, z_arm), 0.7, 0.7, segments=4, uv_scale=16.0, ao=0.82, smooth=False)
    # Iron bezel frame around signboard (Y in [y_center-1.3 .. y_center+1.3])
    acc.add_box(MAT_IRON, sxa - 1.2, y_center - 1.3, sz0 - 1.2, sxb + 1.2, y_center + 1.3, sz1 + 1.2,
                faces=("nx", "px", "nz", "pz"), uv_scale=16.0, ao=0.84)
    # Inner oak core (edges hidden inside bezel) + proud dual-sided enamel sign faces at y_center +/- 1.5
    # South-facing (-Y): standing South looking North -> left is -X (sxa), right is +X (sxb)
    acc.add_poly(
        mat_sign,
        [(sxa, y_center - 1.5, sz0), (sxb, y_center - 1.5, sz0), (sxb, y_center - 1.5, sz1), (sxa, y_center - 1.5, sz1)],
        ao=0.96, outward_hint=(0.0, -1.0, 0.0),
        explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
    )
    # North-facing (+Y): standing North looking South -> left is +X (sxb), right is -X (sxa)
    acc.add_poly(
        mat_sign,
        [(sxb, y_center + 1.5, sz0), (sxa, y_center + 1.5, sz0), (sxa, y_center + 1.5, sz1), (sxb, y_center + 1.5, sz1)],
        ao=0.96, outward_hint=(0.0, 1.0, 0.0),
        explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
    )


def _add_copper_gutter_and_downspouts(acc: _ExteriorMeshAccumulator):
    """Patinated copper rain gutters (ereszcsatornak) & cylindrical swan-neck downspouts."""
    def add_eave_gutter_x(x_pos: float, y0: float, y1: float, z_eave: float, sgn_x: float):
        # Half-round copper trough (3-facet curved U-channel) + outer lip bead
        acc.add_cylinder(MAT_COPPER, (x_pos, y0, z_eave), (x_pos, y1, z_eave), 2.4, 2.4, segments=6, uv_scale=32.0, ao=0.90, cap_bot=True, cap_top=True, smooth=False)
        # Iron eave hanger straps every 48u
        yy = y0 + 24.0
        while yy < y1 - 16.0:
            acc.add_box(MAT_IRON, x_pos - 2.6, yy - 0.8, z_eave - 2.6, x_pos + 2.6, yy + 0.8, z_eave + 2.6, uv_scale=16.0, ao=0.76)
            yy += 48.0

    def add_copper_downspout(wall_x: float, sgn_x: float, yc: float, z_bot: float, z_eave: float, eave_x: float):
        xp = wall_x + sgn_x * 4.2
        # Collector funnel hopper at eave
        acc.add_cylinder(MAT_COPPER, (eave_x, yc, z_eave - 6.0), (eave_x, yc, z_eave + 1.0), 2.2, 4.2, segments=6, uv_scale=24.0, ao=0.88, cap_top=True, smooth=False)
        # S-shaped swan-neck connecting eave hopper to vertical wall pipe
        neck = [
            (eave_x, yc, z_eave - 5.5),
            (0.5 * (eave_x + xp), yc, z_eave - 10.5),
            (xp, yc, z_eave - 15.0),
        ]
        acc.add_swept_tube(MAT_COPPER, neck, [2.1, 2.0, 2.0], segments=6, uv_scale=24.0, ao=0.86)
        # Vertical cylindrical copper pipe
        acc.add_cylinder(MAT_COPPER, (xp, yc, z_bot + 7.0), (xp, yc, z_eave - 14.5), 2.0, 2.0, segments=8, uv_scale=32.0, ao=0.86, smooth=True)
        # Curved discharge shoe at sidewalk/terrace level
        shoe = [
            (xp, yc, z_bot + 7.5),
            (xp + sgn_x * 2.2, yc, z_bot + 3.8),
            (xp + sgn_x * 5.2, yc, z_bot + 2.0),
        ]
        acc.add_swept_tube(MAT_COPPER, shoe, [2.0, 2.1, 2.2], segments=6, uv_scale=20.0, ao=0.82, cap_end=True)
        # Iron wall-collar straps every 46u
        zs = z_bot + 26.0
        while zs < z_eave - 22.0:
            acc.add_cylinder(MAT_IRON, (xp, yc, zs), (xp, yc, zs + 2.2), 2.6, 2.6, segments=8, uv_scale=16.0, ao=0.76, smooth=False)
            zs += 46.0

    # Central Baroque House East & West eave gutters (eave overhangs at X=304 & X=-240, Z=238)
    add_eave_gutter_x(305.5, -302.0, 238.0, 239.0, 1.0)
    add_eave_gutter_x(-241.5, -302.0, 238.0, 239.0, -1.0)
    # Twin copper swan-neck downspouts on NE & SW corners (clear of existing iron downspouts!)
    add_copper_downspout(288.0, 1.0, 212.0, 6.0, 239.0, 305.5)
    add_copper_downspout(-224.0, -1.0, -274.0, 6.0, 239.0, -241.5)

    # Western Townhouse Row stepped eave gutters along X=-754.5
    add_eave_gutter_x(-754.5, -418.0, -162.0, 245.5, 1.0)
    add_eave_gutter_x(-754.5, -158.0,   94.0, 261.5, 1.0)
    add_eave_gutter_x(-754.5,   98.0,  354.0, 237.5, 1.0)

    # Matthias Church East eave copper gutter & SE/NE corner downspouts (Z=64..298, proud of X=-320/-308)
    add_eave_gutter_x(-306.5, 554.0, 1318.0, 300.5, 1.0)
    add_copper_downspout(-320.0, 1.0, 566.0, 64.0, 300.5, -306.5)
    add_copper_downspout(-320.0, 1.0, 1304.0, 64.0, 300.5, -306.5)


def _add_manhole_covers(acc: _ExteriorMeshAccumulator):
    """9 Cast-iron Budapest street manhole covers (csatornafedelek), 0.45u proud of cobbles (no nz face -> 0 Z-fight)."""
    positions = [
        # Tarnok utca East roadway
        ( 410.0, -280.0,  0.0),
        ( 420.0,  -40.0,  0.0),
        ( 445.0,  220.0,  0.0),
        # Tarnok utca West alley
        (-470.0, -220.0,  0.0),
        (-500.0,   90.0,  0.0),
        # Szentharomsag ter
        (  20.0,  740.0, 64.0),
        ( 460.0,  840.0, 64.0),
        # Hunyadi Courtyard
        ( 180.0, -720.0,  0.0),
        ( 280.0,-1090.0,  0.0),
    ]
    for mx, my, mz in positions:
        # Outer beveled cast-iron frame ring (r=16.5 -> 15.2, z=mz+0.15 .. mz+0.55) + top lid at mz+0.55
        acc.add_cylinder(MAT_IRON, (mx, my, mz + 0.15), (mx, my, mz + 0.55), 16.5, 15.4, segments=12, uv_scale=24.0, ao=0.72, cap_bot=False, cap_top=True, smooth=False)
        # Inner raised circular boss & grip ribs (mz+0.55 .. mz+0.85)
        acc.add_cylinder(MAT_BRONZE, (mx, my, mz + 0.55), (mx, my, mz + 0.85), 11.8, 11.2, segments=12, uv_scale=20.0, ao=0.78, cap_bot=False, cap_top=True, smooth=False)


def _add_stone_wheel_guards(acc: _ExteriorMeshAccumulator):
    """10 Carved 19th-century Buda stone gateway wheel-guards (kerekvetok) hugging archway corners (collide=False)."""
    guards = [
        # Baroque House North & South Kapualj archway corners (resting on Z=6 sidewalk)
        (-53.0,  231.0, 6.0), ( 85.0,  231.0, 6.0),
        (-53.0, -295.0, 6.0), ( 85.0, -295.0, 6.0),
        # Western Townhouse W1 Carriage Gate corners (Z=6 sidewalk)
        (-760.0, -342.0, 6.0), (-760.0, -234.0, 6.0),
        # Habsburg Gate Central Carriageway Pier Corners (Z=0 cobbles)
        (-114.0, -438.0, 0.0), (178.0, -438.0, 0.0),
        (-114.0, -486.0, 0.0), (178.0, -486.0, 0.0),
    ]
    for gx, gy, gz in guards:
        prof = [
            (6.8, gz + 0.35), (6.5, gz + 6.0), (5.5, gz + 16.0),
            (4.4, gz + 23.0), (2.8, gz + 27.0), (0.8, gz + 28.5),
        ]
        acc.add_lathe(MAT_STONE, gx, gy, prof, segments=8, uv_scale=28.0, ao=0.88, cap_top=True, smooth=True)


def _add_antishatter_window_tape(acc: _ExteriorMeshAccumulator):
    """
    1943 wartime anti-shatter criss-cross paper tape strips on select glazed street windows
    (0.7u proud of recessed glass face, strictly inside wooden frame, collide=False).
    """
    def add_tape_x(face_dir: str, x_ext: float, y0: float, y1: float, z0: float, z1: float):
        # Glass outer face in sector1_tarnok_detail is at x_ext - 14.0 (px) or x_ext + 14.0 (nx)
        sgn = 1.0 if face_dir == "px" else -1.0
        xt = (x_ext - 13.3) if face_dir == "px" else (x_ext + 13.3)
        ya, yb = y0 + 3.0, y1 - 3.0
        za, zb = z0 + 5.0, z1 - 3.0
        hw = 1.15
        # Diagonal strip 1 (bottom-left -> top-right) & strip 2 (top-left -> bottom-right)
        for (p0, p1) in [((ya, za), (yb, zb)), ((ya, zb), (yb, za))]:
            dy = p1[0] - p0[0]
            dz = p1[1] - p0[1]
            ln = max(1e-3, math.hypot(dy, dz))
            py_n = -dz / ln * hw
            pz_n =  dy / ln * hw
            # Offset strip 2 slightly prouder (+0.25u) so the X intersection has zero Z-fight!
            x_cur = xt + (0.25 * sgn if p0[1] > p1[1] else 0.0)
            pts = [
                (x_cur, p0[0] - py_n, p0[1] - pz_n),
                (x_cur, p1[0] - py_n, p1[1] - pz_n),
                (x_cur, p1[0] + py_n, p1[1] + pz_n),
                (x_cur, p0[0] + py_n, p0[1] + pz_n),
            ]
            acc.add_poly(MAT_CREAM, pts, uv_scale=16.0, ao=0.95, outward_hint=(sgn, 0.0, 0.0), color_rgb=(244, 236, 214))

    def add_tape_y(face_dir: str, y_ext: float, x0: float, x1: float, z0: float, z1: float):
        sgn = 1.0 if face_dir == "py" else -1.0
        yt = (y_ext - 13.3) if face_dir == "py" else (y_ext + 13.3)
        xa, xb = x0 + 3.0, x1 - 3.0
        za, zb = z0 + 5.0, z1 - 3.0
        hw = 1.15
        for (p0, p1) in [((xa, za), (xb, zb)), ((xa, zb), (xb, za))]:
            dx = p1[0] - p0[0]
            dz = p1[1] - p0[1]
            ln = max(1e-3, math.hypot(dx, dz))
            px_n = -dz / ln * hw
            pz_n =  dx / ln * hw
            y_cur = yt + (0.25 * sgn if p0[1] > p1[1] else 0.0)
            pts = [
                (p0[0] - px_n, y_cur, p0[1] - pz_n),
                (p1[0] - px_n, y_cur, p1[1] - pz_n),
                (p1[0] + px_n, y_cur, p1[1] + pz_n),
                (p0[0] + px_n, y_cur, p0[1] + pz_n),
            ]
            acc.add_poly(MAT_CREAM, pts, uv_scale=16.0, ao=0.95, outward_hint=(0.0, sgn, 0.0), color_rgb=(244, 236, 214))

    # Central Baroque House glazed street windows
    add_tape_x("px",  288.0, -208.0, -144.0,  42.0,  94.0)
    add_tape_x("px",  288.0, -208.0, -144.0, 162.0, 210.0)
    add_tape_x("px",  288.0,  104.0,  168.0, 162.0, 210.0)
    add_tape_x("nx", -224.0,   48.0,  112.0,  42.0,  94.0)
    add_tape_y("py",  224.0,  136.0,  200.0,  42.0,  94.0)
    add_tape_y("ny", -288.0,  136.0,  200.0,  42.0,  94.0)
    # Western Townhouses W1 & W3 glazed windows
    add_tape_x("px", -768.0, -368.0, -312.0, 156.0, 208.0)
    add_tape_x("px", -768.0,  256.0,  312.0,  42.0,  94.0)


def _add_moss_weathering_base_strips(acc: _ExteriorMeshAccumulator):
    """
    Organic weathered moss & creeping grass base bevel strips along stone rampart & church
    footings (strictly proud >= 0.6u of walls and Z >= z0+0.45u, collide=False).
    """
    def add_strip_y(y_wall: float, sgn_y: float, x0: float, x1: float, z0: float, seed: float):
        # Sloped irregular triangular-prism moss fillet along X
        n_seg = max(3, int(round((x1 - x0) / 36.0)))
        for i in range(n_seg):
            xa = x0 + (x1 - x0) * (i / n_seg)
            xb = x0 + (x1 - x0) * ((i + 1) / n_seg)
            ha = 4.8 + 1.8 * math.sin(i * 1.9 + seed)
            hb = 4.8 + 1.8 * math.sin((i + 1) * 1.9 + seed)
            da = 4.2 + 1.2 * math.cos(i * 2.3 + seed)
            db = 4.2 + 1.2 * math.cos((i + 1) * 2.3 + seed)
            y_in = y_wall + sgn_y * 0.65
            p_in_a = (xa, y_in, z0 + ha)
            p_in_b = (xb, y_in, z0 + hb)
            p_out_a = (xa, y_wall + sgn_y * (0.65 + da), z0 + 0.50)
            p_out_b = (xb, y_wall + sgn_y * (0.65 + db), z0 + 0.50)
            mat = MAT_IVY if (i % 2 == 0) else MAT_GRASS
            acc.add_poly(mat, [p_out_a, p_out_b, p_in_b, p_in_a], uv_scale=32.0, ao=0.76,
                         outward_hint=(0.0, sgn_y * 0.7, 0.7), color_rgb=(176, 194, 148))

    def add_strip_x(x_wall: float, sgn_x: float, y0: float, y1: float, z0: float, seed: float):
        n_seg = max(3, int(round((y1 - y0) / 36.0)))
        for i in range(n_seg):
            ya = y0 + (y1 - y0) * (i / n_seg)
            yb = y0 + (y1 - y0) * ((i + 1) / n_seg)
            ha = 4.8 + 1.8 * math.sin(i * 1.9 + seed)
            hb = 4.8 + 1.8 * math.sin((i + 1) * 1.9 + seed)
            da = 4.2 + 1.2 * math.cos(i * 2.3 + seed)
            db = 4.2 + 1.2 * math.cos((i + 1) * 2.3 + seed)
            x_in = x_wall + sgn_x * 0.65
            p_in_a = (x_in, ya, z0 + ha)
            p_in_b = (x_in, yb, z0 + hb)
            p_out_a = (x_wall + sgn_x * (0.65 + da), ya, z0 + 0.50)
            p_out_b = (x_wall + sgn_x * (0.65 + db), yb, z0 + 0.50)
            mat = MAT_IVY if (i % 2 == 0) else MAT_GRASS
            acc.add_poly(mat, [p_out_a, p_out_b, p_in_b, p_in_a], uv_scale=32.0, ao=0.76,
                         outward_hint=(sgn_x * 0.7, 0.0, 0.7), color_rgb=(176, 194, 148))

    # Fisherman's Bastion South Retaining Wall footings (plinth face at Y=538)
    add_strip_y(538.0, -1.0, -310.0, -220.0, 0.0, 1.0)
    add_strip_y(538.0, -1.0,   92.0,  214.0, 0.0, 2.0)
    add_strip_y(538.0, -1.0,  618.0,  918.0, 0.0, 3.0)
    # Turul Terrace West & South footings (plinth at X=662, Y=-458)
    add_strip_x(662.0, -1.0, -438.0, -150.0, 0.0, 4.0)
    add_strip_x(662.0, -1.0,   22.0,  246.0, 0.0, 5.0)
    add_strip_y(-458.0, -1.0, 680.0,  920.0, 0.0, 6.0)
    # Matthias Church South & East plinth footings (Y=550, X=-310)
    add_strip_y(550.0, -1.0, -980.0, -772.0,  0.0, 7.0)
    add_strip_y(550.0, -1.0, -732.0, -556.0,  0.0, 8.0)
    add_strip_x(-310.0, 1.0,  608.0,  724.0, 64.0, 9.0)
    add_strip_x(-310.0, 1.0,  972.0, 1096.0, 64.0, 10.0)
    # Habsburg Gate dwarf wall footings (Y=-449 & Y=-475)
    add_strip_y(-449.0,  1.0, -396.0, -176.0, 0.0, 11.0)
    add_strip_y(-475.0, -1.0,  242.0,  582.0, 0.0, 12.0)


def _add_kubelwagen_scorch_ring(acc: _ExteriorMeshAccumulator, cx: float = 456.0, cy: float = 64.0, z0: float = 0.0):
    """
    Multi-ring charred scorched soot & ash decal beneath the burning German Kubelwagen at (456, 64, 0):
    - Proud at Z = 0.48u (top-only pz normal, strictly within X[340..540] street cobbles -> 0 Z-fight!)
    - Dark charred core fading radially to weathered soot rim + low charred ash rubble lumps (collide=False).
    """
    n_seg = 18
    rings_spec = [
        (0.0,  0.0,  0.56, 0.35, (28, 25, 24)),
        (36.0, 48.0, 0.54, 0.36, (38, 34, 32)),
        (56.0, 72.0, 0.50, 0.44, (64, 58, 54)),
        (72.0, 88.0, 0.46, 0.58, (108, 100, 94)),
    ]
    angs = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
    ring_pts = []
    for ri, (rx, ry, dz, ao_r, col) in enumerate(rings_spec):
        if ri == 0:
            ring_pts.append([(cx, cy, z0 + dz)])
        else:
            pts = []
            for k, a in enumerate(angs):
                # Organic jagged blast/soot contour
                j = 1.0 + 0.12 * math.sin(a * 3.0 + ri * 1.4) + 0.08 * math.cos(a * 5.0 - ri)
                pts.append((cx + math.cos(a) * rx * j, cy + math.sin(a) * ry * j, z0 + dz))
            ring_pts.append(pts)

    # Inner fan
    c_pt = ring_pts[0][0]
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        acc.add_poly(
            MAT_SOOT_ROCK,
            [c_pt, ring_pts[1][k], ring_pts[1][kn]],
            uv_scale=48.0,
            ao=[rings_spec[0][3], rings_spec[1][3], rings_spec[1][3]],
            outward_hint=(0.0, 0.0, 1.0),
            color_rgb=[rings_spec[0][4], rings_spec[1][4], rings_spec[1][4]],
        )
    # Concentric radial fade rings
    for ri in range(1, len(rings_spec) - 1):
        ao_a, col_a = rings_spec[ri][3], rings_spec[ri][4]
        ao_b, col_b = rings_spec[ri + 1][3], rings_spec[ri + 1][4]
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            acc.add_poly(
                MAT_SOOT_ROCK,
                [ring_pts[ri][k], ring_pts[ri + 1][k], ring_pts[ri + 1][kn], ring_pts[ri][kn]],
                uv_scale=48.0,
                ao=[ao_a, ao_b, ao_b, ao_a],
                outward_hint=(0.0, 0.0, 1.0),
                color_rgb=[col_a, col_b, col_b, col_a],
            )
    # 6 Scattered charred ash & scorched debris mounds right around the burning tires
    for di, (dx, dy, rad) in enumerate([(-42, 22, 4.5), (-38, -28, 3.8), (46, 36, 4.2), (44, -18, 3.6), (-18, 66, 4.0), (22, -52, 3.5)]):
        acc.add_organic_lobe(
            MAT_SOOT_ROCK, (cx + dx, cy + dy, z0 + 1.4), (rad, rad * 0.85, 1.8),
            seed=30.0 + di, bump=0.14, ao_top=0.44, ao_bot=0.35, uv_scale=24.0, subdiv=0,
            color_top=(58, 52, 48), color_bot=(34, 30, 28), flatten_axis=(2, -1.0),
        )


def _build_street_furniture_and_weathering(acc: _ExteriorMeshAccumulator, m: CoD2MapBuilder, clip_records: list):
    # 2A. 10 Custom 3D Wrought-Iron Buda Gas Streetlamps
    for name, lx, ly, lz, yaw in CUSTOM_LAMP_SPECS:
        mins, maxs = _add_buda_gas_streetlamp(acc, m, lx, ly, lz, yaw_deg=yaw)
        clip_records.append((name, mins, maxs))

    # 2B. Iconic Cylindrical Budapest Hirdetooszlop (Litfassaule)
    mins, maxs = _add_budapest_litfassaule(acc, m, 145.0, 330.0, 0.0)
    clip_records.append(("Litfas_Tarnok_N", mins, maxs))

    # 2C. 3 Vintage Striped Cafe Awnings (proud of Tarnok Baroque House & Townhouse W2!)
    _add_striped_cafe_awning(acc, "px",  288.0,  100.0,  170.0, 105.0, 90.0, proj=34.0)  # Open Cafe Window
    _add_striped_cafe_awning(acc, "px",  288.0, -214.0, -138.0, 105.0, 90.0, proj=34.0)  # Apothecary Window
    _add_striped_cafe_awning(acc, "px", -768.0,  -64.0,    0.0, 106.0, 93.0, proj=30.0)  # Townhouse W2 Shopfront

    # Ornate Wrought-Iron Hanging Ruszwurm Shop Signs
    _add_hanging_ruszwurm_sign(acc,  288.0,  76.0, 82.0, proj_dir=1.0, mat_sign=MAT_RUSZWURM)
    _add_hanging_ruszwurm_sign(acc, -768.0,  18.0, 82.0, proj_dir=1.0, mat_sign=MAT_RUSZWURM)
    # Also dress the existing Shop Portal hanging board (X[298..316], Y[-1.5..1.5], Z[90..104]) proud at Y = +/-2.2!
    acc.add_poly(
        MAT_RUSZWURM,
        [(298.5, -2.2, 90.5), (315.5, -2.2, 90.5), (315.5, -2.2, 103.5), (298.5, -2.2, 103.5)],
        ao=0.96, outward_hint=(0.0, -1.0, 0.0),
        explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
    )
    acc.add_poly(
        MAT_RUSZWURM,
        [(315.5, 2.2, 90.5), (298.5, 2.2, 90.5), (298.5, 2.2, 103.5), (315.5, 2.2, 103.5)],
        ao=0.96, outward_hint=(0.0, 1.0, 0.0),
        explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
    )

    # 2 Authentic 1943 Air-Raid Shelter Enamel Signs (budavar_shelter_sign) near Kazamata Cellar Entrances
    # Near Mid Cellar Doorway on Baroque House West Wall (X=-224 -> proud at X=-225.4, Y[-12..14], Z[66..84])
    acc.add_box(MAT_IRON, -225.2, -13.0, 65.0, -224.2, 15.0, 85.0, faces=("nx", "ny", "py", "nz", "pz"), uv_scale=16.0, ao=0.80)
    acc.add_poly(
        MAT_SHELTER,
        [(-225.6, 14.0, 66.0), (-225.6, -12.0, 66.0), (-225.6, -12.0, 84.0), (-225.6, 14.0, 84.0)],
        ao=0.94, outward_hint=(-1.0, 0.0, 0.0),
        explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
    )
    # Near North Kazamata Stairwell Exit on Matthias Church South Wall (Y=560 -> proud at Y=558.4, X[-586..-558], Z[66..84])
    acc.add_box(MAT_IRON, -587.0, 558.8, 65.0, -557.0, 559.8, 85.0, faces=("ny", "nx", "px", "nz", "pz"), uv_scale=16.0, ao=0.80)
    acc.add_poly(
        MAT_SHELTER,
        [(-586.0, 558.4, 66.0), (-558.0, 558.4, 66.0), (-558.0, 558.4, 84.0), (-586.0, 558.4, 84.0)],
        ao=0.94, outward_hint=(0.0, -1.0, 0.0),
        explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
    )

    # 2D. Copper Rain Gutters & Downspouts, Manholes, Wheel-Guards, Window Tape, Moss & Scorch Ring
    _add_copper_gutter_and_downspouts(acc)
    _add_manhole_covers(acc)
    _add_stone_wheel_guards(acc)
    _add_antishatter_window_tape(acc)
    _add_moss_weathering_base_strips(acc)
    _add_kubelwagen_scorch_ring(acc, 456.0, 64.0, 0.0)


# =============================================================================
# 4. DELIVERABLE 3: REFINED FLAK 88 DETAILS (HUNYADI COURTYARD)
# =============================================================================

def _build_refined_flak88_details(acc: _ExteriorMeshAccumulator, cx: float = 416.0, cy: float = -640.0, z0: float = 0.0):
    """
    High-detail non-colliding SmoothMesh micro-architecture tightly hugging the existing
    Flak 88 emplacement at (416, -640, 0) without modifying ANY collision/jump bounds:
      - Swept angled steel gun shield wings, upper sloped brow cowl, sight hood, rivets & handwheels
      - Smooth tapered 12-sided barrel jacket + 4-baffle perforated Flak 88 muzzle brake
      - Twin gleaming brass recoil recuperator cylinders + rear sliding breech & gunner seat
      - 3 slatted wicker/oak 88mm ammo baskets with protruding brass shells + 14 spent brass casings
    """
    # Existing Flak 88 reference bounds:
    #   shield: X[cx-28..cx+28], Y[cy+12..cy+18], Z[22..68]
    #   barrel: rear X[cx-3..cx+3], Y[cy+18..cy+96], Z[44..50]; front X[cx-2..cx+2], Y[cy+96..cy+148], Z[45..49]
    #   cradle: X[cx-16..cx+16], Y[cy-12..cy+12], Z[34..52]

    # 1. Swept Angled Steel Gun Shield Cheek Wings (flanking X = cx +/- 28.5, angling back to Y = cy - 4)
    for sgn in (-1.0, 1.0):
        x_in = cx + sgn * 28.5
        x_out = cx + sgn * 42.0
        y_f = cy + 16.5
        y_b = cy - 2.0
        t_x = sgn * 1.6
        # Front face, rear face, outer edge, top & bottom edges of angled armor plate (Z = 20..68)
        p_f0, p_f1 = (x_in, y_f, z0 + 20.0), (x_out, y_b, z0 + 20.0)
        p_f2, p_f3 = (x_out, y_b, z0 + 68.0), (x_in, y_f, z0 + 68.0)
        p_b0, p_b1 = (x_in - t_x, y_f - 2.2, z0 + 20.0), (x_out - t_x, y_b - 2.2, z0 + 20.0)
        p_b2, p_b3 = (x_out - t_x, y_b - 2.2, z0 + 68.0), (x_in - t_x, y_f - 2.2, z0 + 68.0)
        acc.add_poly(MAT_IRON, [p_f0, p_f1, p_f2, p_f3], uv_scale=32.0, ao=0.90, outward_hint=(sgn * 0.7, 0.7, 0.0))
        acc.add_poly(MAT_IRON, [p_b1, p_b0, p_b3, p_b2], uv_scale=32.0, ao=0.72, outward_hint=(-sgn * 0.7, -0.7, 0.0))
        acc.add_poly(MAT_IRON, [p_f1, p_b1, p_b2, p_f2], uv_scale=24.0, ao=0.84, outward_hint=(sgn, -0.3, 0.0))
        acc.add_poly(MAT_IRON, [p_f3, p_f2, p_b2, p_b3], uv_scale=24.0, ao=0.94, outward_hint=(0.0, 0.0, 1.0))

    # Sloped Armored Upper Brow Plate angling back from Z=68.5..75.5 over the shield
    acc.add_poly(MAT_IRON, [(cx - 28.0, cy + 18.0, z0 + 68.5), (cx + 28.0, cy + 18.0, z0 + 68.5),
                            (cx + 26.0, cy + 6.0,  z0 + 75.5), (cx - 26.0, cy + 6.0,  z0 + 75.5)],
                 uv_scale=32.0, ao=0.94, outward_hint=(0.0, 0.5, 0.85))
    acc.add_poly(MAT_IRON, [(cx + 28.0, cy + 16.0, z0 + 67.5), (cx - 28.0, cy + 16.0, z0 + 67.5),
                            (cx - 26.0, cy + 6.0,  z0 + 73.8), (cx + 26.0, cy + 6.0,  z0 + 73.8)],
                 uv_scale=32.0, ao=0.70, outward_hint=(0.0, -0.5, -0.85))

    # Armor Rivet Studs & Gunner Sight Aperture Hood proud on front shield face (Y = cy + 18.6)
    acc.add_box(MAT_BRONZE, cx - 22.0, cy + 18.2, z0 + 50.0, cx - 10.0, cy + 23.0, z0 + 60.0,
                faces=("nx", "px", "py", "nz", "pz"), uv_scale=16.0, ao=0.88)
    for rx in (-24.0, -14.0, 14.0, 24.0):
        for rz in (26.0, 44.0, 62.0):
            acc.add_box(MAT_BRONZE, cx + rx - 1.0, cy + 18.2, z0 + rz - 1.0, cx + rx + 1.0, cy + 19.6, z0 + rz + 1.0,
                        faces=("nx", "px", "py", "nz", "pz"), uv_scale=12.0, ao=0.92)

    # Twin Bronze Elevation & Traverse Handwheels flanking gun cradle
    for hx in (cx - 19.5, cx + 19.5):
        acc.add_cylinder(MAT_BRONZE, (hx, cy + 2.0, z0 + 42.0), (hx + (2.0 if hx > cx else -2.0), cy + 2.0, z0 + 42.0),
                         6.0, 6.0, segments=10, uv_scale=20.0, ao=0.92, cap_bot=True, cap_top=True, smooth=False)

    # 2. Smooth Tapered Cylindrical 88mm Gun Barrel Sleeve & Perforated Muzzle Brake (pointing +Y)
    # Wraps cleanly outside existing square barrel (+/-3u rear, +/-2u front) at center (cx, y, z0 + 47.0)!
    zb_c = z0 + 47.0
    acc.add_cylinder(MAT_IRON, (cx, cy + 18.4, zb_c), (cx, cy + 96.0, zb_c), 4.8, 3.8, segments=12, uv_scale=32.0, ao=0.88, smooth=True)
    acc.add_cylinder(MAT_IRON, (cx, cy + 96.0, zb_c), (cx, cy + 148.5, zb_c), 3.6, 2.9, segments=12, uv_scale=32.0, ao=0.90, smooth=True)
    # Barrel reinforcement collars
    for y_col, r_col in ((cy + 58.0, 5.1), (cy + 96.0, 4.4), (cy + 144.0, 3.5)):
        acc.add_cylinder(MAT_BRONZE, (cx, y_col - 2.0, zb_c), (cx, y_col + 2.0, zb_c), r_col, r_col, segments=12, uv_scale=20.0, ao=0.90, cap_bot=True, cap_top=True, smooth=True)

    # Perforated Multi-Baffle German Flak 88 Muzzle Brake (Y = cy + 148.5 .. cy + 164.0, clear of Habsburg fence at Y=-462!)
    y_mb = cy + 148.5
    acc.add_cylinder(MAT_IRON, (cx, y_mb, zb_c), (cx, y_mb + 2.5, zb_c), 3.4, 4.6, segments=10, uv_scale=20.0, ao=0.86, cap_bot=True, smooth=True)
    # 3 Spaced Baffle Rings with side-vent recesses (4 iron bridge ribs connecting the baffles)
    for bi in range(3):
        yb0 = y_mb + 2.5 + bi * 4.5
        acc.add_cylinder(MAT_IRON, (cx, yb0, zb_c), (cx, yb0 + 2.2, zb_c), 4.6, 4.6, segments=10, uv_scale=16.0, ao=0.88, cap_bot=True, cap_top=True, smooth=True)
        if bi < 2:
            # Narrow core tube + 4 vent struts between baffles
            acc.add_cylinder(MAT_IRON, (cx, yb0 + 2.2, zb_c), (cx, yb0 + 4.5, zb_c), 2.8, 2.8, segments=8, uv_scale=16.0, ao=0.68, smooth=True)
            for ang_s in (0.0, 0.5 * math.pi, math.pi, 1.5 * math.pi):
                sx = cx + math.cos(ang_s) * 4.1
                sz = zb_c + math.sin(ang_s) * 4.1
                acc.add_cylinder(MAT_IRON, (sx, yb0 + 2.0, sz), (sx, yb0 + 4.7, sz), 0.75, 0.75, segments=4, uv_scale=12.0, ao=0.82, smooth=False)
    # Dark muzzle bore recess face at tip
    acc.add_cylinder(MAT_GLASS_DARK, (cx, y_mb + 13.7, zb_c), (cx, y_mb + 14.4, zb_c), 2.4, 2.4, segments=8, uv_scale=12.0, ao=0.40, cap_top=True, smooth=False)

    # 3. Twin Gleaming Brass Recoil Recuperator Cylinders (above & below barrel) + Sliding Breech & Gunner Seat
    for z_rec in (zb_c + 8.0, zb_c - 8.0):
        acc.add_cylinder(MAT_GOLD, (cx, cy + 18.5, z_rec), (cx, cy + 92.0, z_rec), 2.7, 2.4, segments=10, uv_scale=28.0, ao=0.96, cap_bot=True, cap_top=True, smooth=True)
        # Iron mounting clamps tying recuperators to main barrel
        for yc_cl in (cy + 36.0, cy + 72.0):
            acc.add_box(MAT_IRON, cx - 3.6, yc_cl - 1.5, min(z_rec, zb_c), cx + 3.6, yc_cl + 1.5, max(z_rec, zb_c), uv_scale=16.0, ao=0.80)

    # Rear Sliding Breech Block & Brass Loading Tray (Y = cy - 30 .. cy - 12.5, Z = 40..53)
    acc.add_box(MAT_IRON, cx - 7.5, cy - 26.0, z0 + 40.0, cx + 7.5, cy - 12.5, z0 + 54.0, uv_scale=24.0, ao=0.82)
    acc.add_box(MAT_BRONZE, cx - 4.5, cy - 35.0, z0 + 42.0, cx + 4.5, cy - 26.0, z0 + 45.0, uv_scale=20.0, ao=0.88)
    # Gunner's side steel seat (left rear of cradle)
    acc.add_cylinder(MAT_IRON, (cx - 22.0, cy - 12.0, z0 + 18.0), (cx - 22.0, cy - 12.0, z0 + 28.0), 1.4, 1.4, segments=6, uv_scale=16.0, ao=0.78, smooth=False)
    acc.add_cylinder(MAT_IRON, (cx - 22.0, cy - 12.0, z0 + 28.0), (cx - 22.0, cy - 12.0, z0 + 30.5), 7.0, 7.2, segments=8, uv_scale=20.0, ao=0.86, cap_bot=True, cap_top=True, smooth=False)

    # 4. Three Slatted Wicker/Oak 88mm Ammo Baskets (Munitionskorbe) with Protruding Brass Shells
    baskets = [
        (cx - 38.0, cy - 30.0,  18.0),
        (cx - 22.0, cy - 42.0, -24.0),
        (cx + 34.0, cy - 32.0,  12.0),
    ]
    for bx, by, byaw in baskets:
        # Rectangular oak/wicker 3-round carrying case lying flat or upright (upright cylindrical-pack basket, 14x10x24u)
        acc.add_box(MAT_OAK, bx - 9.0, by - 5.5, z0 + 0.4, bx + 9.0, by + 5.5, z0 + 22.0, faces=("nx", "px", "ny", "py", "pz"), uv_scale=24.0, ao=0.84)
        # Iron reinforcement clasp bands
        acc.add_box(MAT_IRON, bx - 9.5, by - 6.0, z0 + 4.0, bx + 9.5, by + 6.0, z0 + 6.2, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=16.0, ao=0.78)
        acc.add_box(MAT_IRON, bx - 9.5, by - 6.0, z0 + 17.0, bx + 9.5, by + 6.0, z0 + 19.2, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=16.0, ao=0.78)
        # 3 Protruding gleaming 88mm brass shell bases inside open basket top
        for sx_off in (-5.0, 0.0, 5.0):
            acc.add_cylinder(MAT_GOLD, (bx + sx_off, by, z0 + 22.0), (bx + sx_off, by, z0 + 26.5), 2.1, 2.0, segments=8, uv_scale=16.0, ao=0.98, cap_top=True, smooth=True)

    # 5. 14 Scattered Gleaming Spent 88mm Brass Shell Casings behind the breech on the cobbles
    casing_specs = [
        (-16, -34,  22), (-10, -44,  68), ( -2, -38, 130), (  8, -42,  15),
        ( 16, -36,  95), ( 22, -48, 152), ( -8, -54,  42), (  4, -52, 112),
        ( 14, -56,  75), (-24, -22,  35), ( 26, -24, 140), ( -4, -60,   8),
        ( 18, -28,  55), (-14, -48, 165),
    ]
    for dx, dy, ang_deg in casing_specs:
        ang = math.radians(ang_deg)
        ux, uy = math.cos(ang), math.sin(ang)
        sx, sy = cx + dx, cy + dy
        p0 = (sx - ux * 7.5, sy - uy * 7.5, z0 + 1.8)
        p1 = (sx + ux * 7.5, sy + uy * 7.5, z0 + 1.8)
        acc.add_cylinder(MAT_GOLD, p0, p1, 1.55, 1.35, segments=6, uv_scale=16.0, ao=0.96, cap_bot=True, cap_top=True, smooth=False)


# =============================================================================
# 5. PUBLIC ENTRY POINT
# =============================================================================

def build_exterior_1943_living_city(m: CoD2MapBuilder) -> dict[str, int]:
    """
    Populates Sectors 1-5 exteriors of mp_budavar with 1943 Budapest living-city vegetation,
    wrought-iron gas lamps, cylindrical Litfassaule, striped awnings, Ruszwurm hanging signs,
    copper gutters, manholes, wheel-guards, anti-shatter tape, moss, Kubelwagen soot ring,
    and refined Flak 88 micro-details.
    Returns summary statistics dict (verts, tris, meshes, clip_boxes).
    """
    prev_sector = getattr(m, "current_sector", 1)
    m.set_sector(1)

    acc = _ExteriorMeshAccumulator(sector_id=1)
    clip_records: list[tuple[str, tuple[float, float, float], tuple[float, float, float]]] = []

    _build_vegetation(acc, m, clip_records)
    _build_street_furniture_and_weathering(acc, m, clip_records)
    _build_refined_flak88_details(acc, cx=416.0, cy=-640.0, z0=0.0)

    stats = acc.emit_to(m)
    stats["clip_boxes"] = len(clip_records)
    m.set_sector(prev_sector)
    return stats


# =============================================================================
# 6. BUILT-IN SELF-TEST & FULL CLEARANCE AUDIT
# =============================================================================

def _run_self_test() -> None:
    print("=== Running exterior_1943_living_city.py Self-Test ===")
    m = CoD2MapBuilder("mp_budavar_test")
    stats = build_exterior_1943_living_city(m)

    total_v = 0
    total_t = 0
    slivers = 0
    folds = 0
    bad_uvs = 0
    bad_lm = 0
    bad_nrm = 0
    bad_mats: list[str] = []
    mat_breakdown: dict[str, list[int]] = {}

    for sm in m.smooth_meshes:
        vc = int(sm.positions.shape[0])
        tc = int(sm.tris.shape[0])
        total_v += vc
        total_t += tc
        entry = mat_breakdown.setdefault(sm.material, [0, 0, 0])
        entry[0] += vc
        entry[1] += tc
        entry[2] += 1

        if sm.material not in VERIFIED_LIVING_CITY_MATS:
            bad_mats.append(sm.material)

        pos = sm.positions.astype(np.float64)
        nrm = sm.normals.astype(np.float64)
        tris = sm.tris

        # Unit normals
        nlen = np.linalg.norm(nrm, axis=1)
        bad_nrm += int(np.sum(np.abs(nlen - 1.0) > 0.01))
        # Finite UVs & bounded LM UVs
        bad_uvs += int(np.sum(~np.isfinite(sm.uvs)) + np.sum(np.abs(sm.uvs) >= 512.0))
        bad_lm += int(np.sum((sm.lm_uvs_norm < 0.0) | (sm.lm_uvs_norm > 1.0)))

        # Slivers & vertex-normal folds
        p0, p1, p2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
        cr = np.cross(p1 - p0, p2 - p0)
        csq = np.sum(cr * cr, axis=1)
        slivers += int(np.sum(csq < 4.0e-3))
        fold_mask = np.zeros(tc, dtype=bool)
        for k in range(3):
            fold_mask |= (np.sum(cr * nrm[tris[:, k]], axis=1) <= 0.0)
        folds += int(np.sum(fold_mask))

    print(f"SmoothMeshes : {len(m.smooth_meshes)}")
    print(f"Total Verts  : {total_v} / 32000 ({100.0 * total_v / 32000.0:.1f}%)")
    print(f"Total Tris   : {total_t}")
    print(f"Slivers      : {slivers} (|cross|^2 < 4e-3)")
    print(f"Normal Folds : {folds}")
    print(f"Bad Normals  : {bad_nrm}, Bad UVs: {bad_uvs}, Bad LM UVs: {bad_lm}")
    print(f"Unverified Materials: {bad_mats}")
    print("\nPer-Material Breakdown:")
    for mat_k, (mv, mt, mm) in sorted(mat_breakdown.items()):
        print(f"  {mat_k:26s}: {mv:6d} verts | {mt:6d} tris | {mm} mesh(es)")

    # Clearance check for ALL new clip_player boxes against spawns, doorways, stairs, jumps, flags, radios & existing lamps
    print("\n--- Checking ALL new clip_player boxes (>= 56u clearance) ---")
    from budavar_world_builder import build_mp_budavar
    from cod2_qa_audit import _build_solid_tester

    full_map = build_mp_budavar()
    hits = _build_solid_tester(full_map)

    spawns = []
    lamps = []
    for e in full_map.entities:
        cn = e.get("classname", "")
        if "spawn" in cn or cn == "mp_global_intermission":
            spawns.append(tuple(map(float, e["origin"].split())))
        if e.get("model", "").endswith("prop_streetlamp_off"):
            lamps.append(tuple(map(float, e["origin"].split())))

    doorways = [
        (592, 1176, 66), (684, 1072, 66), (872, 1056, 210), (-340, 848, 66),
        (-440, 580, 66), (-176, -48, 4), (224, -48, 4), (32, -462, 2),
        (-656, -688, 2), (-276, -872, 2), (-276, -1112, 2), (-268, -828, 142), (-458, -64, -126),
    ]
    stair_pts = [
        (-168, 96, 2), (-168, 160, 2), (76, 160, 128),
        (330, 356, 0), (330, 572, 64), (502, 356, 0), (502, 572, 64),
        (-64, 388, 0), (-64, 572, 64), (628, 1212, 64), (628, 1280, 64), (892, 1280, 208),
        (-440, 404, 0), (-440, 584, 64), (-932, 696, 64), (-932, 632, 64), (-716, 632, 176),
        (800, 376, 0), (800, 228, 40), (564, -64, 0), (700, -64, 40),
        (-952, -1160, 0), (-952, -1248, 0), (-648, -1248, 140),
        (-216, -608, 0), (-216, -844, 140),
        (-624, 326, -128), (-624, 516, 0), (-560, 516, 0),
        (-460, -64, -128), (-252, -64, 0), (-624, -404, -128), (-624, -636, 0),
    ]
    jump_pts = [
        (32, 240, 128), (32, 274, 164), (-48, 96, 128), (-48, 126, 158),
        (96, -160, 2), (152, -160, 38), (-360, 112, 0), (-360, 160, 36),
        (456, -40, 0), (456, 12, 34), (456, 64, 58), (140, 592, 64), (140, 554, 100),
        (896, 800, 64), (942, 800, 100), (278, 1280, 64), (278, 1322, 100),
        (840, 800, 208), (800, 800, 244), (904, 786, 208), (942, 786, 244),
        (740, 1200, 208), (740, 1242, 244), (432, 688, 64), (432, 736, 100),
        (-436, 900, 176), (-481, 900, 211), (-600, 636, 176), (-600, 680, 211),
        (-636, 780, 64), (-636, 816, 100), (-636, 1168, 80), (-636, 1212, 116),
        (896, 148, 40), (942, 148, 76), (942, 88, 108),
        (380, -424, 0), (380, -444.5, 36), (380, -500, 0), (380, -479.5, 36),
        (700, -88, 40), (752, -88, 76), (-316, -1076, 140), (-274, -1076, 176),
        (-216, -844, 140), (-216, -882, 176), (-48, -712, 0), (-48, -760, 36),
        (-624, 316, 0), (-624, 346, 36), (-360, -156, 0), (-360, -126, 36),
        (-624, -380, 0), (-624, -410, 36), (-656, 0, -128), (-716, 0, -92),
    ]
    radios_flags = [(240, 720, 64), (816, 32, 40), (32, -80, 2), (-624, 0, -128), (224, -960, 0), (240, 1152, 64), (192, -1184, 0)]
    protected = spawns + doorways + stair_pts + jump_pts + radios_flags

    min_clearance = 9999.0
    solid_overlaps = 0
    for idx, b in enumerate(m.world_brushes):
        bx0, by0, bz0 = b.mins
        bx1, by1, bz1 = b.maxs
        cx, cy = 0.5 * (bx0 + bx1), 0.5 * (by0 + by1)
        # Distance from AABB to nearest protected point on same Z band
        best_d = 9999.0
        for px, py, pz in protected:
            if abs(pz - bz0) > 90.0:
                continue
            dx = max(bx0 - px, 0.0, px - bx1)
            dy = max(by0 - py, 0.0, py - by1)
            best_d = min(best_d, math.hypot(dx, dy))
        min_lamp = min(math.hypot(cx - lx, cy - ly) for lx, ly, _ in lamps)
        bh = hits(bx0, by0, bz0 + 2.0, bx1, by1, bz1)
        flr = hits(cx - 5.0, cy - 5.0, bz0 - 4.0, cx + 5.0, cy + 5.0, bz0 + 1.0)
        solid_overlaps += len(bh)
        min_clearance = min(min_clearance, best_d)
        print(f"  clip#{idx:02d} ({cx:6.1f},{cy:7.1f},{bz0:4.1f}..{bz1:5.1f}): edge_clear={best_d:5.1f}u min_lamp={min_lamp:5.1f}u hits={len(bh)} floor={len(flr)>0}")
        assert best_d >= 56.0, f"clip#{idx} too close to protected point ({best_d:.1f}u < 56u)!"
        assert min_lamp >= 60.0, f"clip#{idx} overlaps existing streetlamp ({min_lamp:.1f}u)!"
        assert len(bh) == 0, f"clip#{idx} overlaps existing solid brush {bh[0].mins}..{bh[0].maxs}!"
        assert len(flr) > 0, f"clip#{idx} is floating (no floor beneath)!"

    assert total_v <= 32000, f"Vertex budget exceeded: {total_v} > 32000!"
    assert slivers == 0, f"Sliver triangles detected: {slivers}!"
    assert folds == 0, f"Vertex-normal folds detected: {folds}!"
    assert bad_nrm == 0 and bad_uvs == 0 and bad_lm == 0, "Vertex attribute defect detected!"
    assert not bad_mats, f"Unverified materials used: {bad_mats}"
    print(f"\nALL CHECKS PASSED! verts={total_v}/32000, tris={total_t}, meshes={len(m.smooth_meshes)}, "
          f"min_clip_clearance={min_clearance:.1f}u (>= 56u), solid_overlaps={solid_overlaps}, 0 slivers, 0 folds.")


if __name__ == "__main__":
    _run_self_test()
