#!/usr/bin/python3
"""
Full-Spectrum Call of Duty 2 (Patch 1.3) QA, Zero-Z-Fight, Texture/IWi v5,
5-Gametype Playability, Engine Runtime-Blocker & UX/UI Audit Suite
for mp_budavar (zzz_mp_budavar.iwd + mp_budavar.map + budavar_3d_preview.html).
"""

import os
import re
import sys
import json
import math
import struct
import zipfile
import subprocess
from collections import defaultdict

PROJECT_DIR  = "/home/antigravity/cod2_budavar"
STAGING_DIR  = os.path.join(PROJECT_DIR, "iwd_staging")
MAP_PATH     = os.path.join(PROJECT_DIR, "map_source", "mp_budavar.map")
BSP_PATH     = os.path.join(STAGING_DIR, "maps", "mp", "mp_budavar.d3dbsp")
IWD_PATH     = os.path.join(PROJECT_DIR, "zzz_mp_budavar.iwd")
REF_LISTS    = os.path.join(PROJECT_DIR, "reference_data", "cod2_lists")
PREVIEW_HTML = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_3d_preview.html"

sys.path.insert(0, os.path.join(PROJECT_DIR, "tools"))
from budavar_world_builder import build_mp_budavar
from d3dbsp_compiler import infer_material_flags


def load_json_name_set(path: str, key_hint: str = "") -> set[str]:
    raw = json.load(open(path, "r", encoding="utf-8"))
    if isinstance(raw, dict):
        for v in raw.values():
            if isinstance(v, list):
                raw = v
                break
    out = set()
    for item in raw:
        if isinstance(item, str):
            out.add(item)
        elif isinstance(item, dict):
            for k in ("name", "file", "path", key_hint):
                if k and k in item:
                    out.add(item[k])
                    break
    return out


def audit_zero_z_fighting(m, upgraded_sectors=(0, 1, 2, 3, 4, 5, 6)):
    """Checks ALL rendered faces on identical planes + normals for overlapping 2D projections."""
    upgraded_set = set(upgraded_sectors)
    upgraded_errors = []
    legacy_errors = []
    sector_z_counts = defaultdict(int)
    plane_buckets = defaultdict(list)

    for idx, f in enumerate(m.faces):
        nx, ny, nz = f.normal
        v0 = f.verts[0]
        dist = nx * v0[0] + ny * v0[1] + nz * v0[2]
        key = (int(round(nx * 1000)), int(round(ny * 1000)), int(round(nz * 1000)), int(round(dist * 20)))
        anx, any_, anz = abs(nx), abs(ny), abs(nz)
        if anx >= any_ and anx >= anz:
            us = [v[1] for v in f.verts]
            vs = [v[2] for v in f.verts]
        elif any_ >= anx and any_ >= anz:
            us = [v[0] for v in f.verts]
            vs = [v[2] for v in f.verts]
        else:
            us = [v[0] for v in f.verts]
            vs = [v[1] for v in f.verts]
        umin, umax = min(us), max(us)
        vmin, vmax = min(vs), max(vs)
        if (umax - umin) < 1e-3 or (vmax - vmin) < 1e-3:
            continue
        plane_buckets[key].append((idx, f.sector_id, f.material, umin, umax, vmin, vmax, f.verts[0]))

    eps = 0.05
    for key, flist in plane_buckets.items():
        n = len(flist)
        if n < 2:
            continue
        for i in range(n):
            idx1, sec1, mat1, u0_a, u1_a, v0_a, v1_a, p_a = flist[i]
            for j in range(i + 1, n):
                idx2, sec2, mat2, u0_b, u1_b, v0_b, v1_b, p_b = flist[j]
                ou = min(u1_a, u1_b) - max(u0_a, u0_b)
                ov = min(v1_a, v1_b) - max(v0_a, v0_b)
                if ou > eps and ov > eps:
                    f1_v = m.faces[idx1].verts
                    f2_v = m.faces[idx2].verts
                    if len(f1_v) == 3 and len(f2_v) == 3:
                        continue
                    msg = (
                        f"Z-FIGHT [S{sec1}/S{sec2}] plane {key}: face#{idx1}({mat1} [{u0_a:.1f}..{u1_a:.1f}, {v0_a:.1f}..{v1_a:.1f}]) "
                        f"vs face#{idx2}({mat2} [{u0_b:.1f}..{u1_b:.1f}, {v0_b:.1f}..{v1_b:.1f}]) near {p_a}"
                    )
                    if sec1 == sec2:
                        sector_z_counts[sec1] += 1
                    else:
                        sector_z_counts[sec1] += 1
                        sector_z_counts[sec2] += 1
                    if sec1 in upgraded_set or sec2 in upgraded_set:
                        upgraded_errors.append(msg)
                    else:
                        legacy_errors.append(msg)
    return upgraded_errors, legacy_errors, dict(sector_z_counts)


def audit_textures_and_materials(m) -> tuple[list[str], dict]:
    """Deep audit of 100% self-contained budavar_* materials, retail Image_LoadDxtc mip walk, bcn decode, and BSP vertex UVs/normals/triangles."""
    import numpy as np
    from PIL import Image

    errors = []
    allowed_tools = {"caulk", "nodraw", "clip", "clip_player", "clip_missile", "trigger", "ladder", "sky_toujane"}

    custom_mat_dir = os.path.join(STAGING_DIR, "materials")
    custom_iwi_dir = os.path.join(STAGING_DIR, "images")
    custom_mats = set(os.listdir(custom_mat_dir)) if os.path.isdir(custom_mat_dir) else set()
    custom_iwis = set(os.listdir(custom_iwi_dir)) if os.path.isdir(custom_iwi_dir) else set()

    used_mats = set()
    for b in m.world_brushes:
        used_mats.update(b.materials.values())
        for _, _, bm in b.bevel_planes:
            used_mats.add(bm)
    for _, sbrushes in m.submodels:
        for sb in sbrushes:
            used_mats.update(sb.materials.values())
    for f in m.faces:
        used_mats.add(f.material)
    for sm in getattr(m, "smooth_meshes", []):
        used_mats.add(sm.material)

    # Zero External Brush Material Gate: every brush/face material MUST be either allowed tool/sky or packaged custom budavar_*
    for mat in sorted(used_mats):
        if mat in allowed_tools:
            continue
        if not mat.startswith("budavar_") or mat not in custom_mats:
            errors.append(f"EXTERNAL/UNVERIFIED BRUSH MATERIAL '{mat}': not in packaged iwd_staging/materials/budavar_* (risks $default numbered grid)!")

    # Verify every custom binary material + exact embedded name + matching .iwi + retail phong_blend spec on vistas
    for cmat in sorted(custom_mats):
        mp = os.path.join(custom_mat_dir, cmat)
        blob = open(mp, "rb").read()
        if len(blob) < 88:
            errors.append(f"CORRUPT CUSTOM MATERIAL '{cmat}': too short ({len(blob)} bytes)")
            continue
        mat_name_ofs = struct.unpack_from("<I", blob, 0)[0]
        if mat_name_ofs >= len(blob):
            errors.append(f"CORRUPT CUSTOM MATERIAL '{cmat}': bad name offset {mat_name_ofs}")
            continue
        end_nul = blob.find(b"\x00", mat_name_ofs)
        embedded_name = blob[mat_name_ofs:end_nul].decode("ascii", errors="replace")
        if embedded_name != cmat:
            errors.append(f"MATERIAL NAME MISMATCH: file '{cmat}' embeds '{embedded_name}'")
        if f"{cmat}.iwi" not in custom_iwis:
            errors.append(f"MISSING IWI FOR CUSTOM MATERIAL '{cmat}': expected images/{cmat}.iwi")
        if cmat.startswith("budavar_vista_"):
            gf, sk = struct.unpack_from("<BB", blob, 0x0C)
            u0, u1, tf, unk18 = struct.unpack_from("<BBHI", blob, 0x14)
            sb0, sb1 = struct.unpack_from("<II", blob, 0x2C)
            if b"phong_blend\x00" not in blob or (gf, sk) != (3, 28) or (u0, u1, tf, unk18) != (0, 2, 32, 4) or (sb0, sb1) != (0x28128965, 0x00000004):
                errors.append(
                    f"VISTA PHONG_BLEND SPEC MISMATCH in '{cmat}': gf/sk={(gf,sk)}, +0x14={(u0,u1,tf,unk18)}, stateBits={(hex(sb0),hex(sb1))}"
                )

    # Verify EVERY .iwi v5 binary in iwd_staging/images/ via exact Retail Image_LoadDxtc mip walk + bcn pixel decode!
    iwi_summary = []
    for iwi_fn in sorted(custom_iwis):
        ip = os.path.join(custom_iwi_dir, iwi_fn)
        ib = open(ip, "rb").read()
        if len(ib) < 28:
            errors.append(f"IWI TOO SHORT: {iwi_fn}")
            continue
        magic, ver, fmt, flags, w, h, depth, m0, m1, m2, m3 = struct.unpack_from("<3sBBBHHHIIII", ib, 0)
        if magic != b"IWi" or ver != 5 or fmt != 13:
            errors.append(f"BAD IWI HEADER in {iwi_fn}: magic={magic} ver={ver} fmt={fmt} (expected IWi v5 DXT5=13)")
        if (w & (w - 1)) != 0 or (h & (h - 1)) != 0 or w < 4 or h < 4 or w > 2048 or h > 2048:
            errors.append(f"BAD IWI DIMENSIONS in {iwi_fn}: {w}x{h}")
        if m0 != len(ib):
            errors.append(f"BAD IWI MIP[0] SIZE in {iwi_fn}: mip0={m0} != filesize={len(ib)}")

        if flags & 2:
            top_len = max(1, w // 4) * max(1, h // 4) * 16
            exp_total = 28 + top_len
        else:
            cw, ch = w, h
            level_sizes = []
            while True:
                sz = max(1, (cw + 3) // 4) * max(1, (ch + 3) // 4) * 16
                level_sizes.append(sz)
                if cw == 1 and ch == 1:
                    break
                cw = max(1, cw // 2)
                ch = max(1, ch // 2)
            # Retail Image_LoadDxtc reads from smallest mip -> largest mip at cumulative end offsets
            cur = 28
            end_by_lvl = {}
            for lvl_rev, sz in enumerate(reversed(level_sizes)):
                orig_lvl = len(level_sizes) - 1 - lvl_rev
                cur += sz
                end_by_lvl[orig_lvl] = cur
            exp_total = cur
            top_len = level_sizes[0]
            if (m0, m1, m2, m3) != (end_by_lvl[0], end_by_lvl.get(1, m0), end_by_lvl.get(2, m1), end_by_lvl.get(3, m2)):
                errors.append(f"BAD RETAIL MIP OFFSETS in {iwi_fn}: header={(m0,m1,m2,m3)} vs expected={(end_by_lvl[0], end_by_lvl.get(1, m0), end_by_lvl.get(2, m1), end_by_lvl.get(3, m2))}")
        if len(ib) != exp_total:
            errors.append(f"IWI MIP CHAIN SIZE MISMATCH in {iwi_fn}: actual={len(ib)} vs expected={exp_total}")
        else:
            try:
                dec = Image.frombytes("RGBA", (w, h), ib[-top_len:], "bcn", (3,))
                arr = np.asarray(dec, dtype=np.float32)
                px_std = float(np.std(arr[:, :, :3]))
                if px_std <= 1.0:
                    errors.append(f"DECODED IWI IMAGE IS FLAT/BLANK in {iwi_fn}: std={px_std:.2f}")
                if iwi_fn.startswith("budavar_vista_"):
                    top_alpha = float(np.mean(arr[:8, :, 3]))
                    bot_alpha = float(np.mean(arr[-16:, :, 3]))
                    if top_alpha > 2.0 or bot_alpha < 252.0:
                        errors.append(f"VISTA ALPHA DISSOLVE DEFECT in {iwi_fn}: top_alpha={top_alpha:.2f} (expected ~0), bot_alpha={bot_alpha:.2f} (expected ~255)")
            except Exception as exc:
                errors.append(f"DXT5 BCN DECODE FAILED in {iwi_fn}: {exc}")
        iwi_summary.append(f"{iwi_fn}({w}x{h})")

    # Verify BSP lump directory offsets (retail CoD2 1.3 R_GetLumpElemCount requires fileofs >= 4 even when len == 0!)
    bsp = open(BSP_PATH, "rb").read()
    for l_idx in range(39):
        ll, lo = struct.unpack_from("<II", bsp, 8 + l_idx * 8)
        if lo < 4 or lo + ll > len(bsp) or (lo % 4) != 0:
            errors.append(f"FUNNY LUMP OFFSET on lump {l_idx}: len={ll}, ofs={lo}, filesize={len(bsp)}")
    m_len, m_ofs   = struct.unpack_from("<II", bsp, 8 + 0 * 8)  # LUMP_MATERIALS = 0
    lg_len, lg_ofs = struct.unpack_from("<II", bsp, 8 + 2 * 8)  # LUMP_LIGHTGRIDENTRIES = 2
    lc_len, lc_ofs = struct.unpack_from("<II", bsp, 8 + 3 * 8)  # LUMP_LIGHTGRIDCOLORS = 3
    v_len, v_ofs   = struct.unpack_from("<II", bsp, 8 + 8 * 8)  # LUMP_DRAWVERTS = 8
    i_len, i_ofs   = struct.unpack_from("<II", bsp, 8 + 9 * 8)  # LUMP_DRAWINDICES = 9
    s_len, s_ofs   = struct.unpack_from("<II", bsp, 8 + 7 * 8)  # LUMP_TRIANGLES = 7
    n_mats = m_len // 72
    bsp_mat_names = []
    for mi in range(n_mats):
        raw_nm = bsp[m_ofs + mi * 72:m_ofs + mi * 72 + 64]
        bm = raw_nm.split(b"\x00", 1)[0].decode("ascii", errors="replace")
        bsp_mat_names.append(bm)
        if bm not in allowed_tools and (not bm.startswith("budavar_") or bm not in custom_mats):
            errors.append(f"BSP LUMP_MATERIALS CONTAINS EXTERNAL/UNVERIFIED MATERIAL '{bm}'!")

    n_verts = v_len // 68
    n_soups = s_len // 16

    bad_uv = 0
    bad_lmap = 0
    bad_nrm = 0
    bad_tb = 0
    verts_xyz = []
    verts_nrm = []
    for vi in range(n_verts):
        vals = struct.unpack_from("<3f3f4B2f2f3f3f", bsp, v_ofs + vi * 68)
        verts_xyz.append((vals[0], vals[1], vals[2]))
        nx, ny, nz = vals[3], vals[4], vals[5]
        verts_nrm.append((nx, ny, nz))
        u, v, lu, lv = vals[10], vals[11], vals[12], vals[13]
        tx, ty, tz = vals[14], vals[15], vals[16]
        bx, by, bz = vals[17], vals[18], vals[19]
        if not (math.isfinite(u) and math.isfinite(v) and abs(u) < 512.0 and abs(v) < 512.0):
            bad_uv += 1
        if not (math.isfinite(lu) and math.isfinite(lv) and 0.0 <= lu <= 1.0 and 0.0 <= lv <= 1.0):
            bad_lmap += 1
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
        if abs(nlen - 1.0) > 0.02:
            bad_nrm += 1
        tlen = math.sqrt(tx * tx + ty * ty + tz * tz)
        blen = math.sqrt(bx * bx + by * by + bz * bz)
        if abs(tlen - 1.0) > 0.03 or abs(blen - 1.0) > 0.03 or abs(tx * nx + ty * ny + tz * nz) > 0.05 or abs(bx * nx + by * ny + bz * nz) > 0.05:
            bad_tb += 1

    degen_tris = 0
    ccw_tris = 0
    bad_lmap_none = 0
    bad_short_idx = 0
    vista_radii = []
    max_world_3d_r = 0.0
    for si in range(n_soups):
        mid, lid, fv, vc, ic, fi = struct.unpack_from("<HHIHHI", bsp, s_ofs + si * 16)
        mname = bsp_mat_names[mid] if mid < len(bsp_mat_names) else ""
        if lid == 31 and not mname.startswith("sky_"):
            bad_lmap_none += 1
        if ic > 32767:
            bad_short_idx += 1
        is_sky = mname.startswith("sky_")
        is_vista = mname.startswith("budavar_vista_")
        for vi_local in range(vc):
            vx, vy, vz = verts_xyz[fv + vi_local]
            rr = math.hypot(vx, vy)
            if is_vista:
                vista_radii.append(rr)
            elif not is_sky and vz > -440.0 and rr > max_world_3d_r:
                # (geometry below the ring's bottom edge Z=-440, e.g. the sealed valley floor, can never be seen past it)
                max_world_3d_r = rr
        for ti in range(0, ic, 3):
            i0, i1, i2 = struct.unpack_from("<3H", bsp, i_ofs + (fi + ti) * 2)
            p0 = verts_xyz[fv + i0]
            p1 = verts_xyz[fv + i1]
            p2 = verts_xyz[fv + i2]
            n0 = verts_nrm[fv + i0]
            e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
            e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
            cx = e1[1] * e2[2] - e1[2] * e2[1]
            cy = e1[2] * e2[0] - e1[0] * e2[2]
            cz = e1[0] * e2[1] - e1[1] * e2[0]
            if (cx * cx + cy * cy + cz * cz) < 1e-4:
                degen_tris += 1
            elif (cx * n0[0] + cy * n0[1] + cz * n0[2]) >= 0.0:
                ccw_tris += 1
    if vista_radii:
        min_vista_r = min(vista_radii)
        if max_world_3d_r >= min_vista_r - 2.0:
            errors.append(f"3D GEOMETRY PIERCES HORIZON RING: max_3d_radius={max_world_3d_r:.1f} >= horizon_min_r={min_vista_r:.1f}!")

    # Verify LightGrid (Lump 2 & Lump 3)
    n_lg_entries = lg_len // 8
    n_lg_colors = lc_len // 24
    if n_lg_entries == 0 or n_lg_colors == 0 or (lg_len % 8) != 0 or (lc_len % 24) != 0:
        errors.append(f"INVALID LIGHTGRID: entries={n_lg_entries} (len={lg_len}), colors={n_lg_colors} (len={lc_len})")
    else:
        prev_sort = -1
        lg_unsorted = 0
        lg_bad_col = 0
        lg_bad_bit1 = 0
        for ei in range(n_lg_entries):
            k_val, low_val, _, col_val = struct.unpack_from("<IBBH", bsp, lg_ofs + ei * 8)
            if low_val & 2:
                lg_bad_bit1 += 1
            if col_val >= n_lg_colors:
                lg_bad_col += 1
            sort_k = (k_val << 8) | (low_val & 0xFE)
            if sort_k <= prev_sort:
                lg_unsorted += 1
            prev_sort = sort_k
        if lg_unsorted:
            errors.append(f"LIGHTGRID NOT STRICTLY SORTED: {lg_unsorted} out-of-order entries!")
        if lg_bad_col:
            errors.append(f"LIGHTGRID COLOR INDEX OUT OF BOUNDS: {lg_bad_col} entries!")
        if lg_bad_bit1:
            errors.append(f"LIGHTGRID BIT 1 NON-ZERO: {lg_bad_bit1} entries!")

    if bad_uv:
        errors.append(f"VERTEX UV DEFECTS: {bad_uv} vertices have extreme/NaN texCoords")
    if bad_lmap:
        errors.append(f"LIGHTMAP UV DEFECTS: {bad_lmap} vertices outside [0,1]")
    if bad_nrm:
        errors.append(f"NORMAL VECTOR DEFECTS: {bad_nrm} vertices non-unit length")
    if bad_tb:
        errors.append(f"TANGENT/BINORMAL DEFECTS: {bad_tb} vertices non-unit or non-orthogonal to normal")
    if degen_tris:
        errors.append(f"DEGENERATE TRIANGLES: {degen_tris} zero-area triangles in LUMP_DRAWINDICES")
    if ccw_tris:
        errors.append(f"REVERSED WINDING BUG: {ccw_tris} CCW triangles in LUMP_DRAWINDICES (CoD2 1.3 requires 100% CW!)")
    if bad_lmap_none:
        errors.append(f"LIGHTMAP_NONE ON PHONG_REPLACE: {bad_lmap_none} non-sky/non-water surfaces use lid=31!")
    if bad_short_idx:
        errors.append(f"SIGNED SHORT OVERFLOW: {bad_short_idx} surfaces have indexCount > 32767!")

    return errors, {
        "used_materials": len(used_mats),
        "custom_materials": len(custom_mats),
        "custom_iwis": len(custom_iwis),
        "verified_vertices": n_verts,
        "degen_tris": degen_tris,
        "ccw_tris": ccw_tris,
        "lightgrid_entries": n_lg_entries,
        "lightgrid_colors": n_lg_colors,
    }


def _build_solid_tester(m):
    solid_brushes = []
    for b in m.world_brushes:
        if b.non_colliding:
            continue
        cflags = infer_material_flags(b.materials["pz"])[1]
        if cflags & (0x00000001 | 0x00010000):
            solid_brushes.append(b)

    def brush_hits_box(b, bx0, by0, bz0, bx1, by1, bz1) -> bool:
        if bx1 <= b.mins[0] or bx0 >= b.maxs[0]:
            return False
        if by1 <= b.mins[1] or by0 >= b.maxs[1]:
            return False
        if bz1 <= b.mins[2] or bz0 >= b.maxs[2]:
            return False
        for (pnx, pny, pnz), pdist, _ in b.bevel_planes:
            cx = bx0 if pnx >= 0 else bx1
            cy = by0 if pny >= 0 else by1
            cz = bz0 if pnz >= 0 else bz1
            if pnx * cx + pny * cy + pnz * cz >= pdist - 0.05:
                return False
        return True

    def hits(bx0, by0, bz0, bx1, by1, bz1):
        return [b for b in solid_brushes if brush_hits_box(b, bx0, by0, bz0, bx1, by1, bz1)]

    return hits


def audit_playability_and_spawns(m) -> tuple[list[str], dict]:
    """Audits all 76 spawns, HQ radios, SD Bombzones A/B, CTF flags, intermission camera & doorway clearance."""
    errors = []
    hits = _build_solid_tester(m)

    spawn_classes = {
        "mp_dm_spawn": 0,
        "mp_tdm_spawn": 0,
        "mp_sd_spawn_attacker": 0,
        "mp_sd_spawn_defender": 0,
        "mp_ctf_spawn_allied": 0,
        "mp_ctf_spawn_axis": 0,
    }
    spawns_by_class = defaultdict(list)

    for ent in m.entities:
        cn = ent.get("classname", "")
        if cn in spawn_classes:
            spawn_classes[cn] += 1
            ox, oy, oz = map(float, ent["origin"].split())
            spawns_by_class[cn].append((ox, oy, oz))
            hit_any = hits(ox - 15.5, oy - 15.5, oz + 1.0, ox + 15.5, oy + 15.5, oz + 70.0)
            if hit_any:
                errors.append(f"STUCK SPAWN: {cn} at {(ox, oy, oz)} hits brush {hit_any[0].mins}..{hit_any[0].maxs}")
            floor_any = hits(ox - 12.0, oy - 12.0, oz - 10.0, ox + 12.0, oy + 12.0, oz + 0.5)
            if not floor_any:
                errors.append(f"FLOATING SPAWN: {cn} at {(ox, oy, oz)} has no floor within 10u below!")

    # Same-class telefrag overlap (< 34u)
    for cn, pts in spawns_by_class.items():
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                d = math.dist(pts[i], pts[j])
                if d < 34.0:
                    errors.append(f"TELEFRAG SPAWN OVERLAP in {cn}: {pts[i]} vs {pts[j]} (dist={d:.1f}u < 34u)")

    # Intermission camera clearance
    intermissions = [e for e in m.entities if e.get("classname") == "mp_global_intermission"]
    if len(intermissions) < 1:
        errors.append("MISSING mp_global_intermission entity!")
    else:
        ix, iy, iz = map(float, intermissions[0]["origin"].split())
        if hits(ix - 8.0, iy - 8.0, iz - 8.0, ix + 8.0, iy + 8.0, iz + 8.0):
            errors.append(f"OBSTRUCTED INTERMISSION CAMERA at {(ix, iy, iz)}!")

    # HQ Radios clearance (parsed directly from maps/mp/mp_budavar.gsc level.radio[i] — stock CoD2 1.3 pattern!)
    main_gsc_path = os.path.join(STAGING_DIR, "maps", "mp", "mp_budavar.gsc")
    gsc_txt = open(main_gsc_path, "r", encoding="utf-8").read()
    radio_coords = [
        (float(a), float(b), float(c))
        for a, b, c in re.findall(r'level\.radio\[\d+\]\s*=\s*spawn\(\s*"script_model"\s*,\s*\(\s*([^,]+),\s*([^,]+),\s*([^)]+)\)\s*\)', gsc_txt)
    ]
    if len(radio_coords) < 5:
        errors.append(f"HQ RADIOS < 5 in mp_budavar.gsc: found {len(radio_coords)}")
    for idx_r, (rx, ry, rz) in enumerate(radio_coords):
        rhit = hits(rx - 14.0, ry - 14.0, rz + 2.0, rx + 14.0, ry + 14.0, rz + 40.0)
        if rhit:
            errors.append(f"OBSTRUCTED HQ RADIO #{idx_r} at {(rx, ry, rz)} swallowed by brush {rhit[0].mins}..{rhit[0].maxs}")
        rfloor = hits(rx - 10.0, ry - 10.0, rz - 6.0, rx + 10.0, ry + 10.0, rz + 1.0)
        if not rfloor:
            errors.append(f"FLOATING HQ RADIO #{idx_r} at {(rx, ry, rz)}!")

    # Check CTF flag capsules (allied_flag & axis_flag) are unobstructed & walkable
    sub_names = []
    for kv, sbs in m.submodels:
        tn = kv.get("targetname", "")
        sub_names.append(tn)
        if tn in ("allied_flag", "axis_flag"):
            fx, fy, fz = map(float, kv["origin"].split())
            fhit = hits(fx - 15.0, fy - 15.0, fz + 2.0, fx + 15.0, fy + 15.0, fz + 70.0)
            if fhit:
                errors.append(f"OBSTRUCTED CTF FLAG '{tn}' at {(fx, fy, fz)} hits {fhit[0].mins}..{fhit[0].maxs}")

    if sub_names.count("bombzone") < 2 or "bombtrigger" not in sub_names:
        errors.append(f"INCOMPLETE SD TRIGGERS: {sub_names}")
    if "allied_flag" not in sub_names or "axis_flag" not in sub_names:
        errors.append(f"INCOMPLETE CTF FLAGS: {sub_names}")

    # Check key playable building doorway corridors (player capsule 32x32x72 must pass cleanly!)
    key_doorways = [
        ("Bastion Main Tower West Portal", (592.0, 1176.0, 66.0)),
        ("Bastion Main Tower South Portal", (684.0, 1072.0, 66.0)),
        ("Bastion Tower -> Upper Cloister Exit", (872.0, 1056.0, 210.0)),
        ("Matthias Church Mária-kapu Portal", (-340.0, 848.0, 66.0)),
        ("Matthias Church South Vestry Portal", (-440.0, 580.0, 66.0)),
        ("Burgher House West Kapualj Portal", (-176.0, -48.0, 4.0)),
        ("Burgher House East Arcade Portal", (224.0, -48.0, 4.0)),
        ("Habsburg Gate Central Lane", (32.0, -462.0, 2.0)),
        ("Palace St. Stephen Hall North Portal", (-656.0, -688.0, 2.0)),
        ("Palace St. Stephen Hall East Portal N", (-276.0, -872.0, 2.0)),
        ("Palace St. Stephen Hall East Portal S", (-276.0, -1112.0, 2.0)),
        ("Palace Stöckl Stair -> Loggia Entry", (-268.0, -828.0, 142.0)),
        ("Kazamata Mid Cellar Tunnel Entry", (-458.0, -64.0, -126.0)),
    ]
    for dname, (dx, dy, dz) in key_doorways:
        dhit = hits(dx - 15.5, dy - 15.5, dz, dx + 15.5, dy + 15.5, dz + 70.0)
        if dhit:
            errors.append(f"BLOCKED DOORWAY '{dname}' at {(dx, dy, dz)} hits brush {dhit[0].mins}..{dhit[0].maxs}")

    # Simulate CoD2 1.3 PM_StepSlideMove (32x32x72 standing hull, STEPSIZE=18.0u) UP & DOWN all 14 staircases
    # plus verify sub-terrain Z=-128..-16 East of X=-224 is hermetically sealed!
    def find_floor_z(px: float, py: float, z_hint: float, h_box: float = 72.0):
        # Find highest standable Z in [z_hint - 20 .. z_hint + 18.0] where [z + 0.25 .. z + h_box] is clear
        best_z = None
        for dz_i in range(36, -42, -1):
            zt = z_hint + dz_i * 0.5
            if not hits(px - 15.5, py - 15.5, zt + 0.25, px + 15.5, py + 15.5, zt + h_box):
                if hits(px - 15.5, py - 15.5, zt - 1.5, px + 15.5, py + 15.5, zt + 0.25):
                    best_z = zt
                    break
        return best_z

    def sim_walk_path(waypoints: list[tuple[float, float, float]]) -> tuple[bool, str]:
        sx, sy, sz0 = waypoints[0]
        cur_z = find_floor_z(sx, sy, sz0)
        if cur_z is None:
            return False, f"start {(sx, sy, sz0)} obstructed or floating"
        cx, cy = sx, sy
        for tx, ty, tz_exp in waypoints[1:]:
            dist = math.hypot(tx - cx, ty - cy)
            steps = max(1, int(math.ceil(dist / 2.0)))
            for s in range(1, steps + 1):
                nx = cx + (tx - cx) * (s / steps)
                ny = cy + (ty - cy) * (s / steps)
                nz = find_floor_z(nx, ny, cur_z)
                if nz is None or (nz - cur_z) > 18.01 or (cur_z - nz) > 20.0:
                    return False, f"blocked at ({nx:.1f}, {ny:.1f}, z={cur_z:.1f} -> {nz})"
                cur_z = nz
            cx, cy = tx, ty
        if abs(cur_z - waypoints[-1][2]) > 14.0:
            return False, f"wrong final Z={cur_z:.1f} (expected {waypoints[-1][2]:.1f})"
        return True, "ok"

    stair_paths = [
        ("S1_Baroque_Int",     [(-168.0, 96.0, 2.0), (-168.0, 160.0, 2.0), (76.0, 160.0, 128.0)]),
        ("S2_Schulek_W",       [(330.0, 356.0, 0.0), (330.0, 572.0, 64.0)]),
        ("S2_Schulek_E",       [(502.0, 356.0, 0.0), (502.0, 572.0, 64.0)]),
        ("S2_West_Square",     [(-64.0, 388.0, 0.0), (-64.0, 572.0, 64.0)]),
        ("S2_Main_Tower_Int",  [(628.0, 1212.0, 64.0), (628.0, 1280.0, 64.0), (892.0, 1280.0, 208.0)]),
        ("S3_South_Vestry",    [(-440.0, 404.0, 0.0), (-440.0, 584.0, 64.0)]),
        ("S3_Oratory_Int",     [(-932.0, 696.0, 64.0), (-932.0, 632.0, 64.0), (-716.0, 632.0, 176.0)]),
        ("S4_Turul_North",     [(800.0, 376.0, 0.0), (800.0, 228.0, 40.0)]),
        ("S4_Turul_West",      [(564.0, -64.0, 0.0), (700.0, -64.0, 40.0)]),
        ("S5_Palace_Int",      [(-952.0, -1160.0, 0.0), (-952.0, -1248.0, 0.0), (-648.0, -1248.0, 140.0)]),
        ("S5_Stockl_Ext",      [(-216.0, -608.0, 0.0), (-216.0, -844.0, 140.0)]),
        ("S6_Kazamata_North",  [(-624.0, 326.0, -128.0), (-624.0, 516.0, 0.0), (-560.0, 516.0, 0.0)]),
        ("S6_Kazamata_Mid",    [(-460.0, -64.0, -128.0), (-252.0, -64.0, 0.0)]),
        ("S6_Kazamata_South",  [(-624.0, -404.0, -128.0), (-624.0, -636.0, 0.0)]),
    ]
    stairs_passed = 0
    for sname, wps in stair_paths:
        ok_up, msg_up = sim_walk_path(wps)
        ok_dn, msg_dn = sim_walk_path(list(reversed(wps)))
        if not ok_up:
            errors.append(f"STAIR WALK-UP FAILED on '{sname}': {msg_up}")
        if not ok_dn:
            errors.append(f"STAIR WALK-DOWN FAILED on '{sname}': {msg_dn}")
        if ok_up and ok_dn:
            stairs_passed += 1

    # Verify sub-terrain escape seal at X=-240, Y=-64, Z=-126..-78 (must hit solid sealing wall!)
    if not hits(-278.0, -100.0, -124.0, -226.0, -28.0, -20.0):
        errors.append("UNSEALED SUB-TERRAIN ESCAPE WALL at S6_Kazamata_Mid (X=-280..-224, Z=-128..-16)!")

    # Verify CoD2 1.3 (jump_height=39.0u) Ledge, Railing, Balustrade, Parapet & Cover Jumpability across Sectors 1-6
    def standable_at(px: float, py: float, z_exp: float, h_box: float = 72.0):
        for dz_i in range(16, -17, -1):
            zt = z_exp + dz_i * 0.5
            if not hits(px - 15.5, py - 15.5, zt + 0.25, px + 15.5, py + 15.5, zt + h_box):
                if hits(px - 15.5, py - 15.5, zt - 1.5, px + 15.5, py + 15.5, zt + 0.25):
                    return zt
        return None

    jump_targets = [
        ("S1_Balcony_North_Railing",     (  32.0,   240.0, 128.0), (  32.0,   274.0, 164.0), 72.0),
        ("S1_Stairwell_2F_Balustrade",   ( -48.0,    96.0, 128.0), ( -48.0,   126.0, 158.0), 72.0),
        ("S1_Cafe_Pharmacy_Counter",     (  96.0,  -160.0,   2.0), ( 152.0,  -160.0,  38.0), 72.0),
        ("S1_Street_Crate01",            (-360.0,   112.0,   0.0), (-360.0,   160.0,  36.0), 72.0),
        ("S1_Kubelwagen_Hood",           ( 456.0,   -40.0,   0.0), ( 456.0,    12.0,  34.0), 72.0),
        ("S1_Kubelwagen_Hood_To_Top",    ( 456.0,    12.0,  34.0), ( 456.0,    64.0,  58.0), 72.0),
        ("S2_South_Terrace_Balustrade",  ( 140.0,   592.0,  64.0), ( 140.0,   554.0, 100.0), 72.0),
        ("S2_East_Danube_Parapet",       ( 896.0,   800.0,  64.0), ( 942.0,   800.0, 100.0), 50.0),
        ("S2_North_Curtain_Embrasure",   ( 278.0,  1280.0,  64.0), ( 278.0,  1322.0, 100.0), 50.0),
        ("S2_Upper_Cloister_West_Bal",   ( 840.0,   800.0, 208.0), ( 800.0,   800.0, 244.0), 72.0),
        ("S2_Upper_Cloister_East_Par",   ( 904.0,   786.0, 208.0), ( 942.0,   786.0, 244.0), 72.0),
        ("S2_Tower_2F_Stair_Balustrade", ( 740.0,  1200.0, 208.0), ( 740.0,  1242.0, 244.0), 72.0),
        ("S2_Sandbag_Cover",             ( 432.0,   688.0,  64.0), ( 432.0,   736.0, 100.0), 72.0),
        ("S3_Oratory_East_Balustrade",   (-436.0,   900.0, 176.0), (-481.0,   900.0, 211.0), 72.0),
        ("S3_Oratory_South_Balustrade",  (-600.0,   636.0, 176.0), (-600.0,   680.0, 211.0), 72.0),
        ("S3_Nave_Oak_Pew",              (-636.0,   780.0,  64.0), (-636.0,   816.0, 100.0), 72.0),
        ("S3_High_Altar_Mensa",          (-636.0,  1168.0,  80.0), (-636.0,  1212.0, 116.0), 72.0),
        ("S4_East_Danube_Parapet",       ( 896.0,   148.0,  40.0), ( 942.0,   148.0,  76.0), 72.0),
        ("S4_East_Danube_Merlon",        ( 942.0,   148.0,  76.0), ( 942.0,    88.0, 108.0), 72.0),
        ("S4_Habsburg_Fence_Ledge_N",    ( 380.0,  -424.0,   0.0), ( 380.0,  -444.5,  36.0), 72.0),
        ("S4_Habsburg_Fence_Ledge_S",    ( 380.0,  -500.0,   0.0), ( 380.0,  -479.5,  36.0), 72.0),
        ("S4_Turul_Sandbag_Redoubt",     ( 700.0,   -88.0,  40.0), ( 752.0,   -88.0,  76.0), 72.0),
        ("S5_Corinthian_Loggia_Bal",     (-316.0, -1076.0, 140.0), (-274.0, -1076.0, 176.0), 72.0),
        ("S5_Stockl_Landing_Parapet",    (-216.0,  -844.0, 140.0), (-216.0,  -882.0, 176.0), 72.0),
        ("S5_Courtyard_Crate01",         ( -48.0,  -712.0,   0.0), ( -48.0,  -760.0,  36.0), 72.0),
        ("S6_North_Stairwell_Parapet",   (-624.0,   316.0,   0.0), (-624.0,   346.0,  36.0), 72.0),
        ("S6_Mid_Stairwell_Parapet",     (-360.0,  -156.0,   0.0), (-360.0,  -126.0,  36.0), 72.0),
        ("S6_South_Stairwell_Parapet",   (-624.0,  -380.0,   0.0), (-624.0,  -410.0,  36.0), 72.0),
        ("S6_Underground_Crate_Cover",   (-656.0,     0.0,-128.0), (-716.0,     0.0, -92.0), 72.0),
    ]
    jumps_passed = 0
    for jname, (fx, fy, fz), (lx, ly, lz), hb in jump_targets:
        zf = standable_at(fx, fy, fz, 72.0)
        zl = standable_at(lx, ly, lz, hb)
        if zf is None or zl is None or not (0.0 < zl - zf <= 38.5):
            errors.append(f"LEDGE NOT JUMPABLE '{jname}': floor={zf} (exp {fz}), ledge={zl} (exp {lz})")
        else:
            jumps_passed += 1

    return errors, {
        "total_spawns": sum(spawn_classes.values()),
        "spawn_breakdown": spawn_classes,
        "hq_radios": len(radio_coords),
        "verified_doorways": len(key_doorways),
        "verified_stairs": f"{stairs_passed}/{len(stair_paths)}",
        "verified_jumps": f"{jumps_passed}/{len(jump_targets)}",
        "submodels": sub_names,
    }


def audit_runtime_blockers_and_ux(m) -> tuple[list[str], dict]:
    """Checks CoD2 C++ engine oracle, hard limits, XModels, EFX, GSC/arena/sun/csv, .map & WebGL UX/UI."""
    errors = []
    hits = _build_solid_tester(m)

    # 1. Run compiled C++ CoD2 1.3 Engine Oracle
    oracle_bin = os.path.join(PROJECT_DIR, "tools", "verify_cod2_engine")
    res = subprocess.run([oracle_bin, BSP_PATH], capture_output=True, text=True)
    if res.returncode != 0:
        errors.append(f"COD2 ENGINE ORACLE FAILED:\n{res.stderr}\n{res.stdout}")

    # 1b. KB III.7: inline brush models (*1..*N) must be LOCAL to their entity "origin" key
    #     (engine adds origin -> world-space geometry + origin = double offset, triggers fly off-map)
    with open(BSP_PATH, "rb") as bf:
        _bsp = bf.read()
    _ml, _mo = struct.unpack_from("<II", _bsp, 8 + 35 * 8)
    for _sm_i, (_kv, _sbs) in enumerate(m.submodels, start=1):
        _mn = struct.unpack_from("<6f", _bsp, _mo + _sm_i * 48)
        _o = [float(v) for v in _kv.get("origin", "0 0 0").split()]
        _wmin = [_mn[k] + _o[k] for k in range(3)]
        _wmax = [_mn[k + 3] + _o[k] for k in range(3)]
        _want_min = [min(b.mins[k] for b in _sbs) for k in range(3)]
        _want_max = [max(b.maxs[k] for b in _sbs) for k in range(3)]
        if any(abs(_wmin[k] - _want_min[k]) > 0.5 or abs(_wmax[k] - _want_max[k]) > 0.5 for k in range(3)):
            errors.append(f"SUBMODEL *{_sm_i} '{_kv.get('targetname')}' NOT ORIGIN-LOCAL: origin={_o} "
                          f"bsp bounds={_mn} -> world {_wmin}..{_wmax}, expected {_want_min}..{_want_max}")

    # 2. Check CoD2 IBSP v4 Hard Engine Limits
    bsp = open(BSP_PATH, "rb").read()
    mat_cnt   = struct.unpack_from("<I", bsp, 8 + 0 * 8)[0] // 72
    lmap_pgs  = struct.unpack_from("<I", bsp, 8 + 1 * 8)[0] // (4 * 1024 * 1024)
    plane_cnt = struct.unpack_from("<I", bsp, 8 + 4 * 8)[0] // 16
    brush_cnt = struct.unpack_from("<I", bsp, 8 + 6 * 8)[0] // 4
    vert_cnt  = struct.unpack_from("<I", bsp, 8 + 8 * 8)[0] // 68
    idx_cnt   = struct.unpack_from("<I", bsp, 8 + 9 * 8)[0] // 2
    if mat_cnt >= 1024:
        errors.append(f"EXCEEDED MAX_MAP_MATERIALS: {mat_cnt} >= 1024 (CoD2 global ERR_FATAL limit)")
    if lmap_pgs < 1 or lmap_pgs > 31:
        errors.append(f"INVALID LIGHTMAP PAGES: {lmap_pgs} (must be 1..31)")
    if plane_cnt >= 65536:
        errors.append(f"EXCEEDED MAX_MAP_PLANES: {plane_cnt}")
    if brush_cnt >= 16384:
        errors.append(f"EXCEEDED MAX_MAP_BRUSHES: {brush_cnt}")
    if vert_cnt >= 524288:
        errors.append(f"EXCEEDED MAX_MAP_DRAW_VERTS: {vert_cnt}")

    # 3. Verify all misc_model / script_model XModels against stock xmodel_list.json AND strict Core-MP allowlist
    xmodels = load_json_name_set(os.path.join(REF_LISTS, "xmodel_list.json"))
    VERIFIED_CORE_MP_XMODELS = {
        "crate01", "crate02", "furniture_armoire", "furniture_bookshelves1", "furniture_desk",
        "military_sandbag_curvedsection", "military_sandbag_longsection", "military_hedgehog",
        "prop_barrel_benzin", "prop_barrel_black", "prop_flag_german", "prop_streetlamp_off",
        "static_vehicle_german_kubelwagen", "civiliancar_damaged_blue", "vehicle_africa_jeep_crash_static",
    }
    static_models = 0
    for ent in m.entities:
        cn = ent.get("classname", "")
        if cn == "misc_model":
            static_models += 1
        mdl = ent.get("model", "")
        if cn == "script_model" and mdl.startswith("xmodel/"):
            errors.append(f"COD2 RUNTIME BLOCKER: script_model in LUMP_ENTITIES uses legacy 'xmodel/' prefix ('{mdl}')!")
        if mdl and not mdl.startswith("*"):
            clean_m = mdl[7:] if mdl.startswith("xmodel/") else mdl
            if clean_m not in xmodels:
                errors.append(f"MISSING XMODEL '{clean_m}' in entity {cn} at {ent.get('origin')}")
            elif clean_m not in VERIFIED_CORE_MP_XMODELS:
                errors.append(f"SP-ONLY / UNVERIFIED XMODEL '{clean_m}' in entity {cn} at {ent.get('origin')} (blocked by Core-MP allowlist!)")
    if static_models > 65535:
        errors.append(f"EXCEEDED MAX_STATIC_MODELS: {static_models}")

    # 4. Verify EFX files & 4-arg orientation vectors in mp_budavar_fx.gsc
    fx_set = load_json_name_set(os.path.join(REF_LISTS, "fx_files.json"))
    fx_gsc_path = os.path.join(STAGING_DIR, "maps", "mp", "mp_budavar_fx.gsc")
    fx_txt = open(fx_gsc_path, "r", encoding="utf-8").read()
    for m_fx in re.findall(r'loadfx\(\s*"([^"]+)"\s*\)', fx_txt):
        if m_fx not in fx_set and m_fx.removeprefix("fx/") not in fx_set:
            errors.append(f"MISSING FX FILE '{m_fx}' in mp_budavar_fx.gsc!")
    for loop_call in re.findall(r'loopfx\(([^;]+)\);', fx_txt):
        if loop_call.count("(") < 2:
            errors.append(f"LOOPFX MISSING 4TH ORIENTATION POINT fxPos2: loopfx({loop_call})")

    # 5. Verify LUMP_ENTITIES rules (null-terminated, pure ASCII, balanced braces, classname first, MAX_GENTITIES < 900)
    e_len, e_ofs = struct.unpack_from("<II", bsp, 8 + 37 * 8)
    ent_bytes = bsp[e_ofs:e_ofs + e_len]
    if not ent_bytes.endswith(b"\x00"):
        errors.append("LUMP_ENTITIES is NOT null-terminated (\\x00)!")
    try:
        ent_str = ent_bytes[:-1].decode("ascii")
    except UnicodeDecodeError as exc:
        errors.append(f"NON-ASCII BYTE IN LUMP_ENTITIES: {exc}")
        ent_str = ""
    if ent_str.count("{") != ent_str.count("}"):
        errors.append("UNBALANCED BRACES in LUMP_ENTITIES!")
    for idx_blk, blk in enumerate(re.findall(r"\{([^}]*)\}", ent_str)):
        first_kv = re.search(r'"([^"]+)"\s+"([^"]*)"', blk)
        if not first_kv or first_kv.group(1) != "classname":
            errors.append(f"LUMP_ENTITIES block #{idx_blk} does NOT start with 'classname' (required by R_LoadEntities spawnVars[0])!")

    server_gentities = sum(1 for e in m.entities if e.get("classname") != "misc_model") + len(m.submodels) + 1
    if server_gentities >= 900:
        errors.append(f"SERVER GENTITY RISK: {server_gentities} >= 900 (CoD2 MAX_GENTITIES=1024)")

    # 6. Verify IWD archive integrity, paths, .arena, .csv, .gsc, .sun & loadscreen
    required_iwd = {
        "maps/mp/mp_budavar.d3dbsp",
        "maps/mp/mp_budavar.gsc",
        "maps/mp/mp_budavar_fx.gsc",
        "maps/mp/mp_budavar.csv",
        "mp/mp_budavar.arena",
        "sun/mp_budavar.sun",
        "materials/loadscreen_mp_budavar",
        "images/loadscreen_mp_budavar.iwi",
    }
    with zipfile.ZipFile(IWD_PATH, "r") as zf:
        bad_zip = zf.testzip()
        if bad_zip is not None:
            errors.append(f"CORRUPT ZIP ENTRY in zzz_mp_budavar.iwd: {bad_zip}")
        names = set(zf.namelist())
        missing_req = required_iwd - names
        if missing_req:
            errors.append(f"MISSING REQUIRED FILES IN IWD: {sorted(missing_req)}")
        for n in names:
            if "\\" in n or n.startswith("/") or n.startswith("./"):
                errors.append(f"INVALID IWD PATH FORMAT: '{n}'")

    # Check .arena pure ASCII & 5 gametypes (CoD2 Server Browser UI)
    arena_txt = open(os.path.join(STAGING_DIR, "mp", "mp_budavar.arena"), "rb").read()
    try:
        arena_dec = arena_txt.decode("ascii")
        for gt in ("dm", "tdm", "sd", "ctf", "hq"):
            if gt not in arena_dec:
                errors.append(f"GAMETYPE '{gt}' missing from mp_budavar.arena!")
    except UnicodeDecodeError:
        errors.append("NON-ASCII characters in mp_budavar.arena (will cause CoD2 UI font mojibake)!")

    # Check .sun keys & verify shaders exist in CoD2 stock materials.json
    stock_mats = load_json_name_set(os.path.join(REF_LISTS, "materials.json"))
    sun_txt = open(os.path.join(STAGING_DIR, "sun", "mp_budavar.sun"), "r", encoding="utf-8").read()
    for req_k in ("r_sunsprite_shader", "r_sunflare_shader", "r_sun_fx_position"):
        if req_k not in sun_txt:
            errors.append(f"MISSING SUN KEY '{req_k}' in sun/mp_budavar.sun!")
    for sh_k in ("r_sunsprite_shader", "r_sunflare_shader"):
        m_sh = re.search(rf'{sh_k}\s+"([^"]+)"', sun_txt)
        if m_sh and m_sh.group(1) not in stock_mats:
            errors.append(f"UNKNOWN SUN SHADER '{m_sh.group(1)}' in sun/mp_budavar.sun!")
    csv_txt = open(os.path.join(STAGING_DIR, "maps", "mp", "mp_budavar.csv"), "r", encoding="utf-8").read()
    if "levelBriefing,loadscreen_mp_budavar" not in csv_txt:
        errors.append("BAD LOADSCREEN CSV: expected 'levelBriefing,loadscreen_mp_budavar'")

    # Check GSC balanced braces/parentheses/quotes
    for gsc_fn in ("mp_budavar.gsc", "mp_budavar_fx.gsc"):
        gt = open(os.path.join(STAGING_DIR, "maps", "mp", gsc_fn), "r", encoding="utf-8").read()
        if gt.count("{") != gt.count("}") or gt.count("(") != gt.count(")") or gt.count('"') % 2 != 0:
            errors.append(f"SYNTAX IMBALANCE in {gsc_fn}!")

    # 7. Check Radiant .map iwmap 4 integrity (header, braces, NaN/Inf, detail vs structural flag counts)
    map_txt = open(MAP_PATH, "r", encoding="utf-8").read()
    if not map_txt.startswith("iwmap 4\n"):
        errors.append("BAD .MAP HEADER: does not start with 'iwmap 4'")
    if map_txt.count("{") != map_txt.count("}"):
        errors.append("UNBALANCED BRACES in mp_budavar.map!")
    if "nan" in map_txt.lower() or "inf " in map_txt.lower():
        errors.append("NaN/Inf coordinate detected in mp_budavar.map!")
    detail_face_lines = map_txt.count(" 134217728 lightmap_gray ")
    struct_face_lines = map_txt.count(" 0 lightmap_gray ")
    caulk_face_lines  = map_txt.count(" caulk ")

    # 8. Deep UX/UI Audit of 3D WebGL Preview Artifact (CSP, JS syntax, Preset cameras clear of geometry, responsive classes)
    web_info = {}
    if os.path.isfile(PREVIEW_HTML):
        html = open(PREVIEW_HTML, "r", encoding="utf-8").read()
        ext_urls = re.findall(r'(?:src|href)\s*=\s*["\'](https?://[^"\']+)["\']', html)
        disallowed = [u for u in ext_urls if u != "https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"]
        if disallowed:
            errors.append(f"WEBGL UI CSP VIOLATION: disallowed external URLs {disallowed}")
        scripts = re.findall(r"<script(?![^>]*src=)[^>]*>([\s\S]*?)</script>", html)
        if scripts:
            tmp_js = "/tmp/budavar_ui_check.js"
            with open(tmp_js, "w", encoding="utf-8") as jf:
                jf.write("\n".join(scripts))
            nres = subprocess.run(["node", "--check", tmp_js], capture_output=True, text=True)
            if nres.returncode != 0:
                errors.append(f"WEBGL UI JS SYNTAX ERROR: {nres.stderr}")
        # Check every camera preset origin in PRESETS is NOT stuck inside a solid brush!
        preset_hits = 0
        for pm in re.finditer(r'name:\s*"([^"]+)"[\s\S]{0,240}?pos:\s*\[([^\]]+)\]', html):
            pname = pm.group(1)
            px, py, pz = [float(x.strip()) for x in pm.group(2).split(",")]
            ph = hits(px - 6.0, py - 6.0, pz - 6.0, px + 6.0, py + 6.0, pz + 6.0)
            if ph:
                preset_hits += 1
                errors.append(f"WEBGL UX CAMERA PRESET '{pname}' at {(px, py, pz)} is inside solid brush {ph[0].mins}..{ph[0].maxs}!")
        web_info = {
            "preview_kb": len(html) // 1024,
            "csp_clean": len(disallowed) == 0,
            "preset_cameras_clear": preset_hits == 0,
        }

    return errors, {
        "oracle_output": res.stdout.strip(),
        "limits": {
            "materials": f"{mat_cnt}/1024",
            "lightmap_pages": f"{lmap_pgs}/31",
            "planes": f"{plane_cnt}/65536",
            "brushes": f"{brush_cnt}/16384",
            "vertices": f"{vert_cnt}/524288",
            "triangles": idx_cnt // 3,
            "static_models": f"{static_models}/65535",
            "server_gentities": f"{server_gentities}/1024",
        },
        "map_lines": map_txt.count("\n"),
        "detail_face_lines": detail_face_lines,
        "struct_face_lines": struct_face_lines,
        "caulk_face_lines": caulk_face_lines,
        "web_ui": web_info,
    }


def main():
    print("=" * 78)
    print("  FULL-SPECTRUM CoD2 1.3 QA, TEXTURE, PLAYABILITY, RUNTIME & UX/UI AUDIT")
    print("=" * 78)
    m = build_mp_budavar()

    all_secs = (0, 1, 2, 3, 4, 5, 6)
    z_up_errs, z_leg_errs, z_sec_counts = audit_zero_z_fighting(m, upgraded_sectors=all_secs)
    t_errs, t_info = audit_textures_and_materials(m)
    p_errs, p_info = audit_playability_and_spawns(m)
    r_errs, r_info = audit_runtime_blockers_and_ux(m)

    sec_stats = defaultdict(lambda: {"structural": 0, "detail": 0, "total": 0})
    for b in m.world_brushes:
        st = sec_stats[b.sector_id]
        st["total"] += 1
        if b.is_detail:
            st["detail"] += 1
        else:
            st["structural"] += 1

    tot_s = sum(v["structural"] for v in sec_stats.values())
    tot_d = sum(v["detail"] for v in sec_stats.values())
    tot_b = sum(v["total"] for v in sec_stats.values())

    print("\n[1] ALL-SECTOR LEGO MICRO-ARCHITECTURE DENSITY:")
    for sid in sorted(sec_stats.keys()):
        s = sec_stats[sid]
        zc = z_sec_counts.get(sid, 0)
        print(f"    Sector {sid}: total={s['total']:4d} (structural[0]={s['structural']:3d}, detail[134217728]={s['detail']:4d}) | z_fights={zc}")
    print(f"    -------------------------------------------------------------------------")
    print(f"    TOTAL   : total={tot_b:4d} (structural[0]={tot_s:3d}, detail[134217728]={tot_d:4d}) | detail_ratio={100.0*tot_d/max(1,tot_b):.1f}%")

    print(f"\n[2] FULL-MAP ZERO Z-FIGHTING AUDIT: {len(z_up_errs)} overlaps")
    for e in z_up_errs[:30]:
        print("   ", e)

    print(f"\n[3] TEXTURE, BINARY MATERIAL & IWI v5 MIP-CHAIN AUDIT: {len(t_errs)} issues | {t_info}")
    for e in t_errs[:25]:
        print("   ", e)

    print(f"\n[4] PLAYABILITY, 76 SPAWNS, 5 GAMETYPES, 14 STAIRCASES, 13 DOORWAYS & 29 JUMP LEDGES AUDIT: {len(p_errs)} issues")
    print(f"    Spawns={p_info['total_spawns']} {p_info['spawn_breakdown']} | HQ Radios={p_info['hq_radios']} | Doorways={p_info['verified_doorways']} | Stairs={p_info['verified_stairs']} | Jumps={p_info['verified_jumps']}")
    for e in p_errs[:25]:
        print("   ", e)

    print(f"\n[5] CoD2 1.3 ENGINE RUNTIME-BLOCKER & UX/UI AUDIT: {len(r_errs)} issues")
    print("   ", r_info["oracle_output"].replace("\n", "\n    "))
    print(f"    Hard Limits: {r_info['limits']}")
    print(f"    .map: {r_info['map_lines']} lines | struct_faces={r_info['struct_face_lines']} | detail_faces={r_info['detail_face_lines']} | caulk_faces={r_info['caulk_face_lines']}")
    print(f"    WebGL 3D UX/UI: {r_info['web_ui']}")
    for e in r_errs[:25]:
        print("   ", e)

    total_errs = len(z_up_errs) + len(t_errs) + len(p_errs) + len(r_errs)
    print("\n" + "=" * 78)
    if total_errs == 0:
        print("  [100% PASS — ZERO ERRORS, ZERO Z-FIGHTS, ALL 6 SECTORS CoD2 1.3 VERIFIED!]")
        print("=" * 78)
        sys.exit(0)
    else:
        print(f"  [AUDIT FOUND {total_errs} ISSUE(S) TO RESOLVE!]")
        print("=" * 78)
        sys.exit(1)


if __name__ == "__main__":
    main()
