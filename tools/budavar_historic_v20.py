#!/usr/bin/python3
"""
1943 Budapest Architectural Heritage & Living Historic Landmark Module for mp_budavar v2.0 (CoD2 1.3)
====================================================================================================
Exports `build_budavar_historic_v20(m: CoD2MapBuilder) -> dict[str, int]` adding five signature
historically grounded Buda Castle landmarks and street furniture ensembles to Sectors 1–5:

  1. Szentháromság-oszlop (Baroque Holy Trinity Plague Column on Szentháromság tér at (-80, 880, 64)):
     - Stepped jumpable hexagonal limestone plinth (Tier 1 +16u, Tier 2 +32u)
     - Hexagonal wrought-iron filigree balustrade fence posts & scrollwork rails
     - Sculpted Baroque relief pedestal with 6 S-scroll volute buttresses & gilded bronze medallions
     - Tall fluted/helical Baroque cloud-obelisk shaft with spiraling stone cloud volutes &
       3 gilded starburst medallions
     - SDF-sculpted Baroque Holy Trinity Crown Group (billowing cloud throne, enthroned God the Father
       with triple tiara, Christ with Cross, central Royal Orb & Holy Spirit Dove glory, ~2,500–3,800
       verts via Surface Nets + Taubin smooth + clamped SDF re-projection) + gilded sunburst cross finial
     - Clean upper shaft `clip_player` hull leaving Tier 1 & Tier 2 steps 100% walkable/jumpable

  2. Medieval Gothic Sitting Niches (`sedilia`) in Tárnok utca Archways (6 niches / 3 coupled pairs):
     - Authentic 14th–15th century Buda Castle pointed-trefoil limestone sitting niches flanking
       the Central Baroque House North & South Kapualj archways and Western Townhouse W2 portal
     - Recessed dark gothic stone shadow back panel (proud >= 0.6u -> 0 Z-fighting), carved stone
       bench seat & corbel legs, flanking Gothic colonnettes & swept pointed-trefoil arch hood

  3. 1943 Budapest Green Cast-Iron Telephone Booth (`budapesti telefonfülke`) + Hungarian Royal Postbox:
     - Placed at the scenic South-West Tárnok utca corner (-340, -340, 0) & (-304, -340, 0)
       (>= 160u clear of all spawns, doors, stairs, jumps, trees, lamps & Litfassaule!)
     - Multi-pane glazed copper-slate/forest-green steel booth, chamfered mullions, stepped copper
       cupola roof, gilded "TELEFON" transom frieze, internal rotary payphone + handset & clip_player
     - Fluted cast-iron Hungarian Royal Post (`M. Kir. Posta`) postbox with curved hood, mail slot,
       gilded Hungarian crown finial & `budavar_posta_sign` enamel plaque

  4. Vintage "ARANY SAS PATIKA" Hanging Apothecary Sign + 3 `budavar_posta_sign` Enamel Plaques:
     - Ornate wrought-iron S-scroll bracket + dual-sided `budavar_arany_sas_sign` guild board
       crowned with a gilded heraldic eagle/crown crest on the Tárnok utca Apothecary wing
     - 3 framed `budavar_posta_sign` enamel plaques mounted 0.6u proud beside main Castle portals

  5. Carved Lion-Head Buda Wall Drinking Fountain (`falikút`) + 6 Classic Buda Park Benches:
     - Sculpted semicircular fluted limestone wall basin filled with `budavar_danube_water`,
       carved limestone & Zsolnay eosin medallion backplate, 3D bronze lion-head waterspout &
       shimmering parabolic water stream arc on Halászbástya South Retaining Wall (695, 537.2, 0)
     - 6 scrolled cast-iron & curved oak-slat Buda park benches (jumpable 20u-high `clip_player`!)
       placed under/beside the chestnut & linden trees on Szentháromság tér, Tárnok utca,
       Turul Danube Rampart & Hunyadi Courtyard

STRICT ENGINEERING GUARANTEES:
  * Total vertices STRICTLY <= 24,000 across the entire module (including SDF Holy Trinity group).
  * Zero Z-fighting (all wall/floor attachments offset >= 0.5–0.8u proud), 0 slivers (|cross|^2 >= 4e-3),
    0 vertex-normal folds, 100% consistent outward CCW winding (compiled to CW by d3dbsp_compiler).
  * Zero gameplay/collision regressions: every new `clip_player` box is strictly >= 56u clear of ALL
    76 spawns, Bombzones A/B, CTF flags, HQ radios, 13 doorways, 14 staircases, 29 jump probes,
    trees, gas lamps & Litfassaule; every plinth step & park bench clip is <= 36u high (jumpable).
  * ONLY verified `budavar_*` materials (plus `clip_player` for invisible collision hulls).
"""
from __future__ import annotations

import math
from typing import Optional, Sequence

import numpy as np

from d3dbsp_compiler import CoD2MapBuilder, SmoothMesh, resolve_material
from playable_statues_sdf import (
    _place_sdf_mesh,
    _polygonise_sdf,
    sd_ellipsoid_rot,
    sd_round_box_rot,
    sd_torus_z,
)
from statue_szent_istvan import (
    sd_capped_cyl_z,
    sd_ellipsoid,
    sd_round_box,
    sd_round_cone,
    sd_sphere,
    smax,
    smin,
)

# =============================================================================
# VERIFIED BUDAVAR_* MATERIALS (Existing + v2.0 clamped signage)
# =============================================================================
MAT_ARANY_SAS   = "budavar_arany_sas_sign"     # v2.0 clamped apothecary sign
MAT_POSTA_SIGN  = "budavar_posta_sign"         # v2.0 clamped M. Kir. Posta / street plate
MAT_STONE       = "budavar_soskut_stone"
MAT_TRIM        = "budavar_trim_limestone"
MAT_ASHLAR      = "budavar_palota_ashlar"
MAT_GOLD        = "budavar_church_gold"
MAT_BRONZE      = "budavar_bronze_patina"
MAT_IRON        = "budavar_wrought_iron"
MAT_COPPER      = "budavar_copper_slate"
MAT_EOSIN       = "budavar_zsolnay_eosin"
MAT_DARK_OAK    = "budavar_dark_oak"
MAT_CARVED_OAK  = "budavar_church_carved_oak"
MAT_GLASS_DARK  = "budavar_window_dark"
MAT_WATER       = "budavar_danube_water"

VERIFIED_HISTORIC_V20_MATS = {
    MAT_ARANY_SAS,
    MAT_POSTA_SIGN,
    MAT_STONE,
    MAT_TRIM,
    MAT_ASHLAR,
    MAT_GOLD,
    MAT_BRONZE,
    MAT_IRON,
    MAT_COPPER,
    MAT_EOSIN,
    MAT_DARK_OAK,
    MAT_CARVED_OAK,
    MAT_GLASS_DARK,
    MAT_WATER,
}

# Verified landmark coordinates (100% clear of all spawns, doors, stairs, jumps, trees, lamps, Litfassaule)
TRINITY_CENTER   = (-80.0, 880.0, 64.0)       # Szentháromság tér West-Central plaza
PHONE_CENTER     = (-340.0, -340.0, 0.0)      # Tárnok utca SW scenic corner
POSTBOX_CENTER   = (-304.0, -340.0, 0.0)      # Beside telephone booth
FOUNTAIN_CENTER  = (695.0, 537.2, 0.0)        # Halászbástya South Retaining Wall (between ivy drapes!)

# 6 Classic Buda Cast-Iron & Wood-Slat Park Benches: (name, cx, cy, z0, yaw_deg)
# yaw_deg = direction the person sitting on the bench faces (0=+X, 90=+Y, 180=-X, 270=-Y)
PARK_BENCH_SPECS = [
    ("Bench01_Szentharomsag_W",  -84.0,   710.0, 64.0,   0.0),  # Near Bastion Chestnut, facing Holy Trinity
    ("Bench02_Szentharomsag_E",  660.0,   760.0, 64.0, 180.0),  # Beside Bastion Cloister, facing square
    ("Bench03_Tarnok_Linden",   -580.0,   144.0,  0.0,   0.0),  # Near Tárnok Linden, facing Tárnok utca
    ("Bench04_Turul_Danube",     844.0,  -148.0, 40.0,   0.0),  # Near Rampart Linden, overlooking Danube
    ("Bench05_Hunyadi_Chestnut",-112.0, -1042.0,  0.0,  90.0),  # Near Hunyadi Chestnut, facing courtyard
    ("Bench06_Hunyadi_Palace",   464.0, -1056.0,  0.0, 180.0),  # East Hunyadi Courtyard, facing Palace Dome
]


# =============================================================================
# 1. SELF-CONTAINED PROCEDURAL SMOOTHMESH ACCUMULATOR
# =============================================================================

class _HistoricMeshAccumulator:
    """
    Accumulates micro-architectural 3D SmoothMesh geometry keyed by (material, unlit),
    enforcing outward CCW winding, |cross|^2 >= 5e-3, zero vertex-normal folds,
    6-cluster directional + AO lightmap sub-atlas in [0.045, 0.955]^2, attribute-
    preserving vertex welding, and CoD2 1.3 chunking (V <= 8200, T <= 7600).
    """

    MAX_CHUNK_VERTS = 8200
    MAX_CHUNK_TRIS  = 7600
    MIN_CROSS_SQ    = 5.0e-3

    def __init__(self, sector_id: int = 1):
        self.sector_id = int(sector_id)
        self._batches: dict[
            tuple[str, bool],
            list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]],
        ] = {}

    @staticmethod
    def _select_cell_6(fn: np.ndarray, ao_mean: float) -> tuple[int, int]:
        nx, ny, nz = float(fn[0]), float(fn[1]), float(fn[2])
        if ao_mean < 0.62:
            return (2, 1)
        if nz > 0.62:
            return (0, 1)
        if nz < -0.52:
            return (1, 1)
        if abs(nx) >= abs(ny):
            return (0, 0) if nx >= 0.0 else (1, 0)
        return (2, 0) if ny >= 0.0 else (1, 1)

    @staticmethod
    def _cell_bounds(ci: int, cj: int) -> tuple[float, float, float, float]:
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
        pos = np.asarray(positions, dtype=np.float64)
        nrm = np.asarray(normals, dtype=np.float64)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        uv_a = np.asarray(uvs, dtype=np.float32)
        ao_a = np.asarray(ao, dtype=np.float32)
        tri = np.asarray(tris, dtype=np.int32).copy()
        col_a = (
            np.full((pos.shape[0], 4), 255, dtype=np.uint8)
            if colors is None
            else np.asarray(colors, dtype=np.uint8)
        )

        p0, p1, p2 = pos[tri[:, 0]], pos[tri[:, 1]], pos[tri[:, 2]]
        cr = np.cross(p1 - p0, p2 - p0)
        navg = nrm[tri[:, 0]] + nrm[tri[:, 1]] + nrm[tri[:, 2]]
        flip = np.sum(cr * navg, axis=1) < 0.0
        if np.any(flip):
            tri[flip, 1], tri[flip, 2] = tri[flip, 2].copy(), tri[flip, 1].copy()
            cr[flip] = -cr[flip]

        cr_sq = np.sum(cr * cr, axis=1)
        ok = cr_sq >= self.MIN_CROSS_SQ
        for k in range(3):
            ok &= np.sum(cr * nrm[tri[:, k]], axis=1) > 1e-4
        tri = tri[ok]
        if tri.shape[0] == 0:
            return
        cr = cr[ok]

        fn_u = cr / np.maximum(np.linalg.norm(cr, axis=1, keepdims=True), 1e-9)
        ao_tri = (ao_a[tri[:, 0]] + ao_a[tri[:, 1]] + ao_a[tri[:, 2]]) / 3.0

        cell_groups: dict[tuple[int, int], list[int]] = {}
        for ti in range(tri.shape[0]):
            cell_groups.setdefault(self._select_cell_6(fn_u[ti], float(ao_tri[ti])), []).append(ti)

        batch = self._batches.setdefault((material, bool(unlit)), [])
        for (ci, cj), t_idxs in cell_groups.items():
            sub_t = tri[t_idxs]
            used, inv = np.unique(sub_t.ravel(), return_inverse=True)
            loc_t = inv.reshape(-1, 3).astype(np.int32)
            sp = pos[used]
            sn = nrm[used]
            suv = uv_a[used]
            sao = ao_a[used]
            scol = col_a[used]

            mean_n = np.mean(fn_u[t_idxs], axis=0)
            mn_l = float(np.linalg.norm(mean_n))
            mean_n = mean_n / mn_l if mn_l > 1e-6 else np.array([0.0, 0.0, 1.0])
            t_vec, b_vec = self._world_uv_basis(mean_n)
            pu = sp @ t_vec
            pv = sp @ b_vec
            u0, u1, v0, v1 = self._cell_bounds(ci, cj)
            du = max(1e-3, float(pu.max() - pu.min()))
            dv = max(1e-3, float(pv.max() - pv.min()))
            lu = u0 + ((pu - pu.min()) / du) * (u1 - u0)
            lv = v0 + ((pv - pv.min()) / dv) * (v1 - v0)
            slm = np.stack([lu, lv], axis=1).astype(np.float32)

            batch.append((sp.astype(np.float32), sn.astype(np.float32), suv, slm, sao, scol, loc_t))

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

    def add_rot_box(
        self,
        material: str,
        cx: float, cy: float, z_bot: float,
        hx: float, hy: float, h: float,
        yaw_deg: float = 0.0,
        faces: Sequence[str] = ("nx", "px", "ny", "py", "nz", "pz"),
        uv_scale: float = 40.0,
        ao: float = 0.92,
        unlit: bool = False,
        color_rgb: tuple[int, int, int] = (255, 255, 255),
    ) -> None:
        """Axis-aligned box in local frame rotated around Z by yaw_deg at (cx, cy, z_bot..z_bot+h)."""
        if hx < 0.05 or hy < 0.05 or h < 0.05:
            return
        rad = math.radians(yaw_deg)
        c, s = math.cos(rad), math.sin(rad)

        def pt(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
            return (cx + lx * c - ly * s, cy + lx * s + ly * c, z_bot + lz)

        def vec(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
            return (lx * c - ly * s, lx * s + ly * c, lz)

        fset = set(faces)
        if "nx" in fset:
            self.add_poly(material, [pt(-hx, hy, 0), pt(-hx, -hy, 0), pt(-hx, -hy, h), pt(-hx, hy, h)], uv_scale, ao, vec(-1, 0, 0), unlit, color_rgb=color_rgb)
        if "px" in fset:
            self.add_poly(material, [pt(hx, -hy, 0), pt(hx, hy, 0), pt(hx, hy, h), pt(hx, -hy, h)], uv_scale, ao, vec(1, 0, 0), unlit, color_rgb=color_rgb)
        if "ny" in fset:
            self.add_poly(material, [pt(-hx, -hy, 0), pt(hx, -hy, 0), pt(hx, -hy, h), pt(-hx, -hy, h)], uv_scale, ao, vec(0, -1, 0), unlit, color_rgb=color_rgb)
        if "py" in fset:
            self.add_poly(material, [pt(hx, hy, 0), pt(-hx, hy, 0), pt(-hx, hy, h), pt(hx, hy, h)], uv_scale, ao, vec(0, 1, 0), unlit, color_rgb=color_rgb)
        if "nz" in fset:
            self.add_poly(material, [pt(-hx, hy, 0), pt(hx, hy, 0), pt(hx, -hy, 0), pt(-hx, -hy, 0)], uv_scale, ao * 0.88, (0, 0, -1), unlit, color_rgb=color_rgb)
        if "pz" in fset:
            self.add_poly(material, [pt(-hx, -hy, h), pt(hx, -hy, h), pt(hx, hy, h), pt(-hx, hy, h)], uv_scale, min(1.0, ao * 1.04), (0, 0, 1), unlit, color_rgb=color_rgb)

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
        color_rgb: tuple[int, int, int] = (255, 255, 255),
    ) -> None:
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
            circ = 2.0 * math.pi * max(0.5 * (r0 + r1), 1.0)
            u_span = circ / max(1.0, uv_scale)
            v_bot, v_top = h / max(1.0, uv_scale), 0.0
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
            u_span = circ / max(1.0, uv_scale)
            u_vals = np.linspace(0.0, u_span, n + 1, dtype=np.float32)
            v_bot, v_top = h / max(1.0, uv_scale), 0.0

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
            n = int(segments)
            ph0 = math.radians(phi0_deg)
            angs = np.linspace(ph0, ph0 + 2.0 * math.pi, n + 1)
            ca, sa = np.cos(angs), np.sin(angs)
            rad_xy = np.stack([ca, sa, np.zeros_like(ca)], axis=1)

            seg_n = []
            for j in range(n_prof - 1):
                dr = prof[j + 1][0] - prof[j][0]
                dz = prof[j + 1][1] - prof[j][1]
                ln = math.hypot(dr, dz)
                seg_n.append(None if ln < 0.15 else (dz / ln, -dr / ln))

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
                    if prev_sn[0] * sn[0] + prev_sn[1] * sn[1] >= 0.62:
                        cur_run.append(j)
                    else:
                        runs.append(cur_run)
                        cur_run = [j]
            if cur_run:
                runs.append(cur_run)

            for run in runs:
                ring_indices = [run[0]] + [s + 1 for s in run]
                m_rings = len(ring_indices)
                pos_rows, nrm_rows, uv_rows = [], [], []
                v_acc = 0.0
                for ri_loc, p_idx in enumerate(ring_indices):
                    r_v, z_v = prof[p_idx]
                    if ri_loc > 0:
                        pr, pz = prof[ring_indices[ri_loc - 1]]
                        v_acc += math.hypot(r_v - pr, z_v - pz) / max(1.0, uv_scale)
                    ring_p = np.column_stack([cx + r_v * ca, cy + r_v * sa, np.full(n + 1, z_v, dtype=np.float64)])
                    nr_s, nz_s = 0.0, 0.0
                    if ri_loc > 0:
                        nr_s += seg_n[run[ri_loc - 1]][0]
                        nz_s += seg_n[run[ri_loc - 1]][1]
                    if ri_loc < m_rings - 1:
                        nr_s += seg_n[run[ri_loc]][0]
                        nz_s += seg_n[run[ri_loc]][1]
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
                    b0, b1 = r_loc * stride, (r_loc + 1) * stride
                    for i in range(n):
                        if r0_v >= 0.15:
                            tris.append((b0 + i, b0 + i + 1, b1 + i + 1))
                        if r1_v >= 0.15:
                            tris.append((b0 + i, b1 + i + 1, b1 + i))
                if tris:
                    ao_v = np.full(pos_all.shape[0], float(ao), dtype=np.float32)
                    cols = np.repeat(np.array([[color_rgb[0], color_rgb[1], color_rgb[2], 255]], dtype=np.uint8), pos_all.shape[0], axis=0)
                    self.add_smooth_patch(material, pos_all, nrm_all, uv_all, ao_v, np.asarray(tris, dtype=np.int32), unlit=unlit, colors=cols)

            if cap_bottom and prof[0][0] >= 0.35:
                r0, z0 = prof[0]
                self.add_poly(material, [(cx + r0 * ca[i], cy + r0 * sa[i], z0) for i in range(n - 1, -1, -1)], uv_scale, ao * 0.86, (0, 0, -1), unlit, color_rgb=color_rgb)
            if cap_top and prof[-1][0] >= 0.35:
                r1, z1 = prof[-1]
                self.add_poly(material, [(cx + r1 * ca[i], cy + r1 * sa[i], z1) for i in range(n)], uv_scale, min(1.0, ao * 1.04), (0, 0, 1), unlit, color_rgb=color_rgb)
            return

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
                    smooth=False, unlit=unlit, phi0_deg=phi0_deg, color_rgb=color_rgb,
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
        unlit: bool = False,
        color_rgb: tuple[int, int, int] = (255, 255, 255),
    ) -> None:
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
        pos_rows, nrm_rows, uv_rows = [], [], []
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
            b0, b1 = i * stride, (i + 1) * stride
            for k in range(n):
                tris.append((b0 + k, b0 + k + 1, b1 + k + 1))
                tris.append((b0 + k, b1 + k + 1, b1 + k))
        tri_arr = np.asarray(tris, dtype=np.int32)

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
            self.add_smooth_patch(material, pos_all, nrm_all, uv_all, ao_v, tri_arr, unlit=unlit, colors=cols)
        else:
            for i in range(m_pts - 1):
                c_mid = 0.5 * (pts[i] + pts[i + 1])
                r0_r, r1_r = pos_rows[i], pos_rows[i + 1]
                for k in range(n):
                    q = [r0_r[k], r0_r[k + 1], r1_r[k + 1], r1_r[k]]
                    q_mid = 0.25 * (q[0] + q[1] + q[2] + q[3])
                    self.add_poly(material, q, uv_scale, ao, q_mid - c_mid, unlit=unlit, color_rgb=color_rgb)

        if cap_start and rads[0] >= 0.45:
            self.add_poly(material, list(reversed(pos_rows[0][:-1])), uv_scale, ao * 0.85, -tangs[0], unlit=unlit, color_rgb=color_rgb)
        if cap_end and rads[-1] >= 0.45:
            self.add_poly(material, list(pos_rows[-1][:-1]), uv_scale, ao * 0.96, tangs[-1], unlit=unlit, color_rgb=color_rgb)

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
# 2. DELIVERABLE 1: SZENTHÁROMSÁG-OSZLOP (HOLY TRINITY PLAGUE COLUMN + SDF CROWN)
# =============================================================================

def _holy_trinity_crown_sdf(P: np.ndarray) -> np.ndarray:
    """
    Signed Distance Field for the Baroque Holy Trinity Crown Group (Szentháromság-szoborcsoport,
    inspired by Fülöp Ungleich & Antal Hörger's 1713 Buda Castle Plague Column):
      - Local space: +Y faces forward (towards Szent István Statue / East-South), +Z up, z=0 at capital top.
      - All feature radii >= 2.2 * step (~3.5u) for clean watertight Surface Nets polygonization.
      - Components:
          1. Billowing Baroque cloud-bank throne pedestal with 6 spiraling cloud puffs
          2. Enthroned God the Father (left, x=-8.5) with flowing Baroque robe, bearded head,
             Papal Triple Tiara, right arm raised in blessing & left hand on the Royal Orb
          3. Enthroned Christ the Son (right, x=+8.5) with draped Baroque cloak, embracing
             a bold diagonal sculpted Cross across His right shoulder & reaching to the Royal Orb
          4. Central Orbis Terrarum (Royal Orb) uniting both figures
          5. Ascending Baroque cloud glory arch & sculpted descending Dove of the Holy Spirit
    """
    P = P.astype(np.float32)

    # 1. Billowing Baroque Cloud Throne Pedestal (z = 0..16)
    cloud = sd_ellipsoid(P, (0.0, 0.0, 5.5), (16.5, 13.5, 6.5))
    cloud = smin(cloud, sd_capped_cyl_z(P, (0.0, 0.0, 2.0), 14.0, 2.5), 2.5)
    for ang_deg, cr_r, cz, rad in (
        (  0.0, 12.5,  8.5, 6.0),
        ( 60.0, 13.0,  9.5, 5.8),
        (120.0, 12.5, 10.0, 5.8),
        (180.0, 13.0,  9.0, 6.2),
        (240.0, 12.5,  9.5, 5.6),
        (300.0, 13.0,  8.5, 5.8),
    ):
        a = math.radians(ang_deg)
        cloud = smin(cloud, sd_sphere(P, (cr_r * math.cos(a), cr_r * math.sin(a), cz), rad), 3.2)
    # Central cloud mound supporting the two enthroned figures
    cloud = smin(cloud, sd_ellipsoid(P, (0.0, -2.0, 14.0), (14.5, 9.5, 7.0)), 3.5)

    # 2. Enthroned God the Father (Left: x = -8.2, y = -0.5, z = 14..49)
    # Seated lower robe & billowing Baroque knee drapery
    f_robe = sd_ellipsoid_rot(P, (-8.5, 2.2, 18.0), (6.5, 7.2, 6.8), yaw_deg=12.0, pitch_deg=-10.0)
    f_skirt = sd_round_cone(P, (-10.0, 4.5, 10.5), (-8.5, 2.5, 20.0), 5.2, 5.8)
    f_torso = sd_ellipsoid_rot(P, (-8.5, -1.2, 28.5), (5.8, 5.0, 8.2), roll_deg=-6.0)
    f_cloak = sd_ellipsoid_rot(P, (-13.0, -2.5, 27.0), (4.2, 5.6, 10.5), yaw_deg=-18.0, roll_deg=-14.0)
    father = smin(smin(f_robe, f_skirt, 3.0), smin(f_torso, f_cloak, 3.2), 3.0)
    # Shoulders, neck, bearded head & iconic Triple Tiara
    father = smin(father, sd_ellipsoid(P, (-8.5, -0.8, 35.5), (6.2, 4.4, 3.6)), 2.2)
    father = smin(father, sd_ellipsoid(P, (-8.0, 0.2, 40.2), (3.4, 3.6, 4.2)), 1.6)  # Head
    father = smin(father, sd_ellipsoid(P, (-7.8, 2.4, 37.6), (2.4, 2.4, 3.0)), 1.2)  # Flowing beard
    # Triple Tiara crowning God the Father (z = 43..49.5)
    tiara = sd_round_cone(P, (-8.0, 0.0, 42.8), (-8.0, -0.2, 48.8), 3.1, 1.8)
    tiara = smin(tiara, sd_torus_z(P, (-8.0, 0.0, 44.2), 2.5, 0.9), 0.7)
    father = smin(father, tiara, 1.0)
    # Right arm raised in Baroque blessing, left arm resting on Royal Orb
    f_arm_r = sd_round_cone(P, (-12.5, 0.0, 34.0), (-14.5, 4.5, 40.5), 2.5, 2.0)
    f_arm_l = sd_round_cone(P, (-4.5, 0.2, 33.0), (-2.2, 4.5, 29.5), 2.4, 2.0)
    father = smin(father, smin(f_arm_r, f_arm_l, 1.5), 1.8)

    # 3. Enthroned Christ the Son (Right: x = +8.2, y = +0.5, z = 14..46)
    c_robe = sd_ellipsoid_rot(P, (8.5, 2.5, 17.5), (6.4, 7.0, 6.6), yaw_deg=-12.0, pitch_deg=-10.0)
    c_skirt = sd_round_cone(P, (10.0, 4.8, 10.5), (8.5, 2.8, 19.5), 5.0, 5.6)
    c_torso = sd_ellipsoid_rot(P, (8.5, -0.8, 28.0), (5.4, 4.6, 7.8), roll_deg=6.0)
    c_cloak = sd_ellipsoid_rot(P, (12.8, -2.2, 26.5), (4.0, 5.4, 10.2), yaw_deg=18.0, roll_deg=14.0)
    christ = smin(smin(c_robe, c_skirt, 3.0), smin(c_torso, c_cloak, 3.2), 3.0)
    # Shoulders, bowed head & flowing hair
    christ = smin(christ, sd_ellipsoid(P, (8.5, -0.5, 34.8), (5.8, 4.2, 3.4)), 2.2)
    christ = smin(christ, sd_ellipsoid(P, (7.6, 0.8, 39.4), (3.3, 3.5, 4.0)), 1.6)
    # Left arm reaching to central Orb, right arm embracing the Cross
    c_arm_l = sd_round_cone(P, (4.5, 0.4, 32.5), (2.2, 4.5, 29.5), 2.3, 1.9)
    c_arm_r = sd_round_cone(P, (12.2, 0.2, 33.5), (13.2, 4.2, 29.5), 2.4, 2.0)
    christ = smin(christ, smin(c_arm_l, c_arm_r, 1.5), 1.8)
    # Sculpted Diagonal Baroque Cross embraced by Christ
    cross_stem = sd_round_cone(P, (11.2, 4.6, 16.0), (16.2, 2.2, 46.5), 2.0, 1.9)
    cross_bar  = sd_round_cone(P, (9.8, 3.2, 39.5), (20.5, 2.4, 37.5), 1.9, 1.9)
    christ = smin(christ, smin(cross_stem, cross_bar, 0.9), 1.4)

    # 4. Central Royal Orb (Orbis Terrarum) between Father & Son
    orb = sd_sphere(P, (0.0, 4.8, 27.5), 4.6)

    # 5. Ascending Baroque Cloud Glory Arch & Descending Holy Spirit Dove (z = 34..60)
    arch_l = sd_round_cone(P, (-7.5, -4.2, 32.0), (-3.8, -3.0, 48.0), 4.4, 3.8)
    arch_r = sd_round_cone(P, ( 7.5, -4.2, 32.0), ( 3.8, -3.0, 48.0), 4.4, 3.8)
    glory_disc = sd_ellipsoid(P, (0.0, -2.0, 51.0), (8.2, 4.2, 8.2))
    # Sculpted Dove wings & body in high relief on the front of the glory medallion
    dove_body = sd_round_cone(P, (0.0, 1.2, 54.5), (0.0, 2.8, 46.8), 2.3, 1.8)
    dove_wl = sd_ellipsoid_rot(P, (-5.8, 1.6, 52.8), (5.5, 2.2, 2.6), yaw_deg=14.0, roll_deg=-18.0)
    dove_wr = sd_ellipsoid_rot(P, ( 5.8, 1.6, 52.8), (5.5, 2.2, 2.6), yaw_deg=-14.0, roll_deg=18.0)
    glory = smin(smin(arch_l, arch_r, 3.2), glory_disc, 3.0)
    glory = smin(glory, smin(dove_body, smin(dove_wl, dove_wr, 1.2), 1.2), 1.4)

    d = smin(cloud, father, 2.6)
    d = smin(d, christ, 2.6)
    d = smin(d, orb, 1.4)
    d = smin(d, glory, 2.8)
    return d


def _build_holy_trinity_column(
    acc: _HistoricMeshAccumulator,
    m: CoD2MapBuilder,
    clip_records: list,
    cx: float = TRINITY_CENTER[0],
    cy: float = TRINITY_CENTER[1],
    z0: float = TRINITY_CENTER[2],
) -> dict[str, int]:
    """
    Constructs the Szentháromság-oszlop (Baroque Holy Trinity Plague Column) on Szentháromság tér:
      - Tier 1 (+16u) & Tier 2 (+32u) jumpable hexagonal limestone steps + molded nosings
      - Hexagonal wrought-iron filigree balustrade fence around perimeter (open E/W approaches!)
      - Sculpted Baroque hexagonal relief pedestal with 6 S-scroll volute buttresses & bronze reliefs
      - Tall fluted/helical Baroque cloud-obelisk shaft with spiraling cloud volutes & 3 gilded medallions
      - SDF-sculpted Baroque Holy Trinity Crown Group + gilded Baroque sunburst rays & cross finial
    """
    # 1. Stepped Hexagonal Limestone Plinth (Tier 1: z0..z0+16, Tier 2: z0+16..z0+32 -> jumpable!)
    acc.add_lathe(
        MAT_STONE, cx, cy,
        [
            (45.5, z0 + 0.35),
            (45.5, z0 + 14.0),
            (46.5, z0 + 14.2),
            (46.5, z0 + 16.0),
            (36.0, z0 + 16.0),
            (36.0, z0 + 30.0),
            (37.2, z0 + 30.2),
            (37.2, z0 + 32.0),
            (25.5, z0 + 32.0),
        ],
        segments=6, uv_scale=48.0, ao=0.92, cap_top=True, smooth=False, phi0_deg=30.0,
    )
    # Contrasting limestone step nosing trims on Tier 1 & Tier 2
    acc.add_cylinder(MAT_TRIM, (cx, cy, z0 + 14.2), (cx, cy, z0 + 16.2), 46.8, 46.8, segments=6, uv_scale=32.0, ao=0.96, smooth=False, phi0_deg=30.0)
    acc.add_cylinder(MAT_TRIM, (cx, cy, z0 + 30.2), (cx, cy, z0 + 32.2), 37.5, 37.5, segments=6, uv_scale=32.0, ao=0.96, smooth=False, phi0_deg=30.0)

    # Jumpable stepped clip_player boxes for Tier 1 (+16u) & Tier 2 (+32u <= 36u!)
    t1_min, t1_max = (cx - 36.0, cy - 36.0, z0), (cx + 36.0, cy + 36.0, z0 + 16.0)
    t2_min, t2_max = (cx - 28.0, cy - 28.0, z0 + 16.0), (cx + 28.0, cy + 28.0, z0 + 32.0)
    m.add_box(*t1_min, *t1_max, mat_all="clip_player", render=False, detail=True)
    m.add_box(*t2_min, *t2_max, mat_all="clip_player", render=False, detail=True)
    clip_records.append(("Trinity_Plinth_T1", t1_min, t1_max, 16.0))
    clip_records.append(("Trinity_Plinth_T2", t2_min, t2_max, 32.0))

    # 2. Hexagonal Wrought-Iron Filigree Balustrade Posts & Rails around Tier 1 outer rim (R = 42.5u)
    hex_r = 42.5
    hex_pts = []
    for i in range(6):
        ang = math.radians(30.0 + i * 60.0)
        hx = cx + hex_r * math.cos(ang)
        hy = cy + hex_r * math.sin(ang)
        hex_pts.append((hx, hy))
        # Carved limestone corner post plinth + wrought-iron stanchion + gilded finial sphere
        acc.add_cylinder(MAT_TRIM, (hx, hy, z0 + 16.0), (hx, hy, z0 + 23.0), 3.4, 3.0, segments=6, uv_scale=20.0, ao=0.92, cap_top=True, smooth=False)
        acc.add_cylinder(MAT_IRON, (hx, hy, z0 + 23.0), (hx, hy, z0 + 42.0), 1.6, 1.3, segments=6, uv_scale=20.0, ao=0.86, cap_top=True, smooth=False)
        acc.add_cylinder(MAT_GOLD, (hx, hy, z0 + 42.0), (hx, hy, z0 + 45.8), 2.1, 0.4, segments=6, uv_scale=16.0, ao=0.98, smooth=False)

    # Connect 4 hexagonal sides with filigree wrought-iron rails + vertical spindles (leaving West & East ceremonial steps open!)
    for i in range(6):
        if i in (2, 5):  # Open West & East ceremonial step entries for crisp sightlines & jump access
            continue
        p_a = np.array([hex_pts[i][0], hex_pts[i][1], 0.0])
        p_b = np.array([hex_pts[(i + 1) % 6][0], hex_pts[(i + 1) % 6][1], 0.0])
        # Bottom & top wrought-iron horizontal filigree rails
        acc.add_cylinder(MAT_IRON, (p_a[0], p_a[1], z0 + 22.0), (p_b[0], p_b[1], z0 + 22.0), 0.95, 0.95, segments=4, uv_scale=24.0, ao=0.84, smooth=False)
        acc.add_cylinder(MAT_IRON, (p_a[0], p_a[1], z0 + 38.5), (p_b[0], p_b[1], z0 + 38.5), 1.15, 1.15, segments=4, uv_scale=24.0, ao=0.88, smooth=False)
        # 5 vertical wrought-iron filigree pickets with alternating gilded spear tips
        for k in range(1, 6):
            t = k / 6.0
            px = p_a[0] + (p_b[0] - p_a[0]) * t
            py = p_a[1] + (p_b[1] - p_a[1]) * t
            acc.add_cylinder(MAT_IRON, (px, py, z0 + 22.0), (px, py, z0 + 38.5), 0.72, 0.72, segments=4, uv_scale=16.0, ao=0.84, smooth=False)
            if k % 2 == 1:
                acc.add_cylinder(MAT_GOLD, (px, py, z0 + 38.5), (px, py, z0 + 41.8), 1.05, 0.25, segments=4, uv_scale=12.0, ao=0.98, smooth=False)

    # 3. Sculpted Baroque Relief Pedestal with 6 S-Scroll Volute Buttresses (Z = z0+32 .. z0+96)
    acc.add_lathe(
        MAT_ASHLAR, cx, cy,
        [
            (26.0, z0 + 32.0),
            (26.0, z0 + 38.0),
            (23.5, z0 + 41.5),
            (21.5, z0 + 43.0),
            (20.5, z0 + 82.0),
            (23.0, z0 + 85.0),
            (26.8, z0 + 88.5),
            (27.8, z0 + 93.0),
            (25.0, z0 + 96.0),
        ],
        segments=6, uv_scale=44.0, ao=0.92, cap_top=True, smooth=False, phi0_deg=30.0,
    )
    # 6 Baroque S-Scroll Volute Buttresses at the hexagonal corners + 6 Bronze Relief Cartouches on the flat faces
    for i in range(6):
        ang_c = math.radians(30.0 + i * 60.0)
        ux, uy = math.cos(ang_c), math.sin(ang_c)
        # Swept S-scroll limestone volute buttress hugging each corner of the pedestal
        vol_pts = [
            (cx + ux * 28.5, cy + uy * 28.5, z0 + 34.0),
            (cx + ux * 27.0, cy + uy * 27.0, z0 + 44.0),
            (cx + ux * 24.0, cy + uy * 24.0, z0 + 58.0),
            (cx + ux * 22.0, cy + uy * 22.0, z0 + 72.0),
            (cx + ux * 24.5, cy + uy * 24.5, z0 + 83.0),
        ]
        vol_rads = [4.0, 3.6, 2.8, 2.5, 3.2]
        acc.add_swept_tube(MAT_TRIM, vol_pts, vol_rads, segments=6, uv_scale=28.0, ao=0.94, cap_start=True, cap_end=True)

        # Bronze Baroque relief cartouche & gilded frame centered on each flat face
        ang_f = math.radians(60.0 + i * 60.0)
        fx, fy = math.cos(ang_f), math.sin(ang_f)
        tx, ty = -fy, fx  # tangent along hex face
        dist_f = 18.6     # proud of flat hex face (20.5 * cos(30°) = 17.75u -> +0.85u proud!)
        hw, hh = 6.8, 12.5
        zc_f = z0 + 62.5
        # Beveled gilded limestone frame & inner bronze relief tablet
        for mat_p, off_d, rw, rh, aov in (
            (MAT_GOLD,   dist_f,       hw + 1.4, hh + 1.4, 0.96),
            (MAT_BRONZE, dist_f + 0.9, hw,       hh,       0.86),
        ):
            q = [
                (cx + fx * off_d - tx * rw, cy + fy * off_d - ty * rw, zc_f - rh),
                (cx + fx * off_d + tx * rw, cy + fy * off_d + ty * rw, zc_f - rh),
                (cx + fx * off_d + tx * rw, cy + fy * off_d + ty * rw, zc_f + rh),
                (cx + fx * off_d - tx * rw, cy + fy * off_d - ty * rw, zc_f + rh),
            ]
            acc.add_poly(mat_p, q, uv_scale=28.0, ao=aov, outward_hint=(fx, fy, 0.0))

    # 4. Tall Fluted & Helical Baroque Cloud-Obelisk Shaft (Z = z0+96 .. z0+224)
    # Molded attic column base & tapered 12-sided Baroque obelisk shaft
    acc.add_lathe(
        MAT_STONE, cx, cy,
        [
            (19.5, z0 + 96.0),
            (19.5, z0 + 101.0),
            (16.8, z0 + 105.0),
            (14.8, z0 + 110.0),
            (12.2, z0 + 158.0),
            ( 9.8, z0 + 204.0),
            (11.6, z0 + 210.0),
            (14.8, z0 + 218.0),
            (16.2, z0 + 224.0),
        ],
        segments=12, uv_scale=44.0, ao=0.94, cap_top=True, smooth=True,
    )
    # Gilded Composite Capital Collar & Abacus Band at Z = z0 + 217..224
    acc.add_cylinder(MAT_GOLD, (cx, cy, z0 + 216.5), (cx, cy, z0 + 221.0), 15.2, 16.5, segments=12, uv_scale=28.0, ao=0.98, cap_bot=True, cap_top=True, smooth=True)

    # 3 Helical Spiraling Baroque Cloud-Volute Ribbons climbing the obelisk shaft (Z = z0+108 .. z0+208)
    for strand in range(3):
        base_ang = strand * (2.0 * math.pi / 3.0)
        s_pts = []
        s_rads = []
        n_st = 14
        for k in range(n_st):
            t = k / (n_st - 1)
            zz = z0 + 108.0 + t * 100.0
            ang = base_ang + t * 2.2 * math.pi
            r_shaft = 14.8 * (1.0 - t) + 9.8 * t
            # Undulating Baroque cloud puffs along the helical ribbon
            puff = 2.6 + 1.15 * math.sin(t * 7.0 * math.pi + strand * 1.3)
            r_c = r_shaft + puff * 0.45
            s_pts.append((cx + r_c * math.cos(ang), cy + r_c * math.sin(ang), zz))
            s_rads.append(puff)
        acc.add_swept_tube(MAT_TRIM, s_pts, s_rads, segments=6, uv_scale=30.0, ao=0.94, cap_start=True, cap_end=True)

    # 3 Gilded Baroque Starburst Medallion Collars banding the cloud shaft (Z = z0+132, 164, 194)
    for zm, rm in ((z0 + 132.0, 14.5), (z0 + 164.0, 13.0), (z0 + 194.0, 11.4)):
        acc.add_cylinder(MAT_GOLD, (cx, cy, zm - 1.8), (cx, cy, zm + 1.8), rm, rm, segments=12, uv_scale=24.0, ao=0.98, cap_bot=True, cap_top=True, smooth=True)
        for bi in range(6):
            ba = math.radians(bi * 60.0 + (zm - z0))
            bx, by = math.cos(ba), math.sin(ba)
            acc.add_cylinder(
                MAT_GOLD,
                (cx + bx * (rm - 0.5), cy + by * (rm - 0.5), zm),
                (cx + bx * (rm + 4.2), cy + by * (rm + 4.2), zm + 0.8),
                1.6, 0.35, segments=4, uv_scale=16.0, ao=0.98, smooth=False,
            )

    # 5. SDF-Sculpted Baroque Holy Trinity Crown Group (Surface Nets + Taubin + Clamped Re-Projection!)
    # Placed atop the Baroque capital at Z = z0 + 223.5 (facing +X/+Y towards Szent István Statue & Bastion!)
    V, N, T, AO = _polygonise_sdf(
        cache_key=("holy_trinity_crown_v20", 1.84),
        sdf=_holy_trinity_crown_sdf,
        bmin=(-24.0, -16.0, -2.0),
        bmax=( 24.0,  16.0, 64.0),
        step=1.84,
        clamp_z_min=0.0,
        smooth_iters=3,
        proj_iters=3,
    )
    sdf_stats = _place_sdf_mesh(
        m, V, N, T, AO,
        cx=cx, cy=cy, z_base=z0 + 223.5,
        facing="+x", mirror=False,
        material=MAT_STONE, tex_scale=44.0, texels_per_unit=1.5,
    )

    # 6. Gilded Baroque Sunburst Glory Rays & Apostolic Cross Finial crowning the SDF Trinity Group!
    # In world space, facing="+x" maps local +Y -> +X, local +X -> -Y, so glory center (0, -2, 51) -> (cx-2, cy, z0+274.5)
    gx, gy, gz = cx - 2.2, cy, z0 + 274.5
    for ri in range(16):
        ang = math.radians(ri * 22.5)
        r_len = 22.0 if (ri % 2 == 0) else 15.5
        r_base = 7.2
        dy_r = math.cos(ang)
        dz_r = math.sin(ang)
        p_in = (gx, gy + dy_r * r_base, gz + dz_r * r_base)
        p_out = (gx, gy + dy_r * r_len, gz + dz_r * r_len)
        acc.add_cylinder(MAT_GOLD, p_in, p_out, 1.15, 0.28, segments=4, uv_scale=16.0, ao=0.99, smooth=False)

    # Gilded Baroque Finial Cross rising above the Sunburst Glory (Z = z0+283 .. z0+304)
    acc.add_cylinder(MAT_GOLD, (gx + 1.0, gy, z0 + 281.0), (gx + 1.0, gy, z0 + 304.0), 1.4, 1.1, segments=6, uv_scale=16.0, ao=0.99, cap_top=True, smooth=False)
    acc.add_cylinder(MAT_GOLD, (gx + 1.0, gy - 8.5, z0 + 295.0), (gx + 1.0, gy + 8.5, z0 + 295.0), 1.15, 1.15, segments=6, uv_scale=16.0, ao=0.99, cap_bot=True, cap_top=True, smooth=False)
    acc.add_cylinder(MAT_GOLD, (gx + 1.0, gy - 5.5, z0 + 300.0), (gx + 1.0, gy + 5.5, z0 + 300.0), 0.95, 0.95, segments=6, uv_scale=16.0, ao=0.99, cap_bot=True, cap_top=True, smooth=False)

    # Clean upper shaft clip_player hull (starts at z0 + 32 so Tier 1 & Tier 2 remain 100% jumpable!)
    sh_min, sh_max = (cx - 19.0, cy - 19.0, z0 + 32.0), (cx + 19.0, cy + 19.0, z0 + 296.0)
    m.add_box(*sh_min, *sh_max, mat_all="clip_player", render=False, detail=True)
    clip_records.append(("Trinity_Upper_Shaft", sh_min, sh_max, 296.0))

    return sdf_stats


# =============================================================================
# 3. DELIVERABLE 2: MEDIEVAL GOTHIC SITTING NICHES (`SEDILIA`) IN TÁRNOK UTCA
# =============================================================================

def _add_gothic_sedilia_niche(
    acc: _HistoricMeshAccumulator,
    wall_face: str,      # 'py' (+Y normal), 'ny' (-Y normal), or 'px' (+X normal)
    wall_plinth_coord: float,  # Outer face of existing stone plinth -> we place proud by +0.6u!
    u_center: float,     # Center coordinate along wall (X for py/ny, Y for px)
    z_floor: float = 6.0,
) -> None:
    """
    Sculpts an authentic 14th–15th century Buda Castle Gothic Pointed-Trefoil Sitting Niche (`sedilia`):
      - Recessed dark stone back panel (proud 0.6u of plinth -> ZERO Z-fighting!)
      - Molded carved limestone seat bench + twin gothic corbel bench legs (Z = z_floor .. z_floor + 19)
      - Flanking cylindrical Gothic colonnettes with Attic bases & foliate capitals (Z + 19 .. Z + 52)
      - Swept pointed Gothic hood arch with 3 inner trefoil cusps & apex finial (Z + 52 .. Z + 76)
    Strictly collide=False SmoothMesh (protrudes only 10u onto 40–64u wide sidewalks, 0 doorway impact!).
    """
    if wall_face == "py":
        n_vec = np.array([0.0, 1.0, 0.0])
        t_vec = np.array([1.0, 0.0, 0.0])
        base_pt = np.array([u_center, wall_plinth_coord + 0.6, z_floor])
    elif wall_face == "ny":
        n_vec = np.array([0.0, -1.0, 0.0])
        t_vec = np.array([-1.0, 0.0, 0.0])
        base_pt = np.array([u_center, wall_plinth_coord - 0.6, z_floor])
    elif wall_face == "px":
        n_vec = np.array([1.0, 0.0, 0.0])
        t_vec = np.array([0.0, -1.0, 0.0])
        base_pt = np.array([wall_plinth_coord + 0.6, u_center, z_floor])
    else:
        raise ValueError(f"Unsupported sedilia wall_face '{wall_face}'")

    def W(u: float, d: float, z: float) -> tuple[float, float, float]:
        p = base_pt + u * t_vec + d * n_vec + np.array([0.0, 0.0, z])
        return (float(p[0]), float(p[1]), float(p[2]))

    hw = 15.5     # Half-width of niche opening (total 31u wide!)
    seat_z = 18.0
    spring_z = 52.0
    apex_z = 72.0

    # 1. Dark recessed Gothic shadow backplate (d = 0.0 -> 0.6u proud of wall plinth; octagonal pointed profile)
    back_poly = [
        W(-hw, 0.0, 0.4),
        W( hw, 0.0, 0.4),
        W( hw, 0.0, spring_z),
        W( hw * 0.70, 0.0, spring_z + 10.5),
        W( 0.0, 0.0, apex_z),
        W(-hw * 0.70, 0.0, spring_z + 10.5),
        W(-hw, 0.0, spring_z),
    ]
    acc.add_poly(MAT_STONE, back_poly, uv_scale=40.0, ao=0.46, outward_hint=n_vec, color_rgb=(132, 128, 122))

    # 2. Carved Limestone Bench Seat (d = 0.2..10.5, z = 14.5..18.5) & Twin Gothic Bench Corbel Legs
    # Top, front, underside, and side cheeks of overhanging stone seat slab
    sd_out = 10.5
    acc.add_poly(MAT_TRIM, [W(-hw - 2.2, 0.2, seat_z), W(hw + 2.2, 0.2, seat_z), W(hw + 2.2, sd_out, seat_z), W(-hw - 2.2, sd_out, seat_z)], uv_scale=32.0, ao=0.96, outward_hint=(0, 0, 1))
    acc.add_poly(MAT_TRIM, [W(-hw - 2.2, sd_out, seat_z - 3.6), W(hw + 2.2, sd_out, seat_z - 3.6), W(hw + 2.2, sd_out, seat_z), W(-hw - 2.2, sd_out, seat_z)], uv_scale=32.0, ao=0.90, outward_hint=n_vec)
    acc.add_poly(MAT_STONE, [W(-hw - 2.2, sd_out, seat_z - 3.6), W(-hw - 2.2, 0.2, seat_z - 3.6), W(hw + 2.2, 0.2, seat_z - 3.6), W(hw + 2.2, sd_out, seat_z - 3.6)], uv_scale=32.0, ao=0.68, outward_hint=(0, 0, -1))
    acc.add_poly(MAT_TRIM, [W(-hw - 2.2, 0.2, seat_z - 3.6), W(-hw - 2.2, sd_out, seat_z - 3.6), W(-hw - 2.2, sd_out, seat_z), W(-hw - 2.2, 0.2, seat_z)], uv_scale=24.0, ao=0.84, outward_hint=-t_vec)
    acc.add_poly(MAT_TRIM, [W(hw + 2.2, sd_out, seat_z - 3.6), W(hw + 2.2, 0.2, seat_z - 3.6), W(hw + 2.2, 0.2, seat_z), W(hw + 2.2, sd_out, seat_z)], uv_scale=24.0, ao=0.84, outward_hint=t_vec)

    # Twin carved bench end supports (u = +/- (hw - 1.5), z = 0.4..14.5)
    for sgn in (-1.0, 1.0):
        u0 = sgn * (hw - 3.0) if sgn > 0 else -(hw + 1.2)
        u1 = (hw + 1.2) if sgn > 0 else - (hw - 3.0)
        acc.add_poly(MAT_STONE, [W(u0, 8.8, 0.4), W(u1, 8.8, 0.4), W(u1, 8.8, seat_z - 3.6), W(u0, 8.8, seat_z - 3.6)], uv_scale=28.0, ao=0.84, outward_hint=n_vec)
        acc.add_poly(MAT_STONE, [W(u0, 0.2, 0.4), W(u0, 8.8, 0.4), W(u0, 8.8, seat_z - 3.6), W(u0, 0.2, seat_z - 3.6)], uv_scale=28.0, ao=0.78, outward_hint=-t_vec)
        acc.add_poly(MAT_STONE, [W(u1, 8.8, 0.4), W(u1, 0.2, 0.4), W(u1, 0.2, seat_z - 3.6), W(u1, 8.8, seat_z - 3.6)], uv_scale=28.0, ao=0.78, outward_hint=t_vec)

    # 3. Flanking Gothic Colonnettes (Attic base + slender shaft + foliate capital + recessed jamb walls)
    for sgn in (-1.0, 1.0):
        uc = sgn * (hw + 0.5)
        # Side jamb reveal cheek (d = 0.0..7.0, z = seat_z..spring_z)
        acc.add_poly(
            MAT_STONE,
            [W(sgn * hw, 0.0, seat_z), W(sgn * hw, 6.8, seat_z), W(sgn * hw, 6.8, spring_z), W(sgn * hw, 0.0, spring_z)],
            uv_scale=32.0, ao=0.72, outward_hint=(-sgn * t_vec),
        )
        # Outer jamb return
        acc.add_poly(
            MAT_STONE,
            [W(sgn * (hw + 3.0), 6.8, seat_z), W(sgn * (hw + 3.0), 0.0, seat_z), W(sgn * (hw + 3.0), 0.0, spring_z), W(sgn * (hw + 3.0), 6.8, spring_z)],
            uv_scale=32.0, ao=0.86, outward_hint=(sgn * t_vec),
        )
        # Colonnette base, cylindrical shaft, foliate capital at d = 6.2
        acc.add_cylinder(MAT_TRIM, W(uc, 6.2, seat_z), W(uc, 6.2, seat_z + 3.8), 2.8, 2.2, segments=6, uv_scale=20.0, ao=0.92, cap_top=True, smooth=False)
        acc.add_cylinder(MAT_STONE, W(uc, 6.2, seat_z + 3.8), W(uc, 6.2, spring_z - 4.2), 1.9, 1.8, segments=6, uv_scale=28.0, ao=0.90, smooth=True)
        acc.add_cylinder(MAT_TRIM, W(uc, 6.2, spring_z - 4.2), W(uc, 6.2, spring_z), 2.0, 3.1, segments=6, uv_scale=20.0, ao=0.96, cap_top=True, smooth=False)

    # 4. Swept Pointed Gothic Outer Hood Arch & Inner Pointed-Trefoil Cusp Arch!
    # Outer pointed Gothic archivolt molding (left & right halves meeting at crisp apex!)
    for sgn in (-1.0, 1.0):
        arch_pts = []
        arch_rads = []
        for k in range(6):
            t = k / 5.0
            # Pointed Gothic lancet curve from (sgn*(hw+0.5), spring_z) to (0, apex_z)
            u_a = sgn * (hw + 0.5) * math.cos(t * 0.5 * math.pi)
            z_a = spring_z + (apex_z - spring_z) * math.pow(math.sin(t * 0.5 * math.pi), 0.78)
            arch_pts.append(W(u_a, 6.4, z_a))
            arch_rads.append(2.65 if k in (0, 5) else 2.45)
        acc.add_swept_tube(MAT_TRIM, arch_pts, arch_rads, segments=6, uv_scale=24.0, ao=0.96, cap_start=True, cap_end=True)

        # Inner trefoil cusp lobe projecting inward into the Gothic arch head
        cusp_pts = [
            W(sgn * (hw - 0.5), 4.0, spring_z + 1.5),
            W(sgn * (hw - 3.8), 4.0, spring_z + 6.0),
            W(sgn * (hw - 5.2), 4.0, spring_z + 10.5),
            W(sgn * 6.5,        4.0, spring_z + 12.2),
            W(sgn * 2.5,        4.0, spring_z + 16.5),
            W(0.0,              4.0, apex_z - 2.2),
        ]
        acc.add_swept_tube(MAT_STONE, cusp_pts, [1.55, 1.45, 1.5, 1.45, 1.4, 1.5], segments=5, uv_scale=20.0, ao=0.86, cap_start=True, cap_end=True)

    # Carved Gothic Apex Finial Blossom crowning the pointed arch
    acc.add_cylinder(MAT_TRIM, W(0.0, 6.6, apex_z + 0.5), W(0.0, 6.6, apex_z + 7.5), 2.2, 0.55, segments=6, uv_scale=16.0, ao=0.98, smooth=False)


def _build_tarnok_sedilia(acc: _HistoricMeshAccumulator) -> None:
    """Places 3 coupled pairs (6 niches) of medieval Buda Gothic sedilia along Tárnok utca archways."""
    # Pair 1: Central Baroque House North Facade (plinth outer Y=228.0, facing +Y toward Szentháromság tér)
    _add_gothic_sedilia_niche(acc, "py", 228.0, -162.0, z_floor=6.0)
    _add_gothic_sedilia_niche(acc, "py", 228.0, -112.0, z_floor=6.0)

    # Pair 2: Central Baroque House South Facade (plinth outer Y=-292.0, facing -Y toward Habsburg Gate)
    _add_gothic_sedilia_niche(acc, "ny", -292.0, -162.0, z_floor=6.0)
    _add_gothic_sedilia_niche(acc, "ny", -292.0, -112.0, z_floor=6.0)

    # Pair 3: Western Townhouse W2 Facade (plinth outer X=-764.0, facing +X right beside W2 shop portal!)
    _add_gothic_sedilia_niche(acc, "px", -764.0, -120.0, z_floor=6.0)
    _add_gothic_sedilia_niche(acc, "px", -764.0,  -84.0, z_floor=6.0)


# =============================================================================
# 4. DELIVERABLE 3: 1943 BUDAPEST TELEPHONE BOOTH + HUNGARIAN ROYAL POSTBOX
# =============================================================================

def _build_phone_booth_and_postbox(
    acc: _HistoricMeshAccumulator,
    m: CoD2MapBuilder,
    clip_records: list,
    pb_cx: float = PHONE_CENTER[0],
    pb_cy: float = PHONE_CENTER[1],
    pb_z0: float = PHONE_CENTER[2],
    post_cx: float = POSTBOX_CENTER[0],
    post_cy: float = POSTBOX_CENTER[1],
    post_z0: float = POSTBOX_CENTER[2],
) -> None:
    """
    Constructs:
      (A) Iconic 1943 Budapest Forest-Green/Copper-Slate Cast-Iron Telephone Booth (`budapesti telefonfülke`):
          - Molded Soskut stone plinth (38x38u, Z=0.35..5.0)
          - 4 chamfered cast-iron/copper-slate corner posts + lower paneled kick-plates (Z=5..26)
          - Multi-pane glazed steel frame on all 4 sides (3x3 muntin grid over dark glazing panes,
            brass door handle on +Y entry door facing Tárnok utca!)
          - Molded frieze cornice with gilded "TELEFON" transom frieze panels on all 4 sides (Z=78..87)
          - Stepped copper-slate cupola roof (Z=87..102) + turned brass/gold spire finial (Z=102..111)
          - Visible internal wooden backboard, rotary cast-iron payphone box, chrome/gold dial & handset
          - Clean `clip_player` hull (40x40x102u)
      (B) Classic Hungarian Royal Post (`M. Kir. Posta`) Cast-Iron Postbox right beside it:
          - Fluted cast-iron pedestal (Z=0.35..34)
          - Cylindrical/octagonal green/bronze postbox drum (Z=34..58) with curved hooded rain lip,
            front mail-drop slot hood, crisp `budavar_posta_sign` enamel front plaque & gilded Holy Crown finial
          - Clean `clip_player` hull (20x20x60u)
    """
    # --- (A) 1943 BUDAPEST TELEPHONE BOOTH ---
    # 1. Stepped Soskut Stone Plinth (Z = pb_z0+0.35 .. pb_z0+5.0)
    acc.add_box(MAT_STONE, pb_cx - 20.0, pb_cy - 20.0, pb_z0 + 0.35, pb_cx + 20.0, pb_cy + 20.0, pb_z0 + 5.0,
                faces=("nx", "px", "ny", "py", "pz"), uv_scale=36.0, ao=0.90)
    # 2. Cast-iron base molding collar & 4 chamfered vertical corner mullions (Z = 5..78)
    hw = 17.5
    acc.add_box(MAT_COPPER, pb_cx - hw - 0.8, pb_cy - hw - 0.8, pb_z0 + 5.0, pb_cx + hw + 0.8, pb_cy + hw + 0.8, pb_z0 + 8.5,
                faces=("nx", "px", "ny", "py", "pz"), uv_scale=32.0, ao=0.86, color_rgb=(172, 212, 186))
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            px = pb_cx + sx * (hw - 1.4)
            py = pb_cy + sy * (hw - 1.4)
            acc.add_cylinder(MAT_COPPER, (px, py, pb_z0 + 8.5), (px, py, pb_z0 + 79.0), 2.3, 2.3, segments=6, uv_scale=32.0, ao=0.88, smooth=False, color_rgb=(166, 208, 182))

    # 3. Lower Cast-Iron Kick Panels (Z = 8.5..26.0) + Recessed Raised Panel Moldings on all 4 sides
    acc.add_box(MAT_COPPER, pb_cx - (hw - 1.2), pb_cy - (hw - 1.2), pb_z0 + 8.5, pb_cx + (hw - 1.2), pb_cy + (hw - 1.2), pb_z0 + 26.0,
                faces=("nx", "px", "ny", "py", "pz"), uv_scale=32.0, ao=0.86, color_rgb=(162, 206, 178))
    # Horizontal sill molding rail at Z = 26..28.5
    acc.add_box(MAT_IRON, pb_cx - hw - 0.4, pb_cy - hw - 0.4, pb_z0 + 26.0, pb_cx + hw + 0.4, pb_cy + hw + 0.4, pb_z0 + 28.5,
                faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=24.0, ao=0.82)

    # 4. Multi-Pane Glazed Core (Z = 28.5..76.5) + Steel Window Muntin Grid (2 vertical x 2 horizontal per side!)
    gw = hw - 2.4
    acc.add_box(MAT_GLASS_DARK, pb_cx - gw, pb_cy - gw, pb_z0 + 28.5, pb_cx + gw, pb_cy + gw, pb_z0 + 76.5,
                faces=("nx", "px", "ny", "py"), uv_scale=36.0, ao=0.72, color_rgb=(188, 214, 210))
    # Exterior vertical & horizontal glazing muntin bars on all 4 faces (proud of gw by +1.0u)
    mw = gw + 1.0
    for z_bar in (pb_z0 + 44.5, pb_z0 + 60.5):
        acc.add_box(MAT_COPPER, pb_cx - mw, pb_cy - mw, z_bar - 0.85, pb_cx + mw, pb_cy + mw, z_bar + 0.85,
                    faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=24.0, ao=0.88, color_rgb=(168, 210, 184))
    for off in (-5.2, 5.2):
        # North & South faces vertical muntins
        for sy_m in (-1.0, 1.0):
            ym = pb_cy + sy_m * (gw + 0.65)
            acc.add_box(MAT_COPPER, pb_cx + off - 0.75, ym - 0.5, pb_z0 + 28.5, pb_cx + off + 0.75, ym + 0.5, pb_z0 + 76.5,
                        faces=("nx", "px", "ny", "py"), uv_scale=24.0, ao=0.88, color_rgb=(168, 210, 184))
        # East & West faces vertical muntins
        for sx_m in (-1.0, 1.0):
            xm = pb_cx + sx_m * (gw + 0.65)
            acc.add_box(MAT_COPPER, xm - 0.5, pb_cy + off - 0.75, pb_z0 + 28.5, xm + 0.5, pb_cy + off + 0.75, pb_z0 + 76.5,
                        faces=("nx", "px", "ny", "py"), uv_scale=24.0, ao=0.88, color_rgb=(168, 210, 184))

    # Gilded Brass Door Pull Handle on the +Y (North) Entry Door!
    acc.add_cylinder(MAT_GOLD, (pb_cx + 10.5, pb_cy + hw + 0.4, pb_z0 + 36.0), (pb_cx + 10.5, pb_cy + hw + 0.4, pb_z0 + 47.0), 0.75, 0.75, segments=6, uv_scale=12.0, ao=0.98, cap_bot=True, cap_top=True, smooth=False)
    acc.add_cylinder(MAT_GOLD, (pb_cx + 10.5, pb_cy + gw + 0.4, pb_z0 + 37.5), (pb_cx + 10.5, pb_cy + hw + 0.4, pb_z0 + 37.5), 0.55, 0.55, segments=4, uv_scale=12.0, ao=0.96, smooth=False)
    acc.add_cylinder(MAT_GOLD, (pb_cx + 10.5, pb_cy + gw + 0.4, pb_z0 + 45.5), (pb_cx + 10.5, pb_cy + hw + 0.4, pb_z0 + 45.5), 0.55, 0.55, segments=4, uv_scale=12.0, ao=0.96, smooth=False)

    # 5. Internal Rotary Payphone Silhouette (mounted on inner south backboard visible right behind front glass!)
    # Recessed oak backboard + black iron coin-phone box + brass rotary dial + handset cradle
    acc.add_box(MAT_DARK_OAK, pb_cx - 6.5, pb_cy - gw + 1.2, pb_z0 + 36.0, pb_cx + 6.5, pb_cy - gw + 2.8, pb_z0 + 62.0,
                faces=("nx", "px", "py", "nz", "pz"), uv_scale=24.0, ao=0.76)
    acc.add_box(MAT_IRON, pb_cx - 4.2, pb_cy - gw + 2.8, pb_z0 + 43.0, pb_cx + 4.2, pb_cy - gw + 7.2, pb_z0 + 57.5,
                faces=("nx", "px", "py", "nz", "pz"), uv_scale=16.0, ao=0.80)
    acc.add_cylinder(MAT_GOLD, (pb_cx, pb_cy - gw + 7.1, pb_z0 + 50.0), (pb_cx, pb_cy - gw + 8.0, pb_z0 + 50.0), 2.3, 2.1, segments=8, uv_scale=12.0, ao=0.96, cap_top=True, smooth=False)
    # Bakelite/iron handset resting horizontally atop cradle
    acc.add_cylinder(MAT_IRON, (pb_cx - 4.8, pb_cy - gw + 5.2, pb_z0 + 59.0), (pb_cx + 4.8, pb_cy - gw + 5.2, pb_z0 + 59.0), 1.1, 1.1, segments=6, uv_scale=12.0, ao=0.84, cap_bot=True, cap_top=True, smooth=False)

    # 6. "TELEFON" Transom Frieze Band & Overhanging Cornice (Z = 76.5..88.0)
    acc.add_box(MAT_COPPER, pb_cx - hw - 0.6, pb_cy - hw - 0.6, pb_z0 + 76.5, pb_cx + hw + 0.6, pb_cy + hw + 0.6, pb_z0 + 86.0,
                faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=32.0, ao=0.90, color_rgb=(162, 208, 180))
    # Luminous gilded/enamel "TELEFON" transom plaques on all 4 faces (proud by +0.6u)
    tw = hw - 3.0
    for face_d, pts_t in (
        ((0, 1, 0),  [(pb_cx + tw, pb_cy + hw + 1.1, pb_z0 + 78.2), (pb_cx - tw, pb_cy + hw + 1.1, pb_z0 + 78.2), (pb_cx - tw, pb_cy + hw + 1.1, pb_z0 + 84.4), (pb_cx + tw, pb_cy + hw + 1.1, pb_z0 + 84.4)]),
        ((0, -1, 0), [(pb_cx - tw, pb_cy - hw - 1.1, pb_z0 + 78.2), (pb_cx + tw, pb_cy - hw - 1.1, pb_z0 + 78.2), (pb_cx + tw, pb_cy - hw - 1.1, pb_z0 + 84.4), (pb_cx - tw, pb_cy - hw - 1.1, pb_z0 + 84.4)]),
        ((1, 0, 0),  [(pb_cx + hw + 1.1, pb_cy - tw, pb_z0 + 78.2), (pb_cx + hw + 1.1, pb_cy + tw, pb_z0 + 78.2), (pb_cx + hw + 1.1, pb_cy + tw, pb_z0 + 84.4), (pb_cx + hw + 1.1, pb_cy - tw, pb_z0 + 84.4)]),
        ((-1, 0, 0), [(pb_cx - hw - 1.1, pb_cy + tw, pb_z0 + 78.2), (pb_cx - hw - 1.1, pb_cy - tw, pb_z0 + 78.2), (pb_cx - hw - 1.1, pb_cy - tw, pb_z0 + 84.4), (pb_cx - hw - 1.1, pb_cy + tw, pb_z0 + 84.4)]),
    ):
        acc.add_poly(MAT_GOLD, pts_t, uv_scale=24.0, ao=0.98, outward_hint=face_d, unlit=True)

    # 7. Stepped Copper-Slate Pagoda/Cupola Roof (Z = 86..103) + Turned Brass Spire Finial (Z = 103..112)
    acc.add_box(MAT_IRON, pb_cx - hw - 2.4, pb_cy - hw - 2.4, pb_z0 + 86.0, pb_cx + hw + 2.4, pb_cy + hw + 2.4, pb_z0 + 89.2,
                faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=32.0, ao=0.88)
    # 4-sided sloped cupola tiers using 4-segment lathe (phi0=45° aligns edges cleanly to X/Y!)
    acc.add_lathe(
        MAT_COPPER, pb_cx, pb_cy,
        [
            (25.2, pb_z0 + 89.2),
            (21.0, pb_z0 + 93.5),
            (15.5, pb_z0 + 97.5),
            ( 8.0, pb_z0 + 101.0),
            ( 4.0, pb_z0 + 103.0),
        ],
        segments=4, uv_scale=36.0, ao=0.94, cap_top=True, smooth=False, phi0_deg=45.0, color_rgb=(170, 214, 188),
    )
    acc.add_lathe(
        MAT_GOLD, pb_cx, pb_cy,
        [(3.2, pb_z0 + 103.0), (1.4, pb_z0 + 105.5), (2.6, pb_z0 + 108.0), (1.8, pb_z0 + 110.2), (0.35, pb_z0 + 113.0)],
        segments=8, uv_scale=16.0, ao=0.99, smooth=True,
    )

    pb_min, pb_max = (pb_cx - 20.0, pb_cy - 20.0, pb_z0), (pb_cx + 20.0, pb_cy + 20.0, pb_z0 + 102.0)
    m.add_box(*pb_min, *pb_max, mat_all="clip_player", render=False, detail=True)
    clip_records.append(("Budapest_PhoneBooth", pb_min, pb_max, 102.0))

    # --- (B) HUNGARIAN ROYAL POST (`M. Kir. Posta`) CAST-IRON POSTBOX ---
    # 1. Stepped octagonal stone base + fluted cast-iron pedestal (Z = 0.35..34.0)
    acc.add_lathe(
        MAT_STONE, post_cx, post_cy,
        [(10.0, post_z0 + 0.35), (10.0, post_z0 + 4.5), (8.2, post_z0 + 6.0)],
        segments=8, uv_scale=24.0, ao=0.90, cap_top=True, smooth=False,
    )
    acc.add_lathe(
        MAT_IRON, post_cx, post_cy,
        [
            (7.5, post_z0 + 6.0),
            (6.4, post_z0 + 10.0),
            (4.8, post_z0 + 13.0),
            (4.2, post_z0 + 30.0),
            (6.8, post_z0 + 33.5),
            (8.6, post_z0 + 35.0),
        ],
        segments=8, uv_scale=28.0, ao=0.86, smooth=True,
    )
    # 2. Classic Cast-Iron Postbox Body (Z = 35..57) with Hooded Curved Cap & Golden Hungarian Crown Crest!
    acc.add_box(MAT_BRONZE, post_cx - 7.8, post_cy - 6.8, post_z0 + 35.0, post_cx + 7.8, post_cy + 6.8, post_z0 + 56.5,
                faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=28.0, ao=0.90, color_rgb=(176, 206, 178))
    # Protruding curved rain-hood mail slot on front (+Y) face (Z = 51.5..54.5)
    acc.add_box(MAT_IRON, post_cx - 5.5, post_cy + 6.8, post_z0 + 51.2, post_cx + 5.5, post_cy + 9.2, post_z0 + 54.0,
                faces=("nx", "px", "py", "nz", "pz"), uv_scale=16.0, ao=0.82)
    acc.add_box(MAT_GLASS_DARK, post_cx - 4.4, post_cy + 6.9, post_z0 + 51.5, post_cx + 4.4, post_cy + 8.6, post_z0 + 52.8,
                faces=("py",), uv_scale=12.0, ao=0.45)

    # Crisp `budavar_posta_sign` enamel plaque mounted proud on front (+Y) face of the Postbox!
    acc.add_box(MAT_IRON, post_cx - 6.6, post_cy + 6.8, post_z0 + 38.2, post_cx + 6.6, post_cy + 7.4, post_z0 + 49.4,
                faces=("nx", "px", "py", "nz", "pz"), uv_scale=16.0, ao=0.80)
    acc.add_poly(
        MAT_POSTA_SIGN,
        [
            (post_cx + 6.0, post_cy + 7.7, post_z0 + 38.8),
            (post_cx - 6.0, post_cy + 7.7, post_z0 + 38.8),
            (post_cx - 6.0, post_cy + 7.7, post_z0 + 48.8),
            (post_cx + 6.0, post_cy + 7.7, post_z0 + 48.8),
        ],
        ao=0.98, outward_hint=(0.0, 1.0, 0.0),
        explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
    )

    # Molded overhanging roof cap + domed bronze hood + gilded Hungarian Holy Crown finial (Z = 56.5..68.0)
    acc.add_box(MAT_IRON, post_cx - 9.2, post_cy - 8.2, post_z0 + 56.5, post_cx + 9.2, post_cy + 8.2, post_z0 + 58.8,
                faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=24.0, ao=0.86)
    acc.add_lathe(
        MAT_BRONZE, post_cx, post_cy,
        [(8.4, post_z0 + 58.8), (7.0, post_z0 + 61.5), (4.2, post_z0 + 63.5), (1.8, post_z0 + 64.5)],
        segments=8, uv_scale=24.0, ao=0.92, cap_top=True, smooth=True,
    )
    # Gilded Holy Crown orb + tilted cross finial (subtle Hungarian royal touch!)
    acc.add_lathe(
        MAT_GOLD, post_cx, post_cy,
        [(2.0, post_z0 + 64.4), (2.7, post_z0 + 66.0), (2.2, post_z0 + 67.6), (0.8, post_z0 + 68.4)],
        segments=8, uv_scale=12.0, ao=0.99, cap_top=True, smooth=True,
    )
    acc.add_cylinder(MAT_GOLD, (post_cx, post_cy, post_z0 + 68.0), (post_cx + 0.8, post_cy, post_z0 + 71.8), 0.45, 0.40, segments=4, uv_scale=10.0, ao=0.99, smooth=False)
    acc.add_cylinder(MAT_GOLD, (post_cx - 1.5, post_cy, post_z0 + 70.2), (post_cx + 2.1, post_cy, post_z0 + 70.5), 0.38, 0.38, segments=4, uv_scale=10.0, ao=0.99, smooth=False)

    po_min, po_max = (post_cx - 10.0, post_cy - 10.0, post_z0), (post_cx + 10.0, post_cy + 10.0, post_z0 + 60.0)
    m.add_box(*po_min, *po_max, mat_all="clip_player", render=False, detail=True)
    clip_records.append(("Hungarian_Royal_Postbox", po_min, po_max, 60.0))


# =============================================================================
# 5. DELIVERABLE 4: "ARANY SAS PATIKA" HANGING SIGN + 3 POSTA/STREET PLAQUES
# =============================================================================

def _build_arany_sas_sign_and_plaques(acc: _HistoricMeshAccumulator) -> None:
    """
    Constructs:
      (A) Ornate dual-sided hanging "ARANY SAS PATIKA • ALAPÍTVA 1686" guild sign on the
          Tárnok utca Central Baroque House Apothecary wing (X = 288.0, Y = -92.0, Z = 130..165),
          strictly clear of all shutters, awnings, downspouts, belt cornice & lamps!
      (B) 3 crisp framed `budavar_posta_sign` enamel plaques mounted 0.6u proud beside main
          Buda Castle portals (Tárnok utca Shop Portal, Matthias Church SE Corner, Royal Palace
          Hunyadi Courtyard Portal) -> ZERO Z-fighting!
    """
    # --- (A) HANGING "ARANY SAS PATIKA" APOTHECARY SIGN ---
    xw = 288.6   # Proud +0.6u off East plaster facade X=288.0
    yc = -92.0   # Clean 58u-wide pier between 2F Apothecary & Sniper window shutters!
    z_bar = 158.0

    # Ornate cast-iron vertical wall mounting plate + decorative rivets
    acc.add_box(MAT_IRON, xw, yc - 2.4, 134.0, xw + 1.8, yc + 2.4, 165.0,
                faces=("px", "ny", "py", "nz", "pz"), uv_scale=20.0, ao=0.84)
    # Main projecting wrought-iron horizontal sign arm (X = 289.4 .. 332.0)
    acc.add_cylinder(MAT_IRON, (xw + 1.0, yc, z_bar), (xw + 43.0, yc, z_bar), 1.15, 0.95, segments=6, uv_scale=20.0, ao=0.88, cap_top=True, smooth=False)
    # Gilded spear-point tip at outer end of bracket arm
    acc.add_cylinder(MAT_GOLD, (xw + 42.8, yc, z_bar), (xw + 47.5, yc, z_bar), 1.45, 0.25, segments=6, uv_scale=12.0, ao=0.98, smooth=False)

    # Upper curved S-scroll wrought-iron stay brace (z = 164 -> z = 158)
    acc.add_swept_tube(
        MAT_IRON,
        [
            (xw + 1.2, yc, 164.0),
            (xw + 8.0, yc, 165.5),
            (xw + 16.0, yc, 162.5),
            (xw + 24.0, yc, 159.5),
            (xw + 32.0, yc, 158.2),
        ],
        [0.85, 0.80, 0.78, 0.78, 0.80],
        segments=5, uv_scale=16.0, ao=0.86, cap_start=True, cap_end=True,
    )
    # Lower swept wrought-iron scroll bracket (z = 136 -> z = 158)
    acc.add_swept_tube(
        MAT_IRON,
        [
            (xw + 1.2, yc, 136.0),
            (xw + 5.5, yc, 138.0),
            (xw + 9.0, yc, 144.0),
            (xw + 12.0, yc, 152.0),
            (xw + 19.0, yc, 157.5),
        ],
        [0.95, 0.85, 0.80, 0.80, 0.82],
        segments=5, uv_scale=16.0, ao=0.84, cap_start=True, cap_end=True,
    )

    # Twin wrought-iron suspension rings/chains hanging the guild board (X = 301 & 325, Z = 153..158)
    for sx in (xw + 12.5, xw + 34.5):
        acc.add_cylinder(MAT_IRON, (sx, yc, 152.5), (sx, yc, 158.2), 0.65, 0.65, segments=5, uv_scale=12.0, ao=0.84, smooth=False)

    # Sculpted Gilded Heraldic Golden Eagle / Crown Crest perched atop the bracket arm (X = 311, Z = 159..169)
    ec_x = xw + 23.5
    acc.add_cylinder(MAT_GOLD, (ec_x, yc, 158.8), (ec_x, yc, 165.2), 2.4, 1.5, segments=6, uv_scale=16.0, ao=0.98, cap_bot=True, cap_top=True, smooth=False)
    # Swept gilded eagle wings left & right along X
    for sgn in (-1.0, 1.0):
        acc.add_swept_tube(
            MAT_GOLD,
            [
                (ec_x + sgn * 1.4, yc, 162.5),
                (ec_x + sgn * 5.2, yc, 165.8),
                (ec_x + sgn * 9.0, yc, 167.2),
                (ec_x + sgn * 11.2, yc, 164.5),
            ],
            [1.45, 1.30, 1.05, 0.45],
            segments=5, uv_scale=14.0, ao=0.99, cap_end=True,
        )

    # Dual-sided Molded Iron & Gilded Frame + `budavar_arany_sas_sign` Signboard (X[296..328], Z[131..153])
    sx0, sx1 = xw + 8.0, xw + 39.0
    sz0, sz1 = 131.5, 153.0
    # Outer gilded metal rim frame
    acc.add_box(MAT_GOLD, sx0 - 1.2, yc - 1.6, sz0 - 1.2, sx1 + 1.2, yc + 1.6, sz1 + 1.2,
                faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=24.0, ao=0.94)
    # Dual-sided crisp `budavar_arany_sas_sign` panels (offset +/- 2.0u -> proud +0.4u off frame -> 0 Z-fight!)
    acc.add_poly(
        MAT_ARANY_SAS,
        [(sx0, yc - 2.0, sz0), (sx1, yc - 2.0, sz0), (sx1, yc - 2.0, sz1), (sx0, yc - 2.0, sz1)],
        ao=0.98, outward_hint=(0.0, -1.0, 0.0),
        explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
    )
    acc.add_poly(
        MAT_ARANY_SAS,
        [(sx1, yc + 2.0, sz0), (sx0, yc + 2.0, sz0), (sx0, yc + 2.0, sz1), (sx1, yc + 2.0, sz1)],
        ao=0.98, outward_hint=(0.0, 1.0, 0.0),
        explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
    )

    # --- (B) 3 CRISP `budavar_posta_sign` ENAMEL PLAQUES BESIDE MAIN CASTLE PORTALS (0.6u proud!) ---
    def add_wall_enamel_plaque(face_dir: str, wall_coord: float, u0: float, u1: float, z0: float, z1: float) -> None:
        if face_dir == "px":
            x_b0, x_b1, x_f = wall_coord + 0.6, wall_coord + 1.4, wall_coord + 1.8
            acc.add_box(MAT_IRON, x_b0, u0 - 1.0, z0 - 1.0, x_b1, u1 + 1.0, z1 + 1.0,
                        faces=("px", "ny", "py", "nz", "pz"), uv_scale=16.0, ao=0.84)
            acc.add_poly(MAT_POSTA_SIGN, [(x_f, u0, z0), (x_f, u1, z0), (x_f, u1, z1), (x_f, u0, z1)],
                         ao=0.98, outward_hint=(1, 0, 0), explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)])
        elif face_dir == "ny":
            y_b0, y_b1, y_f = wall_coord - 1.4, wall_coord - 0.6, wall_coord - 1.8
            acc.add_box(MAT_IRON, u0 - 1.0, y_b0, z0 - 1.0, u1 + 1.0, y_b1, z1 + 1.0,
                        faces=("ny", "nx", "px", "nz", "pz"), uv_scale=16.0, ao=0.84)
            acc.add_poly(MAT_POSTA_SIGN, [(u0, y_f, z0), (u1, y_f, z0), (u1, y_f, z1), (u0, y_f, z1)],
                         ao=0.98, outward_hint=(0, -1, 0), explicit_uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)])

    # Plaque 1: Tárnok utca Baroque House East Shop Portal (X=288.0, Y[62..82], Z[54..70], clear of pilaster & sign!)
    add_wall_enamel_plaque("px", 288.0, 62.0, 82.0, 54.0, 70.0)
    # Plaque 2: Matthias Church SE Corner beside South Vestry Steps (Y=560.0, X[-368..-344], Z[84..102], below street sign!)
    add_wall_enamel_plaque("ny", 560.0, -368.0, -344.0, 84.0, 102.0)
    # Plaque 3: Buda Castle Royal Palace Hunyadi Courtyard Portal Pier (X=-256.0, Y[-1024..-1000], Z[62..78], between banners!)
    add_wall_enamel_plaque("px", -256.0, -1024.0, -1000.0, 62.0, 78.0)


# =============================================================================
# 6. DELIVERABLE 5: LION-HEAD WALL FOUNTAIN (`FALIKÚT`) + 6 BUDA PARK BENCHES
# =============================================================================

def _build_wall_drinking_fountain(
    acc: _HistoricMeshAccumulator,
    m: CoD2MapBuilder,
    clip_records: list,
    fx: float = FOUNTAIN_CENTER[0],
    fy: float = FOUNTAIN_CENTER[1],
    fz: float = FOUNTAIN_CENTER[2],
) -> None:
    """
    Constructs a classic Buda Castle Carved Lion-Head Wall Drinking Fountain (`falikút`)
    proud of the Halászbástya South Retaining Wall (Y=538 plinth -> backplate at Y=537.2, facing -Y!):
      - Fluted limestone console pedestal leg (Z = 0.4..19.0)
      - Semicircular fluted limestone basin bowl (R = 17.5u, Z = 18.5..33.0) with molded rim lip
      - Shimmering `budavar_danube_water` pool surface (Z = 30.8) + subtle splash ripple rings
      - Carved semicircular limestone & `budavar_zsolnay_eosin` ceramic medallion backplate (Z = 33..56)
      - 3D Sculpted Bronze Lion-Head Waterspout (radial bronze mane locks, brow ridge, ears, snout,
        open jaws & gilded bronze spout pipe at Z = 44.5)
      - Shimmering parabolic `budavar_danube_water` stream arc pouring from the lion's mouth into the basin
      - Jumpable 33u-high `clip_player` hull on the basin!
    """
    # 1. Carved Limestone Wall Backing Stele (proud of Y=538 plinth -> Y = fy-1.8 .. fy, Z = 0.4..56.0)
    acc.add_box(MAT_TRIM, fx - 14.5, fy - 1.8, fz + 0.4, fx + 14.5, fy, fz + 52.0,
                faces=("nx", "px", "ny", "pz"), uv_scale=32.0, ao=0.90)
    # Semicircular arched stone hood crown atop stele (Z = 52..62)
    n_arc = 10
    arc_pts = [(fx - 15.0, fy - 2.2, fz + 51.5)]
    for i in range(n_arc + 1):
        ang = math.pi * (1.0 - i / n_arc)
        arc_pts.append((fx + 15.0 * math.cos(ang), fy - 2.2, fz + 51.5 + 10.5 * math.sin(ang)))
    arc_pts.append((fx + 15.0, fy - 2.2, fz + 51.5))
    acc.add_poly(MAT_STONE, arc_pts[1:-1], uv_scale=32.0, ao=0.94, outward_hint=(0.0, -1.0, 0.0))

    # 2. Sculpted Fluted Stone Console Pedestal supporting the Basin (Y = fy - 10.5, Z = 0.4..19.5)
    acc.add_lathe(
        MAT_STONE, fx, fy - 9.5,
        [
            (9.5, fz + 0.4),
            (9.0, fz + 4.5),
            (6.5, fz + 8.5),
            (5.5, fz + 14.5),
            (8.8, fz + 18.5),
            (11.5, fz + 20.5),
        ],
        segments=10, uv_scale=32.0, ao=0.88, smooth=True,
    )

    # 3. Semicircular Fluted Limestone Wall Basin Bowl (centered at (fx, fy - 1.5), projecting -Y out to R = 17.5u!)
    n_b = 12
    # Angles from pi to 2*pi project cleanly in the -Y half-plane!
    angs = np.linspace(math.pi, 2.0 * math.pi, n_b + 1)
    bowl_prof = [
        ( 7.5, fz + 19.0),
        (12.2, fz + 22.0),
        (15.6, fz + 26.5),
        (16.8, fz + 31.2),
        (18.2, fz + 32.0),
        (18.2, fz + 33.8),
        (15.4, fz + 33.8),
        (15.0, fz + 29.8),
    ]
    # Build outer fluted basin shell & top lip as crisp outward quads
    for j in range(len(bowl_prof) - 1):
        r0, z_a = bowl_prof[j]
        r1, z_b = bowl_prof[j + 1]
        is_rim = (j >= 4)
        mat_s = MAT_TRIM if is_rim else MAT_STONE
        for i in range(n_b):
            a0, a1 = float(angs[i]), float(angs[i + 1])
            # Slight sculptural fluting modulation on outer belly
            fl0 = (0.55 * math.cos(i * math.pi)) if (1 <= j <= 3) else 0.0
            fl1 = (0.55 * math.cos((i + 1) * math.pi)) if (1 <= j <= 3) else 0.0
            p00 = (fx + (r0 + fl0) * math.cos(a0), fy - 1.5 + (r0 + fl0) * math.sin(a0), z_a)
            p01 = (fx + (r0 + fl1) * math.cos(a1), fy - 1.5 + (r0 + fl1) * math.sin(a1), z_a)
            p11 = (fx + (r1 + fl1) * math.cos(a1), fy - 1.5 + (r1 + fl1) * math.sin(a1), z_b)
            p10 = (fx + (r1 + fl0) * math.cos(a0), fy - 1.5 + (r1 + fl0) * math.sin(a0), z_b)
            am = 0.5 * (a0 + a1)
            dr_s = r1 - r0
            dz_s = z_b - z_a
            oh = (dz_s * math.cos(am), dz_s * math.sin(am), -dr_s)
            acc.add_poly(mat_s, [p00, p01, p11, p10], uv_scale=28.0, ao=0.92 if j < 6 else 0.78, outward_hint=oh)

    # Shimmering `budavar_danube_water` semicircular pool surface inside basin (Z = fz + 31.2)
    w_pts = [(fx + 15.2 * math.cos(float(a)), fy - 1.5 + 15.2 * math.sin(float(a)), fz + 31.2) for a in angs]
    w_pts.append((fx, fy - 1.8, fz + 31.2))
    acc.add_poly(MAT_WATER, w_pts, uv_scale=24.0, ao=0.98, outward_hint=(0.0, 0.0, 1.0), unlit=True)

    # 4. Carved Zsolnay Eosin Ceramic Medallion Plaque + Limestone Wreath Ring behind Lion Head (Z = 44.5)
    z_lion = fz + 44.5
    acc.add_cylinder(MAT_EOSIN, (fx, fy - 1.8, z_lion), (fx, fy - 3.0, z_lion), 10.5, 10.0, segments=12, uv_scale=24.0, ao=0.96, cap_top=True, smooth=True)
    acc.add_cylinder(MAT_TRIM, (fx, fy - 1.8, z_lion), (fx, fy - 2.6, z_lion), 12.2, 11.6, segments=12, uv_scale=24.0, ao=0.94, cap_top=True, smooth=True)

    # 5. Sculpted 3D Bronze Lion-Head Waterspout (protruding -Y from medallion at Z = 44.5!)
    # Radial mane rosette (10 sculpted bronze mane tufts surrounding the lion face)
    for mi in range(10):
        ma = math.radians(mi * 36.0)
        mx = fx + 4.8 * math.cos(ma)
        mz = z_lion + 4.8 * math.sin(ma)
        acc.add_cylinder(MAT_BRONZE, (fx + 2.0 * math.cos(ma), fy - 2.8, z_lion + 2.0 * math.sin(ma)),
                         (mx, fy - 4.4, mz), 2.2, 1.2, segments=5, uv_scale=14.0, ao=0.88, cap_top=True, smooth=False)
    # Central bronze lion cranium, brow, cheek muzzle & twin rounded ears
    acc.add_cylinder(MAT_BRONZE, (fx, fy - 2.6, z_lion), (fx, fy - 6.8, z_lion - 0.3), 4.6, 3.3, segments=10, uv_scale=16.0, ao=0.92, cap_top=True, smooth=True)
    acc.add_cylinder(MAT_BRONZE, (fx, fy - 6.2, z_lion - 0.8), (fx, fy - 8.4, z_lion - 1.4), 2.5, 1.9, segments=8, uv_scale=14.0, ao=0.94, cap_top=True, smooth=True)
    for ex_s in (-2.8, 2.8):
        acc.add_cylinder(MAT_BRONZE, (fx + ex_s, fy - 3.4, z_lion + 3.6), (fx + ex_s * 1.15, fy - 4.8, z_lion + 4.6), 1.35, 0.9, segments=6, uv_scale=12.0, ao=0.90, cap_top=True, smooth=False)
    # Gilded bronze waterspout nozzle projecting from the lion's jaws!
    acc.add_cylinder(MAT_GOLD, (fx, fy - 7.8, z_lion - 1.8), (fx, fy - 10.6, z_lion - 2.4), 1.15, 0.92, segments=8, uv_scale=12.0, ao=0.98, cap_top=True, smooth=True)

    # 6. Shimmering Parabolic Water Stream Arc (`budavar_danube_water`, unlit=True) pouring into the basin!
    stream_pts = []
    stream_rads = []
    for k in range(8):
        t = k / 7.0
        sy_w = (fy - 10.4) - t * 3.6
        sz_w = (z_lion - 2.4) - (t * t) * ((z_lion - 2.4) - (fz + 31.0))
        stream_pts.append((fx, sy_w, sz_w))
        stream_rads.append(0.62 - 0.14 * t + 0.18 * (t ** 3))
    acc.add_swept_tube(MAT_WATER, stream_pts, stream_rads, segments=6, uv_scale=16.0, ao=1.0, cap_end=True, unlit=True, color_rgb=(216, 240, 255))
    # White-foam splash crown ring where stream hits water surface!
    acc.add_cylinder(MAT_WATER, (fx, fy - 14.0, fz + 31.3), (fx, fy - 14.0, fz + 32.0), 2.4, 1.8, segments=8, uv_scale=12.0, ao=1.0, cap_top=True, smooth=True, unlit=True, color_rgb=(235, 248, 255))

    # Jumpable basin clip_player (height 33u <= 36u!)
    f_min, f_max = (fx - 17.5, fy - 19.5, fz), (fx + 17.5, fy, fz + 33.0)
    m.add_box(*f_min, *f_max, mat_all="clip_player", render=False, detail=True)
    clip_records.append(("LionHead_WallFountain", f_min, f_max, 33.0))


def _add_buda_park_bench(
    acc: _HistoricMeshAccumulator,
    m: CoD2MapBuilder,
    clip_records: list,
    name: str,
    cx: float, cy: float, z0: float,
    yaw_deg: float = 0.0,
) -> None:
    """
    Constructs a classic 1943 Budapest Cast-Iron & Wood-Slat Park Bench (`budai pad`):
      - Local frame: +X = forward (direction sitter faces), Y in [-28..+28] (56u wide), Z in [0..34]
      - 2 sculpted scrolled wrought-iron end frames (swept S-curved legs, seat support & armrest volutes)
      - 1 central iron under-seat tie-bar + diagonal brace
      - 4 curved oak seat slats (Z = 16.5..19.0) + 3 curved oak backrest slats (Z = 22.5..33.5)
      - Jumpable 20u-high `clip_player` on seat footprint (<= 36u)!
    """
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)

    def L(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (cx + lx * c - ly * s, cy + lx * s + ly * c, z0 + lz)

    half_len = 26.5   # Total bench width ~56u
    frame_y = 22.5

    # 1. Twin Scrolled Cast-Iron Side Frames (at ly = -frame_y and +frame_y)
    for sy in (-frame_y, frame_y):
        # Front curved cabriole leg + seat cradle + rear swept leg (swept wrought-iron bar)
        leg_spine = [
            L( 10.2, sy,  0.4),
            L(  9.2, sy,  8.0),
            L(  8.5, sy, 16.5),
            L(  0.0, sy, 15.8),
            L( -7.8, sy, 16.5),
            L( -9.5, sy,  8.0),
            L(-10.8, sy,  0.4),
        ]
        acc.add_swept_tube(MAT_IRON, leg_spine, [1.25, 1.1, 1.15, 1.1, 1.15, 1.1, 1.25], segments=5, uv_scale=20.0, ao=0.84, cap_start=True, cap_end=True)

        # Backrest curved upright stanchion + gracefully scrolled armrest returning to front leg!
        arm_spine = [
            L( -8.5, sy, 16.5),
            L(-10.2, sy, 25.0),
            L(-12.2, sy, 34.0),
        ]
        acc.add_swept_tube(MAT_IRON, arm_spine, [1.15, 1.05, 0.95], segments=5, uv_scale=20.0, ao=0.86, cap_end=True)

        scroll_arm = [
            L( -9.8, sy, 24.5),
            L( -2.0, sy, 25.2),
            L(  6.2, sy, 25.0),
            L(  9.2, sy, 22.8),
            L(  8.6, sy, 17.0),
        ]
        acc.add_swept_tube(MAT_IRON, scroll_arm, [0.95, 0.95, 1.0, 0.95, 0.9], segments=5, uv_scale=18.0, ao=0.88, cap_start=True, cap_end=True)

        # Decorative lower cast-iron scroll stretcher between front & rear legs
        acc.add_cylinder(MAT_IRON, L(-9.2, sy, 7.5), L(9.0, sy, 7.5), 0.78, 0.78, segments=4, uv_scale=16.0, ao=0.80, smooth=False)

    # Under-seat longitudinal iron tie bar connecting both end frames
    acc.add_cylinder(MAT_IRON, L(-1.5, -frame_y, 13.5), L(-1.5, frame_y, 13.5), 0.85, 0.85, segments=5, uv_scale=24.0, ao=0.78, smooth=False)

    # 2. Curved Oak Seat Slats (4 contoured slats running along Y from -half_len..+half_len)
    seat_slats = [
        ( 8.6, 18.2, 1.8, 1.6),  # Front lip slat (slightly rounded up)
        ( 3.6, 17.6, 1.9, 1.5),
        (-1.4, 17.2, 1.9, 1.5),
        (-6.2, 17.5, 1.9, 1.5),
    ]
    for sx, sz, hx_s, h_s in seat_slats:
        acc.add_rot_box(
            MAT_CARVED_OAK,
            cx + sx * c, cy + sx * s, z0 + sz,
            hx=hx_s, hy=half_len, h=h_s, yaw_deg=yaw_deg,
            uv_scale=36.0, ao=0.92,
        )

    # 3. Curved Oak Backrest Slats (3 slats angled slightly back along the upright iron stanchions!)
    back_slats = [
        ( -9.4, 22.2, 1.1, 3.2),
        (-10.5, 26.6, 1.1, 3.2),
        (-11.6, 31.0, 1.1, 3.2),
    ]
    for bx, bz, hx_b, h_b in back_slats:
        acc.add_rot_box(
            MAT_DARK_OAK,
            cx + bx * c, cy + bx * s, z0 + bz,
            hx=hx_b, hy=half_len, h=h_b, yaw_deg=yaw_deg,
            uv_scale=36.0, ao=0.90,
        )

    # 4. Jumpable 20u-high `clip_player` on seat (strictly <= 36u -> CoD2 1.3 jumpable!)
    if abs(math.cos(rad)) >= 0.7:
        hx_c, hy_c = 11.5, 27.0
    else:
        hx_c, hy_c = 27.0, 11.5
    b_min = (cx - hx_c, cy - hy_c, z0)
    b_max = (cx + hx_c, cy + hy_c, z0 + 20.0)
    m.add_box(*b_min, *b_max, mat_all="clip_player", render=False, detail=True)
    clip_records.append((name, b_min, b_max, 20.0))


def _build_fountain_and_benches(
    acc: _HistoricMeshAccumulator,
    m: CoD2MapBuilder,
    clip_records: list,
) -> None:
    _build_wall_drinking_fountain(acc, m, clip_records)
    for b_name, bx, by, bz, byaw in PARK_BENCH_SPECS:
        _add_buda_park_bench(acc, m, clip_records, b_name, bx, by, bz, yaw_deg=byaw)


# =============================================================================
# 7. PUBLIC ENTRY POINT
# =============================================================================

def build_budavar_historic_v20(m: CoD2MapBuilder) -> dict[str, int]:
    """
    Populates Sectors 1–5 of mp_budavar with the 5 signature v2.0 Budapest Architectural
    Heritage ensembles:
      1. Szentháromság-oszlop (Baroque Holy Trinity Plague Column + SDF Crown Group)
      2. Medieval Gothic Sitting Niches (`sedilia`) in Tárnok utca Archways
      3. 1943 Budapest Green Cast-Iron Telephone Booth + Hungarian Royal Postbox
      4. Vintage "ARANY SAS PATIKA" Hanging Apothecary Sign + 3 `budavar_posta_sign` Plaques
      5. Carved Lion-Head Buda Wall Drinking Fountain (`falikút`) + 6 Classic Buda Park Benches
    Returns summary statistics dict (verts, tris, meshes, sdf_verts, sdf_tris, clip_boxes).
    """
    prev_sector = getattr(m, "current_sector", 1)
    m.set_sector(2)  # Primary hero landmark (Szentháromság-oszlop) on Szentháromság tér

    acc = _HistoricMeshAccumulator(sector_id=1)
    clip_records: list[tuple[str, tuple[float, float, float], tuple[float, float, float], float]] = []

    sdf_stats = _build_holy_trinity_column(acc, m, clip_records)
    m.set_sector(1)
    _build_tarnok_sedilia(acc)
    _build_phone_booth_and_postbox(acc, m, clip_records)
    _build_arany_sas_sign_and_plaques(acc)
    _build_fountain_and_benches(acc, m, clip_records)

    proc_stats = acc.emit_to(m)
    m.set_sector(prev_sector)

    return {
        "verts": proc_stats["verts"] + sdf_stats["verts"],
        "tris": proc_stats["tris"] + sdf_stats["tris"],
        "meshes": proc_stats["meshes"] + sdf_stats["meshes"],
        "proc_verts": proc_stats["verts"],
        "sdf_verts": sdf_stats["verts"],
        "sdf_tris": sdf_stats["tris"],
        "clip_boxes": len(clip_records),
    }


# =============================================================================
# 8. BUILT-IN SELF-TEST: MESH INTEGRITY + FULL IN-MEMORY MAP REGRESSION AUDIT
# =============================================================================

def _run_self_test() -> None:
    print("=" * 78)
    print("  RUNNING budavar_historic_v20.py SELF-TEST & FULL MAP REGRESSION AUDIT")
    print("=" * 78)

    # --- PART 1: STANDALONE MESH INTEGRITY VERIFICATION ---
    m_iso = CoD2MapBuilder("mp_budavar_historic_v20_test")
    stats = build_budavar_historic_v20(m_iso)

    total_v = 0
    total_t = 0
    slivers = 0
    folds = 0
    bad_uvs = 0
    bad_lm = 0
    bad_nrm = 0
    bad_mats: list[str] = []
    mat_breakdown: dict[str, list[int]] = {}

    for sm in m_iso.smooth_meshes:
        vc = int(sm.positions.shape[0])
        tc = int(sm.tris.shape[0])
        total_v += vc
        total_t += tc
        entry = mat_breakdown.setdefault(sm.material, [0, 0, 0])
        entry[0] += vc
        entry[1] += tc
        entry[2] += 1

        if sm.material not in VERIFIED_HISTORIC_V20_MATS:
            bad_mats.append(sm.material)

        pos = sm.positions.astype(np.float64)
        nrm = sm.normals.astype(np.float64)
        tris = sm.tris

        nlen = np.linalg.norm(nrm, axis=1)
        bad_nrm += int(np.sum(np.abs(nlen - 1.0) > 0.01))
        bad_uvs += int(np.sum(~np.isfinite(sm.uvs)) + np.sum(np.abs(sm.uvs) >= 512.0))
        bad_lm += int(np.sum((sm.lm_uvs_norm < 0.0) | (sm.lm_uvs_norm > 1.0)))

        p0, p1, p2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
        cr = np.cross(p1 - p0, p2 - p0)
        csq = np.sum(cr * cr, axis=1)
        slivers += int(np.sum(csq < 4.0e-3))
        fold_mask = np.zeros(tc, dtype=bool)
        for k in range(3):
            fold_mask |= (np.sum(cr * nrm[tris[:, k]], axis=1) <= 0.0)
        folds += int(np.sum(fold_mask))

    print(f"[1] Standalone SmoothMesh Integrity:")
    print(f"    SmoothMeshes : {len(m_iso.smooth_meshes)}")
    print(f"    Total Verts  : {total_v} / 24000 ({100.0 * total_v / 24000.0:.1f}%)")
    print(f"      - Proc     : {stats['proc_verts']} verts")
    print(f"      - SDF Crown: {stats['sdf_verts']} verts ({stats['sdf_tris']} tris)")
    print(f"    Total Tris   : {total_t}")
    print(f"    Slivers      : {slivers} (|cross|^2 < 4e-3)")
    print(f"    Normal Folds : {folds}")
    print(f"    Bad Normals  : {bad_nrm}, Bad UVs: {bad_uvs}, Bad LM UVs: {bad_lm}")
    print(f"    Bad Materials: {bad_mats}")
    print("    Per-Material Breakdown:")
    for mk, (mv, mt, mm) in sorted(mat_breakdown.items()):
        print(f"      {mk:26s}: {mv:5d} verts | {mt:5d} tris | {mm} mesh(es)")

    assert total_v <= 24000, f"VERTEX BUDGET EXCEEDED: {total_v} > 24000!"
    assert 2500 <= stats["sdf_verts"] <= 3800, f"SDF Crown verts out of target range 2500..3800: {stats['sdf_verts']}"
    assert slivers == 0, f"SLIVERS DETECTED: {slivers}"
    assert folds == 0, f"VERTEX-NORMAL FOLDS DETECTED: {folds}"
    assert bad_nrm == 0 and bad_uvs == 0 and bad_lm == 0, "VERTEX ATTRIBUTE DEFECT!"
    assert not bad_mats, f"UNVERIFIED MATERIALS: {bad_mats}"
    # Verify stepped plinth & park bench clip heights are <= 36u (CoD2 1.3 jumpable!)
    for idx_j in (0, 1, 5, 6, 7, 8, 9, 10, 11):
        jb = m_iso.world_brushes[idx_j]
        jh = float(jb.maxs[2] - jb.mins[2])
        assert jh <= 36.0, f"Jumpable clip#{idx_j} height {jh:.1f}u > 36u!"

    # --- PART 2: FULL IN-MEMORY MAP BUILD + CLEARANCE + ZERO-Z-FIGHT + PLAYABILITY AUDIT ---
    print("\n[2] Full In-Memory build_mp_budavar() + build_budavar_historic_v20() Audit:")
    from budavar_world_builder import build_mp_budavar
    from cod2_qa_audit import _build_solid_tester, audit_playability_and_spawns, audit_zero_z_fighting
    import exterior_1943_living_city as ext

    full_map = build_mp_budavar()
    base_hits = _build_solid_tester(full_map)

    # Gather ALL protected points (76 spawns, intermission, Bombzones A/B, CTF flags, HQ radios,
    # 13 doorways, 14 stairs, 29 jump probes, trees, gas lamps, stock streetlamps, Litfassaule)
    spawns, stock_lamps = [], []
    for e in full_map.entities:
        cn = e.get("classname", "")
        if "spawn" in cn or cn == "mp_global_intermission":
            spawns.append((cn, tuple(map(float, e["origin"].split()))))
        if e.get("model", "").endswith("prop_streetlamp_off"):
            stock_lamps.append(("stock_lamp", tuple(map(float, e["origin"].split()))))
    custom_lamps = [(nm, (lx, ly, lz)) for nm, lx, ly, lz, _ in ext.CUSTOM_LAMP_SPECS]
    trees = [(nm, (tx, ty, tz)) for nm, tx, ty, tz, *_ in ext.TREE_SPECS]
    litfas = [("Litfas", (145.0, 330.0, 0.0))]
    doorways = [
        ("D0", (592, 1176, 66)), ("D1", (684, 1072, 66)), ("D2", (872, 1056, 210)),
        ("D3", (-340, 848, 66)), ("D4", (-440, 580, 66)), ("D5", (-176, -48, 4)),
        ("D6", (224, -48, 4)), ("D7", (32, -462, 2)), ("D8", (-656, -688, 2)),
        ("D9", (-276, -872, 2)), ("D10", (-276, -1112, 2)), ("D11", (-268, -828, 142)),
        ("D12", (-458, -64, -126)),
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
    objs = [
        ("Radio0", (240, 720, 64)), ("Radio1", (816, 32, 40)), ("Radio2", (32, -80, 2)),
        ("Radio3", (-624, 0, -128)), ("Radio4", (224, -960, 0)),
        ("Flag_Allied", (240, 1152, 64)), ("Flag_Axis", (192, -1184, 0)),
        ("BombA", (344, 888, 64)), ("BombB", (392, -888, 0)),
    ]
    protected = (
        spawns + stock_lamps + custom_lamps + trees + litfas + doorways + objs
        + [("stair", p) for p in stair_pts]
        + [("jump", p) for p in jump_pts]
    )

    print("    Checking ALL new clip_player boxes (>= 56u clearance, 0 solid overlap):")
    min_clear = 9999.0
    for idx, b in enumerate(m_iso.world_brushes):
        bx0, by0, bz0 = b.mins
        bx1, by1, bz1 = b.maxs
        cx_b, cy_b = 0.5 * (bx0 + bx1), 0.5 * (by0 + by1)
        best_d, best_who = 9999.0, ""
        for who, (px, py, pz) in protected:
            if abs(pz - bz0) > 90.0:
                continue
            dx = max(bx0 - px, 0.0, px - bx1)
            dy = max(by0 - py, 0.0, py - by1)
            d = math.hypot(dx, dy)
            if d < best_d:
                best_d, best_who = d, f"{who}@({px:.0f},{py:.0f},{pz:.0f})"
        bh = base_hits(bx0, by0, bz0 + 1.5, bx1, by1, bz1)
        min_clear = min(min_clear, best_d)
        print(f"      clip#{idx:02d} ({cx_b:6.1f},{cy_b:7.1f}, z={bz0:4.0f}..{bz1:5.0f}): clear={best_d:5.1f}u ({best_who:32s}) overlap={len(bh)}")
        assert best_d >= 56.0, f"clip#{idx} violates >= 56u clearance ({best_d:.1f}u to {best_who})!"
        assert len(bh) == 0, f"clip#{idx} overlaps existing solid brush {bh[0].mins}..{bh[0].maxs}!"

    # Now wire build_budavar_historic_v20(full_map) in-memory and run official QA audits!
    build_budavar_historic_v20(full_map)
    z_up_errs, _, _ = audit_zero_z_fighting(full_map, upgraded_sectors=(0, 1, 2, 3, 4, 5, 6))
    p_errs, p_info = audit_playability_and_spawns(full_map)

    print(f"\n    audit_zero_z_fighting       : {len(z_up_errs)} errors")
    for e in z_up_errs[:10]:
        print("      ", e)
    print(f"    audit_playability_and_spawns: {len(p_errs)} errors | {p_info}")
    for e in p_errs[:10]:
        print("      ", e)

    assert len(z_up_errs) == 0, f"Z-fighting regression detected: {len(z_up_errs)} errors!"
    assert len(p_errs) == 0, f"Playability regression detected: {len(p_errs)} errors!"

    print("\n" + "=" * 78)
    print(
        f"  [100% PASS] verts={total_v}/24000 (SDF={stats['sdf_verts']}), tris={total_t}, "
        f"meshes={len(m_iso.smooth_meshes)}, min_clear={min_clear:.1f}u (>=56u), "
        f"0 slivers, 0 folds, 0 Z-fights, 0 playability regressions!"
    )
    print("=" * 78)


if __name__ == "__main__":
    _run_self_test()
