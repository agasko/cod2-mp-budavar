#!/usr/bin/env python3
"""
Showpiece 3D Neo-Gothic Hungarian Parliament (Országház, Steindl Imre, 1902)
===========================================================================
Builds a richly articulated, architecturally faithful ~16,000-triangle 3D
Neo-Gothic Hungarian Parliament on the Pest bank of the Danube for Call of Duty 2
(Patch 1.3) `mp_budavar` (`build_detailed_parliament(m: CoD2MapBuilder) -> None`).

Placement & Envelope:
  - Center: pcx = 2760.0, pcy = 1080.0 (facing -X across the Danube toward Buda Castle)
  - Ground / Quay level: Z = -412.0; Dome finial apex: Z = +178.0
  - Strict XY footprint: X in [2542.0 .. 2968.0], Y in [555.0 .. 1605.0], hypot(x, y) <= 3400.0
  - 100% clean SmoothMesh geometry (0 m.faces / 0 world_brushes -> ZERO Z-fighting),
    100% outward CCW normals (flipped to CW in BSP by d3dbsp_compiler),
    0 degenerate triangles (|cross|^2 >= 2e-3), lm_uvs_norm in [0.04, 0.96]^2,
    aerial perspective haze_mix = 0.07 toward HAZE_RGB = (196, 216, 238).
"""

from __future__ import annotations

import math
from typing import Iterable, Optional, Sequence

import numpy as np

from d3dbsp_compiler import CoD2MapBuilder, SmoothMesh, resolve_material

# =============================================================================
# MATERIALS & CONSTANTS (100% verified self-contained budavar_* custom assets)
# =============================================================================

MAT_PARL_GOTHIC = "budavar_parl_gothic"
MAT_PARL_DOME   = "budavar_parl_dome"
MAT_STONE       = "budavar_soskut_stone"
MAT_ASHLAR      = "budavar_gothic_ashlar"
MAT_TRIM        = "budavar_trim_limestone"
MAT_COPPER      = "budavar_copper_slate"
MAT_ROOF        = "budavar_terracotta_roof"
MAT_FLAG        = "budavar_paving_flagstone"
MAT_DARK        = "budavar_window_dark"
MAT_BRONZE      = "budavar_bronze_patina"

HAZE_RGB: tuple[int, int, int] = (196, 216, 238)
HAZE_MIX: float = 0.07

PCX: float = 2760.0
PCY: float = 1080.0
Z_GROUND: float = -412.0
Z_PODIUM: float = -376.0


# =============================================================================
# PROCEDURAL SMOOTHMESH ACCUMULATOR WITH DIRECTIONAL+AO LIGHTMAP SUB-ATLAS
# =============================================================================

class _ParliamentMeshAccumulator:
    """
    Collects crisp architectural polygons & smooth curved surfaces per material,
    enforces outward CCW winding and non-degeneracy (|cross|^2 >= 2e-3), packs
    lightmap UVs into a 16-cell (4x4) directional + AO sub-atlas strictly inside
    [0.04, 0.96]^2 (preventing light/shadow bleed between opposing facades), welds
    identical vertices within each chunk, and auto-chunks into SmoothMeshes with
    V <= 8800 (< 9500) and T <= 7800 (< 8500).
    """

    MAX_CHUNK_VERTS = 8800
    MAX_CHUNK_TRIS  = 7800
    MIN_CROSS_SQ    = 2.0e-3

    def __init__(self, sector_id: int = 0):
        self.sector_id = sector_id
        self._batches: dict[str, list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]]] = {}

    @staticmethod
    def _select_cell_16(fn: np.ndarray, ao_mean: float) -> tuple[int, int]:
        """
        16-cell partition of 4x4 lightmap grid:
          - Rows 0..1 (8 cells): vertical/steep walls in 8 compass octants
          - Row 2 (4 cells): pitched roofs, weatherings & dome slopes (nz > 0.46) in 4 quadrants
          - Row 3, cols 0..1: deep recessed AO cavities (arcades, lancets, vaults)
          - Row 3, col 2: downward overhangs & arch soffits (nz < -0.48)
          - Row 3, col 3: flat upward terraces & copings (nz > 0.88)
        """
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
        """Returns (u0, u1, v0, v1) strictly within [0.062, 0.938]^2 with 0.044 gutter between cells."""
        step = 0.23  # 4 * 0.23 = 0.92 -> [0.04 .. 0.96]
        pad = 0.022
        u0 = 0.04 + ci * step + pad
        u1 = 0.04 + (ci + 1) * step - pad
        v0 = 0.04 + cj * step + pad
        v1 = 0.04 + (cj + 1) * step - pad
        return u0, u1, v0, v1

    @staticmethod
    def _world_uv_basis(fn: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Horizontal-eave-aligned tangent basis (t_vec horizontal, b_vec up slope/wall)."""
        if abs(float(fn[2])) < 0.98:
            up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
            t = np.cross(up, fn)
            tl = float(np.linalg.norm(t))
            t = t / max(tl, 1e-9)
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
        uv_scale: float = 112.0,
        ao: float | Sequence[float] = 1.0,
        outward_hint: Optional[tuple[float, float, float] | np.ndarray] = None,
    ) -> None:
        """
        Adds a convex planar polygon (3 or 4+ vertices in CCW order viewed from outside).
        Automatically orients to outward_hint if given, validates non-degeneracy of every
        emitted triangle, and computes eave-aligned texture UVs + sub-atlas lightmap UVs.
        """
        n_v = len(pts)
        if n_v < 3:
            return
        arr = np.asarray(pts, dtype=np.float64)
        if isinstance(ao, (int, float)):
            ao_arr = np.full(n_v, float(ao), dtype=np.float32)
        else:
            ao_arr = np.asarray(ao, dtype=np.float32)

        fn = np.zeros(3, dtype=np.float64)
        for i in range(n_v):
            p_cur = arr[i]
            p_nxt = arr[(i + 1) % n_v]
            fn[0] += (p_cur[1] - p_nxt[1]) * (p_cur[2] + p_nxt[2])
            fn[1] += (p_cur[2] - p_nxt[2]) * (p_cur[0] + p_nxt[0])
            fn[2] += (p_cur[0] - p_nxt[0]) * (p_cur[1] + p_nxt[1])
        fn_len = float(np.linalg.norm(fn))
        if fn_len * fn_len < self.MIN_CROSS_SQ:
            return
        fn /= fn_len

        if outward_hint is not None:
            oh = np.asarray(outward_hint, dtype=np.float64)
            if float(np.dot(fn, oh)) < 0.0:
                arr = arr[::-1].copy()
                ao_arr = ao_arr[::-1].copy()
                fn = -fn

        if n_v == 4:
            d02 = float(np.sum((arr[0] - arr[2]) ** 2))
            d13 = float(np.sum((arr[1] - arr[3]) ** 2))
            cand_tris = [(0, 1, 2), (0, 2, 3)] if d02 <= d13 else [(0, 1, 3), (1, 2, 3)]
        else:
            cand_tris = [(0, i, i + 1) for i in range(1, n_v - 1)]

        valid_tris = []
        for i0, i1, i2 in cand_tris:
            cr = np.cross(arr[i1] - arr[i0], arr[i2] - arr[i0])
            csq = float(np.dot(cr, cr))
            if csq >= self.MIN_CROSS_SQ and float(np.dot(cr, fn)) > 1e-4:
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
        tris_np = np.asarray(valid_tris, dtype=np.int32)
        self._batches.setdefault(material, []).append(
            (arr.astype(np.float32), nrms, uvs, lmuvs, ao_arr, tris_np)
        )

    def add_raw_smooth_patch(
        self,
        material: str,
        positions: np.ndarray,
        normals: np.ndarray,
        uvs: np.ndarray,
        ao: np.ndarray,
        tris: np.ndarray,
    ) -> None:
        """
        Adds a smooth-shaded curved surface patch (parabolic dome shell) partitioned
        into the 16 directional lightmap sub-cells.
        """
        if tris.shape[0] == 0:
            return
        pos64 = positions.astype(np.float64)
        nrm64 = normals.astype(np.float64)
        nlen = np.linalg.norm(nrm64, axis=1, keepdims=True)
        nrm64 = nrm64 / np.maximum(nlen, 1e-9)

        p0 = pos64[tris[:, 0]]
        p1 = pos64[tris[:, 1]]
        p2 = pos64[tris[:, 2]]
        cr = np.cross(p1 - p0, p2 - p0)
        navg = nrm64[tris[:, 0]] + nrm64[tris[:, 1]] + nrm64[tris[:, 2]]
        flip = np.sum(cr * navg, axis=1) < 0.0
        tris_fixed = tris.copy()
        if np.any(flip):
            tris_fixed[flip, 1], tris_fixed[flip, 2] = tris_fixed[flip, 2].copy(), tris_fixed[flip, 1].copy()
            cr[flip] = -cr[flip]
        csq = np.sum(cr * cr, axis=1)
        ok = csq >= self.MIN_CROSS_SQ
        for k in range(3):
            ok &= np.sum(cr * nrm64[tris_fixed[:, k]], axis=1) > 1e-5
        tris_fixed = tris_fixed[ok]
        if tris_fixed.shape[0] == 0:
            return

        cell_buckets: dict[tuple[int, int], list[int]] = {}
        for ti in range(tris_fixed.shape[0]):
            t_idx = tris_fixed[ti]
            fn_m = nrm64[t_idx].mean(axis=0)
            fn_m /= max(float(np.linalg.norm(fn_m)), 1e-9)
            ao_m = float(ao[t_idx].mean())
            cell_buckets.setdefault(self._select_cell_16(fn_m, ao_m), []).append(ti)

        for (ci, cj), t_list in cell_buckets.items():
            sub_t = tris_fixed[np.asarray(t_list, dtype=np.int32)]
            used, inv = np.unique(sub_t.ravel(), return_inverse=True)
            sub_tl = inv.reshape(-1, 3).astype(np.int32)
            sub_p = pos64[used]
            sub_n = nrm64[used].astype(np.float32)
            sub_uv = uvs[used].astype(np.float32)
            sub_ao = ao[used].astype(np.float32)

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
            sub_lmuv = np.stack([lu, lv], axis=1).astype(np.float32)

            self._batches.setdefault(material, []).append(
                (sub_p.astype(np.float32), sub_n, sub_uv, sub_lmuv, sub_ao, sub_tl)
            )

    def emit_to(self, m: CoD2MapBuilder) -> None:
        """Welds identical vertices and flushes material batches into auto-chunked SmoothMesh objects."""
        for mat_name, records in self._batches.items():
            mat_r = resolve_material(mat_name)
            cur_p: list[np.ndarray] = []
            cur_n: list[np.ndarray] = []
            cur_uv: list[np.ndarray] = []
            cur_lm: list[np.ndarray] = []
            cur_ao: list[np.ndarray] = []
            cur_t: list[np.ndarray] = []
            v_off = 0
            t_cnt = 0

            def flush_chunk():
                nonlocal cur_p, cur_n, cur_uv, cur_lm, cur_ao, cur_t, v_off, t_cnt
                if not cur_t:
                    return
                pos_all = np.concatenate(cur_p, axis=0).astype(np.float32)
                nrm_all = np.concatenate(cur_n, axis=0).astype(np.float32)
                uv_all  = np.concatenate(cur_uv, axis=0).astype(np.float32)
                lm_all  = np.clip(np.concatenate(cur_lm, axis=0), 0.045, 0.955).astype(np.float32)
                ao_all  = np.clip(np.concatenate(cur_ao, axis=0), 0.35, 1.0).astype(np.float32)
                tri_all = np.concatenate(cur_t, axis=0).astype(np.int32)

                # Exact attribute-preserving vertex weld (merges shared edges on identical planes/facets)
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

                # Post-weld degeneracy & outward normal guard
                p0 = pos_w[tri_w[:, 0]].astype(np.float64)
                p1 = pos_w[tri_w[:, 1]].astype(np.float64)
                p2 = pos_w[tri_w[:, 2]].astype(np.float64)
                cr = np.cross(p1 - p0, p2 - p0)
                ok = np.sum(cr * cr, axis=1) >= self.MIN_CROSS_SQ
                for k in range(3):
                    ok &= np.sum(cr * nrm_w[tri_w[:, k]].astype(np.float64), axis=1) > 1e-5
                tri_w = tri_w[ok]
                if tri_w.shape[0] > 0:
                    vc = pos_w.shape[0]
                    patch_k = 10 if tri_w.shape[0] >= 1200 else (8 if tri_w.shape[0] >= 300 else 6)
                    m.smooth_meshes.append(SmoothMesh(
                        positions=pos_w.astype(np.float32),
                        normals=nrm_w.astype(np.float32),
                        uvs=uv_w.astype(np.float32),
                        lm_uvs_norm=lm_w.astype(np.float32),
                        colors=np.full((vc, 4), 255, dtype=np.uint8),
                        tris=tri_w.astype(np.int32),
                        material=mat_r,
                        lm_patch_tiles=patch_k,
                        unlit=False,
                        alpha_blend=False,
                        haze_rgb=HAZE_RGB,
                        vertex_ao=ao_w.astype(np.float32),
                        vertex_haze=np.full(vc, HAZE_MIX, dtype=np.float32),
                        sector_id=self.sector_id,
                    ))

                cur_p, cur_n, cur_uv, cur_lm, cur_ao, cur_t = [], [], [], [], [], []
                v_off = 0
                t_cnt = 0

            for p_a, n_a, uv_a, lm_a, ao_a, tr_a in records:
                nv = p_a.shape[0]
                nt = tr_a.shape[0]
                if v_off > 0 and (v_off + nv > self.MAX_CHUNK_VERTS or t_cnt + nt > self.MAX_CHUNK_TRIS):
                    flush_chunk()
                cur_p.append(p_a)
                cur_n.append(n_a)
                cur_uv.append(uv_a)
                cur_lm.append(lm_a)
                cur_ao.append(ao_a)
                cur_t.append(tr_a + v_off)
                v_off += nv
                t_cnt += nt

            flush_chunk()


# =============================================================================
# REUSABLE NEO-GOTHIC ARCHITECTURAL PRIMITIVES
# =============================================================================

def _add_box(
    acc: _ParliamentMeshAccumulator,
    x0: float, y0: float, z0: float,
    x1: float, y1: float, z1: float,
    mat: str,
    faces: Iterable[str] = ("nx", "px", "ny", "py", "pz"),
    mats: Optional[dict[str, str]] = None,
    uv_scale: float = 112.0,
    ao_top: float = 1.0,
    ao_bot: Optional[float] = None,
) -> None:
    """Emits selected faces of an axis-aligned box with zero unseen/coplanar caps."""
    if x1 - x0 < 0.1 or y1 - y0 < 0.1 or z1 - z0 < 0.1:
        return
    ab = ao_top if ao_bot is None else ao_bot
    fset = set(faces)
    if "nx" in fset:
        acc.add_poly(
            mats.get("nx", mat) if mats else mat,
            [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],
            uv_scale=uv_scale, ao=(ab, ab, ao_top, ao_top), outward_hint=(-1.0, 0.0, 0.0),
        )
    if "px" in fset:
        acc.add_poly(
            mats.get("px", mat) if mats else mat,
            [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
            uv_scale=uv_scale, ao=(ab, ab, ao_top, ao_top), outward_hint=(1.0, 0.0, 0.0),
        )
    if "ny" in fset:
        acc.add_poly(
            mats.get("ny", mat) if mats else mat,
            [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
            uv_scale=uv_scale, ao=(ab, ab, ao_top, ao_top), outward_hint=(0.0, -1.0, 0.0),
        )
    if "py" in fset:
        acc.add_poly(
            mats.get("py", mat) if mats else mat,
            [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],
            uv_scale=uv_scale, ao=(ab, ab, ao_top, ao_top), outward_hint=(0.0, 1.0, 0.0),
        )
    if "pz" in fset:
        acc.add_poly(
            mats.get("pz", mat) if mats else mat,
            [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            uv_scale=uv_scale, ao=ao_top, outward_hint=(0.0, 0.0, 1.0),
        )
    if "nz" in fset:
        acc.add_poly(
            mats.get("nz", mat) if mats else mat,
            [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)],
            uv_scale=uv_scale, ao=ab, outward_hint=(0.0, 0.0, -1.0),
        )


def _add_polygonal_profile(
    acc: _ParliamentMeshAccumulator,
    cx: float, cy: float,
    profile_rz: Sequence[tuple[float, float, str]],
    n_sides: int = 8,
    rot_deg: float = 0.0,
    uv_scale: float = 64.0,
    ao: float = 0.98,
    cap_top: bool = False,
) -> None:
    """
    Extrudes a multi-tier crisp flat-faceted polygonal Gothic shaft/pinnacle/turret/spire.
    profile_rz entries are (radius, z, material_for_segment_starting_here).
    """
    if len(profile_rz) < 2 or n_sides < 3:
        return
    rot = math.radians(rot_deg)
    angs = [rot + 2.0 * math.pi * k / n_sides for k in range(n_sides)]
    cs = [math.cos(a) for a in angs]
    sn = [math.sin(a) for a in angs]

    for j in range(len(profile_rz) - 1):
        r0, z0, mat_seg = profile_rz[j]
        r1, z1, _ = profile_rz[j + 1]
        if math.hypot(r1 - r0, z1 - z0) < 0.15:
            continue
        for k in range(n_sides):
            kn = (k + 1) % n_sides
            am = rot + 2.0 * math.pi * (k + 0.5) / n_sides
            dz = z1 - z0
            dr = r1 - r0
            hint = (math.cos(am) * (abs(dz) + 0.25), math.sin(am) * (abs(dz) + 0.25), -dr)
            if abs(dz) < 0.05:
                hint = (0.0, 0.0, 1.0 if dr < 0 else -1.0)
            if r1 <= 0.05 and r0 > 0.2:
                p0 = (cx + r0 * cs[k],  cy + r0 * sn[k],  z0)
                p1 = (cx + r0 * cs[kn], cy + r0 * sn[kn], z0)
                p2 = (cx, cy, z1)
                acc.add_poly(mat_seg, [p0, p1, p2], uv_scale=uv_scale, ao=ao, outward_hint=(math.cos(am), math.sin(am), 0.25))
            elif r0 <= 0.05 and r1 > 0.2:
                p0 = (cx, cy, z0)
                p1 = (cx + r1 * cs[kn], cy + r1 * sn[kn], z1)
                p2 = (cx + r1 * cs[k],  cy + r1 * sn[k],  z1)
                acc.add_poly(mat_seg, [p0, p1, p2], uv_scale=uv_scale, ao=ao, outward_hint=(math.cos(am), math.sin(am), -0.25))
            elif r0 > 0.05 and r1 > 0.05:
                p0 = (cx + r0 * cs[k],  cy + r0 * sn[k],  z0)
                p1 = (cx + r0 * cs[kn], cy + r0 * sn[kn], z0)
                p2 = (cx + r1 * cs[kn], cy + r1 * sn[kn], z1)
                p3 = (cx + r1 * cs[k],  cy + r1 * sn[k],  z1)
                acc.add_poly(mat_seg, [p0, p1, p2, p3], uv_scale=uv_scale, ao=ao, outward_hint=hint)

    if cap_top and profile_rz[-1][0] > 0.45:
        rt, zt, mt = profile_rz[-1]
        for k in range(n_sides):
            kn = (k + 1) % n_sides
            acc.add_poly(
                mt,
                [(cx, cy, zt), (cx + rt * cs[k], cy + rt * sn[k], zt), (cx + rt * cs[kn], cy + rt * sn[kn], zt)],
                uv_scale=uv_scale, ao=1.0, outward_hint=(0.0, 0.0, 1.0),
            )


def _add_crocketed_pinnacle(
    acc: _ParliamentMeshAccumulator,
    cx: float, cy: float,
    z_base: float, z_tip: float,
    r_base: float,
    mat_shaft: str = MAT_TRIM,
    mat_spire: str = MAT_TRIM,
    n_sides: int = 8,
    extra_crocket: bool = False,
) -> None:
    """
    Sculpts a crisp polygonal Neo-Gothic stone pinnacle: pedestal shaft,
    flared crocket water-table collar, optional mid-spire crocket band, and sharp spire tip.
    """
    h = z_tip - z_base
    if h < 8.0 or r_base < 1.1:
        return
    z_sh = z_base + 0.36 * h
    z_c1 = z_base + 0.43 * h
    prof: list[tuple[float, float, str]] = [
        (r_base,        z_base, mat_shaft),
        (r_base * 1.16, z_sh,   MAT_TRIM),
        (r_base * 0.80, z_c1,   mat_spire),
    ]
    if extra_crocket and h >= 36.0:
        zm = z_c1 + 0.45 * (z_tip - z_c1)
        rm = r_base * 0.48
        prof.extend([
            (rm * 1.24, zm,       MAT_TRIM),
            (rm * 0.84, zm + 2.2, mat_spire),
        ])
    prof.append((0.0, z_tip, mat_spire))
    _add_polygonal_profile(acc, cx, cy, prof, n_sides=n_sides, rot_deg=(180.0 / n_sides), uv_scale=48.0, ao=0.98)


def _pointed_arch_curve_yz(yc: float, z_spring: float, half_span: float, rise: float, n_half: int) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Exact two-centered medieval Gothic compass-arch curve in (Y, Z)."""
    w = float(half_span)
    h = max(w * 1.02, float(rise))
    e = (h * h - w * w) / (2.0 * w)
    ra = w + e
    th_max = math.asin(min(0.9999, h / ra))
    left_pts = []
    right_pts = []
    for i in range(n_half + 1):
        th = th_max * (i / n_half)
        dy = (w + e) * math.cos(th) - e
        dz = ra * math.sin(th)
        left_pts.append((yc - dy, z_spring + dz))
        right_pts.append((yc + dy, z_spring + dz))
    left_pts[-1] = (yc, z_spring + h)
    right_pts[-1] = (yc, z_spring + h)
    return left_pts, right_pts


def _add_pointed_arch_bay_x(
    acc: _ParliamentMeshAccumulator,
    x_wall: float,
    facing_sign: float,          # -1.0 West (-X), +1.0 East (+X)
    yc: float,
    bay_half_w: float,
    z_floor: float,
    z_spring: float,
    arch_half_span: float,
    arch_rise: float,
    z_bay_top: float,
    arch_ring_thick: float,
    arch_protrude: float,
    recess_depth: float,         # > 0 closed recessed dark lancet/vault; <= 0 free-standing open through-arcade!
    mat_spandrel: str,
    mat_arch: str = MAT_TRIM,
    mat_recess: str = MAT_DARK,
    x_open_back: Optional[float] = None,
    n_half: int = 3,
    mullions: int = 0,
    uv_scale_wall: float = 112.0,
) -> None:
    """
    Builds a non-overlapping 3D Neo-Gothic pointed-arch bay facing -X or +X:
      - 3D pointed archivolt ring + deep intrados arch soffit
      - Exact spandrel wall masonry up to z_bay_top
      - Either deeply recessed dark lancet/vault (+ optional 3D stone mullions) OR open through-arcade
    """
    s = -1.0 if facing_sign < 0.0 else 1.0
    out_x = (s, 0.0, 0.0)
    x_front = x_wall + s * arch_protrude
    x_inner = (x_wall - s * recess_depth) if recess_depth > 0.0 else (x_open_back if x_open_back is not None else x_wall - s * 10.0)

    in_l, in_r   = _pointed_arch_curve_yz(yc, z_spring, arch_half_span, arch_rise, n_half)
    out_l, out_r = _pointed_arch_curve_yz(yc, z_spring, min(bay_half_w - 0.7, arch_half_span + arch_ring_thick), arch_rise + arch_ring_thick * 1.18, n_half)

    for c_in, c_out, y_sign in ((in_l, out_l, -1.0), (in_r, out_r, 1.0)):
        for i in range(n_half):
            yi0, zi0 = c_in[i]
            yi1, zi1 = c_in[i + 1]
            yo0, zo0 = c_out[i]
            yo1, zo1 = c_out[i + 1]

            acc.add_poly(
                mat_arch,
                [(x_front, yi0, zi0), (x_front, yo0, zo0), (x_front, yo1, zo1), (x_front, yi1, zi1)],
                uv_scale=48.0, ao=0.98, outward_hint=out_x,
            )
            if arch_protrude > 0.35:
                acc.add_poly(
                    mat_arch,
                    [(x_front, yo0, zo0), (x_wall, yo0, zo0), (x_wall, yo1, zo1), (x_front, yo1, zo1)],
                    uv_scale=48.0, ao=0.94, outward_hint=(0.0, y_sign, 0.65),
                )
            acc.add_poly(
                mat_arch,
                [(x_front, yi0, zi0), (x_inner, yi0, zi0), (x_inner, yi1, zi1), (x_front, yi1, zi1)],
                uv_scale=48.0, ao=(0.82, 0.50, 0.50, 0.82), outward_hint=(0.0, -y_sign, -0.65),
            )

    # Vertical pier jambs & deep reveals below z_spring
    if z_spring > z_floor + 0.5:
        for y_sign, y_in, y_edge in ((-1.0, yc - arch_half_span, yc - bay_half_w), (1.0, yc + arch_half_span, yc + bay_half_w)):
            if abs(y_edge - y_in) > 0.6:
                acc.add_poly(
                    mat_spandrel,
                    [(x_wall, y_in, z_floor), (x_wall, y_edge, z_floor), (x_wall, y_edge, z_spring), (x_wall, y_in, z_spring)],
                    uv_scale=uv_scale_wall, ao=(0.82, 0.82, 0.94, 0.94), outward_hint=out_x,
                )
            acc.add_poly(
                mat_arch,
                [(x_wall, y_in, z_floor), (x_inner, y_in, z_floor), (x_inner, y_in, z_spring), (x_wall, y_in, z_spring)],
                uv_scale=64.0, ao=(0.80, 0.48, 0.50, 0.84), outward_hint=(0.0, -y_sign, 0.0),
            )

    # Spandrel masonry between outer archivolt extrados and rectangular bay corners
    for c_out, y_edge in ((out_l, yc - bay_half_w), (out_r, yc + bay_half_w)):
        yo_base, zo_base = c_out[0]
        if abs(y_edge - yo_base) > 0.5:
            acc.add_poly(
                mat_spandrel,
                [(x_wall, yo_base, zo_base), (x_wall, y_edge, z_spring), (x_wall, y_edge, z_bay_top)],
                uv_scale=uv_scale_wall, ao=0.95, outward_hint=out_x,
            )
        for i in range(n_half):
            yo0, zo0 = c_out[i]
            yo1, zo1 = c_out[i + 1]
            acc.add_poly(
                mat_spandrel,
                [(x_wall, yo0, zo0), (x_wall, yo1, zo1), (x_wall, y_edge, z_bay_top)],
                uv_scale=uv_scale_wall, ao=0.95, outward_hint=out_x,
            )
    z_apex_out = out_l[-1][1]
    if z_bay_top - z_apex_out > 0.6:
        acc.add_poly(
            mat_spandrel,
            [(x_wall, yc, z_apex_out), (x_wall, yc - bay_half_w, z_bay_top), (x_wall, yc + bay_half_w, z_bay_top)],
            uv_scale=uv_scale_wall, ao=0.96, outward_hint=out_x,
        )

    # Recessed dark lancet backplate + optional 3D vertical limestone mullions
    if recess_depth > 0.0:
        if z_spring > z_floor + 0.5:
            acc.add_poly(
                mat_recess,
                [
                    (x_inner, yc - arch_half_span, z_floor),
                    (x_inner, yc + arch_half_span, z_floor),
                    (x_inner, yc + arch_half_span, z_spring),
                    (x_inner, yc - arch_half_span, z_spring),
                ],
                uv_scale=64.0, ao=0.40, outward_hint=out_x,
            )
        for c_in in (in_l, in_r):
            for i in range(n_half):
                yi0, zi0 = c_in[i]
                yi1, zi1 = c_in[i + 1]
                acc.add_poly(
                    mat_recess,
                    [(x_inner, yc, z_spring), (x_inner, yi0, zi0), (x_inner, yi1, zi1)],
                    uv_scale=64.0, ao=0.38, outward_hint=out_x,
                )

        if mullions >= 1:
            xm0 = min(x_inner, x_inner + s * 0.4)
            xm1 = max(x_inner, x_wall - s * 0.6)
            front_f = "nx" if s < 0.0 else "px"
            if xm1 - xm0 > 0.5:
                for mi in range(1, mullions + 1):
                    frac = mi / (mullions + 1)
                    ym = (yc - arch_half_span) + 2.0 * arch_half_span * frac
                    dy_m = abs(ym - yc)
                    w = arch_half_span
                    h = max(w * 1.02, arch_rise)
                    e = (h * h - w * w) / (2.0 * w)
                    ra = w + e
                    zm_top = z_spring + math.sqrt(max(1.0, ra * ra - (dy_m + e) ** 2)) - 0.8
                    _add_box(
                        acc, xm0, ym - 0.85, z_floor, xm1, ym + 0.85, zm_top,
                        MAT_TRIM, faces=(front_f, "ny", "py"), uv_scale=32.0, ao_top=0.88, ao_bot=0.72,
                    )


def _add_stepped_gothic_buttress_x(
    acc: _ParliamentMeshAccumulator,
    x_wall: float,
    facing_sign: float,
    yc: float,
    half_w: float,
    tiers: Sequence[tuple[float, float, float]],
    z_pinnacle_tip: Optional[float] = None,
    pinnacle_sides: int = 6,
    mat_body: str = MAT_STONE,
    mat_cap: str = MAT_TRIM,
) -> None:
    """Multi-tier stepped Neo-Gothic facade buttress with sloped limestone weatherings & crocketed pinnacle."""
    s = -1.0 if facing_sign < 0.0 else 1.0
    front_face = "nx" if s < 0.0 else "px"

    for ti, (zb, zt, depth) in enumerate(tiers):
        next_depth = tiers[ti + 1][2] if ti + 1 < len(tiers) else (depth * 0.78 if z_pinnacle_tip is not None else 0.0)
        weath_h = min(4.0, 0.14 * (zt - zb))
        z_body_top = zt - weath_h

        x_out = x_wall + s * depth
        xa, xb = min(x_wall, x_out), max(x_wall, x_out)
        _add_box(
            acc, xa, yc - half_w, zb, xb, yc + half_w, z_body_top,
            mat_body, faces=(front_face, "ny", "py"), uv_scale=64.0,
            ao_top=0.97, ao_bot=(0.82 if ti == 0 else 0.94),
        )
        x_next = x_wall + s * next_depth
        y0, y1 = yc - half_w - 0.25, yc + half_w + 0.25
        acc.add_poly(
            mat_cap,
            [(x_out, y0, z_body_top), (x_out, y1, z_body_top), (x_next, y1, zt), (x_next, y0, zt)],
            uv_scale=48.0, ao=0.98, outward_hint=(s * 0.7, 0.0, 0.7),
        )

    if z_pinnacle_tip is not None and tiers:
        zt_last = tiers[-1][1]
        d_last = tiers[-1][2] * 0.78
        px = x_wall + s * (0.52 * d_last)
        r_pin = min(half_w * 0.96, max(2.5, 0.48 * d_last))
        _add_crocketed_pinnacle(
            acc, px, yc, zt_last, z_pinnacle_tip, r_pin,
            mat_shaft=MAT_STONE, mat_spire=MAT_TRIM,
            n_sides=pinnacle_sides,
            extra_crocket=((z_pinnacle_tip - zt_last) >= 44.0),
        )


def _add_gothic_roof_dormer_x(
    acc: _ParliamentMeshAccumulator,
    x_front: float,
    x_back: float,
    facing_sign: float,
    yc: float,
    half_w: float,
    z_base: float,
    z_eave: float,
    z_gable_peak: float,
    mat_cheek: str = MAT_TRIM,
    mat_roof: str = MAT_COPPER,
) -> None:
    """Projecting gabled Neo-Gothic dormer lucarne + copper finial spike on a pitched roof."""
    s = -1.0 if facing_sign < 0.0 else 1.0
    out_x = (s, 0.0, 0.0)

    # Left & right stone dormer cheeks + dark lancet window + front pointed gable + 2 roof slopes + spike
    acc.add_poly(mat_cheek, [(x_back, yc - half_w, z_base), (x_front, yc - half_w, z_base), (x_front, yc - half_w, z_eave), (x_back, yc - half_w, z_eave)], uv_scale=32.0, ao=0.95, outward_hint=(0.0, -1.0, 0.0))
    acc.add_poly(mat_cheek, [(x_front, yc + half_w, z_base), (x_back, yc + half_w, z_base), (x_back, yc + half_w, z_eave), (x_front, yc + half_w, z_eave)], uv_scale=32.0, ao=0.95, outward_hint=(0.0, 1.0, 0.0))
    acc.add_poly(MAT_DARK,  [(x_front, yc - half_w, z_base), (x_front, yc + half_w, z_base), (x_front, yc + half_w, z_eave), (x_front, yc - half_w, z_eave)], uv_scale=32.0, ao=0.44, outward_hint=out_x)
    acc.add_poly(mat_cheek, [(x_front, yc - half_w - 0.5, z_eave), (x_front, yc + half_w + 0.5, z_eave), (x_front, yc, z_gable_peak)], uv_scale=32.0, ao=0.99, outward_hint=out_x)

    xf_ov = x_front + s * 0.8
    acc.add_poly(mat_roof, [(xf_ov, yc - half_w - 0.5, z_eave), (x_back, yc - half_w - 0.5, z_eave), (x_back, yc, z_gable_peak), (xf_ov, yc, z_gable_peak)], uv_scale=48.0, ao=0.96, outward_hint=(0.0, -0.7, 0.7))
    acc.add_poly(mat_roof, [(xf_ov, yc + half_w + 0.5, z_eave), (x_back, yc + half_w + 0.5, z_eave), (x_back, yc, z_gable_peak), (xf_ov, yc, z_gable_peak)], uv_scale=48.0, ao=0.96, outward_hint=(0.0, 0.7, 0.7))
    _add_polygonal_profile(
        acc, x_front - s * 0.4, yc,
        [(0.95, z_gable_peak - 0.3, MAT_BRONZE), (0.0, z_gable_peak + 5.6, MAT_BRONZE)],
        n_sides=3, rot_deg=0.0, uv_scale=24.0, ao=1.0,
    )


# =============================================================================
# 1. RIVERFRONT QUAY SUBSTRUCTURE, MONUMENTAL STAIRS & BALUSTRADED PODIUM
# =============================================================================

def _build_podium_and_riverfront_stairs(acc: _ParliamentMeshAccumulator) -> None:
    """
    Subsystem 1 (Z = -412 .. -376):
      - Stone podium terrace (X = 2560..2946, Y = 568..1592, Z = -412..-376)
      - 20 recessed dark pointed-arch embankment vaults along the lower -X Danube face
      - Central ceremonial riverfront grand staircase (Y = 1006..1154, X = 2543..2560)
      - Flanking monumental pedestals with sculpted bronze heraldic lions & candelabra
      - Continuous Gothic stone parapet balustrade & dies along the terrace perimeter
    """
    x0, x1 = 2560.0, 2946.0
    y0, y1 = 562.0, 1598.0

    # Lower moulded water-level plinth skirt (Z = -412 .. -405.5)
    _add_box(acc, x0 - 2.0, y0 - 2.0, Z_GROUND, x0, 992.0, -405.5, MAT_ASHLAR, faces=("nx", "ny", "pz"), uv_scale=96.0, ao_top=0.84, ao_bot=0.68)
    _add_box(acc, x0 - 2.0, 1168.0, Z_GROUND, x0, y1 + 2.0, -405.5, MAT_ASHLAR, faces=("nx", "py", "pz"), uv_scale=96.0, ao_top=0.84, ao_bot=0.68)
    _add_box(acc, x0, y0 - 2.0, Z_GROUND, x1 + 2.0, y0, -405.5, MAT_ASHLAR, faces=("ny", "px", "pz"), uv_scale=96.0, ao_top=0.86, ao_bot=0.70)
    _add_box(acc, x0, y1, Z_GROUND, x1 + 2.0, y1 + 2.0, -405.5, MAT_ASHLAR, faces=("py", "px", "pz"), uv_scale=96.0, ao_top=0.86, ao_bot=0.70)
    _add_box(acc, x1, y0, Z_GROUND, x1 + 2.0, 920.0, -405.5, MAT_ASHLAR, faces=("px", "pz"), uv_scale=96.0, ao_top=0.86, ao_bot=0.70)
    _add_box(acc, x1, 1240.0, Z_GROUND, x1 + 2.0, y1, -405.5, MAT_ASHLAR, faces=("px", "pz"), uv_scale=96.0, ao_top=0.86, ao_bot=0.70)

    # 20 Recessed Dark Pointed Gothic Embankment Vaults along -X Danube Podium Face
    for y_seg0, y_seg1 in ((576.0, 986.0), (1174.0, 1584.0)):
        n_vaults = 10
        bay_w = (y_seg1 - y_seg0) / n_vaults
        for bi in range(n_vaults):
            yc = y_seg0 + (bi + 0.5) * bay_w
            _add_pointed_arch_bay_x(
                acc,
                x_wall=x0,
                facing_sign=-1.0,
                yc=yc,
                bay_half_w=0.5 * bay_w,
                z_floor=-405.5,
                z_spring=-393.5,
                arch_half_span=12.5,
                arch_rise=11.0,
                z_bay_top=-379.5,
                arch_ring_thick=2.4,
                arch_protrude=0.0,
                recess_depth=5.5,
                mat_spandrel=MAT_ASHLAR,
                mat_arch=MAT_TRIM,
                mat_recess=MAT_DARK,
                n_half=1,
                uv_scale_wall=96.0,
            )
            if bi < n_vaults - 1:
                yp = y_seg0 + (bi + 1) * bay_w
                _add_box(acc, x0 - 2.0, yp - 2.2, -405.5, x0, yp + 2.2, -379.5, MAT_STONE, faces=("nx", "ny", "py"), uv_scale=64.0, ao_top=0.92, ao_bot=0.76)

    for ya, yb in ((y0, 576.0), (986.0, 992.0), (1168.0, 1174.0), (1584.0, y1)):
        _add_box(acc, x0 - 1.5, ya, -405.5, x0, yb, -379.5, MAT_STONE, faces=("nx", "ny", "py"), uv_scale=64.0, ao_top=0.92, ao_bot=0.76)

    # North, South & East podium ashlar retaining walls
    _add_box(acc, x0, y0, -405.5, x1, y0 + 4.0, -379.5, MAT_ASHLAR, faces=("ny",), uv_scale=96.0, ao_top=0.92, ao_bot=0.76)
    _add_box(acc, x0, y1 - 4.0, -405.5, x1, y1, -379.5, MAT_ASHLAR, faces=("py",), uv_scale=96.0, ao_top=0.92, ao_bot=0.76)
    _add_box(acc, x1 - 4.0, y0, -405.5, x1, 920.0, -379.5, MAT_ASHLAR, faces=("px",), uv_scale=96.0, ao_top=0.92, ao_bot=0.76)
    _add_box(acc, x1 - 4.0, 1240.0, -405.5, x1, y1, -379.5, MAT_ASHLAR, faces=("px",), uv_scale=96.0, ao_top=0.92, ao_bot=0.76)

    # Overhanging Limestone Podium Terrace Coping Cornice (flush at x0, x1, y0, y1 -> 0 overlap with flagstone deck!)
    _add_box(acc, x0 - 2.5, y0 - 2.5, -379.5, x0, 992.0, Z_PODIUM, MAT_TRIM, faces=("nx", "ny", "nz", "pz"), uv_scale=64.0, ao_top=0.98)
    _add_box(acc, x0 - 2.5, 1168.0, -379.5, x0, y1 + 2.5, Z_PODIUM, MAT_TRIM, faces=("nx", "py", "nz", "pz"), uv_scale=64.0, ao_top=0.98)
    _add_box(acc, x0, y0 - 2.5, -379.5, x1 + 2.5, y0, Z_PODIUM, MAT_TRIM, faces=("ny", "px", "nz", "pz"), uv_scale=64.0, ao_top=0.98)
    _add_box(acc, x0, y1, -379.5, x1 + 2.5, y1 + 2.5, Z_PODIUM, MAT_TRIM, faces=("py", "px", "nz", "pz"), uv_scale=64.0, ao_top=0.98)
    _add_box(acc, x1, y0, -379.5, x1 + 2.5, 920.0, Z_PODIUM, MAT_TRIM, faces=("px", "nz", "pz"), uv_scale=64.0, ao_top=0.98)
    _add_box(acc, x1, 1240.0, -379.5, x1 + 2.5, y1, Z_PODIUM, MAT_TRIM, faces=("px", "nz", "pz"), uv_scale=64.0, ao_top=0.98)

    # Podium Flagstone Terrace Deck (Z = -376.0)
    acc.add_poly(MAT_FLAG, [(x0, y0, Z_PODIUM), (x1, y0, Z_PODIUM), (x1, y1, Z_PODIUM), (x0, y1, Z_PODIUM)], uv_scale=128.0, ao=0.96, outward_hint=(0.0, 0.0, 1.0))

    # Central Ceremonial Riverfront Grand Staircase (Y = 1006..1154, X = 2543..2560)
    n_steps = 9
    sx_start, sx_end = 2543.0, 2560.0
    sz_start, sz_end = -408.4, Z_PODIUM
    dx_s = (sx_end - sx_start) / n_steps
    dz_s = (sz_end - sz_start) / n_steps
    for si in range(n_steps):
        xa = sx_start + si * dx_s
        xb = sx_start + (si + 1) * dx_s
        za = sz_start + si * dz_s
        zb = sz_start + (si + 1) * dz_s
        acc.add_poly(MAT_STONE, [(xa, 1154.0, za), (xa, 1006.0, za), (xa, 1006.0, zb), (xa, 1154.0, zb)], uv_scale=64.0, ao=0.90, outward_hint=(-1.0, 0.0, 0.0))
        acc.add_poly(MAT_FLAG if si % 2 == 1 else MAT_TRIM, [(xa, 1006.0, zb), (xb, 1006.0, zb), (xb, 1154.0, zb), (xa, 1154.0, zb)], uv_scale=64.0, ao=0.96, outward_hint=(0.0, 0.0, 1.0))

    # Flanking Stair Cheek Pedestals & Sculpted Bronze Guarding Lions
    for y_ca, y_cb in ((992.0, 1006.0), (1154.0, 1168.0)):
        ym = 0.5 * (y_ca + y_cb)
        _add_box(acc, 2542.5, y_ca, -411.0, 2553.5, y_cb, -386.5, MAT_STONE, faces=("nx", "px", "ny", "py"), uv_scale=64.0, ao_top=0.95, ao_bot=0.76)
        _add_box(acc, 2542.2, y_ca - 0.6, -386.5, 2554.2, y_cb + 0.6, -383.5, MAT_TRIM, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, ao_top=0.98)
        # Sculpted Bronze Seated Lion facing -X toward Danube
        _add_box(acc, 2544.0, ym - 3.4, -383.5, 2552.4, ym + 3.4, -381.5, MAT_BRONZE, faces=("nx", "px", "ny", "py", "pz"), uv_scale=32.0, ao_top=0.96)
        _add_box(acc, 2547.5, ym - 2.7, -381.5, 2552.0, ym + 2.7, -376.0, MAT_BRONZE, faces=("nx", "px", "ny", "py", "pz"), uv_scale=24.0, ao_top=0.96)
        _add_box(acc, 2544.5, ym - 3.0, -381.5, 2548.2, ym + 3.0, -373.2, MAT_BRONZE, faces=("nx", "px", "ny", "py", "pz"), uv_scale=24.0, ao_top=0.98)
        _add_polygonal_profile(acc, 2545.6, ym, [(2.6, -373.2, MAT_BRONZE), (0.0, -368.0, MAT_BRONZE)], n_sides=6, rot_deg=30.0, uv_scale=24.0, ao=1.0)

        # Upper podium stair cheek pier + bronze candelabrum standard
        _add_box(acc, 2553.5, y_ca, -411.0, 2563.5, y_cb, -366.5, MAT_STONE, faces=("nx", "px", "ny", "py"), uv_scale=64.0, ao_top=0.96, ao_bot=0.78)
        _add_box(acc, 2552.8, y_ca - 0.6, -366.5, 2564.2, y_cb + 0.6, -364.0, MAT_TRIM, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, ao_top=0.99)
        _add_polygonal_profile(acc, 2558.5, ym, [(2.0, -364.0, MAT_BRONZE), (1.1, -351.0, MAT_BRONZE), (2.8, -349.0, MAT_BRONZE), (0.0, -344.5, MAT_BRONZE)], n_sides=6, uv_scale=24.0, ao=1.0)

    # Continuous Gothic Stone Parapet Balustrade & Pier Dies along Terrace Edge
    for y_ba, y_bb in ((y0, 992.0), (1168.0, y1)):
        _add_box(acc, x0, y_ba, Z_PODIUM, x0 + 3.2, y_bb, -369.2, MAT_TRIM, faces=("nx", "px", "ny", "py", "pz"), uv_scale=48.0, ao_top=0.98, ao_bot=0.90)
        n_dies = 8
        for di in range(n_dies + 1):
            yd = max(y_ba + 2.5, min(y_bb - 2.5, y_ba + (y_bb - y_ba) * (di / n_dies)))
            _add_box(acc, x0 - 0.6, yd - 2.3, Z_PODIUM, x0 + 3.8, yd + 2.3, -367.2, MAT_STONE, faces=("nx", "px", "ny", "py", "pz"), uv_scale=48.0, ao_top=0.99)
    _add_box(acc, x0 + 3.2, y0, Z_PODIUM, x1, y0 + 3.2, -369.2, MAT_TRIM, faces=("ny", "py", "px", "pz"), uv_scale=48.0, ao_top=0.98)
    _add_box(acc, x0 + 3.2, y1 - 3.2, Z_PODIUM, x1, y1, -369.2, MAT_TRIM, faces=("ny", "py", "px", "pz"), uv_scale=48.0, ao_top=0.98)
    _add_box(acc, x1 - 3.2, y0 + 3.2, Z_PODIUM, x1, 920.0, -369.2, MAT_TRIM, faces=("nx", "px", "py", "pz"), uv_scale=48.0, ao_top=0.98)
    _add_box(acc, x1 - 3.2, 1240.0, Z_PODIUM, x1, y1 - 3.2, -369.2, MAT_TRIM, faces=("nx", "px", "ny", "pz"), uv_scale=48.0, ao_top=0.98)


# =============================================================================
# 2. SYMMETRIC NORTH & SOUTH CHAMBER WINGS (FELSŐHÁZ & KÉPVISELŐHÁZ)
# =============================================================================

def _build_chamber_wings(acc: _ParliamentMeshAccumulator) -> None:
    """
    Subsystem 2:
      - Symmetric South (Képviselőház, Y = 616..964) & North (Felsőház, Y = 1196..1544) wings
      - Ground-floor Open Pointed-Arch Danube Loggia Arcade (Z = -376..-334):
        free-standing stone piers, sculpted 3D pointed archivolts, vaulted ceiling
        & deeply recessed dark shadow gallery at X = 2615!
      - Multi-tier Neo-Gothic riverfront (-X) & Kossuth tér (+X) facades (budavar_parl_gothic)
        with recessed pointed lancet windows + 3D stone mullions
      - 12 3-tier stepped Gothic buttresses per wing on West + 12 on East (48 buttresses!),
        each crowned above the roof eaves by a tall crocketed pinnacle (48 wing pinnacles!)
      - Hollow courtyard massing, steep red terracotta roofs (ridge Z = -194), 2 staggered tiers
        of gabled dormer lucarnes (36 wing dormers), 2 Chamber Hall cupolas, and 4 tall octagonal
        inner-courtyard Gothic belfry/ventilation towers (Z up to -135)!
    """
    xw_facade = 2610.0
    xe_facade = 2902.0
    xw_inner  = 2668.0
    xe_inner  = 2844.0
    z_loggia_top = -334.0
    z_str1_top   = -330.5
    z_mid_bot    = -286.0
    z_mid_top    = -282.5
    z_eave       = -240.0
    z_parapet    = -235.5
    z_ridge      = -194.0

    for ya, yb in ((616.0, 964.0), (1196.0, 1544.0)):
        wy_c = 0.5 * (ya + yb)
        n_butt = 12
        n_bays = n_butt - 1     # 11 bays * 30.0u = 330.0u
        bay_w  = 30.0
        y_b0   = wy_c - 0.5 * n_bays * bay_w
        y_b1   = y_b0 + n_bays * bay_w

        # --- A. Ground-Floor Open Pointed-Arch Danube Loggia Arcade (Z = -376 .. -334) ---
        acc.add_poly(MAT_DARK,  [(2615.0, yb, Z_PODIUM), (2615.0, ya, Z_PODIUM), (2615.0, ya, z_loggia_top), (2615.0, yb, z_loggia_top)], uv_scale=64.0, ao=(0.36, 0.36, 0.44, 0.44), outward_hint=(-1.0, 0.0, 0.0))
        acc.add_poly(MAT_STONE, [(2594.2, yb, z_loggia_top), (2615.0, yb, z_loggia_top), (2615.0, ya, z_loggia_top), (2594.2, ya, z_loggia_top)], uv_scale=64.0, ao=0.46, outward_hint=(0.0, 0.0, -1.0))
        _add_box(acc, 2595.0, ya, Z_PODIUM, 2615.0, y_b0, z_loggia_top, MAT_STONE, faces=("nx", "py"), uv_scale=64.0, ao_top=0.88, ao_bot=0.74)
        _add_box(acc, 2595.0, y_b1, Z_PODIUM, 2615.0, yb, z_loggia_top, MAT_STONE, faces=("nx", "ny"), uv_scale=64.0, ao_top=0.88, ao_bot=0.74)

        for bi in range(n_bays):
            yc = y_b0 + (bi + 0.5) * bay_w
            _add_pointed_arch_bay_x(
                acc,
                x_wall=2596.0,
                facing_sign=-1.0,
                yc=yc,
                bay_half_w=0.5 * bay_w,
                z_floor=Z_PODIUM,
                z_spring=-353.0,
                arch_half_span=10.6,
                arch_rise=14.2,
                z_bay_top=z_loggia_top,
                arch_ring_thick=2.2,
                arch_protrude=1.2,
                recess_depth=0.0,       # Free-standing open through-arcade!
                x_open_back=2607.0,
                mat_spandrel=MAT_STONE,
                mat_arch=MAT_TRIM,
                n_half=3,
                uv_scale_wall=64.0,
            )

        # Loggia roof gallery stepping back to upper West facade (no redundant nz -> 0 coplanar overlap!)
        _add_box(acc, 2594.2, ya, z_loggia_top, xw_facade, yb, z_str1_top, MAT_TRIM, faces=("nx", "pz"), uv_scale=64.0, ao_top=0.97, ao_bot=0.82)

        # --- B. Upper 2-Storey West (-X) & 3-Storey East (+X) Neo-Gothic Lancet Facades ---
        for y_ma, y_mb in ((ya, y_b0), (y_b1, yb)):
            acc.add_poly(MAT_PARL_GOTHIC, [(xw_facade, y_mb, z_str1_top), (xw_facade, y_ma, z_str1_top), (xw_facade, y_ma, z_eave), (xw_facade, y_mb, z_eave)], uv_scale=112.0, ao=0.94, outward_hint=(-1.0, 0.0, 0.0))
            acc.add_poly(MAT_PARL_GOTHIC, [(xe_facade, y_ma, Z_PODIUM), (xe_facade, y_mb, Z_PODIUM), (xe_facade, y_mb, z_eave), (xe_facade, y_ma, z_eave)], uv_scale=112.0, ao=0.94, outward_hint=(1.0, 0.0, 0.0))

        # East ground-floor Neo-Gothic rusticated base (Z = -376 .. -330.5)
        acc.add_poly(MAT_PARL_GOTHIC, [(xe_facade, y_b0, Z_PODIUM), (xe_facade, y_b1, Z_PODIUM), (xe_facade, y_b1, z_loggia_top), (xe_facade, y_b0, z_loggia_top)], uv_scale=112.0, ao=(0.80, 0.80, 0.94, 0.94), outward_hint=(1.0, 0.0, 0.0))

        for bi in range(n_bays):
            yc = y_b0 + (bi + 0.5) * bay_w
            y_l, y_r = yc - 0.5 * bay_w, yc + 0.5 * bay_w

            # West Danube Piano Nobile (Z = -330.5 .. -286) & Upper Triforium (Z = -282.5 .. -243.5) 3D Pointed Lancet Windows
            acc.add_poly(MAT_PARL_GOTHIC, [(xw_facade, y_r, z_str1_top), (xw_facade, y_l, z_str1_top), (xw_facade, y_l, -323.5), (xw_facade, y_r, -323.5)], uv_scale=112.0, ao=0.94, outward_hint=(-1.0, 0.0, 0.0))
            _add_pointed_arch_bay_x(
                acc, x_wall=xw_facade, facing_sign=-1.0, yc=yc, bay_half_w=0.5 * bay_w,
                z_floor=-323.5, z_spring=-301.5, arch_half_span=8.4, arch_rise=11.5, z_bay_top=z_mid_bot,
                arch_ring_thick=1.9, arch_protrude=0.0, recess_depth=2.8,
                mat_spandrel=MAT_PARL_GOTHIC, mat_arch=MAT_TRIM, mat_recess=MAT_DARK,
                n_half=1, mullions=1, uv_scale_wall=112.0,
            )

            acc.add_poly(MAT_PARL_GOTHIC, [(xw_facade, y_r, z_mid_top), (xw_facade, y_l, z_mid_top), (xw_facade, y_l, -276.5), (xw_facade, y_r, -276.5)], uv_scale=112.0, ao=0.95, outward_hint=(-1.0, 0.0, 0.0))
            _add_pointed_arch_bay_x(
                acc, x_wall=xw_facade, facing_sign=-1.0, yc=yc, bay_half_w=0.5 * bay_w,
                z_floor=-276.5, z_spring=-257.5, arch_half_span=7.8, arch_rise=10.5, z_bay_top=-243.5,
                arch_ring_thick=1.8, arch_protrude=0.0, recess_depth=2.5,
                mat_spandrel=MAT_PARL_GOTHIC, mat_arch=MAT_TRIM, mat_recess=MAT_DARK,
                n_half=1, mullions=0, uv_scale_wall=112.0,
            )

            # East Kossuth tér tall recessed upper Gothic lancet bay (Z = -324 .. -243.5)
            acc.add_poly(MAT_PARL_GOTHIC, [(xe_facade, y_l, z_str1_top), (xe_facade, y_r, z_str1_top), (xe_facade, y_r, -323.5), (xe_facade, y_l, -323.5)], uv_scale=112.0, ao=0.94, outward_hint=(1.0, 0.0, 0.0))
            _add_pointed_arch_bay_x(
                acc, x_wall=xe_facade, facing_sign=1.0, yc=yc, bay_half_w=0.5 * bay_w,
                z_floor=-323.5, z_spring=-262.0, arch_half_span=8.4, arch_rise=13.0, z_bay_top=-243.5,
                arch_ring_thick=1.9, arch_protrude=0.0, recess_depth=2.8,
                mat_spandrel=MAT_PARL_GOTHIC, mat_arch=MAT_TRIM, mat_recess=MAT_DARK,
                n_half=1, mullions=0, uv_scale_wall=112.0,
            )

        # Horizontal Moulded Stringcourses, Frieze & Openwork Roof Parapet Cresting
        _add_box(acc, xe_facade, ya, z_loggia_top, xe_facade + 2.4, yb, z_str1_top, MAT_TRIM, faces=("px", "nz", "pz"), uv_scale=64.0, ao_top=0.96)
        _add_box(acc, xw_facade - 2.2, ya, z_mid_bot, xw_facade, yb, z_mid_top, MAT_TRIM, faces=("nx", "nz", "pz"), uv_scale=64.0, ao_top=0.97)
        _add_box(acc, xe_facade, ya, z_mid_bot, xe_facade + 2.8, yb, z_mid_top, MAT_TRIM, faces=("px", "nz", "pz"), uv_scale=64.0, ao_top=0.97)
        _add_box(acc, xw_facade - 3.0, ya, -243.5, xw_facade + 0.5, yb, z_parapet, MAT_TRIM, faces=("nx", "px", "nz", "pz"), uv_scale=48.0, ao_top=0.99)
        _add_box(acc, xe_facade - 0.5, ya, -243.5, xe_facade + 3.0, yb, z_parapet, MAT_TRIM, faces=("nx", "px", "nz", "pz"), uv_scale=48.0, ao_top=0.99)

        # --- C. 12 Projecting Stepped Gothic Buttresses + 12 Crocketed Pinnacles on West AND 12 on East ---
        for kb in range(n_butt):
            yb_pos = y_b0 + kb * bay_w
            is_accent = (kb in (0, 3, 5, 6, 8, 11))
            _add_stepped_gothic_buttress_x(
                acc, x_wall=xw_facade, facing_sign=-1.0, yc=yb_pos, half_w=2.6,
                tiers=[(Z_PODIUM, z_loggia_top, 18.2), (z_str1_top, z_mid_bot, 13.2), (z_mid_top, z_parapet, 9.4)],
                z_pinnacle_tip=(-185.0 if is_accent else -196.0),
                pinnacle_sides=6, mat_body=MAT_STONE, mat_cap=MAT_TRIM,
            )
            _add_stepped_gothic_buttress_x(
                acc, x_wall=xe_facade, facing_sign=1.0, yc=yb_pos, half_w=2.5,
                tiers=[(Z_PODIUM, z_loggia_top, 11.0), (z_str1_top, z_mid_bot, 8.6), (z_mid_top, z_parapet, 6.8)],
                z_pinnacle_tip=(-189.0 if is_accent else -199.0),
                pinnacle_sides=6, mat_body=MAT_STONE, mat_cap=MAT_TRIM,
            )

        # --- D. Hollow Courtyard Walls & Steep Red Terracotta Roofs (Z = -240 .. -194) ---
        yc_in0, yc_in1 = ya + 44.0, yb - 44.0
        acc.add_poly(MAT_PARL_GOTHIC, [(xw_inner, yc_in0, Z_PODIUM), (xw_inner, yc_in1, Z_PODIUM), (xw_inner, yc_in1, z_eave), (xw_inner, yc_in0, z_eave)], uv_scale=112.0, ao=(0.64, 0.64, 0.88, 0.88), outward_hint=(1.0, 0.0, 0.0))
        acc.add_poly(MAT_PARL_GOTHIC, [(xe_inner, yc_in1, Z_PODIUM), (xe_inner, yc_in0, Z_PODIUM), (xe_inner, yc_in0, z_eave), (xe_inner, yc_in1, z_eave)], uv_scale=112.0, ao=(0.64, 0.64, 0.88, 0.88), outward_hint=(-1.0, 0.0, 0.0))
        acc.add_poly(MAT_PARL_GOTHIC, [(xe_inner, yc_in0, Z_PODIUM), (xw_inner, yc_in0, Z_PODIUM), (xw_inner, yc_in0, z_eave), (xe_inner, yc_in0, z_eave)], uv_scale=112.0, ao=(0.64, 0.64, 0.88, 0.88), outward_hint=(0.0, 1.0, 0.0))
        acc.add_poly(MAT_PARL_GOTHIC, [(xw_inner, yc_in1, Z_PODIUM), (xe_inner, yc_in1, Z_PODIUM), (xe_inner, yc_in1, z_eave), (xw_inner, yc_in1, z_eave)], uv_scale=112.0, ao=(0.64, 0.64, 0.88, 0.88), outward_hint=(0.0, -1.0, 0.0))

        rx_w = 0.5 * (xw_facade + xw_inner)
        rx_e = 0.5 * (xe_facade + xe_inner)
        ry_s, ry_n = ya + 22.0, yb - 22.0
        acc.add_poly(MAT_ROOF, [(xw_facade, yb, z_eave), (xw_facade, ya, z_eave), (rx_w, ry_s, z_ridge), (rx_w, ry_n, z_ridge)], uv_scale=96.0, ao=0.96, outward_hint=(-0.7, 0.0, 0.7))
        acc.add_poly(MAT_ROOF, [(xw_inner, yc_in0, z_eave), (xw_inner, yc_in1, z_eave), (rx_w, ry_n, z_ridge), (rx_w, ry_s, z_ridge)], uv_scale=96.0, ao=0.88, outward_hint=(0.7, 0.0, 0.7))
        acc.add_poly(MAT_ROOF, [(xe_facade, ya, z_eave), (xe_facade, yb, z_eave), (rx_e, ry_n, z_ridge), (rx_e, ry_s, z_ridge)], uv_scale=96.0, ao=0.96, outward_hint=(0.7, 0.0, 0.7))
        acc.add_poly(MAT_ROOF, [(xe_inner, yc_in1, z_eave), (xe_inner, yc_in0, z_eave), (rx_e, ry_s, z_ridge), (rx_e, ry_n, z_ridge)], uv_scale=96.0, ao=0.88, outward_hint=(-0.7, 0.0, 0.7))
        acc.add_poly(MAT_ROOF, [(xw_facade, ya, z_eave), (xe_facade, ya, z_eave), (rx_e, ry_s, z_ridge), (rx_w, ry_s, z_ridge)], uv_scale=96.0, ao=0.94, outward_hint=(0.0, -0.7, 0.7))
        acc.add_poly(MAT_ROOF, [(xe_inner, yc_in0, z_eave), (xw_inner, yc_in0, z_eave), (rx_w, ry_s, z_ridge), (rx_e, ry_s, z_ridge)], uv_scale=96.0, ao=0.88, outward_hint=(0.0, 0.7, 0.7))
        acc.add_poly(MAT_ROOF, [(xe_facade, yb, z_eave), (xw_facade, yb, z_eave), (rx_w, ry_n, z_ridge), (rx_e, ry_n, z_ridge)], uv_scale=96.0, ao=0.94, outward_hint=(0.0, 0.7, 0.7))
        acc.add_poly(MAT_ROOF, [(xw_inner, yc_in1, z_eave), (xe_inner, yc_in1, z_eave), (rx_e, ry_n, z_ridge), (rx_w, ry_n, z_ridge)], uv_scale=96.0, ao=0.88, outward_hint=(0.0, -0.7, 0.7))

        _add_box(acc, rx_w - 0.9, ry_s, z_ridge, rx_w + 0.9, ry_n, z_ridge + 3.2, MAT_BRONZE, faces=("nx", "px", "pz"), uv_scale=32.0, ao_top=1.0)
        _add_box(acc, rx_e - 0.9, ry_s, z_ridge, rx_e + 0.9, ry_n, z_ridge + 3.2, MAT_BRONZE, faces=("nx", "px", "pz"), uv_scale=32.0, ao_top=1.0)

        # --- E. Two Staggered Tiers of Projecting Gabled Neo-Gothic Dormer Lucarnes ---
        for di in (1, 3, 5, 7, 9):
            yd = y_b0 + (di + 0.5) * bay_w
            _add_gothic_roof_dormer_x(acc, x_front=2614.5, x_back=2626.0, facing_sign=-1.0, yc=yd, half_w=4.4, z_base=-233.0, z_eave=-222.0, z_gable_peak=-211.0)
            _add_gothic_roof_dormer_x(acc, x_front=2897.5, x_back=2886.0, facing_sign=1.0,  yc=yd, half_w=4.4, z_base=-233.0, z_eave=-222.0, z_gable_peak=-211.0)
        for di in (2, 4, 6, 8):
            yd = y_b0 + (di + 0.5) * bay_w
            _add_gothic_roof_dormer_x(acc, x_front=2625.5, x_back=2635.5, facing_sign=-1.0, yc=yd, half_w=3.6, z_base=-216.0, z_eave=-207.5, z_gable_peak=-199.5)
            _add_gothic_roof_dormer_x(acc, x_front=2886.5, x_back=2876.5, facing_sign=1.0,  yc=yd, half_w=3.6, z_base=-216.0, z_eave=-207.5, z_gable_peak=-199.5)

        # --- F. Central Chamber Hall Crown (Felsőház & Képviselőház Session Hall Cupolas) ---
        ch_x0, ch_x1 = 2708.0, 2804.0
        ch_y0, ch_y1 = wy_c - 44.0, wy_c + 44.0
        _add_box(acc, ch_x0, ch_y0, Z_PODIUM, ch_x1, ch_y1, -218.0, MAT_PARL_GOTHIC, faces=("nx", "px", "ny", "py"), uv_scale=96.0, ao_top=0.95, ao_bot=0.68)
        _add_box(acc, ch_x0 - 2.0, ch_y0 - 2.0, -218.0, ch_x1 + 2.0, ch_y1 + 2.0, -214.0, MAT_TRIM, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, ao_top=0.98)
        ch_rx0, ch_rx1 = ch_x0 + 18.0, ch_x1 - 18.0
        ch_ry0, ch_ry1 = ch_y0 + 18.0, ch_y1 - 18.0
        acc.add_poly(MAT_PARL_DOME, [(ch_x0 - 1.5, ch_y1 + 1.5, -214.0), (ch_x0 - 1.5, ch_y0 - 1.5, -214.0), (ch_rx0, ch_ry0, -176.0), (ch_rx0, ch_ry1, -176.0)], uv_scale=80.0, ao=0.97, outward_hint=(-0.7, 0.0, 0.7))
        acc.add_poly(MAT_PARL_DOME, [(ch_x1 + 1.5, ch_y0 - 1.5, -214.0), (ch_x1 + 1.5, ch_y1 + 1.5, -214.0), (ch_rx1, ch_ry1, -176.0), (ch_rx1, ch_ry0, -176.0)], uv_scale=80.0, ao=0.97, outward_hint=(0.7, 0.0, 0.7))
        acc.add_poly(MAT_PARL_DOME, [(ch_x0 - 1.5, ch_y0 - 1.5, -214.0), (ch_x1 + 1.5, ch_y0 - 1.5, -214.0), (ch_rx1, ch_ry0, -176.0), (ch_rx0, ch_ry0, -176.0)], uv_scale=80.0, ao=0.97, outward_hint=(0.0, -0.7, 0.7))
        acc.add_poly(MAT_PARL_DOME, [(ch_x1 + 1.5, ch_y1 + 1.5, -214.0), (ch_x0 - 1.5, ch_y1 + 1.5, -214.0), (ch_rx0, ch_ry1, -176.0), (ch_rx1, ch_ry1, -176.0)], uv_scale=80.0, ao=0.97, outward_hint=(0.0, 0.7, 0.7))
        _add_box(acc, ch_rx0, ch_ry0, -176.0, ch_rx1, ch_ry1, -170.0, MAT_COPPER, faces=("nx", "px", "ny", "py", "pz"), uv_scale=48.0, ao_top=1.0)
        for fx_c in (ch_rx0 + 4.0, ch_rx1 - 4.0):
            _add_polygonal_profile(acc, fx_c, wy_c, [(2.8, -170.0, MAT_BRONZE), (0.0, -154.0, MAT_BRONZE)], n_sides=6, uv_scale=24.0, ao=1.0)

        # --- G. 2 Tall Octagonal Inner-Courtyard Gothic Ventilation/Belfry Towers per Wing (4 Total, Z up to -135) ---
        for tx_b, ty_b in ((2680.0, wy_c - 78.0), (2832.0, wy_c + 78.0)):
            _add_polygonal_profile(
                acc, tx_b, ty_b,
                [
                    (13.0, -246.0, MAT_STONE),
                    (12.4, -193.0, MAT_TRIM),
                    (11.4, -190.0, MAT_DARK),
                    (11.4, -176.0, MAT_TRIM),
                    (13.4, -173.0, MAT_COPPER),
                    (0.0,  -135.0, MAT_BRONZE),
                ],
                n_sides=8, rot_deg=22.5, uv_scale=56.0, ao=0.97,
            )


# =============================================================================
# 3. NORTH, SOUTH & EAST KOSSUTH LAJOS TÉR TRANSVERSE RISALIT PAVILIONS
# =============================================================================

def _build_transverse_and_east_risalits(acc: _ParliamentMeshAccumulator) -> None:
    """
    Subsystem 3:
      - Projecting South (Y = 568..618) & North (Y = 1542..1592) Transverse End Risalits
        (X = 2584..2926) with taller mansard/pitched roofs, pointed Gothic West/East end gables,
        and octagonal corner bartizan turrets & tall corner spires (Z up to -148).
      - Grand East Kossuth Lajos tér Ceremonial Entrance Risalit (X = 2902..2965.5, Y = 980..1180)
        with carriage ramp wings, East steps, triple pointed portal arches, steep Gothic gable & pinnacles.
    """
    rx0, rx1 = 2584.0, 2926.0
    z_ris_eave = -232.0
    z_ris_top  = -178.0

    for is_north, (ry0, ry1) in enumerate(((568.0, 615.5), (1544.5, 1592.0))):
        ry_c = 0.5 * (ry0 + ry1)
        out_y_face = "py" if is_north else "ny"
        in_y_face  = "ny" if is_north else "py"
        sy_a = ry0 if is_north else (ry0 - 2.2)
        sy_b = (ry1 + 2.2) if is_north else ry1

        _add_box(acc, rx0, ry0, Z_PODIUM, rx1, ry1, -236.0, MAT_PARL_GOTHIC, faces=("nx", "px", out_y_face, in_y_face), uv_scale=112.0, ao_top=0.96, ao_bot=0.82)
        for zs0, zs1 in ((-334.0, -330.5), (-286.0, -282.5), (-236.0, z_ris_eave)):
            _add_box(acc, rx0 - 2.2, sy_a, zs0, rx1 + 2.2, sy_b, zs1, MAT_TRIM, faces=("nx", "px", out_y_face, "nz", "pz"), uv_scale=56.0, ao_top=0.98)

        # Recessed pointed Gothic window triads on West (-X) and East (+X) end faces
        for side_x, sgn in ((rx0 - 0.1, -1.0), (rx1 + 0.1, 1.0)):
            _add_pointed_arch_bay_x(
                acc, x_wall=side_x, facing_sign=sgn, yc=ry_c, bay_half_w=16.0,
                z_floor=-324.0, z_spring=-268.0, arch_half_span=11.0, arch_rise=16.0, z_bay_top=-242.0,
                arch_ring_thick=2.2, arch_protrude=1.0, recess_depth=3.0,
                mat_spandrel=MAT_STONE, mat_arch=MAT_TRIM, mat_recess=MAT_DARK,
                n_half=2, mullions=2 if sgn < 0 else 1, uv_scale_wall=96.0,
            )

        # Stepped buttresses + pinnacles along outer North/South elevation
        ys_wall = ry1 if is_north else ry0
        ys_sgn  = 1.0 if is_north else -1.0
        for bx in np.linspace(2614.0, 2896.0, 6):
            bx_f = float(bx)
            yb_a, yb_b = min(ys_wall, ys_wall + ys_sgn * 8.0), max(ys_wall, ys_wall + ys_sgn * 8.0)
            _add_box(acc, bx_f - 2.6, yb_a, Z_PODIUM, bx_f + 2.6, yb_b, z_ris_eave + 1.0, MAT_STONE, faces=("nx", "px", out_y_face, "pz"), uv_scale=64.0, ao_top=0.96, ao_bot=0.80)
            _add_crocketed_pinnacle(acc, bx_f, ys_wall + ys_sgn * 4.2, z_ris_eave + 1.0, -196.0, 2.6, n_sides=6)

        # Steep Two-Stage Mansard/Pitched Roof (Terracotta lower steep slope + Copper upper crest)
        z_kn = -198.0
        acc.add_poly(MAT_ROOF,   [(rx0, ry0 - 2.0, z_ris_eave), (rx1, ry0 - 2.0, z_ris_eave), (rx1, ry0 + 11.0, z_kn), (rx0, ry0 + 11.0, z_kn)], uv_scale=80.0, ao=0.96, outward_hint=(0.0, -0.8, 0.6))
        acc.add_poly(MAT_ROOF,   [(rx1, ry1 + 2.0, z_ris_eave), (rx0, ry1 + 2.0, z_ris_eave), (rx0, ry1 - 11.0, z_kn), (rx1, ry1 - 11.0, z_kn)], uv_scale=80.0, ao=0.96, outward_hint=(0.0, 0.8, 0.6))
        acc.add_poly(MAT_COPPER, [(rx0, ry0 + 11.0, z_kn), (rx1, ry0 + 11.0, z_kn), (rx1, ry_c, z_ris_top), (rx0, ry_c, z_ris_top)], uv_scale=80.0, ao=0.98, outward_hint=(0.0, -0.5, 0.85))
        acc.add_poly(MAT_COPPER, [(rx1, ry1 - 11.0, z_kn), (rx0, ry1 - 11.0, z_kn), (rx0, ry_c, z_ris_top), (rx1, ry_c, z_ris_top)], uv_scale=80.0, ao=0.98, outward_hint=(0.0, 0.5, 0.85))
        _add_box(acc, rx0 + 12.0, ry_c - 1.0, z_ris_top, rx1 - 12.0, ry_c + 1.0, z_ris_top + 3.4, MAT_BRONZE, faces=("ny", "py", "pz"), uv_scale=32.0, ao_top=1.0)

        # Pointed Neo-Gothic Stone End Gables on West (-X) & East (+X)
        for gx, sgn in ((rx0 - 0.8, -1.0), (rx1 + 0.8, 1.0)):
            acc.add_poly(MAT_STONE, [(gx, ry0 - 1.5, z_ris_eave), (gx, ry1 + 1.5, z_ris_eave), (gx, ry_c, -173.0)], uv_scale=64.0, ao=0.98, outward_hint=(sgn, 0.0, 0.0))
            _add_crocketed_pinnacle(acc, gx - sgn * 2.0, ry_c, -176.0, -152.0, 2.5, n_sides=6)

        # Octagonal Corner Bartizan Turrets & Tall Corner Spires (6 corner bartizans across North & South risalits!)
        bartizan_corners = [
            (rx0 + 1.0, ry1 - 1.0 if is_north else ry0 + 1.0, -148.0),
            (rx0 + 1.0, ry0 + 1.0 if is_north else ry1 - 1.0, -156.0),
            (rx1 - 1.0, ry1 - 1.0 if is_north else ry0 + 1.0, -152.0),
        ]
        for bcx, bcy, bz_tip in bartizan_corners:
            _add_polygonal_profile(
                acc, bcx, bcy,
                [
                    (2.0,  -344.0, MAT_TRIM),
                    (9.5,  -332.0, MAT_STONE),
                    (9.2,  -225.0, MAT_TRIM),
                    (10.8, -221.5, MAT_TRIM),
                    (8.4,  -217.5, MAT_COPPER),
                    (0.0,  bz_tip, MAT_BRONZE),
                ],
                n_sides=8, rot_deg=22.5, uv_scale=48.0, ao=0.98,
            )

    # --- Grand East Kossuth Lajos tér Ceremonial Entrance Risalit (X = 2902..2965.5, Y = 980..1180) ---
    ex0, ex1 = 2902.0, 2954.0
    ey0, ey1 = 984.0, 1176.0
    _add_box(acc, 2946.0, 980.0, Z_GROUND, 2958.0, 1180.0, Z_PODIUM, MAT_ASHLAR, mats={"pz": MAT_FLAG}, faces=("px", "ny", "py", "pz"), uv_scale=96.0, ao_top=0.96, ao_bot=0.76)
    for is_n_ramp, (ya_r, yb_r) in enumerate(((920.0, 980.0), (1180.0, 1240.0))):
        z_a = -410.5 if not is_n_ramp else Z_PODIUM
        z_b = Z_PODIUM if not is_n_ramp else -410.5
        acc.add_poly(MAT_FLAG,   [(2944.0, ya_r, z_a), (2958.0, ya_r, z_a), (2958.0, yb_r, z_b), (2944.0, yb_r, z_b)], uv_scale=96.0, ao=0.95, outward_hint=(0.0, -0.3 if not is_n_ramp else 0.3, 0.95))
        acc.add_poly(MAT_ASHLAR, [(2958.0, ya_r, Z_GROUND), (2958.0, yb_r, Z_GROUND), (2958.0, yb_r, z_b + 5.0), (2958.0, ya_r, z_a + 5.0)], uv_scale=64.0, ao=0.92, outward_hint=(1.0, 0.0, 0.0))

    for si in range(6):
        sxa = 2965.5 - (si + 1) * (7.5 / 6.0)
        sxb = 2965.5 - si * (7.5 / 6.0)
        sza = -409.0 + si * (33.0 / 6.0)
        szb = -409.0 + (si + 1) * (33.0 / 6.0)
        acc.add_poly(MAT_STONE, [(sxb, 1024.0, sza), (sxb, 1136.0, sza), (sxb, 1136.0, szb), (sxb, 1024.0, szb)], uv_scale=48.0, ao=0.92, outward_hint=(1.0, 0.0, 0.0))
        acc.add_poly(MAT_TRIM,  [(sxa, 1024.0, szb), (sxb, 1024.0, szb), (sxb, 1136.0, szb), (sxa, 1136.0, szb)], uv_scale=48.0, ao=0.97, outward_hint=(0.0, 0.0, 1.0))

    _add_box(acc, ex0, ey0, Z_PODIUM, ex1, ey1, -212.0, MAT_PARL_GOTHIC, faces=("ny", "py"), uv_scale=112.0, ao_top=0.96, ao_bot=0.80)
    for y_ma, y_mb in ((ey0, 1008.0), (1152.0, ey1)):
        acc.add_poly(MAT_STONE, [(ex1, y_ma, Z_PODIUM), (ex1, y_mb, Z_PODIUM), (ex1, y_mb, -212.0), (ex1, y_ma, -212.0)], uv_scale=96.0, ao=0.95, outward_hint=(1.0, 0.0, 0.0))

    for yc_e in (1032.0, 1080.0, 1128.0):
        _add_pointed_arch_bay_x(
            acc, x_wall=ex1, facing_sign=1.0, yc=yc_e, bay_half_w=24.0,
            z_floor=Z_PODIUM, z_spring=-350.0, arch_half_span=15.5, arch_rise=19.0, z_bay_top=-328.0,
            arch_ring_thick=2.8, arch_protrude=1.8, recess_depth=7.5,
            mat_spandrel=MAT_STONE, mat_arch=MAT_TRIM, mat_recess=MAT_DARK,
            n_half=3, uv_scale_wall=96.0,
        )
        _add_pointed_arch_bay_x(
            acc, x_wall=ex1, facing_sign=1.0, yc=yc_e, bay_half_w=24.0,
            z_floor=-322.0, z_spring=-252.0, arch_half_span=14.5, arch_rise=21.0, z_bay_top=-216.0,
            arch_ring_thick=2.6, arch_protrude=1.2, recess_depth=4.5,
            mat_spandrel=MAT_PARL_GOTHIC, mat_arch=MAT_TRIM, mat_recess=MAT_DARK,
            n_half=3, mullions=1, uv_scale_wall=96.0,
        )

    _add_box(acc, ex0, ey0 - 2.0, -328.0, ex1 + 2.5, ey1 + 2.0, -322.0, MAT_TRIM, faces=("px", "ny", "py", "nz", "pz"), uv_scale=56.0, ao_top=0.97)
    _add_box(acc, ex0, ey0 - 2.5, -216.0, ex1 + 3.0, ey1 + 2.5, -210.0, MAT_TRIM, faces=("px", "ny", "py", "nz", "pz"), uv_scale=48.0, ao_top=0.98)

    for yb_e, z_p in ((1006.0, -154.0), (1056.0, -160.0), (1104.0, -160.0), (1154.0, -154.0)):
        _add_stepped_gothic_buttress_x(
            acc, x_wall=ex1, facing_sign=1.0, yc=yb_e, half_w=3.2,
            tiers=[(Z_PODIUM, -326.0, 8.5), (-322.0, -210.0, 6.2)],
            z_pinnacle_tip=z_p, pinnacle_sides=8, mat_body=MAT_STONE, mat_cap=MAT_TRIM,
        )

    acc.add_poly(MAT_STONE, [(ex1 + 1.2, 1002.0, -210.0), (ex1 + 1.2, 1158.0, -210.0), (ex1 + 1.2, PCY, -166.0)], uv_scale=64.0, ao=0.98, outward_hint=(1.0, 0.0, 0.0))
    acc.add_poly(MAT_PARL_DOME, [(ex0, 1002.0, -210.0), (ex1 + 1.2, 1002.0, -210.0), (ex1 + 1.2, PCY, -166.0), (ex0, PCY, -166.0)], uv_scale=80.0, ao=0.96, outward_hint=(0.0, -0.5, 0.85))
    acc.add_poly(MAT_PARL_DOME, [(ex1 + 1.2, 1158.0, -210.0), (ex0, 1158.0, -210.0), (ex0, PCY, -166.0), (ex1 + 1.2, PCY, -166.0)], uv_scale=80.0, ao=0.96, outward_hint=(0.0, 0.5, 0.85))
    _add_crocketed_pinnacle(acc, ex1 - 1.0, PCY, -168.0, -142.0, 3.0, n_sides=8)


# =============================================================================
# 4. CENTRAL CROSSING HALL, WEST DANUBE FŐRIZALIT & TWIN TALL LANCET TOWERS
# =============================================================================

def _build_crossing_forizalit_and_twin_spires(acc: _ParliamentMeshAccumulator) -> None:
    """
    Subsystem 4 (Y = 964..1196):
      - Monumental Central Crossing Hall (X = 2610..2902, Y = 964..1196, Z = -376..-212)
      - Projecting West Danube Főrizalit (X = 2578..2612, Y = 986..1174, Z = -376..-204):
        triple ceremonial pointed portals, triple giant pointed-arch tracery bays
        (recessed dark stained/leaded lancets + 3D stone mullions & pointed archivolts),
        steep crocketed central Gothic gable pediment (Z up to -162) with 3D Rose-Window boss!
      - Twin Tall Neo-Gothic Lancet Towers (cx = 2652.0, cy = 1080 ± 118):
        square buttressed Gothic shafts (Z = -218..-64), 4 miniature corner pinnacle spirelets
        around each spire base (Z = -64..-16), and slender octagonal spires rising to Z = +106!
    """
    cx0, cx1 = 2610.0, 2902.0
    cy0, cy1 = 964.0, 1196.0
    z_cross_eave = -212.0

    _add_box(acc, cx0, cy0, Z_PODIUM, cx1, cy1, -216.5, MAT_PARL_GOTHIC, faces=("nx", "px", "ny", "py"), uv_scale=112.0, ao_top=0.96, ao_bot=0.80)
    _add_box(acc, cx0 - 2.5, cy0 - 2.5, -216.5, cx1 + 2.5, cy1 + 2.5, z_cross_eave, MAT_TRIM, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=56.0, ao_top=0.98)

    in_x0, in_x1 = PCX - 96.0, PCX + 96.0
    in_y0, in_y1 = PCY - 82.0, PCY + 82.0
    acc.add_poly(MAT_PARL_DOME, [(cx0 - 1.5, cy1 + 1.5, z_cross_eave), (cx0 - 1.5, cy0 - 1.5, z_cross_eave), (in_x0, in_y0, -174.0), (in_x0, in_y1, -174.0)], uv_scale=96.0, ao=0.96, outward_hint=(-0.5, 0.0, 0.85))
    acc.add_poly(MAT_PARL_DOME, [(cx1 + 1.5, cy0 - 1.5, z_cross_eave), (cx1 + 1.5, cy1 + 1.5, z_cross_eave), (in_x1, in_y1, -174.0), (in_x1, in_y0, -174.0)], uv_scale=96.0, ao=0.96, outward_hint=(0.5, 0.0, 0.85))
    acc.add_poly(MAT_PARL_DOME, [(cx0 - 1.5, cy0 - 1.5, z_cross_eave), (cx1 + 1.5, cy0 - 1.5, z_cross_eave), (in_x1, in_y0, -174.0), (in_x0, in_y0, -174.0)], uv_scale=96.0, ao=0.96, outward_hint=(0.0, -0.6, 0.8))
    acc.add_poly(MAT_PARL_DOME, [(cx1 + 1.5, cy1 + 1.5, z_cross_eave), (cx0 - 1.5, cy1 + 1.5, z_cross_eave), (in_x0, in_y1, -174.0), (in_x1, in_y1, -174.0)], uv_scale=96.0, ao=0.96, outward_hint=(0.0, 0.6, 0.8))
    _add_box(acc, in_x0, in_y0, -174.0, in_x1, in_y1, -172.0, MAT_STONE, faces=("pz",), uv_scale=96.0, ao_top=0.94)

    # Projecting West Danube Főrizalit
    fx0, fx1 = 2578.0, 2612.0
    fy0, fy1 = 986.0, 1174.0
    _add_box(acc, fx0, fy0, Z_PODIUM, fx1, fy1, -208.0, MAT_STONE, faces=("ny", "py"), uv_scale=96.0, ao_top=0.96, ao_bot=0.82)
    for y_ma, y_mb in ((fy0, 999.0), (1161.0, fy1)):
        acc.add_poly(MAT_STONE, [(fx0, y_mb, Z_PODIUM), (fx0, y_ma, Z_PODIUM), (fx0, y_ma, -208.0), (fx0, y_mb, -208.0)], uv_scale=96.0, ao=0.95, outward_hint=(-1.0, 0.0, 0.0))

    for yc_f in (1026.0, 1080.0, 1134.0):
        _add_pointed_arch_bay_x(
            acc, x_wall=fx0, facing_sign=-1.0, yc=yc_f, bay_half_w=27.0,
            z_floor=Z_PODIUM, z_spring=-351.0, arch_half_span=17.5, arch_rise=17.5, z_bay_top=-330.0,
            arch_ring_thick=3.0, arch_protrude=2.2, recess_depth=8.0,
            mat_spandrel=MAT_STONE, mat_arch=MAT_TRIM, mat_recess=MAT_DARK,
            n_half=4, uv_scale_wall=96.0,
        )
        _add_pointed_arch_bay_x(
            acc, x_wall=fx0, facing_sign=-1.0, yc=yc_f, bay_half_w=27.0,
            z_floor=-324.0, z_spring=-248.0, arch_half_span=17.0, arch_rise=26.5, z_bay_top=-212.0,
            arch_ring_thick=3.0, arch_protrude=1.8, recess_depth=6.0,
            mat_spandrel=MAT_PARL_GOTHIC, mat_arch=MAT_TRIM, mat_recess=MAT_DARK,
            n_half=4, mullions=2, uv_scale_wall=96.0,
        )
        _add_box(acc, fx0 + 1.0, yc_f - 17.0, -278.0, fx0 + 5.8, yc_f + 17.0, -274.5, MAT_TRIM, faces=("nx", "nz", "pz"), uv_scale=32.0, ao_top=0.88)

    _add_box(acc, fx0 - 3.0, fy0 - 2.0, -330.0, fx1, fy1 + 2.0, -324.0, MAT_TRIM, faces=("nx", "ny", "py", "nz", "pz"), uv_scale=56.0, ao_top=0.98)
    _add_box(acc, fx0 - 3.4, fy0 - 2.6, -212.0, fx1, fy1 + 2.6, -204.0, MAT_TRIM, faces=("nx", "ny", "py", "nz", "pz"), uv_scale=48.0, ao_top=0.99)

    for yb_f, z_pf in ((998.0, -148.0), (1053.0, -156.0), (1107.0, -156.0), (1162.0, -148.0)):
        _add_stepped_gothic_buttress_x(
            acc, x_wall=fx0, facing_sign=-1.0, yc=yb_f, half_w=3.4,
            tiers=[(Z_PODIUM, -328.0, 9.5), (-324.0, -266.0, 7.6), (-266.0, -204.0, 5.8)],
            z_pinnacle_tip=z_pf, pinnacle_sides=8, mat_body=MAT_STONE, mat_cap=MAT_TRIM,
        )

    # Steep Crocketed Central Gothic Gable Pediment + 12-Sided 3D Rose-Window Boss Relief
    gx_f = fx0 - 1.2
    acc.add_poly(MAT_STONE, [(gx_f, 1160.0, -204.0), (gx_f, 1000.0, -204.0), (gx_f, PCY, -162.0)], uv_scale=64.0, ao=0.98, outward_hint=(-1.0, 0.0, 0.0))
    acc.add_poly(MAT_PARL_DOME, [(gx_f, 1000.0, -204.0), (cx0 + 18.0, 1000.0, -204.0), (cx0 + 18.0, PCY, -162.0), (gx_f, PCY, -162.0)], uv_scale=80.0, ao=0.96, outward_hint=(0.0, -0.5, 0.86))
    acc.add_poly(MAT_PARL_DOME, [(cx0 + 18.0, 1160.0, -204.0), (gx_f, 1160.0, -204.0), (gx_f, PCY, -162.0), (cx0 + 18.0, PCY, -162.0)], uv_scale=80.0, ao=0.96, outward_hint=(0.0, 0.5, 0.86))

    for y_side in (-1.0, 1.0):
        for ci in range(1, 5):
            ft = ci / 5.0
            cy_cr = PCY + y_side * 80.0 * (1.0 - ft)
            cz_cr = -204.0 + 42.0 * ft
            _add_box(acc, gx_f - 2.0, cy_cr - 1.4, cz_cr, gx_f + 0.5, cy_cr + 1.4, cz_cr + 3.5, MAT_TRIM, faces=("nx", "ny", "py", "pz"), uv_scale=24.0, ao_top=1.0)
    _add_crocketed_pinnacle(acc, gx_f + 1.2, PCY, -164.0, -138.0, 3.2, n_sides=8)

    rz_c = -187.5
    n_rose = 12
    r_outer, r_inner = 11.5, 8.6
    for k in range(n_rose):
        a0 = 2.0 * math.pi * k / n_rose
        a1 = 2.0 * math.pi * (k + 1) / n_rose
        yi0, zi0 = PCY + r_inner * math.cos(a0), rz_c + r_inner * math.sin(a0)
        yi1, zi1 = PCY + r_inner * math.cos(a1), rz_c + r_inner * math.sin(a1)
        yo0, zo0 = PCY + r_outer * math.cos(a0), rz_c + r_outer * math.sin(a0)
        yo1, zo1 = PCY + r_outer * math.cos(a1), rz_c + r_outer * math.sin(a1)
        acc.add_poly(MAT_DARK, [(gx_f - 0.6, PCY, rz_c), (gx_f - 0.6, yi1, zi1), (gx_f - 0.6, yi0, zi0)], uv_scale=32.0, ao=0.46, outward_hint=(-1.0, 0.0, 0.0))
        acc.add_poly(MAT_TRIM, [(gx_f - 2.2, yi0, zi0), (gx_f - 2.2, yi1, zi1), (gx_f - 2.2, yo1, zo1), (gx_f - 2.2, yo0, zo0)], uv_scale=24.0, ao=0.99, outward_hint=(-1.0, 0.0, 0.0))
        acc.add_poly(MAT_TRIM, [(gx_f - 2.2, yo0, zo0), (gx_f, yo0, zo0), (gx_f, yo1, zo1), (gx_f - 2.2, yo1, zo1)], uv_scale=24.0, ao=0.95, outward_hint=(0.0, math.cos(0.5 * (a0 + a1)), math.sin(0.5 * (a0 + a1))))
    _add_box(acc, gx_f - 2.6, PCY - 2.2, rz_c - 2.2, gx_f - 0.6, PCY + 2.2, rz_c + 2.2, MAT_TRIM, faces=("nx", "ny", "py", "nz", "pz"), uv_scale=24.0, ao_top=1.0)

    # Twin Tall Neo-Gothic Lancet Towers (cx = pcx - 108 = 2652.0, cy = pcy ± 118 = 962 & 1198)
    tx = PCX - 108.0
    hw_t = 16.5
    for ty in (PCY - 118.0, PCY + 118.0):
        _add_box(acc, tx - hw_t, ty - hw_t, -218.0, tx + hw_t, ty + hw_t, -162.0, MAT_STONE, faces=("nx", "px", "ny", "py"), uv_scale=80.0, ao_top=0.96, ao_bot=0.84)
        _add_box(acc, tx - hw_t - 1.6, ty - hw_t - 1.6, -162.0, tx + hw_t + 1.6, ty + hw_t + 1.6, -158.0, MAT_TRIM, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, ao_top=0.98)

        _add_box(acc, tx - hw_t, ty - hw_t, -158.0, tx + hw_t, ty + hw_t, -150.0, MAT_STONE, faces=("nx", "px", "ny", "py"), uv_scale=64.0, ao_top=0.96)
        _add_box(acc, tx - hw_t, ty - hw_t, -76.0,  tx + hw_t, ty + hw_t, -68.0,  MAT_STONE, faces=("nx", "px", "ny", "py"), uv_scale=64.0, ao_top=0.97)
        _add_box(acc, tx - hw_t + 3.2, ty - hw_t + 3.2, -150.0, tx + hw_t - 3.2, ty + hw_t - 3.2, -76.0, MAT_DARK, faces=("nx", "px", "ny", "py"), uv_scale=48.0, ao_top=0.45, ao_bot=0.38)
        for sx_c in (-1.0, 1.0):
            for sy_c in (-1.0, 1.0):
                px0 = tx + sx_c * (hw_t - 2.6) - 2.6
                py0 = ty + sy_c * (hw_t - 2.6) - 2.6
                _add_box(acc, px0, py0, -150.0, px0 + 5.2, py0 + 5.2, -76.0, MAT_STONE, faces=("nx", "px", "ny", "py"), uv_scale=48.0, ao_top=0.96)
                bx_a = tx + sx_c * (hw_t + 1.8) - 2.0
                by_a = ty + sy_c * (hw_t + 1.8) - 2.0
                _add_box(acc, bx_a, by_a, -218.0, bx_a + 4.0, by_a + 4.0, -68.0, MAT_TRIM, faces=("nx", "px", "ny", "py", "pz"), uv_scale=48.0, ao_top=0.98, ao_bot=0.86)
        _add_box(acc, tx - hw_t - 0.3, ty - 1.4, -150.0, tx - hw_t + 3.2, ty + 1.4, -76.0, MAT_TRIM, faces=("nx", "ny", "py"), uv_scale=32.0, ao_top=0.94)
        _add_box(acc, tx + hw_t - 3.2, ty - 1.4, -150.0, tx + hw_t + 0.3, ty + 1.4, -76.0, MAT_TRIM, faces=("px", "ny", "py"), uv_scale=32.0, ao_top=0.94)
        _add_box(acc, tx - 1.4, ty - hw_t - 0.3, -150.0, tx + 1.4, ty - hw_t + 3.2, -76.0, MAT_TRIM, faces=("ny", "nx", "px"), uv_scale=32.0, ao_top=0.94)
        _add_box(acc, tx - 1.4, ty + hw_t - 3.2, -150.0, tx + 1.4, ty + hw_t + 0.3, -76.0, MAT_TRIM, faces=("py", "nx", "px"), uv_scale=32.0, ao_top=0.94)

        _add_box(acc, tx - hw_t - 2.4, ty - hw_t - 2.4, -68.0, tx + hw_t + 2.4, ty + hw_t + 2.4, -64.0, MAT_TRIM, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=48.0, ao_top=0.99)

        gw = 11.5
        acc.add_poly(MAT_TRIM, [(tx - hw_t - 0.6, ty + gw, -64.0), (tx - hw_t - 0.6, ty - gw, -64.0), (tx - hw_t + 3.5, ty, -42.0)], uv_scale=32.0, ao=0.99, outward_hint=(-1.0, 0.0, 0.2))
        acc.add_poly(MAT_TRIM, [(tx + hw_t + 0.6, ty - gw, -64.0), (tx + hw_t + 0.6, ty + gw, -64.0), (tx + hw_t - 3.5, ty, -42.0)], uv_scale=32.0, ao=0.99, outward_hint=(1.0, 0.0, 0.2))
        acc.add_poly(MAT_TRIM, [(tx - gw, ty - hw_t - 0.6, -64.0), (tx + gw, ty - hw_t - 0.6, -64.0), (tx, ty - hw_t + 3.5, -42.0)], uv_scale=32.0, ao=0.99, outward_hint=(0.0, -1.0, 0.2))
        acc.add_poly(MAT_TRIM, [(tx + gw, ty + hw_t + 0.6, -64.0), (tx - gw, ty + hw_t + 0.6, -64.0), (tx, ty + hw_t - 3.5, -42.0)], uv_scale=32.0, ao=0.99, outward_hint=(0.0, 1.0, 0.2))

        for sx_c in (-1.0, 1.0):
            for sy_c in (-1.0, 1.0):
                _add_crocketed_pinnacle(
                    acc, tx + sx_c * 15.8, ty + sy_c * 15.8,
                    z_base=-64.0, z_tip=-16.0, r_base=3.8,
                    mat_shaft=MAT_STONE, mat_spire=MAT_TRIM, n_sides=6, extra_crocket=False,
                )

        _add_polygonal_profile(
            acc, tx, ty,
            [
                (14.6, -64.0, MAT_STONE),
                (13.0, -46.0, MAT_COPPER),
                (10.5, -16.0, MAT_TRIM),
                (9.6,  -12.5, MAT_COPPER),
                (7.1,   24.0, MAT_TRIM),
                (6.4,   27.5, MAT_COPPER),
                (3.8,   64.0, MAT_TRIM),
                (3.2,   67.0, MAT_COPPER),
                (1.1,   96.0, MAT_BRONZE),
                (2.3,   98.5, MAT_BRONZE),
                (0.9,  100.8, MAT_BRONZE),
                (0.0,  106.0, MAT_BRONZE),
            ],
            n_sides=8, rot_deg=22.5, uv_scale=48.0, ao=0.99,
        )


# =============================================================================
# 5. ICONIC 16-SIDED NEO-GOTHIC CENTRAL DOME, FLYING BUTTRESSES & LANTERN FLECHE
# =============================================================================

def _dome_radius_at_z(z: float) -> tuple[float, float]:
    """Steindl Imre's pointed Neo-Gothic parabolic dome shell: Z = -68 (R = 94) -> Z = +96 (R = 18)."""
    z0, z1 = -68.0, 96.0
    hz = z1 - z0
    t = max(0.0, min(1.0, (z - z0) / hz))
    u = max(1e-5, 1.0 - (t ** 1.52))
    r = 18.0 + 76.0 * (u ** 0.80)
    if t <= 1e-4:
        dr_dz = 0.0
    else:
        dr_dt = 76.0 * 0.80 * (u ** -0.20) * (-1.52 * (t ** 0.52))
        dr_dz = dr_dt / hz
    return r, dr_dz


def _add_flying_buttress_16(acc: _ParliamentMeshAccumulator, ang: float) -> None:
    """
    One of the 16 radial Gothic tambour buttress units:
      - Outer radial stone buttress pier (R = 108..121, Z = -196..-118)
      - Tall crocketed octagonal tambour pinnacle at R = 114.2 (Z = -118..-42)
      - 3D curved stone flying buttress leaping inward from (R = 109.5, Z = -128)
        to the tambour wall rib at (R = 95.8, Z = -91), plus vertical spandrel strut!
    """
    ca, sa = math.cos(ang), math.sin(ang)
    tx, ty = -sa, ca

    def rpt(r: float, lat: float, z: float) -> tuple[float, float, float]:
        return (PCX + r * ca + lat * tx, PCY + r * sa + lat * ty, z)

    hw = 3.5
    for zb, zt, r_in, r_out in ((-196.0, -156.0, 108.0, 121.5), (-156.0, -118.0, 108.0, 119.5)):
        zw = zt - 3.2
        acc.add_poly(MAT_STONE, [rpt(r_out, -hw, zb), rpt(r_out, hw, zb), rpt(r_out, hw, zw), rpt(r_out, -hw, zw)], uv_scale=56.0, ao=0.97, outward_hint=(ca, sa, 0.0))
        if zt > -152.0:
            zb_in = max(zb, -152.0)
            acc.add_poly(MAT_STONE, [rpt(r_in, hw, zb_in), rpt(r_in, -hw, zb_in), rpt(r_in, -hw, zw), rpt(r_in, hw, zw)], uv_scale=56.0, ao=0.86, outward_hint=(-ca, -sa, 0.0))
        acc.add_poly(MAT_STONE, [rpt(r_in, -hw, zb), rpt(r_out, -hw, zb), rpt(r_out, -hw, zw), rpt(r_in, -hw, zw)], uv_scale=56.0, ao=0.94, outward_hint=(-tx, -ty, 0.0))
        acc.add_poly(MAT_STONE, [rpt(r_out, hw, zb), rpt(r_in, hw, zb), rpt(r_in, hw, zw), rpt(r_out, hw, zw)], uv_scale=56.0, ao=0.94, outward_hint=(tx, ty, 0.0))
        r_next = 119.5 if zt < -130.0 else 118.5
        acc.add_poly(MAT_TRIM, [rpt(r_out, -hw - 0.3, zw), rpt(r_out, hw + 0.3, zw), rpt(r_next, hw + 0.3, zt), rpt(r_next, -hw - 0.3, zt)], uv_scale=48.0, ao=0.99, outward_hint=(ca * 0.5, sa * 0.5, 0.85))
        if zt >= -120.0:
            acc.add_poly(MAT_TRIM, [rpt(r_in, -hw, zt), rpt(r_next, -hw, zt), rpt(r_next, hw, zt), rpt(r_in, hw, zt)], uv_scale=48.0, ao=0.98, outward_hint=(0.0, 0.0, 1.0))

    _add_crocketed_pinnacle(
        acc, PCX + 114.2 * ca, PCY + 114.2 * sa,
        z_base=-118.0, z_tip=-42.0, r_base=4.5,
        mat_shaft=MAT_STONE, mat_spire=MAT_TRIM, n_sides=8, extra_crocket=True,
    )

    n_arc = 4
    fw = 2.1
    r_start, r_end = 109.5, 95.8
    z_bot_s, z_bot_e = -130.0, -95.0
    for i in range(n_arc):
        u0 = i / n_arc
        u1 = (i + 1) / n_arc
        r0 = r_start + (r_end - r_start) * u0
        r1 = r_start + (r_end - r_start) * u1
        zb0 = z_bot_s + (z_bot_e - z_bot_s) * math.sin(0.5 * math.pi * u0)
        zb1 = z_bot_s + (z_bot_e - z_bot_s) * math.sin(0.5 * math.pi * u1)
        zt0 = zb0 + 6.4 - 1.2 * u0
        zt1 = zb1 + 6.4 - 1.2 * u1

        acc.add_poly(MAT_TRIM,  [rpt(r0, -fw, zt0), rpt(r0, fw, zt0), rpt(r1, fw, zt1), rpt(r1, -fw, zt1)], uv_scale=48.0, ao=0.98, outward_hint=(ca * 0.6, sa * 0.6, 0.8))
        acc.add_poly(MAT_STONE, [rpt(r0, fw, zb0), rpt(r0, -fw, zb0), rpt(r1, -fw, zb1), rpt(r1, fw, zb1)], uv_scale=48.0, ao=0.72, outward_hint=(-ca * 0.6, -sa * 0.6, -0.8))
        acc.add_poly(MAT_STONE, [rpt(r0, -fw, zb0), rpt(r1, -fw, zb1), rpt(r1, -fw, zt1), rpt(r0, -fw, zt0)], uv_scale=48.0, ao=0.94, outward_hint=(-tx, -ty, 0.0))
        acc.add_poly(MAT_STONE, [rpt(r1, fw, zb1), rpt(r0, fw, zb0), rpt(r0, fw, zt0), rpt(r1, fw, zt1)], uv_scale=48.0, ao=0.94, outward_hint=(tx, ty, 0.0))

    _add_polygonal_profile(
        acc, PCX + 102.6 * ca, PCY + 102.6 * sa,
        [(1.5, -152.0, MAT_TRIM), (1.4, -108.5, MAT_TRIM)],
        n_sides=4, rot_deg=math.degrees(ang) + 45.0, uv_scale=32.0, ao=0.88,
    )


def _build_hexadecagonal_dome_and_lantern(acc: _ParliamentMeshAccumulator) -> None:
    """
    Subsystem 5 (Z = -212 .. +178):
      - 16-sided lower transition plinth (Z = -212..-152, R ≈ 108)
      - 16 outer Gothic buttress piers + 16 crocketed tambour pinnacles + 16 3D flying buttresses
      - 16-faceted lancet tambour drum (Z = -152..-68) + 16 engaged column ribs + 16 pointed gablets
      - 32-segment smooth parabolic dome shell (budavar_parl_dome) + 16 crisp 3D protruding meridian ribs
        + two staggered rings of 8 miniature Gothic dormer lucarne spirelets
      - Openwork 16-sided Neo-Gothic lantern, bronze crown gallery, copper fleche & finial at Z = +178!
    """
    n16 = 16
    angs16 = [2.0 * math.pi * k / n16 for k in range(n16)]

    # 1. Hexadecagonal Lower Transition Plinth (Z = -212 .. -152)
    _add_polygonal_profile(
        acc, PCX, PCY,
        [
            (110.0, -212.0, MAT_STONE),
            (106.5, -156.5, MAT_STONE),
            (109.5, -154.0, MAT_TRIM),
            (108.5, -152.0, MAT_TRIM),
        ],
        n_sides=16, rot_deg=0.0, uv_scale=96.0, ao=0.95, cap_top=True,
    )

    # 2. 16 Outer Buttress Piers + 16 Crocketed Tambour Pinnacles + 16 Curved Flying Buttresses
    for ang in angs16:
        _add_flying_buttress_16(acc, ang)

    # 3. 16-Faceted Lancet Tambour Drum + 16 Engaged Column Ribs + 16 Pointed Gablets
    r_drum = 91.2
    for k in range(n16):
        a0 = angs16[k]
        a1 = angs16[(k + 1) % n16]
        am = 0.5 * (a0 + a1) if k + 1 < n16 else 0.5 * (a0 + 2.0 * math.pi)
        cm, sm = math.cos(am), math.sin(am)
        out_f = (cm, sm, 0.0)

        p_l = (PCX + r_drum * math.cos(a0), PCY + r_drum * math.sin(a0))
        p_r = (PCX + r_drum * math.cos(a1), PCY + r_drum * math.sin(a1))
        p_m = (0.5 * (p_l[0] + p_r[0]), 0.5 * (p_l[1] + p_r[1]))

        for zb, zt, mat_b, ao_b in (
            (-152.0, -143.0, MAT_STONE,       0.88),
            (-143.0, -114.0, MAT_DARK,        0.44),
            (-114.0, -106.0, MAT_PARL_GOTHIC, 0.90),
            (-106.0,  -75.5, MAT_DARK,        0.44),
            ( -75.5,  -68.0, MAT_STONE,       0.94),
        ):
            acc.add_poly(mat_b, [(p_l[0], p_l[1], zb), (p_r[0], p_r[1], zb), (p_r[0], p_r[1], zt), (p_l[0], p_l[1], zt)], uv_scale=72.0, ao=ao_b, outward_hint=out_f)

        # Slender 3D central limestone mullion on each tambour facet
        tx, ty = -sm, cm
        for m_sgn, m_out in ((-1.0, (-tx, -ty, 0.0)), (1.0, (tx, ty, 0.0))):
            ml_in  = (p_m[0] + m_sgn * 1.1 * tx, p_m[1] + m_sgn * 1.1 * ty)
            ml_out = (ml_in[0] + 2.0 * cm, ml_in[1] + 2.0 * sm)
            acc.add_poly(MAT_TRIM, [(ml_in[0], ml_in[1], -143.0), (ml_out[0], ml_out[1], -143.0), (ml_out[0], ml_out[1], -75.5), (ml_in[0], ml_in[1], -75.5)], uv_scale=32.0, ao=0.90, outward_hint=m_out)
        ml0 = (p_m[0] - 1.1 * tx + 2.0 * cm, p_m[1] - 1.1 * ty + 2.0 * sm)
        ml1 = (p_m[0] + 1.1 * tx + 2.0 * cm, p_m[1] + 1.1 * ty + 2.0 * sm)
        acc.add_poly(MAT_TRIM, [(ml0[0], ml0[1], -143.0), (ml1[0], ml1[1], -143.0), (ml1[0], ml1[1], -75.5), (ml0[0], ml0[1], -75.5)], uv_scale=32.0, ao=0.96, outward_hint=out_f)

        # 3D Pointed Gothic Triangular Gablet over each of the 16 Tambour Facets (Z = -70 .. -53.5)
        g_l = (p_l[0] + 4.2 * cm, p_l[1] + 4.2 * sm, -70.0)
        g_r = (p_r[0] + 4.2 * cm, p_r[1] + 4.2 * sm, -70.0)
        g_tip_f = (p_m[0] + 5.8 * cm, p_m[1] + 5.8 * sm, -53.5)
        g_tip_b = (p_m[0] - 1.0 * cm, p_m[1] - 1.0 * sm, -53.5)
        acc.add_poly(MAT_TRIM,   [g_l, g_r, g_tip_f], uv_scale=32.0, ao=0.99, outward_hint=(cm, sm, 0.15))
        acc.add_poly(MAT_COPPER, [g_l, g_tip_f, g_tip_b, (p_l[0] - 1.0 * cm, p_l[1] - 1.0 * sm, -70.0)], uv_scale=32.0, ao=0.95, outward_hint=(-tx * 0.7, -ty * 0.7, 0.7))
        acc.add_poly(MAT_COPPER, [g_r, (p_r[0] - 1.0 * cm, p_r[1] - 1.0 * sm, -70.0), g_tip_b, g_tip_f], uv_scale=32.0, ao=0.95, outward_hint=(tx * 0.7, ty * 0.7, 0.7))

        # 16 Projecting Engaged Stone Column/Buttress Ribs at every tambour corner (R = 90.2 .. 97.2)
        ck, sk = math.cos(a0), math.sin(a0)
        tkx, tky = -sk, ck
        rw = 2.6
        r_ri, r_ro = 90.2, 97.2
        c_il = (PCX + r_ri * ck - rw * tkx, PCY + r_ri * sk - rw * tky)
        c_ir = (PCX + r_ri * ck + rw * tkx, PCY + r_ri * sk + rw * tky)
        c_ol = (PCX + r_ro * ck - rw * tkx, PCY + r_ro * sk - rw * tky)
        c_or = (PCX + r_ro * ck + rw * tkx, PCY + r_ro * sk + rw * tky)
        acc.add_poly(MAT_STONE, [(c_ol[0], c_ol[1], -152.0), (c_or[0], c_or[1], -152.0), (c_or[0], c_or[1], -68.0), (c_ol[0], c_ol[1], -68.0)], uv_scale=56.0, ao=0.97, outward_hint=(ck, sk, 0.0))
        acc.add_poly(MAT_STONE, [(c_il[0], c_il[1], -152.0), (c_ol[0], c_ol[1], -152.0), (c_ol[0], c_ol[1], -68.0), (c_il[0], c_il[1], -68.0)], uv_scale=56.0, ao=0.92, outward_hint=(-tkx, -tky, 0.0))
        acc.add_poly(MAT_STONE, [(c_or[0], c_or[1], -152.0), (c_ir[0], c_ir[1], -152.0), (c_ir[0], c_ir[1], -68.0), (c_or[0], c_or[1], -68.0)], uv_scale=56.0, ao=0.92, outward_hint=(tkx, tky, 0.0))
        _add_polygonal_profile(
            acc, PCX + 95.8 * ck, PCY + 95.8 * sk,
            [(2.4, -68.0, MAT_TRIM), (0.0, -49.0, MAT_TRIM)],
            n_sides=4, rot_deg=math.degrees(a0) + 45.0, uv_scale=32.0, ao=0.99,
        )

    _add_polygonal_profile(
        acc, PCX, PCY,
        [(92.0, -70.5, MAT_TRIM), (97.6, -69.0, MAT_TRIM), (93.8, -67.5, MAT_TRIM)],
        n_sides=16, rot_deg=0.0, uv_scale=64.0, ao=0.98,
    )

    # 4. 32-Segment Smooth Pointed Parabolic Dome Shell (Z = -68 .. +96, budavar_parl_dome)
    n_seg_dome = 32
    n_ring_dome = 11
    zs_dome = np.linspace(-68.0, 96.0, n_ring_dome)
    phis_dome = np.linspace(0.0, 2.0 * math.pi, n_seg_dome + 1)

    d_pos, d_nrm, d_uv, d_ao = [], [], [], []
    arc_len = 0.0
    prev_rz: Optional[tuple[float, float]] = None

    for j, zv in enumerate(zs_dome):
        zf = float(zv)
        rv, dr_dz = _dome_radius_at_z(zf)
        if prev_rz is not None:
            arc_len += math.hypot(rv - prev_rz[0], zf - prev_rz[1])
        prev_rz = (rv, zf)
        mn_r, mn_z = 1.0, -dr_dz
        mn_l = math.hypot(mn_r, mn_z)
        mn_r /= mn_l
        mn_z /= mn_l
        ao_ring = 0.92 + 0.08 * (j / (n_ring_dome - 1))

        for k in range(n_seg_dome + 1):
            ph = float(phis_dome[k])
            cp, sp = math.cos(ph), math.sin(ph)
            d_pos.append((PCX + rv * cp, PCY + rv * sp, zf))
            d_nrm.append((mn_r * cp, mn_r * sp, mn_z))
            d_uv.append((68.0 * ph / 96.0, -arc_len / 96.0))
            d_ao.append(ao_ring)

    d_tris = []
    stride = n_seg_dome + 1
    for j in range(n_ring_dome - 1):
        for k in range(n_seg_dome):
            v00 = j * stride + k
            v01 = v00 + 1
            v10 = (j + 1) * stride + k
            v11 = v10 + 1
            d_tris.append((v00, v01, v11))
            d_tris.append((v00, v11, v10))

    acc.add_raw_smooth_patch(
        MAT_PARL_DOME,
        positions=np.asarray(d_pos, dtype=np.float32),
        normals=np.asarray(d_nrm, dtype=np.float32),
        uvs=np.asarray(d_uv, dtype=np.float32),
        ao=np.asarray(d_ao, dtype=np.float32),
        tris=np.asarray(d_tris, dtype=np.int32),
    )

    # 5. 16 Crisp 3D Protruding Meridian Dome Ribs (ΔR = +2.8u, width ~4.2u -> 2.0u, Z = -68 .. +96)
    for ang in angs16:
        ca, sa = math.cos(ang), math.sin(ang)
        tx, ty = -sa, ca
        for j in range(n_ring_dome - 1):
            z0 = float(zs_dome[j])
            z1 = float(zs_dome[j + 1])
            r0_in, _ = _dome_radius_at_z(z0)
            r1_in, _ = _dome_radius_at_z(z1)
            ri0, ro0 = r0_in - 0.5, r0_in + 2.85
            ri1, ro1 = r1_in - 0.5, r1_in + 2.65
            hw0 = 1.0 + 1.15 * (r0_in / 94.0)
            hw1 = 1.0 + 1.15 * (r1_in / 94.0)

            def rb(r: float, lat: float, z: float) -> tuple[float, float, float]:
                return (PCX + r * ca + lat * tx, PCY + r * sa + lat * ty, z)

            acc.add_poly(MAT_COPPER, [rb(ro0, -hw0 * 0.72, z0), rb(ro0, hw0 * 0.72, z0), rb(ro1, hw1 * 0.72, z1), rb(ro1, -hw1 * 0.72, z1)], uv_scale=48.0, ao=1.0, outward_hint=(ca, sa, 0.35))
            acc.add_poly(MAT_TRIM,   [rb(ri0, -hw0, z0), rb(ro0, -hw0 * 0.72, z0), rb(ro1, -hw1 * 0.72, z1), rb(ri1, -hw1, z1)], uv_scale=48.0, ao=0.96, outward_hint=(-tx, -ty, 0.15))
            acc.add_poly(MAT_TRIM,   [rb(ro0, hw0 * 0.72, z0), rb(ri0, hw0, z0), rb(ri1, hw1, z1), rb(ro1, hw1 * 0.72, z1)], uv_scale=48.0, ao=0.96, outward_hint=(tx, ty, 0.15))

    # 6. Two Staggered Rings of 8 Miniature Gothic Dormer Lucarne Spirelets on the Dome Facets
    for facet_off, zd_bot, zd_eave, zd_peak, hw_d, r_proj in (
        (0.5, -36.0, -20.0, -10.5, 3.6, 5.2),
        (1.5,   4.0,  17.0,  25.0, 2.9, 4.4),
    ):
        r_at_bot, _ = _dome_radius_at_z(zd_bot)
        r_at_top, _ = _dome_radius_at_z(zd_eave)
        r_front = r_at_bot + r_proj
        r_back  = min(r_at_top, r_at_bot) - 3.5
        for m_i in range(8):
            ang_d = 2.0 * math.pi * (2 * m_i + facet_off) / 16.0
            ca, sa = math.cos(ang_d), math.sin(ang_d)
            tx, ty = -sa, ca

            def dp(r: float, lat: float, z: float) -> tuple[float, float, float]:
                return (PCX + r * ca + lat * tx, PCY + r * sa + lat * ty, z)

            acc.add_poly(MAT_DARK,   [dp(r_front, -hw_d, zd_bot), dp(r_front, hw_d, zd_bot), dp(r_front, hw_d, zd_eave), dp(r_front, -hw_d, zd_eave)], uv_scale=24.0, ao=0.45, outward_hint=(ca, sa, 0.0))
            acc.add_poly(MAT_TRIM,   [dp(r_back, -hw_d, zd_bot), dp(r_front, -hw_d, zd_bot), dp(r_front, -hw_d, zd_eave), dp(r_back, -hw_d, zd_eave)], uv_scale=32.0, ao=0.96, outward_hint=(-tx, -ty, 0.0))
            acc.add_poly(MAT_TRIM,   [dp(r_front, hw_d, zd_bot), dp(r_back, hw_d, zd_bot), dp(r_back, hw_d, zd_eave), dp(r_front, hw_d, zd_eave)], uv_scale=32.0, ao=0.96, outward_hint=(tx, ty, 0.0))
            acc.add_poly(MAT_TRIM,   [dp(r_front, -hw_d - 0.4, zd_eave), dp(r_front, hw_d + 0.4, zd_eave), dp(r_front, 0.0, zd_peak)], uv_scale=24.0, ao=1.0, outward_hint=(ca, sa, 0.1))
            acc.add_poly(MAT_COPPER, [dp(r_back, -hw_d - 0.4, zd_eave), dp(r_front + 0.5, -hw_d - 0.4, zd_eave), dp(r_front + 0.5, 0.0, zd_peak), dp(r_back, 0.0, zd_peak)], uv_scale=32.0, ao=0.97, outward_hint=(-tx * 0.7, -ty * 0.7, 0.7))
            acc.add_poly(MAT_COPPER, [dp(r_front + 0.5, hw_d + 0.4, zd_eave), dp(r_back, hw_d + 0.4, zd_eave), dp(r_back, 0.0, zd_peak), dp(r_front + 0.5, 0.0, zd_peak)], uv_scale=32.0, ao=0.97, outward_hint=(tx * 0.7, ty * 0.7, 0.7))
            _add_polygonal_profile(
                acc, PCX + (r_front - 0.4) * ca, PCY + (r_front - 0.4) * sa,
                [(0.95, zd_peak - 0.4, MAT_BRONZE), (0.0, zd_peak + 8.5, MAT_BRONZE)],
                n_sides=3, rot_deg=math.degrees(ang_d), uv_scale=24.0, ao=1.0,
            )

    # 7. Openwork 16-Sided Neo-Gothic Lantern, Bronze Crown Gallery & Spire Finial (Z = +96 .. +178)
    _add_polygonal_profile(
        acc, PCX, PCY,
        [
            (18.6,  95.5, MAT_TRIM),
            (21.4,  97.8, MAT_TRIM),
            (21.4, 100.2, MAT_BRONZE),
            (18.5, 102.2, MAT_TRIM),
        ],
        n_sides=16, rot_deg=0.0, uv_scale=48.0, ao=0.99, cap_top=True,
    )
    _add_polygonal_profile(
        acc, PCX, PCY,
        [(10.8, 102.2, MAT_DARK), (10.4, 126.5, MAT_DARK), (15.6, 128.5, MAT_TRIM)],
        n_sides=16, rot_deg=0.0, uv_scale=48.0, ao=0.48,
    )

    for m_l in range(8):
        ang_c = 2.0 * math.pi * m_l / 8.0
        cc, sc = math.cos(ang_c), math.sin(ang_c)
        _add_polygonal_profile(
            acc, PCX + 15.8 * cc, PCY + 15.8 * sc,
            [(1.55, 102.2, MAT_TRIM), (1.35, 123.5, MAT_TRIM), (1.85, 125.0, MAT_BRONZE)],
            n_sides=6, rot_deg=math.degrees(ang_c), uv_scale=24.0, ao=0.98,
        )
        _add_polygonal_profile(
            acc, PCX + 16.4 * cc, PCY + 16.4 * sc,
            [(1.9, 125.0, MAT_TRIM), (0.0, 141.0, MAT_BRONZE)],
            n_sides=5, rot_deg=math.degrees(ang_c), uv_scale=24.0, ao=1.0,
        )
        ang_n = 2.0 * math.pi * (m_l + 1) / 8.0
        ang_m = 0.5 * (ang_c + ang_n)
        cm, sm = math.cos(ang_m), math.sin(ang_m)
        p0 = (PCX + 15.8 * cc, PCY + 15.8 * sc, 123.0)
        p1 = (PCX + 15.8 * math.cos(ang_n), PCY + 15.8 * math.sin(ang_n), 123.0)
        pt = (PCX + 16.2 * cm, PCY + 16.2 * sm, 133.0)
        acc.add_poly(MAT_TRIM, [p0, p1, pt], uv_scale=24.0, ao=1.0, outward_hint=(cm, sm, 0.2))

    _add_polygonal_profile(
        acc, PCX, PCY,
        [
            (14.8, 127.0, MAT_TRIM),
            (13.2, 130.0, MAT_COPPER),
            (9.2,  143.0, MAT_BRONZE),
            (8.4,  146.0, MAT_COPPER),
            (5.0,  158.0, MAT_BRONZE),
            (4.2,  160.6, MAT_COPPER),
            (1.3,  168.0, MAT_BRONZE),
            (2.8,  170.2, MAT_BRONZE),
            (1.2,  172.4, MAT_BRONZE),
            (0.0,  178.0, MAT_BRONZE),
        ],
        n_sides=12, rot_deg=0.0, uv_scale=36.0, ao=1.0,
    )
    _add_box(acc, PCX - 0.7, PCY - 4.4, 173.8, PCX + 0.7, PCY + 4.4, 175.1, MAT_BRONZE, faces=("nx", "px", "ny", "py", "nz", "pz"), uv_scale=16.0, ao_top=1.0)
    _add_box(acc, PCX - 4.4, PCY - 0.7, 173.8, PCX - 0.7, PCY + 0.7, 175.1, MAT_BRONZE, faces=("nx", "ny", "py", "nz", "pz"), uv_scale=16.0, ao_top=1.0)
    _add_box(acc, PCX + 0.7, PCY - 0.7, 173.8, PCX + 4.4, PCY + 0.7, 175.1, MAT_BRONZE, faces=("px", "ny", "py", "nz", "pz"), uv_scale=16.0, ao_top=1.0)


# =============================================================================
# PUBLIC ENTRY POINT
# =============================================================================

def build_detailed_parliament(m: CoD2MapBuilder) -> None:
    """
    Emits Steindl Imre's 1902 Neo-Gothic Hungarian Parliament (Országház) into `m.smooth_meshes`
    at (pcx = 2760.0, pcy = 1080.0, Z = -412.0 .. +178.0).
    """
    acc = _ParliamentMeshAccumulator(sector_id=m.current_sector)
    _build_podium_and_riverfront_stairs(acc)
    _build_chamber_wings(acc)
    _build_transverse_and_east_risalits(acc)
    _build_crossing_forizalit_and_twin_spires(acc)
    _build_hexadecagonal_dome_and_lantern(acc)
    acc.emit_to(m)


if __name__ == "__main__":
    builder = CoD2MapBuilder("mp_budavar_parl_test")
    build_detailed_parliament(builder)
    tot_v = sum(sm.positions.shape[0] for sm in builder.smooth_meshes)
    tot_t = sum(sm.tris.shape[0] for sm in builder.smooth_meshes)
    print(f"Parliament SmoothMeshes: {len(builder.smooth_meshes)}, Verts: {tot_v}, Tris: {tot_t}")
