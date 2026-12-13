#!/usr/bin/python3
"""
Sector 0 v19 Landmark & Maritime Diorama Module:
Budavári Sikló (Castle Hill Funicular), 3 Detailed 1943 Danube Vessels + Wakes,
and Pest & Buda Stone Embankment Quay Vaults (`mp_budavar`, Call of Duty 2 1.3)
================================================================================

Public entry point:
    build_danube_funicular_and_ships_v19(m: CoD2MapBuilder) -> dict

Deliverables (100% Sector 0 out-of-bounds SmoothMesh, collide=False,
casts_shadow=False, 0 BSP brushes, strictly <= 18,000 vertices total,
R <= 4350 < 4450 horizon ring, 0 slivers, 0 vertex-normal folds, 0 Z-fights):

  1. Budavári Sikló (Buda Castle Hill Funicular, X in [965.8..1410.2], Y in [-80..+40]):
     - 4-bay arched Neo-Renaissance stone masonry viaduct & sloped track bed
       descending from Castle terrace (Z=-44) to Clark Ádám tér (Z=-398)
     - Twin parallel standard-gauge steel rails, 44 oak crossties, twin central
       steel haul cables over bronze pulley rollers & iconic arched iron footbridge
     - Neo-Renaissance Upper Station (Castle terrace, X>=965.8 clear of Sector 4)
       & Lower Station (Clark Ádám tér) pavilions with arched train portals,
       fluted pilasters, classical cornices, hipped patinated-copper roofs & finials
     - Two iconic 1943 ochre-yellow stepped 3-compartment wooden funicular cabins
       (*Margit* & *Gellért*) passing mid-slope on wedge undercarriages with glazed
       window bands, mullions, gold livery bands, pitched copper roofs & headlamps

  2. Three Detailed 1943 Danube River Vessels + V-Shaped White Foam Wakes:
     - Historic DDSG Paddle-Wheel Steamer (`lapátkerekes gőzhajó`) at (1985, +1160)
       opposite Parliament: smooth tapered curved hull, red boot-top, white saloon,
       twin 10-seg arched red-and-gold paddle-wheel boxes with radial sunburst ribs,
       upper promenade deck with stanchions/railings & aft canvas awning, glazed
       bridge wheelhouse with wings, twin raked dark funnels with crimson/gold
       bands, masts, lifeboats & multi-arm pale foam V-wake (`z_water + 0.72`)
     - Danube Steam Tugboat (`vontató`) at (1870, +2005) + sagging catenary tow cable
       + Twin-Hatch Cargo Barge (`uszály`) at (1845, +1735) cruising toward Margaret
       Bridge with curved hulls, wheelhouse, funnel, pitched canvas cargo hatches & wakes
     - Buda-Pest Commuter Water-Bus Ferry (`átkelőhajó`) at (1835, -660) in the
       Chain Bridge / Elizabeth Bridge reach with curved hull, ochre/glazed passenger
       saloon, arched copper roof, funnel & diagonal foam wake

  3. Pest & Buda Stone Embankment Quay Vaults (`rakparti boltívek`):
     - 3D recessed arched stone quay walls, rusticated projecting piers, elliptical
       barrel-vault intrados & limestone archivolts, continuous overhanging cornice
       ledges, Parliament ceremonial central landing piers & cast-iron mooring
       bollards along both Pest and Buda waterfronts — offset strictly >= 3.6u
       proud of existing flat embankment wall faces (0 Z-fights, clear of all bridges).
"""

from __future__ import annotations

import math
import os
from typing import Callable, Optional, Sequence

import numpy as np

from d3dbsp_compiler import CoD2MapBuilder, SmoothMesh, resolve_material


# =============================================================================
# VERIFIED CUSTOM BUDAVAR_* MATERIALS (100% present in iwi_material_builder.py)
# =============================================================================

MAT_STONE   = "budavar_soskut_stone"
MAT_ASHLAR  = "budavar_palota_ashlar"
MAT_GOTHIC  = "budavar_gothic_ashlar"
MAT_PYLON   = "budavar_bridge_pylon"
MAT_TRUSS   = "budavar_bridge_truss"
MAT_TRIM    = "budavar_trim_limestone"
MAT_COL     = "budavar_column_fluted"
MAT_OCHRE   = "budavar_baroque_ochre"
MAT_CREAM   = "budavar_baroque_cream"
MAT_COPPER  = "budavar_copper_slate"
MAT_ROOF    = "budavar_terracotta_roof"
MAT_CRIMSON = "budavar_royal_carpet"
MAT_GOLD    = "budavar_church_gold"
MAT_OAK     = "budavar_dark_oak"
MAT_IRON    = "budavar_wrought_iron"
MAT_BRONZE  = "budavar_bronze_patina"
MAT_WIN     = "budavar_window_dark"
MAT_FLAG    = "budavar_paving_flagstone"

HAZE_RGB: tuple[int, int, int] = (196, 216, 238)
MAX_SAFE_RADIUS: float = 4346.0  # Strictly <= 4350.0 (< 4450 horizon ring!)
Z_WATER: float = -434.0
Z_QUAY_TOP: float = -412.0


# =============================================================================
# EXACT DANUBE CURVE & LOCAL WATER ELEVATION (MATCHES SECTOR 0 1:1)
# =============================================================================

def _smoothstep(t: float) -> float:
    c = max(0.0, min(1.0, t))
    return c * c * (3.0 - 2.0 * c)


def _danube_banks(y: float) -> tuple[float, float]:
    """Exact copy of `sector0_budapest_3d_surroundings._danube_banks(y)`."""
    tn = _smoothstep((y - 1050.0) / 2750.0)
    north_shift = 148.0 * tn

    isl_u = (y - 3110.0) / 740.0
    island_widen = 136.0 * math.exp(-isl_u * isl_u)

    ts = _smoothstep((-1420.0 - y) / 2450.0)
    south_shift = 104.0 * ts

    meander = -10.0 * math.sin((y + 220.0) / 980.0)

    x_buda = 1480.0 + meander + 0.40 * north_shift - 0.26 * island_widen + south_shift
    x_pest = 2500.0 + meander + 0.98 * north_shift + 0.84 * island_widen + 1.04 * south_shift
    return x_buda, x_pest


def _danube_water_z(x: float, y: float) -> float:
    """Exact local Danube water elevation matching Sector 0 swell (centered at -434.0)."""
    xb, xp = _danube_banks(y)
    s = max(0.0, min(1.0, (x - (xb - 20.0)) / max(1.0, (xp + 20.0) - (xb - 20.0))))
    return (
        Z_WATER
        + 0.36 * math.sin(y / 175.0 + 2.6 * s)
        + 0.20 * math.cos(x / 118.0 - y / 310.0)
        + 0.12 * math.sin((x - 0.6 * y) / 88.0)
    )


def _wake_z(x: float, y: float, extra: float = 0.0) -> float:
    """Foam wake Z strictly proud of local water surface (+0.72u) so 0 Z-fight & 0 swell clipping."""
    return max(Z_WATER + 0.65, _danube_water_z(x, y) + 0.72) + extra


def _aerial_haze(x: float, y: float) -> float:
    r = math.hypot(x, y)
    return float(max(0.03, min(0.32, (r - 1350.0) / (4380.0 - 1350.0) * 0.30)))


# =============================================================================
# COMPACT ZERO-SLIVER, ZERO-FOLD SMOOTHMESH BATCHER (FACETED + SMOOTH GRIDS)
# =============================================================================

class DioramaMeshBatcher:
    """
    Collects both crisp faceted architectural primitives and smooth curved lofted
    meshes, enforcing:
      - strict radial containment: hypot(x, y) <= MAX_SAFE_RADIUS (4346 < 4350)
      - zero slivers: |cross|^2 >= 4e-3 on every emitted triangle
      - zero vertex-normal folds: dot(cross, n_k) > 1e-5 for all 3 triangle vertices
      - per-vertex aerial haze inside shared (material, unlit, normal_cluster) buckets
        -> compact SmoothMesh count (~65-95 meshes) & low lightmap tile footprint
      - world-aligned UV projection + shared-vertex welding to stay comfortably
        within the <= 18,000 vertex budget
    """

    def __init__(self, default_haze: float = 0.05):
        self.default_haze = float(default_haze)
        # key: (mat_r, unlit, cid) -> list of triangle records
        # record: (p0, p1, p2, n0, n1, n2, uv0, uv1, uv2, a0, a1, a2, hz, c0, c1, c2)
        self._buckets: dict[tuple[str, bool, int], list[tuple]] = {}

    @staticmethod
    def _clamp_r(pt: Sequence[float]) -> np.ndarray:
        x, y, z = float(pt[0]), float(pt[1]), float(pt[2])
        r = math.hypot(x, y)
        if r > MAX_SAFE_RADIUS:
            sc = MAX_SAFE_RADIUS / r
            x *= sc
            y *= sc
        return np.array([x, y, z], dtype=np.float64)

    @staticmethod
    def _world_plane_basis(fn: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Deterministic world-space tangent basis per normal so adjacent coplanar quads weld UVs."""
        if abs(float(fn[2])) > 0.92:
            t_f = np.array([1.0, 0.0, 0.0], dtype=np.float64)
            t_f = t_f - np.dot(t_f, fn) * fn
            t_f /= max(float(np.linalg.norm(t_f)), 1e-9)
        else:
            t_f = np.cross(np.array([0.0, 0.0, 1.0], dtype=np.float64), fn)
            t_f /= max(float(np.linalg.norm(t_f)), 1e-9)
        b_f = np.cross(fn, t_f)
        b_f /= max(float(np.linalg.norm(b_f)), 1e-9)
        return t_f, b_f

    def add_poly(
        self,
        material: str,
        pts: Sequence[Sequence[float]],
        uv_scale: float = 96.0,
        ao: float | Sequence[float] = 1.0,
        haze: Optional[float] = None,
        unlit: bool = False,
        color: tuple[int, int, int, int] = (255, 255, 255, 255),
    ) -> None:
        """Adds a 3- or 4+-vertex convex polygon wound CCW when viewed from +normal."""
        n_pts = len(pts)
        if n_pts < 3:
            return
        wpts = [self._clamp_r(p) for p in pts]
        if isinstance(ao, (int, float)):
            aos = [float(ao)] * n_pts
        else:
            aos = [float(x) for x in ao]

        hz = float(np.clip(self.default_haze if haze is None else float(haze), 0.0, 0.85))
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

        for i0, i1, i2 in tri_idx:
            p0, p1, p2 = wpts[i0], wpts[i1], wpts[i2]
            cr = np.cross(p1 - p0, p2 - p0)
            cr2 = float(np.dot(cr, cr))
            if cr2 < 5.5e-3:
                continue
            fn = cr / math.sqrt(cr2)
            t_f, b_f = self._world_plane_basis(fn)

            uv0 = (float(np.dot(p0, t_f) * inv_s), float(-np.dot(p0, b_f) * inv_s))
            uv1 = (float(np.dot(p1, t_f) * inv_s), float(-np.dot(p1, b_f) * inv_s))
            uv2 = (float(np.dot(p2, t_f) * inv_s), float(-np.dot(p2, b_f) * inv_s))

            ax = int(np.argmax(np.abs(fn)))
            cid = ax * 2 + (1 if fn[ax] >= 0.0 else 0)
            key = (mat_r, bool(unlit), cid)
            self._buckets.setdefault(key, []).append(
                (p0, p1, p2, fn, fn, fn, uv0, uv1, uv2, aos[i0], aos[i1], aos[i2], hz, color, color, color)
            )

    def add_smooth_grid(
        self,
        material: str,
        grid_xyz: np.ndarray,
        uv_scale: float = 64.0,
        ao_grid: Optional[np.ndarray] = None,
        haze: Optional[float] = None,
        unlit: bool = False,
        color: tuple[int, int, int, int] = (255, 255, 255, 255),
        wrap_u: bool = False,
        wrap_v: bool = False,
        flip: bool = False,
    ) -> None:
        """
        Adds a smooth-shaded curvilinear (nu, nv, 3) grid with area-weighted vertex
        normals, automatic sliver rejection (|cross|^2 >= 5.5e-3), and fold-safe
        fallback to flat normals on any sharp crease triangle (guarantees 0 folds!).
        Outward normal follows cross(dP/du, dP/dv) (reversed if flip=True).
        """
        pts = np.asarray(grid_xyz, dtype=np.float64).copy()
        nu, nv, _ = pts.shape
        if nu < 2 or nv < 2:
            return

        rad = np.hypot(pts[:, :, 0], pts[:, :, 1])
        over = rad > MAX_SAFE_RADIUS
        if np.any(over):
            sc = MAX_SAFE_RADIUS / rad[over]
            pts[over, 0] *= sc
            pts[over, 1] *= sc

        ao_arr = np.ones((nu, nv), dtype=np.float64) if ao_grid is None else np.asarray(ao_grid, dtype=np.float64)

        u_arc = np.zeros((nu, nv), dtype=np.float64)
        v_arc = np.zeros((nu, nv), dtype=np.float64)
        u_arc[1:, :] = np.cumsum(np.linalg.norm(pts[1:, :, :] - pts[:-1, :, :], axis=2), axis=0)
        v_arc[:, 1:] = np.cumsum(np.linalg.norm(pts[:, 1:, :] - pts[:, :-1, :], axis=2), axis=1)
        inv_s = 1.0 / max(1.0, float(uv_scale))
        uvs = np.stack([u_arc * inv_s, -v_arc * inv_s], axis=2)

        nrm_acc = np.zeros((nu, nv, 3), dtype=np.float64)
        tri_cells: list[tuple[tuple[int, int], tuple[int, int], tuple[int, int]]] = []
        for i in range(nu - 1):
            for j in range(nv - 1):
                c00, c10, c11, c01 = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
                d02 = float(np.sum((pts[c00] - pts[c11]) ** 2))
                d13 = float(np.sum((pts[c10] - pts[c01]) ** 2))
                pair = ((c00, c10, c11), (c00, c11, c01)) if d02 <= d13 else ((c00, c10, c01), (c10, c11, c01))
                for a, b, c in pair:
                    if flip:
                        a, b, c = a, c, b
                    cr = np.cross(pts[b] - pts[a], pts[c] - pts[a])
                    if float(np.dot(cr, cr)) < 5.5e-3:
                        continue
                    nrm_acc[a] += cr
                    nrm_acc[b] += cr
                    nrm_acc[c] += cr
                    tri_cells.append((a, b, c))

        if not tri_cells:
            return

        if wrap_u:
            s_u = nrm_acc[0, :, :] + nrm_acc[-1, :, :]
            nrm_acc[0, :, :] = s_u
            nrm_acc[-1, :, :] = s_u
        if wrap_v:
            s_v = nrm_acc[:, 0, :] + nrm_acc[:, -1, :]
            nrm_acc[:, 0, :] = s_v
            nrm_acc[:, -1, :] = s_v

        nlen = np.linalg.norm(nrm_acc, axis=2, keepdims=True)
        v_nrm = np.where(nlen > 1e-6, nrm_acc / np.maximum(nlen, 1e-9), np.array([0.0, 0.0, 1.0]))

        hz = float(np.clip(self.default_haze if haze is None else float(haze), 0.0, 0.85))
        mat_r = resolve_material(material)

        for a, b, c in tri_cells:
            p0, p1, p2 = pts[a], pts[b], pts[c]
            cr = np.cross(p1 - p0, p2 - p0)
            cr2 = float(np.dot(cr, cr))
            if cr2 < 5.5e-3:
                continue
            fn = cr / math.sqrt(cr2)
            n0, n1, n2 = v_nrm[a], v_nrm[b], v_nrm[c]
            if float(np.dot(fn, n0)) < 0.15 or float(np.dot(fn, n1)) < 0.15 or float(np.dot(fn, n2)) < 0.15:
                n0 = n1 = n2 = fn
            n_avg = n0 + n1 + n2
            ax = int(np.argmax(np.abs(n_avg)))
            cid = ax * 2 + (1 if n_avg[ax] >= 0.0 else 0)
            key = (mat_r, bool(unlit), cid)
            self._buckets.setdefault(key, []).append((
                p0, p1, p2, n0, n1, n2,
                (float(uvs[a][0]), float(uvs[a][1])),
                (float(uvs[b][0]), float(uvs[b][1])),
                (float(uvs[c][0]), float(uvs[c][1])),
                float(ao_arr[a]), float(ao_arr[b]), float(ao_arr[c]),
                hz, color, color, color,
            ))

    def add_box(
        self,
        material: str,
        x0: float, y0: float, z0: float,
        x1: float, y1: float, z1: float,
        faces: tuple[str, ...] = ("nx", "px", "ny", "py", "nz", "pz"),
        mats: Optional[dict[str, str]] = None,
        uv_scale: float = 96.0,
        ao_bot: float = 0.78,
        ao_top: float = 1.0,
        haze: Optional[float] = None,
        unlit: bool = False,
        color: tuple[int, int, int, int] = (255, 255, 255, 255),
    ) -> None:
        if x1 - x0 <= 0.1 or y1 - y0 <= 0.1 or z1 - z0 <= 0.1:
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

    def add_local_box(
        self,
        xf: Callable[[float, float, float], tuple[float, float, float]],
        material: str,
        x0: float, y0: float, z0: float,
        x1: float, y1: float, z1: float,
        faces: tuple[str, ...] = ("nx", "px", "ny", "py", "nz", "pz"),
        mats: Optional[dict[str, str]] = None,
        uv_scale: float = 64.0,
        ao_bot: float = 0.80,
        ao_top: float = 1.0,
        haze: Optional[float] = None,
        unlit: bool = False,
        color: tuple[int, int, int, int] = (255, 255, 255, 255),
    ) -> None:
        if x1 - x0 <= 0.1 or y1 - y0 <= 0.1 or z1 - z0 <= 0.1:
            return
        fset = set(faces)
        md = mats or {}
        if "nx" in fset:
            self.add_poly(md.get("nx", material), [xf(x0, y1, z0), xf(x0, y0, z0), xf(x0, y0, z1), xf(x0, y1, z1)], uv_scale, [ao_bot, ao_bot, ao_top, ao_top], haze, unlit, color)
        if "px" in fset:
            self.add_poly(md.get("px", material), [xf(x1, y0, z0), xf(x1, y1, z0), xf(x1, y1, z1), xf(x1, y0, z1)], uv_scale, [ao_bot, ao_bot, ao_top, ao_top], haze, unlit, color)
        if "ny" in fset:
            self.add_poly(md.get("ny", material), [xf(x0, y0, z0), xf(x1, y0, z0), xf(x1, y0, z1), xf(x0, y0, z1)], uv_scale, [ao_bot, ao_bot, ao_top, ao_top], haze, unlit, color)
        if "py" in fset:
            self.add_poly(md.get("py", material), [xf(x1, y1, z0), xf(x0, y1, z0), xf(x0, y1, z1), xf(x1, y1, z1)], uv_scale, [ao_bot, ao_bot, ao_top, ao_top], haze, unlit, color)
        if "nz" in fset:
            self.add_poly(md.get("nz", material), [xf(x0, y1, z0), xf(x1, y1, z0), xf(x1, y0, z0), xf(x0, y0, z0)], uv_scale, ao_bot * 0.88, haze, unlit, color)
        if "pz" in fset:
            self.add_poly(md.get("pz", material), [xf(x0, y0, z1), xf(x1, y0, z1), xf(x1, y1, z1), xf(x0, y1, z1)], uv_scale, ao_top, haze, unlit, color)

    def add_vertical_prism(
        self,
        material: str,
        xy_bot: Sequence[tuple[float, float]],
        z0: float,
        z1: float,
        xy_top: Optional[Sequence[tuple[float, float]]] = None,
        uv_scale: float = 64.0,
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
        if n < 3 or z1 - z0 <= 0.1:
            return
        bot = list(xy_bot)
        top = list(xy_top) if xy_top is not None else list(xy_bot)
        area2 = sum(bot[i][0] * bot[(i + 1) % n][1] - bot[(i + 1) % n][0] * bot[i][1] for i in range(n))
        if abs(area2) < 1e-4:
            area2 = sum(top[i][0] * top[(i + 1) % n][1] - top[(i + 1) % n][0] * top[i][1] for i in range(n))
        if area2 < 0.0:
            bot.reverse()
            top.reverse()

        top_spread = max(math.hypot(top[i][0] - top[0][0], top[i][1] - top[0][1]) for i in range(n))
        is_apex = top_spread < 0.1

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

    def add_tube(
        self,
        material: str,
        centerline: Sequence[tuple[float, float, float]],
        width: float,
        height: float,
        sides: int = 4,
        uv_scale: float = 48.0,
        caps: tuple[bool, bool] = (False, False),
        ao: float = 0.92,
        haze: Optional[float] = None,
        unlit: bool = False,
        color: tuple[int, int, int, int] = (255, 255, 255, 255),
    ) -> None:
        if len(centerline) < 2 or width <= 0.1 or height <= 0.1:
            return
        pts_l = [np.array(centerline[0], dtype=np.float64)]
        for pt in centerline[1:]:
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

        hw, hh = 0.5 * float(width), 0.5 * float(height)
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
            r0, r1 = rings[i], rings[i + 1]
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

    def add_cylinder_revolved(
        self,
        material: str,
        p_bot: tuple[float, float, float],
        p_top: tuple[float, float, float],
        r_bot: float,
        r_top: float,
        segments: int = 10,
        uv_scale: float = 48.0,
        cap_top: bool = True,
        ao_bot: float = 0.80,
        ao_top: float = 1.0,
        haze: Optional[float] = None,
        color: tuple[int, int, int, int] = (255, 255, 255, 255),
    ) -> None:
        """Smooth tapered cylinder/funnel from p_bot to p_top along arbitrary raked axis."""
        pa = np.array(p_bot, dtype=np.float64)
        pb = np.array(p_top, dtype=np.float64)
        axis = pb - pa
        ln = float(np.linalg.norm(axis))
        if ln < 0.2:
            return
        t = axis / ln
        ref = np.array([1.0, 0.0, 0.0], dtype=np.float64) if abs(t[0]) < 0.85 else np.array([0.0, 1.0, 0.0], dtype=np.float64)
        u = np.cross(t, ref)
        u /= max(float(np.linalg.norm(u)), 1e-9)
        v = np.cross(t, u)
        v /= max(float(np.linalg.norm(v)), 1e-9)

        n_s = max(6, int(segments))
        grid = np.zeros((2, n_s + 1, 3), dtype=np.float64)
        ao_g = np.zeros((2, n_s + 1), dtype=np.float64)
        for k in range(n_s + 1):
            ang = 2.0 * math.pi * k / n_s
            rad_dir = math.cos(ang) * u + math.sin(ang) * v
            grid[0, k] = pa + r_bot * rad_dir
            grid[1, k] = pb + r_top * rad_dir
            ao_g[0, k] = ao_bot
            ao_g[1, k] = ao_top
        self.add_smooth_grid(material, grid, uv_scale=uv_scale, ao_grid=ao_g, haze=haze, color=color, wrap_v=True, flip=True)

        if cap_top and r_top > 0.3:
            ring_top = [tuple(grid[1, k]) for k in range(n_s)]
            p0 = ring_top[0]
            for k in range(1, n_s - 1):
                self.add_poly(material, [p0, ring_top[k], ring_top[k + 1]], uv_scale, ao_top * 0.72, haze, color=color)

    def flush(self, m: CoD2MapBuilder) -> dict[str, int]:
        """Deduplicates shared vertices and emits compact SmoothMeshes into `m.smooth_meshes`."""
        MAX_TRIS_CHUNK = 5200
        total_verts = 0
        total_tris = 0
        total_meshes = 0

        for (mat_r, unlit, cid), recs in self._buckets.items():
            if not recs:
                continue
            a = cid // 2
            u_ax, v_ax = [k for k in range(3) if k != a]

            for c0 in range(0, len(recs), MAX_TRIS_CHUNK):
                sub = recs[c0:c0 + MAX_TRIS_CHUNK]
                v_map: dict[tuple, int] = {}
                pos_l: list[np.ndarray] = []
                nrm_l: list[np.ndarray] = []
                uv_l: list[tuple[float, float]] = []
                ao_l: list[float] = []
                hz_l: list[float] = []
                col_l: list[tuple[int, int, int, int]] = []
                tri_l: list[tuple[int, int, int]] = []

                for p0, p1, p2, n0, n1, n2, uv0, uv1, uv2, a0, a1, a2, hz, col0, col1, col2 in sub:
                    idxs = []
                    for pv_i, nv_i, uv_i, ao_i, c_i in (
                        (p0, n0, uv0, a0, col0),
                        (p1, n1, uv1, a1, col1),
                        (p2, n2, uv2, a2, col2),
                    ):
                        vk = (
                            int(round(pv_i[0] * 16)),
                            int(round(pv_i[1] * 16)),
                            int(round(pv_i[2] * 16)),
                            int(round(nv_i[0] * 100)),
                            int(round(nv_i[1] * 100)),
                            int(round(nv_i[2] * 100)),
                            int(round(uv_i[0] * 64)),
                            int(round(uv_i[1] * 64)),
                            c_i,
                        )
                        vi = v_map.get(vk)
                        if vi is None:
                            vi = len(pos_l)
                            v_map[vk] = vi
                            pos_l.append(pv_i)
                            nrm_l.append(nv_i)
                            uv_l.append(uv_i)
                            ao_l.append(ao_i)
                            hz_l.append(hz)
                            col_l.append(c_i)
                        idxs.append(vi)
                    if idxs[0] != idxs[1] and idxs[1] != idxs[2] and idxs[0] != idxs[2]:
                        tri_l.append((idxs[0], idxs[1], idxs[2]))

                if not tri_l:
                    continue

                pos = np.asarray(pos_l, dtype=np.float32)
                nrm = np.asarray(nrm_l, dtype=np.float32)
                nln = np.linalg.norm(nrm, axis=1, keepdims=True)
                nrm = np.where(nln > 1e-6, nrm / np.maximum(nln, 1e-9), np.array([0.0, 0.0, 1.0], dtype=np.float32))
                uvs = np.asarray(uv_l, dtype=np.float32)
                cols = np.asarray(col_l, dtype=np.uint8)
                ao_arr = np.clip(np.asarray(ao_l, dtype=np.float32), 0.36, 1.0)
                hz_arr = np.clip(np.asarray(hz_l, dtype=np.float32), 0.0, 0.85)
                tris = np.asarray(tri_l, dtype=np.int32)

                # Post-dedup guarantee: 0 slivers (|cross|^2 >= 4.2e-3) & 0 vertex-normal folds!
                cr = np.cross(
                    pos[tris[:, 1]].astype(np.float64) - pos[tris[:, 0]].astype(np.float64),
                    pos[tris[:, 2]].astype(np.float64) - pos[tris[:, 0]].astype(np.float64),
                )
                ok = np.sum(cr * cr, axis=1) >= 4.2e-3
                for k_v in range(3):
                    ok &= np.sum(cr * nrm[tris[:, k_v]].astype(np.float64), axis=1) > 1e-5
                tris = tris[ok]
                if tris.shape[0] == 0:
                    continue

                used, inv = np.unique(tris.ravel(), return_inverse=True)
                pos = pos[used]
                nrm = nrm[used]
                uvs = uvs[used]
                cols = cols[used]
                ao_arr = ao_arr[used]
                hz_arr = hz_arr[used]
                tris = inv.reshape(-1, 3).astype(np.int32)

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
                K = 3 if unlit else int(np.clip(math.ceil(span_max / 300.0) + 2, 3, 6))

                m.smooth_meshes.append(SmoothMesh(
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
                    vertex_haze=hz_arr,
                    sector_id=m.current_sector,
                ))
                total_verts += int(pos.shape[0])
                total_tris += int(tris.shape[0])
                total_meshes += 1

        self._buckets.clear()
        return {"verts": total_verts, "tris": total_tris, "meshes": total_meshes}


def _regular_ngon(cx: float, cy: float, rx: float, ry: float, sides: int = 8, phase_deg: float = 22.5) -> list[tuple[float, float]]:
    ph = math.radians(phase_deg)
    return [
        (cx + rx * math.cos(ph + 2.0 * math.pi * k / sides), cy + ry * math.sin(ph + 2.0 * math.pi * k / sides))
        for k in range(sides)
    ]


# =============================================================================
# 1. BUDAVÁRI SIKLÓ (BUDA CASTLE HILL FUNICULAR)
# =============================================================================

def _build_budavari_siklo(b: DioramaMeshBatcher) -> None:
    """
    Constructs the historic 1943 Budavári Sikló descending the Buda Castle east
    escarpment directly beside Clark Ádám tér & Széchenyi Chain Bridgehead:
      - Corridor: X in [965.8 .. 1410.2], Y in [-80.0 .. +40.0], Z in [-412.0 .. +29.5]
      - Strictly outside playable Castle Hill plateau & Sector 4 rampart buttresses (X >= 965.8 > 965.0)
      - 4-bay arched stone masonry viaduct + sloped track bed (proud of legacy escarpment)
      - Twin steel tracks, 44 oak crossties, twin central haul cables + pulleys + arched iron footbridge
      - Neo-Renaissance Upper Station (Castle terrace) & Lower Station (Clark Ádám tér)
      - Iconic 1943 stepped 3-compartment ochre-yellow wooden cabins *Margit* & *Gellért*
    """
    hz_s = 0.04
    x_top, z_top = 1012.0, -48.0
    x_bot, z_bot = 1344.0, -398.0
    dx_run = x_bot - x_top   # 332.0
    dz_drop = z_top - z_bot  # 350.0

    def z_bed(x: float) -> float:
        return z_top - dz_drop * ((x - x_top) / dx_run)

    y_south_bed, y_north_bed = -66.0, 26.0
    y_mid = -20.0
    y_tracks = (4.0, -44.0)  # North track (*Margit*), South track (*Gellért*)
    gauge_half = 8.5

    # -------------------------------------------------------------------------
    # 1A. SLOPED TRACK BED & 4-BAY ARCHED STONE MASONRY VIADUCT PIERS
    # -------------------------------------------------------------------------
    slab_th = 14.0
    p_tl_s = (x_top, y_south_bed, z_top)
    p_tl_n = (x_top, y_north_bed, z_top)
    p_br_s = (x_bot, y_south_bed, z_bot)
    p_br_n = (x_bot, y_north_bed, z_bot)
    p_tl_sb = (x_top, y_south_bed, z_top - slab_th)
    p_tl_nb = (x_top, y_north_bed, z_top - slab_th)
    p_br_sb = (x_bot, y_south_bed, z_bot - slab_th)
    p_br_nb = (x_bot, y_north_bed, z_bot - slab_th)

    b.add_poly(MAT_FLAG,   [p_tl_s, p_br_s, p_br_n, p_tl_n], uv_scale=80.0, ao=0.92, haze=hz_s)
    b.add_poly(MAT_GOTHIC, [p_tl_nb, p_br_nb, p_br_sb, p_tl_sb], uv_scale=96.0, ao=0.58, haze=hz_s)
    b.add_poly(MAT_TRIM,   [p_tl_sb, p_br_sb, p_br_s, p_tl_s], uv_scale=64.0, ao=0.90, haze=hz_s)
    b.add_poly(MAT_TRIM,   [p_br_nb, p_tl_nb, p_tl_n, p_br_n], uv_scale=64.0, ao=0.90, haze=hz_s)

    # 5 Rusticated Masonry Viaduct Piers + 4 Open Semicircular Barrel-Vaulted Arches!
    pier_spans = [
        (1012.0, 1034.0),
        (1090.0, 1110.0),
        (1166.0, 1186.0),
        (1240.0, 1260.0),
        (1308.0, 1344.0),
    ]
    arch_bays = [
        (1034.0, 1090.0, -186.0),  # Bay 1 (tallest uphill arch, crown -158)
        (1110.0, 1166.0, -256.0),  # Bay 2 (crown -228)
        (1186.0, 1240.0, -324.0),  # Bay 3 (crown -297)
        (1260.0, 1308.0, -384.0),  # Bay 4 (lower arch near Clark Ádám tér, crown -360)
    ]

    for idx_p, (px0, px1) in enumerate(pier_spans):
        z_pier_top = z_bed(px1) - slab_th + 2.0
        if z_pier_top <= Z_QUAY_TOP + 6.0:
            continue
        z_pl = min(-394.0, z_pier_top - 4.0)
        b.add_box(MAT_GOTHIC, px0 - 2.0, y_south_bed - 2.0, Z_QUAY_TOP, px1 + 2.0, y_north_bed + 2.0, z_pl,
                  faces=("nx", "px", "ny", "py", "pz"), uv_scale=96.0, ao_bot=0.58, ao_top=0.80, haze=hz_s)
        b.add_box(MAT_PYLON, px0, y_south_bed, z_pl, px1, y_north_bed, z_pier_top,
                  faces=("nx", "px", "ny", "py"), uv_scale=96.0, ao_bot=0.72, ao_top=0.92, haze=hz_s)
        z_left = z_bed(px0) - slab_th + 1.0
        z_right = z_pier_top
        if z_left - z_right > 1.0:
            b.add_poly(MAT_PYLON, [(px0, y_south_bed, z_right), (px1, y_south_bed, z_right), (px0, y_south_bed, z_left)], uv_scale=96.0, ao=0.86, haze=hz_s)
            b.add_poly(MAT_PYLON, [(px1, y_north_bed, z_right), (px0, y_north_bed, z_right), (px0, y_north_bed, z_left)], uv_scale=96.0, ao=0.86, haze=hz_s)
            b.add_poly(MAT_PYLON, [(px0, y_north_bed, z_right), (px0, y_south_bed, z_right), (px0, y_south_bed, z_left), (px0, y_north_bed, z_left)], uv_scale=96.0, ao=0.76, haze=hz_s)

        if idx_p < len(arch_bays):
            zs_imp = arch_bays[idx_p][2]
            if zs_imp > Z_QUAY_TOP + 12.0:
                b.add_box(MAT_TRIM, px0 - 1.8, y_south_bed - 2.2, zs_imp - 4.5, px1 + 1.8, y_north_bed + 2.2, zs_imp + 1.0,
                          faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, ao_bot=0.82, ao_top=0.98, haze=hz_s)

    n_aseg = 8
    for ax0, ax1, z_spr in arch_bays:
        xc = 0.5 * (ax0 + ax1)
        r_a = 0.5 * (ax1 - ax0)
        for ka in range(n_aseg):
            th0 = math.pi * ka / n_aseg
            th1 = math.pi * (ka + 1) / n_aseg
            xa0, za0 = xc - r_a * math.cos(th0), z_spr + r_a * math.sin(th0)
            xa1, za1 = xc - r_a * math.cos(th1), z_spr + r_a * math.sin(th1)
            zt0 = z_bed(xa0) - slab_th + 1.0
            zt1 = z_bed(xa1) - slab_th + 1.0

            b.add_poly(MAT_ASHLAR, [
                (xa0, y_south_bed, za0), (xa0, y_north_bed, za0),
                (xa1, y_north_bed, za1), (xa1, y_south_bed, za1),
            ], uv_scale=64.0, ao=0.68, haze=hz_s)

            if zt0 - za0 > 0.5 and zt1 - za1 > 0.5:
                b.add_poly(MAT_PYLON, [(xa0, y_south_bed, za0), (xa1, y_south_bed, za1), (xa1, y_south_bed, zt1), (xa0, y_south_bed, zt0)], uv_scale=96.0, ao=0.90, haze=hz_s)
                b.add_poly(MAT_PYLON, [(xa1, y_north_bed, za1), (xa0, y_north_bed, za0), (xa0, y_north_bed, zt0), (xa1, y_north_bed, zt1)], uv_scale=96.0, ao=0.90, haze=hz_s)

            r_out = r_a + 4.8
            xo0 = xc - r_out * math.cos(th0)
            zo0 = min(z_bed(xo0) - slab_th, z_spr + r_out * math.sin(th0))
            xo1 = xc - r_out * math.cos(th1)
            zo1 = min(z_bed(xo1) - slab_th, z_spr + r_out * math.sin(th1))
            ys_f, yn_f = y_south_bed - 2.4, y_north_bed + 2.4
            b.add_poly(MAT_TRIM, [(xa0, ys_f, za0), (xa1, ys_f, za1), (xo1, ys_f, zo1), (xo0, ys_f, zo0)], uv_scale=48.0, ao=0.96, haze=hz_s)
            b.add_poly(MAT_TRIM, [(xo0, ys_f, zo0), (xo1, ys_f, zo1), (xo1, y_south_bed, zo1), (xo0, y_south_bed, zo0)], uv_scale=48.0, ao=0.90, haze=hz_s)
            b.add_poly(MAT_TRIM, [(xa1, yn_f, za1), (xa0, yn_f, za0), (xo0, yn_f, zo0), (xo1, yn_f, zo1)], uv_scale=48.0, ao=0.96, haze=hz_s)
            b.add_poly(MAT_TRIM, [(xo1, yn_f, zo1), (xo0, yn_f, zo0), (xo0, y_north_bed, zo0), (xo1, y_north_bed, zo1)], uv_scale=48.0, ao=0.90, haze=hz_s)

    # Flanking Sloped Limestone Parapet Curbs + Wrought-Iron Safety Handrails
    for y_curb0, y_curb1, y_rail in ((-71.5, -66.0, -68.8), (26.0, 31.5, 28.8)):
        ym_c = 0.5 * (y_curb0 + y_curb1)
        b.add_tube(MAT_STONE, [(x_top, ym_c, z_top + 4.5), (x_bot, ym_c, z_bot + 4.5)], width=5.6, height=11.0, sides=4, uv_scale=64.0, caps=(True, True), ao=0.92, haze=hz_s)
        b.add_tube(MAT_TRIM,  [(x_top, ym_c, z_top + 10.6), (x_bot, ym_c, z_bot + 10.6)], width=6.6, height=2.2, sides=4, uv_scale=48.0, caps=(True, True), ao=0.98, haze=hz_s)
        b.add_tube(MAT_IRON,  [(x_top + 8.0, y_rail, z_top + 20.0), (x_bot - 8.0, y_rail, z_bot + 20.0)], width=1.6, height=1.6, sides=4, uv_scale=32.0, caps=(True, True), ao=0.94, haze=hz_s)
        for xp_r in np.linspace(x_top + 16.0, x_bot - 16.0, 8):
            xf = float(xp_r)
            zf = z_bed(xf)
            b.add_box(MAT_IRON, xf - 1.0, y_rail - 1.0, zf + 11.2, xf + 1.0, y_rail + 1.0, zf + 20.5,
                      faces=("nx", "px", "ny", "py"), uv_scale=24.0, haze=hz_s)

    # Central masonry divider curb between the two tracks
    b.add_tube(MAT_TRIM, [(x_top + 4.0, y_mid, z_top + 2.5), (x_bot - 4.0, y_mid, z_bot + 2.5)], width=4.8, height=5.0, sides=4, uv_scale=48.0, caps=(True, True), ao=0.90, haze=hz_s)

    # -------------------------------------------------------------------------
    # 1B. TWIN STEEL RAILS, 44 WOODEN CROSSTIES, CENTRAL HAUL CABLES & FOOTBRIDGE
    # -------------------------------------------------------------------------
    for y_tr in y_tracks:
        for xt in np.linspace(x_top + 10.0, x_bot - 10.0, 22):
            xf = float(xt)
            ht = 1.6
            hw_x = 2.2
            z_a = z_bed(xf - hw_x) + 0.5
            z_b = z_bed(xf + hw_x) + 0.5
            y0_t, y1_t = y_tr - gauge_half - 3.6, y_tr + gauge_half + 3.6
            b.add_poly(MAT_OAK, [(xf - hw_x, y0_t, z_a + ht), (xf + hw_x, y0_t, z_b + ht), (xf + hw_x, y1_t, z_b + ht), (xf - hw_x, y1_t, z_a + ht)], uv_scale=32.0, ao=0.86, haze=hz_s)
            b.add_poly(MAT_OAK, [(xf + hw_x, y0_t, z_b), (xf + hw_x, y1_t, z_b), (xf + hw_x, y1_t, z_b + ht), (xf + hw_x, y0_t, z_b + ht)], uv_scale=32.0, ao=0.76, haze=hz_s)
            b.add_poly(MAT_OAK, [(xf - hw_x, y1_t, z_a), (xf - hw_x, y0_t, z_a), (xf - hw_x, y0_t, z_a + ht), (xf - hw_x, y1_t, z_a + ht)], uv_scale=32.0, ao=0.76, haze=hz_s)

        for ry in (y_tr - gauge_half, y_tr + gauge_half):
            b.add_tube(MAT_IRON, [(x_top, ry, z_top + 3.2), (x_bot, ry, z_bot + 3.2)],
                       width=1.8, height=2.2, sides=4, uv_scale=32.0, caps=(False, False), ao=0.95, haze=hz_s)

        b.add_tube(MAT_IRON, [(x_top, y_tr, z_top + 4.4), (x_bot, y_tr, z_bot + 4.4)],
                   width=1.1, height=1.1, sides=4, uv_scale=32.0, caps=(False, False), ao=0.90, haze=hz_s)
        for xp_pul in np.linspace(x_top + 28.0, x_bot - 28.0, 6):
            xf = float(xp_pul)
            zf = z_bed(xf) + 3.2
            b.add_box(MAT_BRONZE, xf - 2.0, y_tr - 2.2, zf - 1.2, xf + 2.0, y_tr + 2.2, zf + 1.8,
                      faces=("nx", "px", "ny", "py", "pz"), uv_scale=16.0, haze=hz_s)

    # Iconic Arched Wrought-Iron Sikló Pedestrian Footbridge over the upper incline [X = 1062..1080]
    fb_x0, fb_x1 = 1062.0, 1080.0
    fb_xc = 0.5 * (fb_x0 + fb_x1)
    z_fb_deck = z_bed(fb_xc) + 64.0
    for ya0, ya1 in ((-80.0, -70.0), (30.0, 40.0)):
        b.add_box(MAT_STONE, fb_x0 - 2.0, ya0, z_bed(fb_xc) - 18.0, fb_x1 + 2.0, ya1, z_fb_deck + 12.0,
                  faces=("nx", "px", "ny", "py", "pz"), uv_scale=64.0, haze=hz_s)
    n_fb = 6
    fb_ys = np.linspace(-72.0, 32.0, n_fb + 1)

    def _z_fb(yv: float) -> float:
        u = (yv - (-72.0)) / 104.0
        return z_fb_deck + 6.5 * math.sin(math.pi * u)

    for k in range(n_fb):
        ya, yb = float(fb_ys[k]), float(fb_ys[k + 1])
        za, zb = _z_fb(ya), _z_fb(yb)
        b.add_poly(MAT_OAK,   [(fb_x0, ya, za), (fb_x1, ya, za), (fb_x1, yb, zb), (fb_x0, yb, zb)], uv_scale=48.0, haze=hz_s)
        b.add_poly(MAT_IRON,  [(fb_x1, ya, za - 3.0), (fb_x0, ya, za - 3.0), (fb_x0, yb, zb - 3.0), (fb_x1, yb, zb - 3.0)], uv_scale=48.0, ao=0.68, haze=hz_s)
        b.add_poly(MAT_TRUSS, [(fb_x0, ya, za - 2.5), (fb_x0, yb, zb - 2.5), (fb_x0, yb, zb + 10.5), (fb_x0, ya, za + 10.5)], uv_scale=48.0, haze=hz_s)
        b.add_poly(MAT_TRUSS, [(fb_x1, yb, zb - 2.5), (fb_x1, ya, za - 2.5), (fb_x1, ya, za + 10.5), (fb_x1, yb, zb + 10.5)], uv_scale=48.0, haze=hz_s)
    for rx_fb in (fb_x0, fb_x1):
        b.add_tube(MAT_IRON, [(rx_fb, float(y), _z_fb(float(y)) + 11.2) for y in fb_ys], width=2.0, height=1.6, sides=4, uv_scale=32.0, caps=(True, True), haze=hz_s)

    # -------------------------------------------------------------------------
    # 1C. NEO-RENAISSANCE UPPER & LOWER SIKLÓ STATION PAVILIONS
    # -------------------------------------------------------------------------
    def _build_station_pavilion(x0: float, x1: float, y0: float, y1: float, z0: float, h_plinth: float, h_wall: float, h_roof: float, is_upper: bool) -> None:
        z_pl = z0 + h_plinth
        z_ew = z_pl + h_wall
        z_co = z_ew + 5.5
        ym = 0.5 * (y0 + y1)
        xm = 0.5 * (x0 + x1)

        # 1. Rusticated limestone ground plinth + stringcourse + ochre upper story
        b.add_box(MAT_PYLON, x0, y0, z0, x1, y1, z_pl, faces=("nx", "px", "ny", "py"), uv_scale=80.0, ao_bot=0.68, ao_top=0.92, haze=hz_s)
        b.add_box(MAT_TRIM, x0 - 1.8, y0 - 1.8, z_pl, x1 + 1.8, y1 + 1.8, z_pl + 3.4,
                  faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, haze=hz_s)
        b.add_box(MAT_OCHRE, x0 + 0.5, y0 + 0.5, z_pl + 3.4, x1 - 0.5, y1 - 0.5, z_ew,
                  faces=("nx", "px", "ny", "py"), uv_scale=80.0, ao_bot=0.86, ao_top=0.98, haze=hz_s)

        # 2. Twin dark recessed train-portal openings facing the incline (+X for upper, -X for lower)
        px_face = (x1 + 0.9) if is_upper else (x0 - 0.9)
        z_p0 = (z_top - 4.0) if is_upper else (z_bot - 8.0)
        z_p1 = z_p0 + 34.0
        for y_tr in y_tracks:
            if is_upper:
                b.add_poly(MAT_WIN, [(px_face, y_tr - 13.0, z_p0), (px_face, y_tr + 13.0, z_p0), (px_face, y_tr + 13.0, z_p1), (px_face, y_tr - 13.0, z_p1)], uv_scale=48.0, ao=0.42, haze=hz_s)
                b.add_box(MAT_TRIM, x1 + 0.5, y_tr - 15.5, z_p1, x1 + 3.2, y_tr + 15.5, z_p1 + 4.2, faces=("px", "ny", "py", "nz", "pz"), uv_scale=32.0, haze=hz_s)
            else:
                b.add_poly(MAT_WIN, [(px_face, y_tr + 13.0, z_p0), (px_face, y_tr - 13.0, z_p0), (px_face, y_tr - 13.0, z_p1), (px_face, y_tr + 13.0, z_p1)], uv_scale=48.0, ao=0.42, haze=hz_s)
                b.add_box(MAT_TRIM, x0 - 3.2, y_tr - 15.5, z_p1, x0 - 0.5, y_tr + 15.5, z_p1 + 4.2, faces=("nx", "ny", "py", "nz", "pz"), uv_scale=32.0, haze=hz_s)

        # 3. Neo-Renaissance fluted pilasters & arched glazed windows (on East Clark Ádám tér front for Lower; on South/North flanks for Upper!)
        if not is_upper:
            for py_c in np.linspace(y0 + 10.0, y1 - 10.0, 5):
                pf = float(py_c)
                b.add_box(MAT_COL, x1 - 0.2, pf - 2.8, z_pl + 3.4, x1 + 2.4, pf + 2.8, z_ew, faces=("px", "ny", "py"), uv_scale=48.0, haze=hz_s)
            for wy_c in (ym - 28.0, ym, ym + 28.0):
                b.add_poly(MAT_WIN, [
                    (x1 + 0.6, wy_c - 8.5, z_pl + 9.0), (x1 + 0.6, wy_c + 8.5, z_pl + 9.0),
                    (x1 + 0.6, wy_c + 8.5, z_ew - 6.0), (x1 + 0.6, wy_c - 8.5, z_ew - 6.0),
                ], uv_scale=32.0, ao=0.58, haze=hz_s)
                b.add_box(MAT_TRIM, x1 - 0.2, wy_c - 10.0, z_ew - 6.0, x1 + 2.6, wy_c + 10.0, z_ew - 2.4, faces=("px", "ny", "py", "nz", "pz"), uv_scale=24.0, haze=hz_s)
        else:
            # Upper station: classical glazed clerestory windows on South (-Y) & North (+Y) flanks + central pilaster on East face
            b.add_box(MAT_COL, x1 + 0.5, ym - 4.0, z_pl + 3.4, x1 + 3.2, ym + 4.0, z_ew, faces=("px", "ny", "py"), uv_scale=48.0, haze=hz_s)
            for sy_f, y_w in ((-1.0, y0 - 0.2), (1.0, y1 + 0.2)):
                for wx_c in (xm - 10.0, xm + 10.0):
                    if sy_f < 0:
                        b.add_poly(MAT_WIN, [(wx_c - 5.5, y_w, z_pl + 9.0), (wx_c + 5.5, y_w, z_pl + 9.0), (wx_c + 5.5, y_w, z_ew - 6.0), (wx_c - 5.5, y_w, z_ew - 6.0)], uv_scale=32.0, ao=0.60, haze=hz_s)
                    else:
                        b.add_poly(MAT_WIN, [(wx_c + 5.5, y_w, z_pl + 9.0), (wx_c - 5.5, y_w, z_pl + 9.0), (wx_c - 5.5, y_w, z_ew - 6.0), (wx_c + 5.5, y_w, z_ew - 6.0)], uv_scale=32.0, ao=0.60, haze=hz_s)

        # 4. Overhanging carved limestone cornice + hipped patinated copper roof + pedimented dormer & finials
        b.add_box(MAT_TRIM, x0 - 4.2, y0 - 4.2, z_ew, x1 + 4.2, y1 + 4.2, z_co,
                  faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, haze=hz_s)

        rx0, rx1 = x0 - 3.2, x1 + 3.2
        ry0, ry1 = y0 - 3.2, y1 + 3.2
        ridge_x0, ridge_x1 = xm - 5.5, xm + 5.5
        ridge_y0, ridge_y1 = ym - 0.28 * (y1 - y0), ym + 0.28 * (y1 - y0)
        z_pk = z_co + h_roof
        b.add_vertical_prism(
            MAT_COPPER,
            [(rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1)],
            z_co, z_pk,
            [(ridge_x0, ridge_y0), (ridge_x1, ridge_y0), (ridge_x1, ridge_y1), (ridge_x0, ridge_y1)],
            uv_scale=64.0, cap_top=True, mat_top=MAT_COPPER, ao_bot=0.86, ao_top=1.0, haze=hz_s,
        )
        b.add_box(MAT_BRONZE, xm - 1.5, ridge_y0, z_pk, xm + 1.5, ridge_y1, z_pk + 4.0,
                  faces=("nx", "px", "ny", "py", "pz"), uv_scale=24.0, haze=hz_s)
        for fy in (ridge_y0, ridge_y1):
            b.add_vertical_prism(MAT_GOLD, _regular_ngon(xm, fy, 2.2, 2.2, 6), z_pk + 2.0, z_pk + 12.0,
                                 [(xm, fy)] * 6, uv_scale=16.0, cap_top=False, haze=hz_s)

        # Classical triangular pediment gable centered on the East (+X) roof eave
        b.add_box(MAT_TRIM, x1 + 1.5, ym - 18.0, z_co, x1 + 5.2, ym + 18.0, z_co + 2.5,
                  faces=("px", "ny", "py", "nz", "pz"), uv_scale=32.0, haze=hz_s)
        b.add_poly(MAT_OCHRE, [(x1 + 3.8, ym - 16.0, z_co + 2.5), (x1 + 3.8, ym + 16.0, z_co + 2.5), (x1 + 3.8, ym, z_co + 15.0)], uv_scale=32.0, haze=hz_s)
        b.add_tube(MAT_TRIM, [(x1 + 4.4, ym - 17.5, z_co + 2.5), (x1 + 4.4, ym, z_co + 16.2), (x1 + 4.4, ym + 17.5, z_co + 2.5)], width=2.4, height=2.4, sides=4, caps=(True, True), haze=hz_s)

    # Upper Station Pavilion (x0=970.0 -> overhanging cornice at 965.8 > 965.0, strictly clear of Sector 4 rampart!)
    _build_station_pavilion(x0=970.0, x1=1016.0, y0=-74.0, y1=34.0, z0=-100.0, h_plinth=46.0, h_wall=40.0, h_roof=22.0, is_upper=True)

    # Lower Station Pavilion at Clark Ádám tér (X = 1340.0 .. 1406.0, Z = -412.0 .. -308.0)
    _build_station_pavilion(x0=1340.0, x1=1406.0, y0=-74.0, y1=34.0, z0=Z_QUAY_TOP, h_plinth=42.0, h_wall=36.0, h_roof=22.0, is_upper=False)

    # -------------------------------------------------------------------------
    # 1D. TWO ICONIC 1943 STEPPED 3-COMPARTMENT FUNICULAR CABINS (*MARGIT* & *GELLÉRT*)
    # -------------------------------------------------------------------------
    def _build_funicular_cabin(xc: float, yc: float, is_ascending: bool) -> None:
        hw_y = 11.4
        comp_len = 16.4
        step_dx = 15.6

        x_lo, x_hi = xc + 24.5, xc - 24.5
        z_lo, z_hi = z_bed(x_lo) + 4.2, z_bed(x_hi) + 4.2
        for sy_ch in (-gauge_half, gauge_half):
            b.add_tube(MAT_IRON, [(x_hi, yc + sy_ch, z_hi + 2.4), (x_lo, yc + sy_ch, z_lo + 2.4)],
                       width=2.4, height=4.4, sides=4, uv_scale=24.0, caps=(True, True), ao=0.78, haze=hz_s)
        for wx_off in (-16.0, 16.0):
            wx = xc + wx_off
            wz = z_bed(wx) + 6.4
            for sy_w in (-gauge_half, gauge_half):
                b.add_box(MAT_IRON, wx - 3.6, yc + sy_w - 1.3, wz - 3.6, wx + 3.6, yc + sy_w + 1.3, wz + 3.6,
                          faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=16.0, ao_bot=0.65, ao_top=0.88, haze=hz_s)
        for sy_tr in (-hw_y + 1.2, hw_y - 1.2):
            p_hi_t = (xc - 22.0, yc + sy_tr, z_bed(xc - 22.0) + 12.0)
            p_lo_t = (xc + 22.0, yc + sy_tr, z_bed(xc + 22.0) + 12.0)
            p_lo_b = (xc + 22.0, yc + sy_tr, z_bed(xc + 22.0) + 4.5)
            p_hi_b = (xc - 22.0, yc + sy_tr, z_bed(xc - 22.0) + 4.5)
            if sy_tr < 0:
                b.add_poly(MAT_TRUSS, [p_hi_b, p_lo_b, p_lo_t, p_hi_t], uv_scale=32.0, ao=0.72, haze=hz_s)
            else:
                b.add_poly(MAT_TRUSS, [p_lo_b, p_hi_b, p_hi_t, p_lo_t], uv_scale=32.0, ao=0.72, haze=hz_s)

        for k in (-1, 0, 1):
            cx_k = xc + k * step_dx
            z_fl = z_bed(cx_k - 0.45 * comp_len) + 5.8
            x0_k, x1_k = cx_k - 0.5 * comp_len, cx_k + 0.5 * comp_len
            y0_k, y1_k = yc - hw_y, yc + hw_y

            z_waist = z_fl + 11.5
            z_win_top = z_waist + 10.5
            z_eave = z_win_top + 2.6
            z_ridge = z_eave + 4.8

            b.add_box(MAT_OAK,   x0_k + 0.4, y0_k + 0.4, z_fl - 4.5, x1_k - 0.4, y1_k - 0.4, z_fl,
                      faces=("nx", "px", "ny", "py", "nz"), uv_scale=32.0, ao_bot=0.62, ao_top=0.80, haze=hz_s)
            b.add_box(MAT_OCHRE, x0_k, y0_k, z_fl, x1_k, y1_k, z_waist,
                      faces=("nx", "px", "ny", "py"), uv_scale=48.0, ao_bot=0.84, ao_top=0.98, haze=hz_s)
            b.add_box(MAT_GOLD,  x0_k - 0.4, y0_k - 0.4, z_waist - 1.6, x1_k + 0.4, y1_k + 0.4, z_waist,
                      faces=("nx", "px", "ny", "py", "pz"), uv_scale=24.0, haze=hz_s)
            b.add_box(MAT_WIN,   x0_k + 0.5, y0_k + 0.5, z_waist, x1_k - 0.5, y1_k - 0.5, z_win_top,
                      faces=("nx", "px", "ny", "py"), uv_scale=32.0, ao_bot=0.68, ao_top=0.82, haze=hz_s)
            for mx in (x0_k + 0.6, cx_k, x1_k - 0.6):
                for my in (y0_k + 0.2, y1_k - 0.2):
                    b.add_box(MAT_OAK, mx - 0.9, my - 0.8, z_waist, mx + 0.9, my + 0.8, z_win_top,
                              faces=("nx", "px", "ny", "py"), uv_scale=24.0, haze=hz_s)
            b.add_box(MAT_OAK,   x0_k - 0.4, y0_k - 0.4, z_win_top, x1_k + 0.4, y1_k + 0.4, z_eave,
                      faces=("nx", "px", "ny", "py", "nz"), uv_scale=32.0, haze=hz_s)
            b.add_vertical_prism(
                MAT_COPPER,
                [(x0_k - 1.4, y0_k - 1.6), (x1_k + 1.4, y0_k - 1.6), (x1_k + 1.4, y1_k + 1.6), (x0_k - 1.4, y1_k + 1.6)],
                z_eave, z_ridge,
                [(x0_k + 0.4, yc - 2.2), (x1_k - 0.4, yc - 2.2), (x1_k - 0.4, yc + 2.2), (x0_k + 0.4, yc + 2.2)],
                uv_scale=48.0, cap_bot=True, cap_top=True, mat_bot=MAT_OAK, mat_top=MAT_COPPER, ao_bot=0.84, ao_top=1.0, haze=hz_s,
            )

        x_nose = (xc - step_dx - 0.5 * comp_len - 1.6) if is_ascending else (xc + step_dx + 0.5 * comp_len + 1.6)
        z_nose = (z_bed(xc - step_dx - 0.45 * comp_len) + 12.0) if is_ascending else (z_bed(xc + step_dx - 0.45 * comp_len) + 12.0)
        b.add_box(MAT_CREAM, x_nose - 1.5, yc - 2.0, z_nose - 2.0, x_nose + 1.5, yc + 2.0, z_nose + 2.0,
                  faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=16.0, haze=0.0, unlit=True, color=(255, 244, 198, 255))

    _build_funicular_cabin(xc=1142.0, yc=4.0,   is_ascending=True)
    _build_funicular_cabin(xc=1206.0, yc=-44.0, is_ascending=False)


# =============================================================================
# 2. THREE DETAILED 1943 DANUBE VESSELS + V-SHAPED WHITE FOAM WAKES
# =============================================================================

def _make_vessel_frame(cx: float, cy: float, heading_from_north_deg: float) -> Callable[[float, float, float], tuple[float, float, float]]:
    """Right-handed local frame: +X=Starboard, +Y=Forward(bow), +Z=Up."""
    rad = math.radians(heading_from_north_deg)
    fx, fy = math.sin(rad), math.cos(rad)
    rx, ry = math.cos(rad), -math.sin(rad)

    def xf(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (cx + lx * rx + ly * fx, cy + lx * ry + ly * fy, lz)

    return xf


def _add_curved_hull(
    b: DioramaMeshBatcher,
    xf: Callable[[float, float, float], tuple[float, float, float]],
    y_stations: Sequence[float],
    half_beams: Sequence[float],
    z_keel: float,
    z_gunwale: Sequence[float],
    mat_lower: str,
    mat_boot: str,
    mat_upper: str,
    mat_deck: str,
    haze: float,
    flare_ratio: float = 1.12,
    tumble_keel: float = 0.72,
) -> None:
    """Lofts a smooth tapered 3-strake curved hull + wooden main deck."""
    n_st = len(y_stations)
    for side in (1.0, -1.0):
        bands = [
            (mat_boot,  0.00, 0.28, 0.78, 0.88),
            (mat_lower, 0.28, 0.66, 0.84, 0.94),
            (mat_upper, 0.66, 1.00, 0.92, 1.00),
        ]
        for b_mat, f0, f1, ao0, ao1 in bands:
            grid = np.zeros((n_st, 2, 3), dtype=np.float64)
            ao_g = np.zeros((n_st, 2), dtype=np.float64)
            for i in range(n_st):
                yl = float(y_stations[i])
                hb = float(half_beams[i])
                zg = float(z_gunwale[i])
                for j, fv in enumerate((f0, f1)):
                    zl = z_keel + fv * (zg - z_keel)
                    w_fac = tumble_keel + (flare_ratio - tumble_keel) * (fv ** 0.72)
                    xl = side * max(0.35, hb * w_fac)
                    grid[i, j] = xf(xl, yl, zl)
                    ao_g[i, j] = ao0 if j == 0 else ao1
            b.add_smooth_grid(b_mat, grid, uv_scale=48.0, ao_grid=ao_g, haze=haze, flip=(side < 0.0))

    for i in range(n_st - 1):
        y0, y1 = float(y_stations[i]), float(y_stations[i + 1])
        w0 = max(0.35, float(half_beams[i]) * flare_ratio)
        w1 = max(0.35, float(half_beams[i + 1]) * flare_ratio)
        z0, z1 = float(z_gunwale[i]) - 0.6, float(z_gunwale[i + 1]) - 0.6
        b.add_poly(mat_deck, [xf(-w0, y0, z0), xf(w0, y0, z0), xf(w1, y1, z1), xf(-w1, y1, z1)], uv_scale=48.0, ao=0.92, haze=haze)


def _add_foam_v_wake(
    b: DioramaMeshBatcher,
    xf: Callable[[float, float, float], tuple[float, float, float]],
    y_bow: float,
    y_stern: float,
    half_beam: float,
    wake_len: float,
    spread_angle_deg: float = 17.5,
    haze: float = 0.06,
    has_paddle_wash: bool = False,
    y_paddle: float = 0.0,
) -> None:
    """Crisp V-shaped pale white foam Kelvin wake ribbons strictly above local water surface."""
    foam_col = (236, 246, 255, 255)
    foam_soft = (206, 226, 242, 255)
    tan_a = math.tan(math.radians(spread_angle_deg))

    def _emit_ribbon(pts_inner: list[tuple[float, float]], pts_outer: list[tuple[float, float]], col: tuple[int, int, int, int]) -> None:
        for k in range(len(pts_inner) - 1):
            ix0, iy0 = pts_inner[k]
            ix1, iy1 = pts_inner[k + 1]
            ox0, oy0 = pts_outer[k]
            ox1, oy1 = pts_outer[k + 1]
            p00 = (ix0, iy0, _wake_z(ix0, iy0))
            p01 = (ox0, oy0, _wake_z(ox0, oy0))
            p11 = (ox1, oy1, _wake_z(ox1, oy1))
            p10 = (ix1, iy1, _wake_z(ix1, iy1))
            cr = np.cross(np.array(p01) - np.array(p00), np.array(p11) - np.array(p00))
            if cr[2] >= 0.0:
                b.add_poly(MAT_CREAM, [p00, p01, p11, p10], uv_scale=64.0, ao=1.0, haze=haze * 0.5, unlit=True, color=col)
            else:
                b.add_poly(MAT_CREAM, [p00, p10, p11, p01], uv_scale=64.0, ao=1.0, haze=haze * 0.5, unlit=True, color=col)

    n_seg = 7
    y_end = y_stern - wake_len
    for side in (-1.0, 1.0):
        inner_w, outer_w = [], []
        for k in range(n_seg + 1):
            t = k / n_seg
            yl = y_bow - 6.0 - t * (y_bow - 6.0 - y_end)
            dist_bow = max(0.0, (y_bow - 6.0) - yl)
            x_hull = half_beam + 3.0 if yl >= y_stern else half_beam + 3.0 + (y_stern - yl) * tan_a
            x_kelvin = 4.0 + dist_bow * (tan_a * 0.85)
            x_center = max(x_hull * (0.45 + 0.55 * min(1.0, dist_bow / 45.0)), x_kelvin)
            rw = 4.2 + 9.5 * (math.sin(math.pi * min(1.0, t * 0.92)) ** 0.7)
            wx_in, wy_in, _ = xf(side * max(1.0, x_center - 0.45 * rw), yl, 0.0)
            wx_out, wy_out, _ = xf(side * (x_center + 0.55 * rw), yl, 0.0)
            inner_w.append((wx_in, wy_in))
            outer_w.append((wx_out, wy_out))
        _emit_ribbon(inner_w, outer_w, foam_col)

    n_st = 5
    left_c, right_c = [], []
    for k in range(n_st + 1):
        t = k / n_st
        yl = y_stern + 2.0 - t * (wake_len * 0.86)
        hw = max(1.4, (half_beam * 0.62) * (1.0 - 0.82 * (t ** 1.15)))
        lx_w, ly_w, _ = xf(-hw, yl, 0.0)
        rx_w, ry_w, _ = xf(hw, yl, 0.0)
        left_c.append((lx_w, ly_w))
        right_c.append((rx_w, ry_w))
    _emit_ribbon(left_c, right_c, foam_soft)

    if has_paddle_wash:
        for side in (-1.0, 1.0):
            p_in, p_out = [], []
            for k in range(6):
                t = k / 5.0
                yl = y_paddle - 10.0 - t * (wake_len * 0.92 + (y_paddle - y_stern))
                x_c = half_beam + 12.5 + 14.0 * t
                hw = 5.8 * (1.0 - 0.55 * t) + 1.8 * math.sin(math.pi * t)
                wx0, wy0, _ = xf(side * (x_c - hw), yl, 0.0)
                wx1, wy1, _ = xf(side * (x_c + hw), yl, 0.0)
                p_in.append((wx0, wy0))
                p_out.append((wx1, wy1))
            _emit_ribbon(p_in, p_out, foam_col)


def _build_ddsg_paddle_steamer(b: DioramaMeshBatcher) -> None:
    """
    Vessel 1: Historic 1943 DDSG Danube Paddle-Wheel Steamer (`lapátkerekes gőzhajó`)
    Cruising northbound at (1985.0, +1160.0), heading +4 deg, opposite Parliament & Halászbástya.
    """
    cx, cy = 1985.0, 1160.0
    hz = _aerial_haze(cx, cy)
    xf = _make_vessel_frame(cx, cy, heading_from_north_deg=4.0)

    y_st = [-148.0, -138.0, -118.0, -82.0, -30.0, 26.0, 78.0, 118.0, 142.0, 156.0]
    hb_st = [  2.2,   15.5,   23.2,  26.5,  27.2, 27.2, 25.8,  19.2,   9.0,   1.0]
    zg_st = [-412.5, -413.2, -414.0, -414.5, -414.8, -414.6, -413.6, -411.5, -409.5, -408.0]
    _add_curved_hull(
        b, xf, y_st, hb_st, z_keel=-435.5, z_gunwale=zg_st,
        mat_lower=MAT_IRON, mat_boot=MAT_ROOF, mat_upper=MAT_CREAM, mat_deck=MAT_OAK,
        haze=hz, flare_ratio=1.10, tumble_keel=0.74,
    )
    b.add_tube(MAT_GOLD, [xf(0.0, 154.0, -408.5), xf(0.0, 174.0, -403.5)], width=2.2, height=2.2, sides=4, caps=(False, True), haze=hz)

    # Main White Saloon Superstructure + Panoramic Dark Glazed Window Ribbons
    b.add_local_box(xf, MAT_CREAM, -22.5, -108.0, -415.0, 22.5, 102.0, -405.5, faces=("nx", "px", "ny", "py"), uv_scale=48.0, haze=hz)
    b.add_local_box(xf, MAT_WIN,   -21.8, -104.0, -405.5, 21.8,  98.0, -396.5, faces=("nx", "px", "ny", "py"), uv_scale=32.0, ao_bot=0.68, ao_top=0.84, haze=hz)
    for my_w in np.linspace(-92.0, 86.0, 9):
        mf = float(my_w)
        b.add_local_box(xf, MAT_CREAM, -22.6, mf - 1.4, -405.5, -21.5, mf + 1.4, -396.5, faces=("nx", "ny", "py"), uv_scale=24.0, haze=hz)
        b.add_local_box(xf, MAT_CREAM,  21.5, mf - 1.4, -405.5,  22.6, mf + 1.4, -396.5, faces=("px", "ny", "py"), uv_scale=24.0, haze=hz)
    b.add_local_box(xf, MAT_CREAM, -24.5, -112.0, -396.5, 24.5, 108.0, -393.5, faces=("nx", "px", "ny", "py", "nz", "pz"), mats={"pz": MAT_OAK}, uv_scale=48.0, haze=hz)

    # Twin Arched Red-and-Gold Paddle-Wheel Boxes (Port & Starboard Sponsons!)
    y_pad_c = 6.0
    r_pad = 31.0
    z_pad_spr = -414.5
    n_pad = 10

    for side in (-1.0, 1.0):
        x_in, x_out = side * 26.5, side * 45.5
        for y_a, y_b, w_a, w_b in ((-48.0, -24.0, 27.5, 45.5), (36.0, 60.0, 45.5, 27.5)):
            if side > 0:
                q_top = [xf(26.5, y_a, -414.2), xf(w_a, y_a, -414.2), xf(w_b, y_b, -414.2), xf(26.5, y_b, -414.2)]
                q_sd  = [xf(w_a, y_a, -420.0), xf(w_b, y_b, -420.0), xf(w_b, y_b, -414.2), xf(w_a, y_a, -414.2)]
            else:
                q_top = [xf(-w_a, y_a, -414.2), xf(-26.5, y_a, -414.2), xf(-26.5, y_b, -414.2), xf(-w_b, y_b, -414.2)]
                q_sd  = [xf(-w_b, y_b, -420.0), xf(-w_a, y_a, -420.0), xf(-w_a, y_a, -414.2), xf(-w_b, y_b, -414.2)]
            b.add_poly(MAT_OAK, q_top, uv_scale=32.0, haze=hz)
            b.add_poly(MAT_CREAM, q_sd, uv_scale=32.0, haze=hz)

        b.add_local_box(xf, MAT_IRON, min(x_in, x_out), y_pad_c - r_pad, -433.5, max(x_in, x_out), y_pad_c + r_pad, z_pad_spr,
                        faces=("nx", "px", "ny", "py"), uv_scale=32.0, ao_bot=0.60, ao_top=0.82, haze=hz)

        hub = xf(x_out + side * 0.8, y_pad_c, z_pad_spr + 2.0)
        for k in range(n_pad):
            th0, th1 = math.pi * k / n_pad, math.pi * (k + 1) / n_pad
            y0_a, z0_a = y_pad_c - r_pad * math.cos(th0), z_pad_spr + r_pad * math.sin(th0)
            y1_a, z1_a = y_pad_c - r_pad * math.cos(th1), z_pad_spr + r_pad * math.sin(th1)

            if side > 0:
                b.add_poly(MAT_CREAM,   [xf(x_in, y0_a, z0_a), xf(x_out, y0_a, z0_a), xf(x_out, y1_a, z1_a), xf(x_in, y1_a, z1_a)], uv_scale=32.0, ao=0.96, haze=hz)
                b.add_poly(MAT_CRIMSON, [hub, xf(x_out, y0_a, z0_a), xf(x_out, y1_a, z1_a)], uv_scale=32.0, ao=0.92, haze=hz)
            else:
                b.add_poly(MAT_CREAM,   [xf(x_out, y0_a, z0_a), xf(x_in, y0_a, z0_a), xf(x_in, y1_a, z1_a), xf(x_out, y1_a, z1_a)], uv_scale=32.0, ao=0.96, haze=hz)
                b.add_poly(MAT_CRIMSON, [hub, xf(x_out, y1_a, z1_a), xf(x_out, y0_a, z0_a)], uv_scale=32.0, ao=0.92, haze=hz)

            r_in_g = r_pad - 4.2
            x_g = x_out + side * 1.1
            yi0, zi0 = y_pad_c - r_in_g * math.cos(th0), z_pad_spr + r_in_g * math.sin(th0)
            yi1, zi1 = y_pad_c - r_in_g * math.cos(th1), z_pad_spr + r_in_g * math.sin(th1)
            if side > 0:
                b.add_poly(MAT_GOLD, [xf(x_g, yi0, zi0), xf(x_g, y0_a, z0_a), xf(x_g, y1_a, z1_a), xf(x_g, yi1, zi1)], uv_scale=24.0, ao=1.0, haze=hz)
            else:
                b.add_poly(MAT_GOLD, [xf(x_g, yi1, zi1), xf(x_g, y1_a, z1_a), xf(x_g, y0_a, z0_a), xf(x_g, yi0, zi0)], uv_scale=24.0, ao=1.0, haze=hz)

        for ang_deg in (25.0, 58.0, 90.0, 122.0, 155.0):
            ar = math.radians(ang_deg)
            p_end = xf(x_out + side * 1.4, y_pad_c - (r_pad - 4.0) * math.cos(ar), z_pad_spr + (r_pad - 4.0) * math.sin(ar))
            b.add_tube(MAT_GOLD, [xf(x_out + side * 1.4, y_pad_c, z_pad_spr + 2.0), p_end], width=1.6, height=1.6, sides=4, caps=(False, True), haze=hz)
        b.add_local_box(xf, MAT_GOLD, min(x_out, x_out + side * 2.6), y_pad_c - 6.0, z_pad_spr - 1.0, max(x_out, x_out + side * 2.6), y_pad_c + 6.0, z_pad_spr + 7.5,
                        faces=("nx", "px", "ny", "py", "pz"), uv_scale=16.0, haze=hz)

    # Upper Promenade Deck Railings, Stanchions & Aft White Canvas Sun-Awning
    prom_rail = [
        xf(-23.6, -110.0, -385.0), xf(23.6, -110.0, -385.0),
        xf(23.6,   106.0, -385.0), xf(-23.6, 106.0, -385.0),
        xf(-23.6, -110.0, -385.0),
    ]
    b.add_tube(MAT_CREAM, prom_rail, width=1.8, height=1.6, sides=4, caps=(False, False), haze=hz)
    for sy_p in (-23.6, 23.6):
        for py_st in np.linspace(-104.0, 100.0, 9):
            b.add_local_box(xf, MAT_CREAM, sy_p - 0.8, float(py_st) - 0.8, -393.5, sy_p + 0.8, float(py_st) + 0.8, -385.0,
                            faces=("nx", "px", "ny", "py"), uv_scale=16.0, haze=hz)

    b.add_vertical_prism(
        MAT_CREAM,
        [xf(-23.0, -106.0, 0.0)[:2], xf(23.0, -106.0, 0.0)[:2], xf(23.0, -22.0, 0.0)[:2], xf(-23.0, -22.0, 0.0)[:2]],
        -375.5, -371.5,
        [xf(-10.0, -106.0, 0.0)[:2], xf(10.0, -106.0, 0.0)[:2], xf(10.0, -22.0, 0.0)[:2], xf(-10.0, -22.0, 0.0)[:2]],
        uv_scale=48.0, cap_bot=True, cap_top=True, ao_bot=0.84, ao_top=1.0, haze=hz,
    )
    for sy_a in (-22.0, 22.0):
        for py_a in (-102.0, -64.0, -26.0):
            b.add_local_box(xf, MAT_IRON, sy_a - 0.8, py_a - 0.8, -393.5, sy_a + 0.8, py_a + 0.8, -375.5,
                            faces=("nx", "px", "ny", "py"), uv_scale=16.0, haze=hz)

    # Glazed Bridge Wheelhouse + Open Bridge Wings
    b.add_local_box(xf, MAT_OAK,   -16.5, 26.0, -393.5, 16.5, 70.0, -383.5, faces=("nx", "px", "ny", "py"), uv_scale=32.0, haze=hz)
    b.add_local_box(xf, MAT_WIN,   -15.8, 27.0, -383.5, 15.8, 69.0, -373.0, faces=("nx", "px", "ny", "py"), uv_scale=24.0, ao_bot=0.66, ao_top=0.84, haze=hz)
    b.add_local_box(xf, MAT_CREAM, -18.5, 24.0, -373.0, 18.5, 73.0, -369.5, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=32.0, haze=hz)
    b.add_local_box(xf, MAT_CREAM, -43.0, 32.0, -383.5, -16.5, 46.0, -381.0, faces=("nx", "ny", "py", "nz", "pz"), uv_scale=32.0, haze=hz)
    b.add_local_box(xf, MAT_CREAM,  16.5, 32.0, -383.5,  43.0, 46.0, -381.0, faces=("px", "ny", "py", "nz", "pz"), uv_scale=32.0, haze=hz)
    b.add_local_box(xf, MAT_OAK,   -43.0, 44.5, -381.0, -16.5, 46.0, -374.5, faces=("nx", "ny", "py", "pz"), uv_scale=24.0, haze=hz)
    b.add_local_box(xf, MAT_OAK,    16.5, 44.5, -381.0,  43.0, 46.0, -374.5, faces=("px", "ny", "py", "pz"), uv_scale=24.0, haze=hz)

    # Twin Raked Tall Funnels (Dark Iron + Crimson & Gold DDSG Funnel Bands) + Masts + Lifeboats
    for y_fn in (12.0, -28.0):
        b.add_cylinder_revolved(MAT_IRON,    xf(0.0, y_fn,        -393.5), xf(0.0, y_fn - 3.2, -352.0), 8.2, 7.6, segments=10, uv_scale=32.0, cap_top=False, haze=hz)
        b.add_cylinder_revolved(MAT_CRIMSON, xf(0.0, y_fn - 3.2,  -352.0), xf(0.0, y_fn - 4.4, -338.0), 7.8, 7.6, segments=10, uv_scale=24.0, cap_top=False, haze=hz)
        b.add_cylinder_revolved(MAT_GOLD,    xf(0.0, y_fn - 4.4,  -338.0), xf(0.0, y_fn - 4.7, -334.0), 7.9, 7.9, segments=10, uv_scale=24.0, cap_top=False, haze=hz)
        b.add_cylinder_revolved(MAT_IRON,    xf(0.0, y_fn - 4.7,  -334.0), xf(0.0, y_fn - 5.5, -324.0), 7.6, 7.2, segments=10, uv_scale=24.0, cap_top=True,  haze=hz)

    b.add_cylinder_revolved(MAT_OAK, xf(0.0, 108.0, -412.0), xf(0.0, 104.0, -322.0), 2.4, 1.0, segments=6, uv_scale=32.0, cap_top=True, haze=hz)
    b.add_tube(MAT_OAK, [xf(-18.0, 105.5, -354.0), xf(18.0, 105.5, -354.0)], width=1.4, height=1.4, sides=4, caps=(True, True), haze=hz)
    b.add_cylinder_revolved(MAT_OAK, xf(0.0, -126.0, -412.5), xf(0.0, -130.0, -358.0), 1.8, 0.8, segments=6, uv_scale=32.0, cap_top=True, haze=hz)

    for sy_lb in (-18.5, 18.5):
        b.add_local_box(xf, MAT_CREAM, sy_lb - 4.2, -74.0, -391.5, sy_lb + 4.2, -46.0, -385.0,
                        faces=("nx", "px", "ny", "py", "nz", "pz"), mats={"pz": MAT_OAK}, uv_scale=24.0, haze=hz)

    _add_foam_v_wake(b, xf, y_bow=154.0, y_stern=-148.0, half_beam=27.0, wake_len=245.0, spread_angle_deg=16.5, haze=hz, has_paddle_wash=True, y_paddle=y_pad_c)


def _build_tugboat_and_cargo_barge(b: DioramaMeshBatcher) -> None:
    """
    Vessel 2: 1943 Danube Steam Tugboat (`vontató`) + Sagging Steel Tow Cable +
    Twin-Hatch Cargo Barge (`uszály`) cruising Northbound toward Margaret Bridge.
    """
    # --- 2A. STEAM TUGBOAT ---
    tx, ty = 1870.0, 2005.0
    hz_t = _aerial_haze(tx, ty)
    xft = _make_vessel_frame(tx, ty, heading_from_north_deg=8.0)

    yt_st = [-66.0, -56.0, -34.0, 0.0, 32.0, 54.0, 68.0]
    ht_st = [  4.5,  14.8,  18.5, 19.0, 18.0, 11.5,  1.2]
    zt_st = [-417.5, -418.0, -418.5, -418.2, -416.8, -414.5, -412.5]
    _add_curved_hull(
        b, xft, yt_st, ht_st, z_keel=-435.5, z_gunwale=zt_st,
        mat_lower=MAT_IRON, mat_boot=MAT_ROOF, mat_upper=MAT_IRON, mat_deck=MAT_OAK,
        haze=hz_t, flare_ratio=1.08, tumble_keel=0.76,
    )
    b.add_local_box(xft, MAT_CREAM, -12.5, -38.0, -418.5, 12.5, 24.0, -405.0, faces=("nx", "px", "ny", "py", "pz"), uv_scale=48.0, haze=hz_t)
    b.add_local_box(xft, MAT_WIN,   -13.1, -32.0, -411.0, 13.1, 18.0, -407.0, faces=("nx", "px"), uv_scale=24.0, haze=hz_t)
    b.add_local_box(xft, MAT_OAK,   -10.0,   2.0, -405.0, 10.0, 22.0, -398.5, faces=("nx", "px", "ny", "py"), uv_scale=32.0, haze=hz_t)
    b.add_local_box(xft, MAT_WIN,    -9.4,   2.6, -398.5,  9.4, 21.4, -390.5, faces=("nx", "px", "ny", "py"), uv_scale=24.0, haze=hz_t)
    b.add_local_box(xft, MAT_COPPER,-11.2,   0.8, -390.5, 11.2, 23.2, -387.5, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=32.0, haze=hz_t)

    b.add_cylinder_revolved(MAT_IRON, xft(0.0, -14.0, -405.0), xft(0.0, -16.8, -372.0), 6.2, 5.6, segments=8, uv_scale=32.0, cap_top=False, haze=hz_t)
    b.add_cylinder_revolved(MAT_ROOF, xft(0.0, -16.8, -372.0), xft(0.0, -17.6, -362.0), 5.8, 5.6, segments=8, uv_scale=24.0, cap_top=False, haze=hz_t)
    b.add_cylinder_revolved(MAT_IRON, xft(0.0, -17.6, -362.0), xft(0.0, -18.2, -354.0), 5.6, 5.2, segments=8, uv_scale=24.0, cap_top=True,  haze=hz_t)
    b.add_cylinder_revolved(MAT_OAK,  xft(0.0,  34.0, -416.5), xft(0.0,  32.0, -366.0), 1.8, 0.8, segments=6, uv_scale=24.0, cap_top=True,  haze=hz_t)
    b.add_tube(MAT_IRON, [xft(-14.0, -46.0, -418.0), xft(-11.0, -46.0, -408.0), xft(11.0, -46.0, -408.0), xft(14.0, -46.0, -418.0)],
               width=1.8, height=1.8, sides=4, caps=(False, False), haze=hz_t)
    _add_foam_v_wake(b, xft, y_bow=66.0, y_stern=-66.0, half_beam=19.0, wake_len=105.0, spread_angle_deg=18.0, haze=hz_t)

    # --- 2B. TWIN-HATCH CARGO BARGE ---
    bx, by = 1845.0, 1735.0
    hz_b = _aerial_haze(bx, by)
    xfb = _make_vessel_frame(bx, by, heading_from_north_deg=7.0)

    yb_st = [-112.0, -100.0, -78.0, 0.0, 78.0, 100.0, 112.0]
    hb_b  = [   6.5,   19.5,  23.5, 24.0, 23.5,  19.0,   6.0]
    zb_st = [-417.0, -418.0, -419.0, -419.2, -419.0, -417.8, -416.5]
    _add_curved_hull(
        b, xfb, yb_st, hb_b, z_keel=-435.5, z_gunwale=zb_st,
        mat_lower=MAT_IRON, mat_boot=MAT_ROOF, mat_upper=MAT_OAK, mat_deck=MAT_OAK,
        haze=hz_b, flare_ratio=1.05, tumble_keel=0.82,
    )

    for hy0, hy1 in ((-74.0, -6.0), (8.0, 76.0)):
        b.add_local_box(xfb, MAT_OAK, -17.5, hy0, -419.5, 17.5, hy1, -409.5, faces=("nx", "px", "ny", "py"), uv_scale=48.0, haze=hz_b)
        b.add_vertical_prism(
            MAT_CREAM,
            [xfb(-18.2, hy0 - 0.6, 0.0)[:2], xfb(18.2, hy0 - 0.6, 0.0)[:2], xfb(18.2, hy1 + 0.6, 0.0)[:2], xfb(-18.2, hy1 + 0.6, 0.0)[:2]],
            -409.5, -402.0,
            [xfb(-2.0, hy0 + 1.0, 0.0)[:2], xfb(2.0, hy0 + 1.0, 0.0)[:2], xfb(2.0, hy1 - 1.0, 0.0)[:2], xfb(-2.0, hy1 - 1.0, 0.0)[:2]],
            uv_scale=48.0, cap_top=True, ao_bot=0.84, ao_top=1.0, haze=hz_b,
        )
        for by_str in np.linspace(hy0 + 12.0, hy1 - 12.0, 4):
            bf = float(by_str)
            b.add_tube(MAT_OAK, [xfb(-18.0, bf, -409.2), xfb(0.0, bf, -401.5), xfb(18.0, bf, -409.2)],
                       width=1.4, height=1.2, sides=4, caps=(False, False), haze=hz_b)

    b.add_local_box(xfb, MAT_CREAM, -14.0, -100.0, -418.5, 14.0, -78.0, -403.0, faces=("nx", "px", "ny", "py"), uv_scale=32.0, haze=hz_b)
    b.add_local_box(xfb, MAT_WIN,   -14.6,  -95.0, -410.0, 14.6, -83.0, -405.5, faces=("nx", "px"), uv_scale=24.0, haze=hz_b)
    b.add_local_box(xfb, MAT_ROOF,  -15.2, -101.2, -403.0, 15.2, -76.8, -399.5, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=32.0, haze=hz_b)
    _add_foam_v_wake(b, xfb, y_bow=110.0, y_stern=-112.0, half_beam=24.0, wake_len=155.0, spread_angle_deg=15.0, haze=hz_b)

    # --- 2C. SAGGING CATENARY STEEL TOW CABLE ---
    p_tow_a = np.array(xft(0.0, -48.0, -411.0), dtype=np.float64)
    p_tow_b = np.array(xfb(0.0, 104.0, -415.0), dtype=np.float64)
    tow_pts = []
    for k in range(9):
        u = k / 8.0
        pt = (1.0 - u) * p_tow_a + u * p_tow_b
        pt[2] -= 13.5 * 4.0 * u * (1.0 - u)
        tow_pts.append(tuple(pt))
    b.add_tube(MAT_IRON, tow_pts, width=1.6, height=1.6, sides=4, caps=(False, False), ao=0.85, haze=hz_t)


def _build_commuter_waterbus_ferry(b: DioramaMeshBatcher) -> None:
    """
    Vessel 3: 1943 Buda-Pest Commuter Water-Bus Ferry (`átkelőhajó`)
    Cruising diagonally ESE in the Chain Bridge / Elizabeth Bridge reach at (1835.0, -660.0).
    """
    cx, cy = 1835.0, -660.0
    hz = _aerial_haze(cx, cy)
    xf = _make_vessel_frame(cx, cy, heading_from_north_deg=122.0)

    yf_st = [-72.0, -62.0, -42.0, 0.0, 42.0, 62.0, 76.0]
    hf_st = [  3.0,  13.8,  18.2, 18.8, 17.8, 11.4,  1.2]
    zf_st = [-417.5, -418.0, -418.5, -418.5, -417.5, -415.8, -414.2]
    _add_curved_hull(
        b, xf, yf_st, hf_st, z_keel=-435.5, z_gunwale=zf_st,
        mat_lower=MAT_IRON, mat_boot=MAT_ROOF, mat_upper=MAT_CREAM, mat_deck=MAT_OAK,
        haze=hz, flare_ratio=1.08, tumble_keel=0.75,
    )

    b.add_local_box(xf, MAT_OCHRE, -14.8, -46.0, -418.5, 14.8, 44.0, -408.5, faces=("nx", "px", "ny", "py"), uv_scale=48.0, haze=hz)
    b.add_local_box(xf, MAT_WIN,   -14.2, -44.0, -408.5, 14.2, 42.0, -399.5, faces=("nx", "px", "ny", "py"), uv_scale=24.0, ao_bot=0.68, ao_top=0.84, haze=hz)
    for my_f in np.linspace(-38.0, 36.0, 6):
        mf = float(my_f)
        b.add_local_box(xf, MAT_CREAM, -14.9, mf - 1.1, -408.5, -14.0, mf + 1.1, -399.5, faces=("nx", "ny", "py"), uv_scale=24.0, haze=hz)
        b.add_local_box(xf, MAT_CREAM,  14.0, mf - 1.1, -408.5,  14.9, mf + 1.1, -399.5, faces=("px", "ny", "py"), uv_scale=24.0, haze=hz)
    b.add_vertical_prism(
        MAT_COPPER,
        [xf(-16.2, -48.5, 0.0)[:2], xf(16.2, -48.5, 0.0)[:2], xf(16.2, 46.5, 0.0)[:2], xf(-16.2, 46.5, 0.0)[:2]],
        -399.5, -394.5,
        [xf(-8.0, -46.5, 0.0)[:2], xf(8.0, -46.5, 0.0)[:2], xf(8.0, 44.5, 0.0)[:2], xf(-8.0, 44.5, 0.0)[:2]],
        uv_scale=48.0, cap_bot=True, cap_top=True, ao_bot=0.84, ao_top=1.0, haze=hz,
    )

    b.add_local_box(xf, MAT_CREAM, -9.2, 16.0, -395.5, 9.2, 38.0, -389.0, faces=("nx", "px", "ny", "py"), uv_scale=32.0, haze=hz)
    b.add_local_box(xf, MAT_WIN,   -8.6, 16.8, -389.0, 8.6, 37.2, -382.0, faces=("nx", "px", "ny", "py"), uv_scale=24.0, haze=hz)
    b.add_local_box(xf, MAT_CREAM,-10.2, 15.0, -382.0,10.2, 39.0, -379.5, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=24.0, haze=hz)
    b.add_cylinder_revolved(MAT_IRON, xf(0.0, -6.0, -395.5), xf(0.0, -8.2, -372.0), 4.6, 4.1, segments=8, uv_scale=24.0, cap_top=False, haze=hz)
    b.add_cylinder_revolved(MAT_GOLD, xf(0.0, -8.2, -372.0), xf(0.0, -8.8, -366.5), 4.3, 4.2, segments=8, uv_scale=24.0, cap_top=False, haze=hz)
    b.add_cylinder_revolved(MAT_IRON, xf(0.0, -8.8, -366.5), xf(0.0, -9.4, -361.0), 4.1, 3.8, segments=8, uv_scale=24.0, cap_top=True,  haze=hz)
    b.add_cylinder_revolved(MAT_OAK,  xf(0.0, 56.0, -416.0), xf(0.0, 54.0, -376.0), 1.4, 0.7, segments=6, uv_scale=24.0, cap_top=True,  haze=hz)

    _add_foam_v_wake(b, xf, y_bow=74.0, y_stern=-72.0, half_beam=18.5, wake_len=140.0, spread_angle_deg=17.0, haze=hz)


# =============================================================================
# 3. PEST & BUDA STONE EMBANKMENT QUAY VAULTS (`rakparti boltívek`)
# =============================================================================

def _build_embankment_quay_vaults(b: DioramaMeshBatcher) -> None:
    """
    Constructs 3D recessed arched stone quay walls (`rakparti boltívek`),
    rusticated masonry piers, elliptical barrel-vault intrados & limestone
    archivolts, overhanging cornice ledges, and cast-iron mooring bollards
    along both Pest and Buda waterfronts — strictly offset >= 3.6u riverward
    of existing flat embankment faces (and >= 0.6u proud of coping edges) so
    0 Z-fights occur!
    """
    def _bank_frame(y: float, side: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        xb0, xp0 = _danube_banks(y - 25.0)
        xb1, xp1 = _danube_banks(y + 25.0)
        xb, xp = _danube_banks(y)
        if side == "pest":
            t_vec = np.array([xp1 - xp0, 50.0], dtype=np.float64)
            t_vec /= max(float(np.linalg.norm(t_vec)), 1e-9)
            r_right = np.array([t_vec[1], -t_vec[0]], dtype=np.float64)
            out_n = -r_right
            p_wall = np.array([xp + 22.0, y], dtype=np.float64) - 21.0 * r_right
        else:
            t_vec = np.array([xb1 - xb0, 50.0], dtype=np.float64)
            t_vec /= max(float(np.linalg.norm(t_vec)), 1e-9)
            r_right = np.array([t_vec[1], -t_vec[0]], dtype=np.float64)
            out_n = r_right
            p_wall = np.array([xb - 22.0, y], dtype=np.float64) + 21.0 * r_right
        return p_wall, out_n, t_vec

    def _add_vault_run(side: str, y_start: float, y_end: float, n_bays: int, bollard_every: int = 2) -> None:
        d_back = 3.6   # Strictly >= 1.5u proud of existing flat wall (+3.6u) AND +0.6u proud of existing coping!
        d_face = 10.6  # 7.0u deep recessed arched stone vault!
        d_arch = 11.8  # Proud limestone archivolt key-ring
        d_corn = 13.2  # Overhanging stone cornice ledge
        z_bot = -435.5
        z_spr = -426.5
        z_top_sp = -412.6
        z_corn_top = -409.0  # +0.5u above existing coping top (-409.5) -> 0 coplanar overlap!
        pier_frac = 0.24
        n_arc = 6

        ys = np.linspace(y_start, y_end, n_bays + 1)
        hz = _aerial_haze(2500.0 if side == "pest" else 1480.0, 0.5 * (y_start + y_end))

        def qpt(yv: float, d_out: float, zv: float) -> tuple[float, float, float]:
            pw, on, _ = _bank_frame(yv, side)
            xy = pw + d_out * on
            return (float(xy[0]), float(xy[1]), float(zv))

        def face_quad(mat: str, ya: float, yb: float, d_out: float, za: float, zb: float, uv_s: float = 64.0, ao_lo: float = 0.72, ao_hi: float = 0.96) -> None:
            if side == "pest":
                pts = [qpt(yb, d_out, za), qpt(ya, d_out, za), qpt(ya, d_out, zb), qpt(yb, d_out, zb)]
            else:
                pts = [qpt(ya, d_out, za), qpt(yb, d_out, za), qpt(yb, d_out, zb), qpt(ya, d_out, zb)]
            b.add_poly(mat, pts, uv_scale=uv_s, ao=[ao_lo, ao_lo, ao_hi, ao_hi], haze=hz)

        def cap_quad(mat: str, ya: float, yb: float, d0: float, d1: float, zv: float, up: bool = True, uv_s: float = 48.0, ao: float = 0.96) -> None:
            want_flip = (side == "pest") if up else (side != "pest")
            if not want_flip:
                pts = [qpt(ya, d0, zv), qpt(ya, d1, zv), qpt(yb, d1, zv), qpt(yb, d0, zv)]
            else:
                pts = [qpt(ya, d0, zv), qpt(yb, d0, zv), qpt(yb, d1, zv), qpt(ya, d1, zv)]
            b.add_poly(mat, pts, uv_scale=uv_s, ao=ao, haze=hz)

        for kb in range(n_bays):
            ya, yb = float(ys[kb]), float(ys[kb + 1])
            bay_len = yb - ya
            hw_p = 0.5 * pier_frac * bay_len
            y_v0, y_v1 = ya + hw_p, yb - hw_p
            ym = 0.5 * (y_v0 + y_v1)
            r_v = 0.5 * (y_v1 - y_v0)
            r_h = min(11.8, r_v * 0.42)

            # Pier front faces
            face_quad(MAT_PYLON, ya, y_v0, d_face, z_bot, z_top_sp, uv_s=64.0, ao_lo=0.66, ao_hi=0.94)
            face_quad(MAT_PYLON, y_v1, yb, d_face, z_bot, z_top_sp, uv_s=64.0, ao_lo=0.66, ao_hi=0.94)
            # Recessed dark stone vault back wall
            face_quad(MAT_GOTHIC, y_v0, y_v1, d_back, z_bot, z_spr + r_h, uv_s=64.0, ao_lo=0.48, ao_hi=0.62)

            # Vault side jamb reveals
            if side == "pest":
                b.add_poly(MAT_ASHLAR, [qpt(y_v0, d_back, z_bot), qpt(y_v0, d_face, z_bot), qpt(y_v0, d_face, z_spr), qpt(y_v0, d_back, z_spr)], uv_scale=48.0, ao=0.68, haze=hz)
                b.add_poly(MAT_ASHLAR, [qpt(y_v1, d_face, z_bot), qpt(y_v1, d_back, z_bot), qpt(y_v1, d_back, z_spr), qpt(y_v1, d_face, z_spr)], uv_scale=48.0, ao=0.68, haze=hz)
            else:
                b.add_poly(MAT_ASHLAR, [qpt(y_v0, d_face, z_bot), qpt(y_v0, d_back, z_bot), qpt(y_v0, d_back, z_spr), qpt(y_v0, d_face, z_spr)], uv_scale=48.0, ao=0.68, haze=hz)
                b.add_poly(MAT_ASHLAR, [qpt(y_v1, d_back, z_bot), qpt(y_v1, d_face, z_bot), qpt(y_v1, d_face, z_spr), qpt(y_v1, d_back, z_spr)], uv_scale=48.0, ao=0.68, haze=hz)

            # 6-Segment Elliptical Vault Barrel Intrados, Spandrel & Proud Limestone Archivolt
            for ka in range(n_arc):
                th0, th1 = math.pi * ka / n_arc, math.pi * (ka + 1) / n_arc
                yv0, zv0 = ym - r_v * math.cos(th0), z_spr + r_h * math.sin(th0)
                yv1, zv1 = ym - r_v * math.cos(th1), z_spr + r_h * math.sin(th1)

                if side == "pest":
                    b.add_poly(MAT_ASHLAR, [qpt(yv0, d_back, zv0), qpt(yv0, d_face, zv0), qpt(yv1, d_face, zv1), qpt(yv1, d_back, zv1)], uv_scale=48.0, ao=0.60, haze=hz)
                    b.add_poly(MAT_PYLON,  [qpt(yv1, d_face, zv1), qpt(yv0, d_face, zv0), qpt(yv0, d_face, z_top_sp), qpt(yv1, d_face, z_top_sp)], uv_scale=64.0, ao=0.92, haze=hz)
                else:
                    b.add_poly(MAT_ASHLAR, [qpt(yv1, d_back, zv1), qpt(yv1, d_face, zv1), qpt(yv0, d_face, zv0), qpt(yv0, d_back, zv0)], uv_scale=48.0, ao=0.60, haze=hz)
                    b.add_poly(MAT_PYLON,  [qpt(yv0, d_face, zv0), qpt(yv1, d_face, zv1), qpt(yv1, d_face, z_top_sp), qpt(yv0, d_face, z_top_sp)], uv_scale=64.0, ao=0.92, haze=hz)

                zo0, zo1 = min(z_top_sp, zv0 + 2.2), min(z_top_sp, zv1 + 2.2)
                if side == "pest":
                    b.add_poly(MAT_TRIM, [qpt(yv1, d_arch, zv1), qpt(yv0, d_arch, zv0), qpt(yv0, d_arch, zo0), qpt(yv1, d_arch, zo1)], uv_scale=32.0, ao=0.98, haze=hz)
                else:
                    b.add_poly(MAT_TRIM, [qpt(yv0, d_arch, zv0), qpt(yv1, d_arch, zv1), qpt(yv1, d_arch, zo1), qpt(yv0, d_arch, zo0)], uv_scale=32.0, ao=0.98, haze=hz)

            # Continuous Overhanging Limestone Quay Cornice Ledge
            face_quad(MAT_TRIM, ya, yb, d_corn, z_top_sp, z_corn_top, uv_s=48.0, ao_lo=0.88, ao_hi=1.0)
            cap_quad(MAT_TRIM, ya, yb, 2.0, d_corn, z_corn_top, up=True, uv_s=48.0, ao=1.0)
            cap_quad(MAT_TRIM, ya, yb, d_face, d_corn, z_top_sp, up=False, uv_s=48.0, ao=0.72)

            # Cast-Iron Mooring Bollard (`kikötőbak`) on every Nth pier cap
            if kb % bollard_every == 0:
                pw_b, on_b, _ = _bank_frame(ya, side)
                b_xy = pw_b + (d_face - 1.2) * on_b
                bx_i, by_i = float(b_xy[0]), float(b_xy[1])
                b.add_vertical_prism(MAT_TRIM, _regular_ngon(bx_i, by_i, 3.6, 3.6, 4, 45.0), z_corn_top, z_corn_top + 1.4, uv_scale=24.0, cap_top=True, haze=hz)
                b.add_vertical_prism(MAT_IRON, _regular_ngon(bx_i, by_i, 2.2, 2.2, 6), z_corn_top + 1.4, z_corn_top + 6.8,
                                     _regular_ngon(bx_i, by_i, 1.8, 1.8, 6), uv_scale=16.0, cap_top=False, ao_bot=0.78, ao_top=0.94, haze=hz)
                b.add_vertical_prism(MAT_IRON, _regular_ngon(bx_i, by_i, 1.8, 1.8, 6), z_corn_top + 6.8, z_corn_top + 8.6,
                                     _regular_ngon(bx_i, by_i, 2.8, 2.8, 6), uv_scale=16.0, cap_top=True, ao_bot=0.88, ao_top=1.0, haze=hz)

        # End return caps sealing both ends cleanly
        for y_end_c, is_lo in ((y_start, True), (y_end, False)):
            if (side == "pest" and is_lo) or (side == "buda" and not is_lo):
                b.add_poly(MAT_PYLON, [qpt(y_end_c, d_face, z_bot), qpt(y_end_c, d_back, z_bot), qpt(y_end_c, d_back, z_corn_top), qpt(y_end_c, d_face, z_corn_top)], uv_scale=64.0, ao=0.80, haze=hz)
            else:
                b.add_poly(MAT_PYLON, [qpt(y_end_c, d_back, z_bot), qpt(y_end_c, d_face, z_bot), qpt(y_end_c, d_face, z_corn_top), qpt(y_end_c, d_back, z_corn_top)], uv_scale=64.0, ao=0.80, haze=hz)

    # --- PEST WATERFRONT QUAY VAULTS (beneath Parliament, Chain Bridge -> Margaret Bridge & Dunakorzó) ---
    _add_vault_run("pest", -1150.0,  -350.0, n_bays=10, bollard_every=2)  # Dunakorzó / Vigadó waterfront
    _add_vault_run("pest",   -80.0,   480.0, n_bays=7,  bollard_every=2)  # MTA / Széchenyi rakpart
    _add_vault_run("pest",   520.0,  1640.0, n_bays=14, bollard_every=2)  # Directly beneath Hungarian Parliament!
    _add_vault_run("pest",  1680.0,  2160.0, n_bays=6,  bollard_every=2)  # Jászai Mari tér -> Margaret Bridge

    # --- BUDA WATERFRONT QUAY VAULTS (below Halászbástya / Batthyány tér & Várkert Bazár) ---
    _add_vault_run("buda", -1150.0,  -390.0, n_bays=9,  bollard_every=3)  # Várkert Bazár riverfront
    _add_vault_run("buda",    90.0,  1530.0, n_bays=16, bollard_every=2)  # Bem rakpart opposite Parliament!


# =============================================================================
# MASTER ENTRY POINT
# =============================================================================

def build_danube_funicular_and_ships_v19(m: CoD2MapBuilder) -> dict[str, int]:
    """
    Appends the v19 Budavári Sikló (Castle Hill Funicular), 3 detailed 1943 Danube
    river vessels with V-shaped pale foam wakes, and Pest/Buda stone embankment
    quay vaults into Sector 0 as 100% non-colliding SmoothMeshes (0 BSP brushes).
    """
    prev_sector = m.current_sector
    m.set_sector(0)

    b = DioramaMeshBatcher(default_haze=0.05)

    # 1. Budavári Sikló (Arched Masonry Viaduct, Twin Tracks, Upper/Lower Stations, *Margit* & *Gellért*)
    _build_budavari_siklo(b)

    # 2. Three Detailed 1943 Danube River Vessels + V-Shaped White Foam Wakes
    _build_ddsg_paddle_steamer(b)
    _build_tugboat_and_cargo_barge(b)
    _build_commuter_waterbus_ferry(b)

    # 3. Pest & Buda Stone Embankment Quay Vaults (`rakparti boltívek`) & Mooring Bollards
    _build_embankment_quay_vaults(b)

    stats = b.flush(m)
    m.set_sector(prev_sector)
    return stats


# =============================================================================
# BUILT-IN SELF-TEST & STRICT QA VERIFICATION
# =============================================================================

def _run_self_test() -> None:
    m = CoD2MapBuilder("mp_budavar_v19_test")
    stats = build_danube_funicular_and_ships_v19(m)

    assert len(m.world_brushes) == 0, f"Expected 0 BSP brushes, got {len(m.world_brushes)}"
    assert len(m.faces) == 0, f"Expected 0 legacy faces, got {len(m.faces)}"

    mat_dir = "/home/antigravity/cod2_budavar/iwd_staging/materials"
    verified_mats = set(os.listdir(mat_dir)) if os.path.isdir(mat_dir) else set()

    total_verts = 0
    total_tris = 0
    max_r = 0.0
    min_x = 1e9
    sliver_cnt = 0
    fold_cnt = 0
    bad_norm_cnt = 0
    bad_lmuv_cnt = 0
    used_mats = set()

    for idx, sm in enumerate(m.smooth_meshes):
        pos = np.asarray(sm.positions, dtype=np.float64)
        nrm = np.asarray(sm.normals, dtype=np.float64)
        tris = np.asarray(sm.tris, dtype=np.int64)
        luv = np.asarray(sm.lm_uvs_norm, dtype=np.float64)

        assert np.all(np.isfinite(pos)), f"Mesh #{idx} has non-finite positions!"
        assert np.all(np.isfinite(nrm)), f"Mesh #{idx} has non-finite normals!"
        assert pos.shape[0] <= 10000, f"Mesh #{idx} exceeds CoD2 soup vertex cap: {pos.shape[0]}"
        assert tris.shape[0] * 3 <= 28000, f"Mesh #{idx} exceeds CoD2 signed-16 index cap: {tris.shape[0] * 3}"

        used_mats.add(sm.material)
        if verified_mats:
            assert sm.material in verified_mats, f"Unverified material '{sm.material}'!"

        total_verts += int(pos.shape[0])
        total_tris += int(tris.shape[0])
        if pos.shape[0] > 0:
            max_r = max(max_r, float(np.max(np.hypot(pos[:, 0], pos[:, 1]))))
            min_x = min(min_x, float(np.min(pos[:, 0])))

        nlen = np.linalg.norm(nrm, axis=1)
        bad_norm_cnt += int(np.sum(np.abs(nlen - 1.0) > 1e-3))
        bad_lmuv_cnt += int(np.sum((luv < 0.0) | (luv > 1.0)))

        cr = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
        cr2 = np.sum(cr * cr, axis=1)
        sliver_cnt += int(np.sum(cr2 < 4e-3))

        for k in range(3):
            dots = np.sum(cr * nrm[tris[:, k]], axis=1)
            fold_cnt += int(np.sum(dots <= 0.0))

    # Verify wake clearance strictly above local Danube swell & vessel non-overlap vs existing boats/bridges
    min_wake_dz = 999.0
    for sm in m.smooth_meshes:
        if sm.unlit and sm.material == MAT_CREAM:
            for p in sm.positions:
                if float(p[2]) < -420.0:
                    min_wake_dz = min(min_wake_dz, float(p[2]) - _danube_water_z(float(p[0]), float(p[1])))
    assert min_wake_dz >= 0.65, f"Foam wake too close to water swell: {min_wake_dz:.3f}u"

    existing_obstacles = (
        ("Existing Steamer", 1930.0, 2022.0,   300.0,   656.0),
        ("Existing Barge 1", 2060.0, 2110.0, -1115.0,  -805.0),
        ("Existing Barge 2", 2460.0, 2510.0,  2765.0,  3075.0),
        ("Chain Bridge",     1410.0, 2570.0,  -330.0,  -110.0),
        ("Margaret Bridge",  1450.0, 2650.0,  2225.0,  2490.0),
        ("Elizabeth Bridge", 1450.0, 2650.0, -1840.0, -1680.0),
    )

    # Per-component bounds & clearance verification
    comp_report = []
    for cname, cfn, is_vessel in (
        ("Budavári Sikló", _build_budavari_siklo, False),
        ("DDSG Paddle Steamer", _build_ddsg_paddle_steamer, True),
        ("Tugboat + Cargo Barge", _build_tugboat_and_cargo_barge, True),
        ("Commuter Water-Bus Ferry", _build_commuter_waterbus_ferry, True),
        ("Pest/Buda Quay Vaults", _build_embankment_quay_vaults, False),
    ):
        mc = CoD2MapBuilder("c")
        bc = DioramaMeshBatcher()
        cfn(bc)
        sc = bc.flush(mc)
        if is_vessel:
            pts = np.concatenate([sm.positions for sm in mc.smooth_meshes], axis=0)
            vx0, vx1 = float(pts[:, 0].min()), float(pts[:, 0].max())
            vy0, vy1 = float(pts[:, 1].min()), float(pts[:, 1].max())
            for oname, ox0, ox1, oy0, oy1 in existing_obstacles:
                assert not (min(vx1, ox1) > max(vx0, ox0) and min(vy1, oy1) > max(vy0, oy0)), (
                    f"OVERLAP detected: {cname} vs {oname}!"
                )
        comp_report.append((cname, sc["verts"], sc["tris"], sc["meshes"]))

    print("=" * 74)
    print("danube_funicular_ships_v19.py SELF-TEST REPORT")
    print("=" * 74)
    for cname, cv, ct, cm in comp_report:
        print(f"  [{cname:24s}] verts={cv:6,d} | tris={ct:5,d} | meshes={cm:3d}")
    print("-" * 74)
    print(f"  TOTAL SmoothMeshes : {len(m.smooth_meshes)}")
    print(f"  TOTAL vertices     : {total_verts:,}  (budget <= 18,000)")
    print(f"  TOTAL triangles    : {total_tris:,}")
    print(f"  BSP brushes / faces: {len(m.world_brushes)} / {len(m.faces)}  (must be 0 / 0)")
    print(f"  Min X (outside S4) : {min_x:.2f}u  (must be > 965.0u)")
    print(f"  Max radius R       : {max_r:.2f}u  (limit <= 4350.0u)")
    print(f"  Wake min dZ water  : +{min_wake_dz:.3f}u  (must be >= +0.65u)")
    print(f"  Slivers (<4e-3)    : {sliver_cnt}  (must be 0)")
    print(f"  Normal folds       : {fold_cnt}  (must be 0)")
    print(f"  Bad unit normals   : {bad_norm_cnt}  (must be 0)")
    print(f"  Out-of-range LMUV  : {bad_lmuv_cnt}  (must be 0)")
    print(f"  Verified mats ({len(used_mats):2d}) : {', '.join(sorted(used_mats))}")
    print("=" * 74)

    assert total_verts <= 18000, f"VERTEX BUDGET EXCEEDED: {total_verts} > 18000!"
    assert min_x > 965.0, f"PLAYABLE/SECTOR-4 INTRUSION: min_x={min_x:.2f} <= 965.0!"
    assert max_r <= 4350.0, f"MAX RADIUS EXCEEDED: {max_r:.2f} > 4350.0!"
    assert sliver_cnt == 0, f"SLIVERS FOUND: {sliver_cnt}!"
    assert fold_cnt == 0, f"NORMAL FOLDS FOUND: {fold_cnt}!"
    assert bad_norm_cnt == 0, f"BAD NORMALS FOUND: {bad_norm_cnt}!"
    assert bad_lmuv_cnt == 0, f"OUT-OF-RANGE LM UVS FOUND: {bad_lmuv_cnt}!"
    print("ALL SELF-TEST GATES PASSED 100%!")


if __name__ == "__main__":
    _run_self_test()
