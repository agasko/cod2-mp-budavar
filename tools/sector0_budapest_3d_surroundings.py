#!/usr/bin/python3
"""
Sector 0: Organic 360° 3D Out-of-Bounds Budapest Vista Panorama (mp_budavar v1.4)
=================================================================================
Delivers authentic Call of Duty 2 (mp_rhine / mp_toujane / mp_breakout) multi-layered
3D depth parallax around playable Castle Hill using smooth organic heightfields,
revolved 24-segment domes/bastions, continuous ribbon extrusions, and 128 street-rotated
historic Budapest courtyard/mansard blocks:

  1. Expanded ±4864.0 Sealed Structural Skybox Shell (Z = -640..+1820, sky_toujane / caulk, 0 Z-fights).
  2. Strict Radial Containment (R <= 4380.0 < 4450.0) & Zero Playable Intrusion
     (strictly outside Castle Hill hull X in [-1056..+960], Y in [-1408..+1408], Z >= -192).
  3. Organic SmoothMesh Valley Basin, Curved S-Bend Danube (Z = -434), Curved Buda & Pest
     Stone Embankments, Pointed Teardrop Margaret Island + Octagonal Art Nouveau Water Tower,
     and Tapered 1943 Danube Paddle Steamer + Cargo Barges.
  4. Undulating Castle Hill Dolomite Crags & Grassy Talus Slopes (all 4 sides, parted at Y ≈ -220),
     Clark Ádám tér & Neo-Classical Budai Váralagút Tunnel Portal, Budavári Sikló Funicular &
     2 Ascending Wooden Carriages, Várkert Bazár Neo-Renaissance Arcades & Gloriette Pavilions,
     and Circular 20-Segment Medieval Nagy-Rondella Cannon Bastion.
  5. Three Iconic 1943 Danube Bridges with Smooth Continuous Catenaries & Curved Arches:
     - Széchenyi Chain Bridge (Y ≈ -220): arched stone pylons, 4 stone lions, parabolic chains & hangers.
     - 150° V-Bent Margaret Bridge (Y ≈ +2360): island V-bend apex, river piers & 6 curved steel arch ribs.
     - 1943 White Elizabeth Suspension Bridge (Y ≈ -1760): ornate pre-1945 cream steel portals & parabolic chains.
  6. Organic SmoothMesh Gellért Hill (44×36) + Overlapping Sheer White Dolomite Cliff Face,
     1943 Habsburg Citadella (18-seg semicircular West/East artillery rondellas, NO 1947 statue!),
     and 3 Overlapping Forested Buda Mountain Ranges crowned by 16-seg 4-tier Erzsébet-kilátó on János-hegy.
  7. Proportional 24-Segment Revolved Hungarian Parliament (Z = -412..+172, 16 pinnacles) &
     St. Stephen's Basilica (Z = -412..+168) + 128 Street-Rotated Historic Blocks across Víziváros,
     Tabán, Krisztinaváros, and a 4-Row Pest Urban Sea (Gresham Palace, Vigadó, MTA, Belvárosi Templom).
  8. 64-Segment Sky-Fused Cylindrical Horizon Ring at R = 4450.0 (Z = -440..+760).
"""

import math
from typing import Optional
import numpy as np
from d3dbsp_compiler import CoD2MapBuilder


# 100% verified self-contained budavar_* custom assets + allowed sky_toujane / caulk
STONE   = "budavar_soskut_stone"
ASHLAR  = "budavar_palota_ashlar"
GOTHIC  = "budavar_gothic_ashlar"
TRIM    = "budavar_trim_limestone"
CLIFF   = "budavar_cliff_rock"
COPPER  = "budavar_copper_slate"
ROOF    = "budavar_terracotta_roof"
ZSOLNAY = "budavar_zsolnay_tiles"
OCHRE   = "budavar_baroque_ochre"
CREAM   = "budavar_baroque_cream"
BRICK   = "budavar_castle_brick"
CITY    = "budavar_city_facade"
GRASS   = "budavar_park_grass"
FLAG    = "budavar_paving_flagstone"
COBBLE  = "budavar_buda_cobble"
IRON    = "budavar_wrought_iron"
OAK     = "budavar_dark_oak"
WATER   = "budavar_danube_water"
COL     = "budavar_column_fluted"
WIN     = "budavar_window_dark"

HAZE_RGB = (196, 216, 238)
MAX_R_SAFE = 4368.0  # Strictly inside R <= 4380.0 < 4450.0 horizon cylinder


# =============================================================================
# LOW-LEVEL NON-COLLIDING ZERO-Z-FIGHT DETAIL BRUSH WRAPPERS & ANALYTIC CURVES
# =============================================================================

def _s0_box(
    m: CoD2MapBuilder,
    x0: float, y0: float, z0: float,
    x1: float, y1: float, z1: float,
    mat: str,
    visible_faces: tuple[str, ...] = ("nx", "px", "ny", "py", "nz", "pz"),
    mats: Optional[dict[str, str]] = None,
    tex_scale: float = 96.0,
    unlit: bool = False,
):
    """Emits a non-colliding, non-shadow-casting Sector 0 detail box with caulk on unseen faces."""
    m.add_box(
        x0, y0, z0, x1, y1, z1,
        mat_all=mat,
        mats=mats,
        tex_scale=tex_scale,
        collide=False,
        unlit=unlit,
        casts_shadow=False,
        detail=True,
        visible_faces=visible_faces,
        emit_map_brush=True,
    )


def _s0_wedge(
    m: CoD2MapBuilder,
    x0: float, y0: float, z0: float,
    x1: float, y1: float, z1: float,
    slope_dir: str,
    mat_slope: str,
    mat_sides: str = "caulk",
    mat_high_back: str = "caulk",
    mat_bottom: str = "caulk",
    tex_scale: float = 96.0,
):
    """Emits a non-colliding, non-shadow-casting Sector 0 detail sloped wedge."""
    m.add_sloped_wedge(
        x0, y0, z0, x1, y1, z1,
        slope_dir=slope_dir,
        mat_slope=mat_slope,
        mat_sides=mat_sides,
        mat_high_back=mat_high_back,
        mat_bottom=mat_bottom,
        tex_scale=tex_scale,
        detail=True,
        collide=False,
        casts_shadow=False,
    )


def _smoothstep(t: float) -> float:
    c = max(0.0, min(1.0, t))
    return c * c * (3.0 - 2.0 * c)


def _danube_banks(y: float) -> tuple[float, float]:
    """
    Returns (x_buda_quay_edge, x_pest_quay_edge) at world Y.
    Authentic 1943 Budapest Danube S-bend:
      - Chain Bridge (y = -220): x_buda ≈ 1480, x_pest ≈ 2500 (X_center ≈ 1990)
      - North (y -> +3800): curves gently Eastward & widens around Margaret Island
        (X_center ≈ 1980 -> 2125, matching NNE +50°..+70° at R=4350)
      - South (y -> -3850): curves gently East-Southeast around Gellért Hill's cliff toe
        (X_buda_bank ≈ 1480 -> 1580, matching SSE -52°..-70° at R=4350)
    """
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


def _danube_bank_yaw_deg(y: float, side: str = "pest") -> float:
    """Returns street tangent rotation yaw_deg (where yaw=90 aligns building length along river Y)."""
    xb0, xp0 = _danube_banks(y - 60.0)
    xb1, xp1 = _danube_banks(y + 60.0)
    dx = (xp1 - xp0) if side == "pest" else (xb1 - xb0)
    return math.degrees(math.atan2(120.0, dx)) - 90.0  # ~0 deg means length along X, so +90 aligns along Y


def _ensure_positive_jacobian(
    xg: np.ndarray, yg: np.ndarray, zg: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Ensures 2D grid Jacobian (dx/di * dy/dj - dy/di * dx/dj) > 0 so terrain normals point +Z."""
    dx_i = xg[1:, :-1] - xg[:-1, :-1]
    dy_i = yg[1:, :-1] - yg[:-1, :-1]
    dx_j = xg[:-1, 1:] - xg[:-1, :-1]
    dy_j = yg[:-1, 1:] - yg[:-1, :-1]
    det = float(np.median(dx_i * dy_j - dy_i * dx_j))
    if det < 0.0:
        return xg[:, ::-1].copy(), yg[:, ::-1].copy(), zg[:, ::-1].copy()
    return xg, yg, zg


# =============================================================================
# 1. EXPANDED ±4864.0 SEALED STRUCTURAL SKYBOX SHELL
# =============================================================================

def _build_skybox_shell(m: CoD2MapBuilder):
    SX, SY = 4864.0, 4864.0
    SZ0, SZ1 = -640.0, 1820.0
    WALL = 32.0

    # 6 strictly non-overlapping structural hull slabs (0 corner Z-fights!)
    m.add_box(-SX - WALL, -SY - WALL, SZ0 - WALL, SX + WALL, SY + WALL, SZ0, mat_all="caulk", mats={"pz": GRASS}, tex_scale=256.0, unlit=True)
    m.add_box(-SX - WALL, -SY - WALL, SZ1, SX + WALL, SY + WALL, SZ1 + WALL, mat_all="caulk", mats={"nz": "sky_toujane"}, unlit=True)
    m.add_box(-SX - WALL, -SY - WALL, SZ0, -SX, SY + WALL, SZ1, mat_all="caulk", mats={"px": "sky_toujane"}, unlit=True)
    m.add_box(SX, -SY - WALL, SZ0, SX + WALL, SY + WALL, SZ1, mat_all="caulk", mats={"nx": "sky_toujane"}, unlit=True)
    m.add_box(-SX, -SY - WALL, SZ0, SX, -SY, SZ1, mat_all="caulk", mats={"py": "sky_toujane"}, unlit=True)
    m.add_box(-SX, SY, SZ0, SX, SY + WALL, SZ1, mat_all="caulk", mats={"ny": "sky_toujane"}, unlit=True)

    # Recessed sub-bedrock rocky pedestal strictly below playable Z >= -192 (Z = -414..-194)
    _s0_box(
        m, -1050.0, -1402.0, -414.0, 954.0, 1402.0, -194.0,
        CLIFF, visible_faces=("nx", "px", "ny", "py"), tex_scale=256.0,
    )


# =============================================================================
# 2. CURVED S-BEND DANUBE, QUAYS, VALLEY SKIRTS, MARGARET ISLAND & RIVER VESSELS
# =============================================================================

def _build_danube_quays_and_valley_skirts(m: CoD2MapBuilder):
    R_OUTER = 4358.0  # Smooth circular rim strictly inside R <= 4380.0 < 4450.0

    # --- 2A. Continuous Curved S-Bend Danube River Sheet (Z ≈ -434.0, Y in [-4320..+4320]) ---
    # Parameterize each cross-stream column s in [0..1] across its exact inscribed chord inside R_OUTER
    nx_r, ny_r = 12, 58
    xg_r = np.zeros((nx_r, ny_r), dtype=np.float64)
    yg_r = np.zeros((nx_r, ny_r), dtype=np.float64)
    zg_r = np.zeros((nx_r, ny_r), dtype=np.float64)

    s_vals = np.linspace(0.0, 1.0, nx_r)
    xb_n_ref, xp_n_ref = _danube_banks(3600.0)
    xb_s_ref, xp_s_ref = _danube_banks(-3600.0)

    for i, s in enumerate(s_vals):
        xn_est = (1.0 - s) * (xb_n_ref - 20.0) + s * (xp_n_ref + 20.0)
        xs_est = (1.0 - s) * (xb_s_ref - 20.0) + s * (xp_s_ref + 20.0)
        y_max_s = min(4320.0, math.sqrt(max(400.0, R_OUTER * R_OUTER - xn_est * xn_est)) - 12.0)
        y_min_s = max(-4320.0, -math.sqrt(max(400.0, R_OUTER * R_OUTER - xs_est * xs_est)) + 12.0)
        ys_col = np.linspace(y_min_s, y_max_s, ny_r)
        for j, yv in enumerate(ys_col):
            xb, xp = _danube_banks(float(yv))
            xv = (1.0 - s) * (xb - 20.0) + s * (xp + 20.0)
            rv = math.hypot(xv, float(yv))
            if rv > R_OUTER:
                scale = R_OUTER / rv
                xv *= scale
                yv *= scale
            xg_r[i, j] = xv
            yg_r[i, j] = yv
            # Subtle sunlit Danube current wave undulation centered at Z = -434.0
            zg_r[i, j] = -434.0 + 0.45 * math.sin(yv / 190.0 + 2.4 * s) + 0.25 * math.cos(xv / 130.0)

    xg_r, yg_r, zg_r = _ensure_positive_jacobian(xg_r, yg_r, zg_r)
    m.add_terrain_heightfield(
        xg_r, yg_r, zg_r, WATER,
        uv_scale=256.0, lm_patch_tiles=12,
        haze_rgb=HAZE_RGB, haze_start_r=1750.0, haze_end_r=4380.0,
        max_haze=0.44, ao_strength=0.05, max_radius=4372.0,
    )

    # --- 2B. Smooth Curved Buda & Pest Stone River Embankments (Z = -436 .. -410) ---
    buda_wall_pts = []
    buda_cope_pts = []
    for yv in np.linspace(-4040.0, 4040.0, 52):
        xb, _ = _danube_banks(float(yv))
        xw = xb - 22.0
        if math.hypot(xw - 26.0, float(yv)) <= 4348.0:
            buda_wall_pts.append((round(xw, 1), round(float(yv), 1), -424.5))
            buda_cope_pts.append((round(xw, 1), round(float(yv), 1), -411.5))

    m.add_ribbon_extrusion(buda_wall_pts, width=42.0, height=23.0, material=GOTHIC, uv_scale=128.0, lm_patch_tiles=4, haze_mix=0.10, haze_rgb=HAZE_RGB)
    m.add_ribbon_extrusion(buda_cope_pts, width=48.0, height=4.0, material=TRIM, uv_scale=96.0, lm_patch_tiles=4, haze_mix=0.10, haze_rgb=HAZE_RGB)

    pest_wall_pts = []
    pest_cope_pts = []
    for yv in np.linspace(-3440.0, 3360.0, 48):
        _, xp = _danube_banks(float(yv))
        xw = xp + 22.0
        if math.hypot(xw + 26.0, float(yv)) <= 4348.0:
            pest_wall_pts.append((round(xw, 1), round(float(yv), 1), -424.5))
            pest_cope_pts.append((round(xw, 1), round(float(yv), 1), -411.5))

    m.add_ribbon_extrusion(pest_wall_pts, width=42.0, height=23.0, material=GOTHIC, uv_scale=128.0, lm_patch_tiles=4, haze_mix=0.12, haze_rgb=HAZE_RGB)
    m.add_ribbon_extrusion(pest_cope_pts, width=48.0, height=4.0, material=TRIM, uv_scale=96.0, lm_patch_tiles=4, haze_mix=0.12, haze_rgb=HAZE_RGB)

    # --- 2C. Lower Valley Ground Terrain Skirts (5 Disjoint Curvilinear Sheets inside R <= 4360) ---
    # (1) Urban Pest Flagstone Plain [x_pest+40 .. R_OUTER]
    nx_p, ny_p = 13, 44
    xg_p = np.zeros((nx_p, ny_p), dtype=np.float64)
    yg_p = np.zeros((nx_p, ny_p), dtype=np.float64)
    zg_p = np.zeros((nx_p, ny_p), dtype=np.float64)
    y_pest_inner = np.linspace(-3420.0, 3340.0, ny_p)
    u_pest = np.linspace(0.0, 1.0, nx_p)
    for j, y_in in enumerate(y_pest_inner):
        _, xp = _danube_banks(float(y_in))
        x_in = xp + 40.0
        th = math.atan2(float(y_in), x_in)
        x_out = R_OUTER * math.cos(th)
        y_out = R_OUTER * math.sin(th)
        for i, u in enumerate(u_pest):
            xv = (1.0 - u) * x_in + u * x_out
            yv = (1.0 - u) * float(y_in) + u * y_out
            xg_p[i, j] = xv
            yg_p[i, j] = yv
            zg_p[i, j] = -411.8 + 2.4 * u + 0.6 * math.sin(yv / 420.0) * math.cos(xv / 380.0)

    xg_p, yg_p, zg_p = _ensure_positive_jacobian(xg_p, yg_p, zg_p)
    m.add_terrain_heightfield(
        xg_p, yg_p, zg_p, FLAG,
        uv_scale=256.0, lm_patch_tiles=12,
        haze_rgb=HAZE_RGB, haze_start_r=1700.0, haze_end_r=4380.0,
        max_haze=0.44, ao_strength=0.14, max_radius=4372.0,
    )

    # (2) Urban Víziváros & Várkert Buda Riverfront Flagstone Strip [X = 1120 .. x_buda-40, Y = -1460..+3960]
    nx_v, ny_v = 7, 36
    xg_v = np.zeros((nx_v, ny_v), dtype=np.float64)
    yg_v = np.zeros((nx_v, ny_v), dtype=np.float64)
    zg_v = np.zeros((nx_v, ny_v), dtype=np.float64)
    y_viz = np.linspace(-1460.0, 3960.0, ny_v)
    u_viz = np.linspace(0.0, 1.0, nx_v)
    for j, yv in enumerate(y_viz):
        xb, _ = _danube_banks(float(yv))
        x_hi = xb - 40.0
        x_lo = 1130.0 if yv <= 1480.0 else (1130.0 - 260.0 * _smoothstep((yv - 1480.0) / 2200.0))
        for i, u in enumerate(u_viz):
            xv = (1.0 - u) * x_lo + u * x_hi
            rv = math.hypot(xv, float(yv))
            yv_c = float(yv) if rv <= R_OUTER else float(yv) * (R_OUTER / rv)
            xg_v[i, j] = xv
            yg_v[i, j] = yv_c
            zg_v[i, j] = -412.6 + 1.2 * (1.0 - u) + 0.35 * math.sin(yv_c / 310.0)

    xg_v, yg_v, zg_v = _ensure_positive_jacobian(xg_v, yg_v, zg_v)
    m.add_terrain_heightfield(
        xg_v, yg_v, zg_v, FLAG,
        uv_scale=224.0, lm_patch_tiles=10,
        haze_rgb=HAZE_RGB, haze_start_r=1700.0, haze_end_r=4380.0,
        max_haze=0.42, ao_strength=0.14, max_radius=4372.0,
    )

    # (3) Buda Green Valley Basin Skirts (North Óbuda/Rózsadomb, West Krisztinaváros/Vérmező, South Tabán/Lágymányos)
    # Unified smooth polar-annular green valley floor wrapping theta in [68° .. 292°] strictly outside Castle Hill!
    nr_b, nth_b = 14, 52
    xg_b = np.zeros((nr_b, nth_b), dtype=np.float64)
    yg_b = np.zeros((nr_b, nth_b), dtype=np.float64)
    zg_b = np.zeros((nr_b, nth_b), dtype=np.float64)
    thetas_b = np.linspace(math.radians(69.5), math.radians(290.5), nth_b)
    u_rad = np.linspace(0.0, 1.0, nr_b)

    for j, th in enumerate(thetas_b):
        ct, st = math.cos(th), math.sin(th)
        # Compute exact inner radius strictly outside Castle Hill + Víziváros strip
        r_box_x = (1135.0 / ct) if ct > 0.08 else ((-1160.0 / ct) if ct < -0.08 else 9999.0)
        r_box_y = (1505.0 / st) if st > 0.08 else ((-1505.0 / st) if st < -0.08 else 9999.0)
        r_in = min(abs(r_box_x), abs(r_box_y))
        # Ensure we stay clear of Buda quay in the NNE / SSE ends
        y_test = r_in * st
        xb_t, _ = _danube_banks(y_test)
        if r_in * ct > xb_t - 44.0 and ct > 0.05:
            r_in = (xb_t - 44.0) / ct
        r_in = max(1180.0, min(2600.0, r_in))
        for i, u in enumerate(u_rad):
            rv = (1.0 - u) * r_in + u * R_OUTER
            xv = rv * ct
            yv = rv * st
            # Keep strictly west of Buda quay / Víziváros flagstone strip
            xb_cur, _ = _danube_banks(yv)
            x_cap = (1126.0 if yv >= -1460.0 else (xb_cur - 42.0))
            if xv > x_cap:
                xv = x_cap - 4.0 * (1.0 - u)
            xg_b[i, j] = xv
            yg_b[i, j] = yv
            zg_b[i, j] = (
                -413.2
                + 2.2 * math.sin(xv / 520.0) * math.cos(yv / 480.0)
                + 2.5 * u
            )

    xg_b, yg_b, zg_b = _ensure_positive_jacobian(xg_b, yg_b, zg_b)
    m.add_terrain_heightfield(
        xg_b, yg_b, zg_b, GRASS,
        uv_scale=256.0, lm_patch_tiles=12,
        haze_rgb=HAZE_RGB, haze_start_r=1700.0, haze_end_r=4380.0,
        max_haze=0.45, ao_strength=0.20, max_radius=4372.0,
    )


def _build_margaret_island_and_vessels(m: CoD2MapBuilder):
    """Pointed Teardrop Margaret Island (Y in [2420..3800], R <= 4360) + Octagonal Water Tower + 1943 Steamer & Barges."""
    y_s, y_n = 2420.0, 3795.0

    def _island_center_and_halfw(yv: float) -> tuple[float, float]:
        xb, xp = _danube_banks(yv)
        xc = 0.5 * (xb + xp) - 8.0
        t = max(0.0, min(1.0, (yv - y_s) / (y_n - y_s)))
        # Authentic pointed teardrop profile (sharp southern bridge tip + pointed northern prow)
        hw = 212.0 * (math.sin(math.pi * t) ** 0.78) * (0.86 + 0.22 * t)
        return xc, hw

    # Stone-embankment island perimeter ribbons (West & East curved stone banks meeting at pointed prows)
    west_bank_pts = []
    east_bank_pts = []
    for yv in np.linspace(y_s + 6.0, y_n - 6.0, 26):
        xc, hw = _island_center_and_halfw(float(yv))
        west_bank_pts.append((round(xc - hw, 1), round(float(yv), 1), -423.0))
        east_bank_pts.append((round(xc + hw, 1), round(float(yv), 1), -423.0))

    m.add_ribbon_extrusion(west_bank_pts, width=20.0, height=23.0, material=TRIM, uv_scale=96.0, lm_patch_tiles=4, haze_mix=0.22, haze_rgb=HAZE_RGB)
    m.add_ribbon_extrusion(east_bank_pts, width=20.0, height=23.0, material=TRIM, uv_scale=96.0, lm_patch_tiles=4, haze_mix=0.22, haze_rgb=HAZE_RGB)

    # Billowing organic multi-dome park foliage canopy heightfield across Margaret Island
    nx_m, ny_m = 15, 30
    xg_m = np.zeros((nx_m, ny_m), dtype=np.float64)
    yg_m = np.zeros((nx_m, ny_m), dtype=np.float64)
    zg_m = np.zeros((nx_m, ny_m), dtype=np.float64)
    y_isl = np.linspace(y_s, y_n, ny_m)
    s_isl = np.linspace(-1.0, 1.0, nx_m)

    wt_y = 3120.0
    wt_x, _ = _island_center_and_halfw(wt_y)

    # 5 organic park grove domes along the island (leaving an open central glade around the Water Tower)
    grove_domes = [
        (2630.0, -0.18, 48.0, 185.0),
        (2850.0,  0.24, 58.0, 210.0),
        (2960.0, -0.32, 52.0, 175.0),
        (3340.0,  0.16, 62.0, 230.0),
        (3560.0, -0.12, 50.0, 195.0),
    ]

    for j, yv in enumerate(y_isl):
        xc, hw = _island_center_and_halfw(float(yv))
        hw_eff = max(8.0, hw - 4.0)
        for i, sv in enumerate(s_isl):
            xv = xc + sv * hw_eff
            xg_m[i, j] = xv
            yg_m[i, j] = float(yv)
            edge_fade = max(0.0, 1.0 - sv * sv)
            # Base grassy island lawn rising above stone embankment (-411)
            z_base = -413.0 + 14.0 * (edge_fade ** 0.65)
            canopy = 0.0
            for gy, gs, gh, gr in grove_domes:
                gx = xc + gs * hw_eff
                d2 = ((xv - gx) / (0.65 * gr)) ** 2 + ((float(yv) - gy) / gr) ** 2
                if d2 < 1.8:
                    canopy += gh * math.exp(-1.4 * d2)
            # Depress canopy gently in a 105u glade around the Water Tower base
            d_wt = math.hypot(xv - wt_x, float(yv) - wt_y)
            glade_mask = _smoothstep((d_wt - 56.0) / 68.0)
            billow = 4.5 * math.sin(xv / 36.0) * math.cos(float(yv) / 42.0) * edge_fade
            zg_m[i, j] = z_base + edge_fade * glade_mask * canopy + billow

    xg_m, yg_m, zg_m = _ensure_positive_jacobian(xg_m, yg_m, zg_m)
    m.add_terrain_heightfield(
        xg_m, yg_m, zg_m, GRASS,
        uv_scale=192.0, lm_patch_tiles=8,
        haze_rgb=HAZE_RGB, haze_start_r=1800.0, haze_end_r=4380.0,
        max_haze=0.38, ao_strength=0.25, max_radius=4370.0,
    )

    # Octagonal Art Nouveau Margaret Island Water Tower (1911, Zielinski Szilárd)
    # Flared buttressed base -> slender tapering shaft -> flared viewing balcony -> elevated tank drum
    wt_shaft_profile = [
        (46.0, -406.0),
        (38.0, -364.0),
        (31.0, -296.0),
        (27.0, -222.0),
        (42.0, -206.0),  # Flared Art Nouveau panoramic viewing balcony corbels
        (43.0, -194.0),  # Balcony parapet
        (34.0, -190.0),
        (35.0, -152.0),  # Upper cylindrical/octagonal reservoir chamber
        (38.0, -146.0),  # Crown cornice
    ]
    m.add_revolved_mesh(
        wt_x, wt_y, wt_shaft_profile, CREAM,
        segments=8, uv_scale=96.0, lm_patch_tiles=5,
        cap_bottom=False, cap_top=False, haze_mix=0.24, haze_rgb=HAZE_RGB,
    )
    wt_dome_profile = [
        (37.0, -146.0),
        (33.0, -130.0),
        (24.0, -112.0),
        (13.0,  -98.0),
        (14.0,  -92.0),  # Cupola lantern gallery
        (11.0,  -80.0),
        ( 4.0,  -70.0),
        ( 0.8,  -62.0),
    ]
    m.add_revolved_mesh(
        wt_x, wt_y, wt_dome_profile, ROOF,
        segments=8, uv_scale=64.0, lm_patch_tiles=4,
        cap_bottom=False, cap_top=True, haze_mix=0.24, haze_rgb=HAZE_RGB,
    )

    # --- 2D. Tapered 1943 Danube Passenger Paddle Steamer (MFTR Gőzhajó) + 2 River Cargo Barges ---
    # White Danube Paddle Steamer cruising northbound between Chain Bridge & Parliament [cx=1976, cy=470]
    sx, sy = 1976.0, 470.0
    # Midship steel hull [Y=350..590, Z=-435..-414] + tapered bow/stern wedges
    _s0_box(m, sx - 28.0, sy - 120.0, -435.0, sx + 28.0, sy + 120.0, -414.0, IRON, visible_faces=("nx", "px", "pz"), tex_scale=48.0)
    _s0_wedge(m, sx - 28.0, sy + 120.0, -435.0, sx, sy + 184.0, -414.0, "+x", IRON, mat_sides=IRON)
    _s0_wedge(m, sx, sy + 120.0, -435.0, sx + 28.0, sy + 184.0, -414.0, "-x", IRON, mat_sides=IRON)
    _s0_wedge(m, sx - 24.0, sy - 168.0, -435.0, sx + 24.0, sy - 120.0, -414.0, "+y", IRON, mat_sides=IRON)
    # White lower promenade saloon & dark window ribbon [Z=-414..-390]
    _s0_box(m, sx - 23.0, sy - 98.0, -414.0, sx + 23.0, sy + 104.0, -398.0, CREAM, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0)
    _s0_box(m, sx - 22.0, sy - 92.0, -398.0, sx + 22.0, sy + 96.0, -390.0, WIN, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0)
    _s0_box(m, sx - 25.0, sy - 102.0, -390.0, sx + 25.0, sy + 108.0, -386.0, CREAM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)
    # Twin side paddlewheel housings (port & starboard sponsons strictly outside sx±28!)
    _s0_box(m, sx - 44.0, sy - 30.0, -432.0, sx - 28.0, sy + 34.0, -394.0, OAK, mats={"pz": CREAM}, visible_faces=("nx", "ny", "py", "pz"), tex_scale=32.0)
    _s0_box(m, sx + 28.0, sy - 30.0, -432.0, sx + 44.0, sy + 34.0, -394.0, OAK, mats={"pz": CREAM}, visible_faces=("px", "ny", "py", "pz"), tex_scale=32.0)
    # Upper wheelhouse bridge cabin [Z=-386..-366] + tall steamship funnel (revolved!)
    _s0_box(m, sx - 15.0, sy + 12.0, -386.0, sx + 15.0, sy + 58.0, -366.0, CREAM, mats={"py": WIN}, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
    m.add_revolved_mesh(
        sx, sy - 8.0,
        [(9.0, -386.0), (8.0, -342.0), (9.5, -338.0), (7.5, -318.0), (1.0, -316.0)],
        IRON, segments=12, uv_scale=32.0, lm_patch_tiles=2, cap_top=True, haze_mix=0.08, haze_rgb=HAZE_RGB,
    )

    # Two 1943 Danube Tow-Barges (South of Chain Bridge & East of Margaret Island)
    for bx, by in ((2085.0, -960.0), (2485.0, 2920.0)):
        _s0_box(m, bx - 24.0, by - 110.0, -435.0, bx + 24.0, by + 110.0, -418.0, IRON, visible_faces=("nx", "px", "pz"), tex_scale=48.0)
        _s0_wedge(m, bx - 24.0, by + 110.0, -435.0, bx + 24.0, by + 152.0, -418.0, "-y", IRON, mat_sides=IRON)
        _s0_wedge(m, bx - 24.0, by - 152.0, -435.0, bx + 24.0, by - 110.0, -418.0, "+y", IRON, mat_sides=IRON)
        _s0_box(m, bx - 18.0, by - 84.0, -418.0, bx + 18.0, by + 64.0, -406.0, OAK, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0)
        _s0_box(m, bx - 14.0, by - 104.0, -418.0, bx + 14.0, by - 86.0, -396.0, CREAM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)


# =============================================================================
# 3. CASTLE HILL ESCARPMENT, VÁRALAGÚT, SIKLÓ, VÁRKERT BAZÁR & NAGY-RONDELLA
# =============================================================================

def _build_escarpment_strip(
    m: CoD2MapBuilder,
    u_count: int, v_count: int,
    eval_fn,
    mat: str,
    uv_scale: float = 192.0,
    ao_strength: float = 0.24,
):
    """Helper to build a smooth organic escarpment crag or grassy talus heightfield strip."""
    xg = np.zeros((u_count, v_count), dtype=np.float64)
    yg = np.zeros((u_count, v_count), dtype=np.float64)
    zg = np.zeros((u_count, v_count), dtype=np.float64)
    us = np.linspace(0.0, 1.0, u_count)
    vs = np.linspace(0.0, 1.0, v_count)
    for i, u in enumerate(us):
        for j, v in enumerate(vs):
            xg[i, j], yg[i, j], zg[i, j] = eval_fn(float(u), float(v))
    xg, yg, zg = _ensure_positive_jacobian(xg, yg, zg)
    m.add_terrain_heightfield(
        xg, yg, zg, mat,
        uv_scale=uv_scale, lm_patch_tiles=8,
        haze_rgb=HAZE_RGB, haze_start_r=1700.0, haze_end_r=4380.0,
        max_haze=0.35, ao_strength=ao_strength, max_radius=4370.0,
    )


def _build_castle_hill_escarpment_and_landmarks(m: CoD2MapBuilder):
    """
    Undulating Castle Hill dolomite crags & grassy talus around all 4 sides (Z = -18..-412),
    parted cleanly at Y in [-294..+48] for Clark Ádám tér, Budai Váralagút & Budavári Sikló,
    plus Várkert Bazár (Y in [-1150..-420]) and Circular 20-seg Medieval Nagy-Rondella.
    """
    # --- 3A. East Escarpment South of Tunnel [Y in -1416..-296]: Dolomite Crags + Talus ---
    def _east_south_crag(u: float, v: float):
        yv = -1416.0 + v * (-296.0 - (-1416.0))
        rib = 18.0 * math.sin(yv / 62.0) * math.sin(math.pi * u) + 9.0 * math.cos(yv / 29.0) * u * (1.0 - u)
        xv = 962.0 + u * 166.0 + rib
        zv = -18.0 - 228.0 * (u ** 0.86) + 14.0 * math.cos(yv / 54.0) * math.sin(math.pi * u)
        return xv, yv, zv

    def _east_south_talus(u: float, v: float):
        yv = -1416.0 + v * (-296.0 - (-1416.0))
        # Meet Várkert Bazár upper back terrace cleanly across Y in [-1150..-420]
        in_varkert = _smoothstep((yv + 1170.0) / 60.0) * (1.0 - _smoothstep((yv + 440.0) / 60.0))
        x_end = 1254.0 * in_varkert + 1286.0 * (1.0 - in_varkert)
        z_end = -302.0 * in_varkert + (-412.0) * (1.0 - in_varkert)
        xv = 1116.0 + u * (x_end - 1116.0)
        zv = -236.0 + u * (z_end - (-236.0)) + 9.0 * math.sin(yv / 85.0) * math.sin(math.pi * u)
        return xv, yv, zv

    _build_escarpment_strip(m, 9, 22, _east_south_crag, CLIFF, uv_scale=160.0, ao_strength=0.28)
    _build_escarpment_strip(m, 7, 22, _east_south_talus, GRASS, uv_scale=192.0, ao_strength=0.22)

    # --- 3B. East Escarpment North of Sikló [Y in +48..+1416]: Dolomite Crags + Talus ---
    def _east_north_crag(u: float, v: float):
        yv = 48.0 + v * (1416.0 - 48.0)
        rib = 20.0 * math.sin(yv / 68.0 + 0.7) * math.sin(math.pi * u) + 10.0 * math.cos(yv / 33.0) * u * (1.0 - u)
        xv = 962.0 + u * 174.0 + rib
        zv = -18.0 - 224.0 * (u ** 0.84) + 15.0 * math.sin(yv / 58.0) * math.sin(math.pi * u)
        return xv, yv, zv

    def _east_north_talus(u: float, v: float):
        yv = 48.0 + v * (1416.0 - 48.0)
        xv = 1122.0 + u * 144.0 + 10.0 * math.sin(yv / 90.0) * math.sin(math.pi * u)
        zv = -232.0 - 180.0 * (u ** 1.05) + 8.0 * math.cos(yv / 76.0) * math.sin(math.pi * u)
        return xv, yv, zv

    _build_escarpment_strip(m, 9, 24, _east_north_crag, CLIFF, uv_scale=160.0, ao_strength=0.28)
    _build_escarpment_strip(m, 7, 24, _east_north_talus, GRASS, uv_scale=192.0, ao_strength=0.22)

    # Grassy crown over the Váralagút tunnel portal + rocky spur between Tunnel & Sikló
    def _tunnel_crown_slope(u: float, v: float):
        yv = -296.0 + v * (48.0 - (-296.0))
        # Above tunnel (Y in -296..-146) stops at X=1106, Z=-206; between Tunnel & Sikló (-146..-84) drops lower
        in_spur = _smoothstep((yv + 150.0) / 18.0) * (1.0 - _smoothstep((yv + 88.0) / 18.0))
        x_end = 1106.0 + 140.0 * in_spur
        z_end = -204.0 - 206.0 * in_spur
        # Over Sikló upper headwall (Y in -84..+48), narrow rocky collar X=962..972, Z=-18..-38
        in_siklo = _smoothstep((yv + 86.0) / 12.0)
        x_end = x_end * (1.0 - in_siklo) + 974.0 * in_siklo
        z_end = z_end * (1.0 - in_siklo) + (-42.0) * in_siklo
        xv = 962.0 + u * (x_end - 962.0)
        zv = -18.0 + u * (z_end - (-18.0)) + 5.0 * math.sin(math.pi * u) * (1.0 - in_siklo)
        return xv, yv, zv

    _build_escarpment_strip(m, 6, 16, _tunnel_crown_slope, GRASS, uv_scale=160.0, ao_strength=0.22)

    # --- 3C. West Escarpment [X in -1360..-1058, Y in -1416..+1416] ---
    def _west_crag(u: float, v: float):
        yv = -1416.0 + v * 2832.0
        rib = -16.0 * math.sin(yv / 74.0) * math.sin(math.pi * u)
        xv = -1058.0 - 148.0 * (1.0 - u) + rib
        zv = -238.0 + 220.0 * (u ** 1.12) + 12.0 * math.cos(yv / 64.0) * math.sin(math.pi * u)
        return xv, yv, zv

    def _west_talus(u: float, v: float):
        yv = -1416.0 + v * 2832.0
        xv = -1356.0 + 162.0 * u - 10.0 * math.cos(yv / 95.0) * math.sin(math.pi * u)
        zv = -412.0 + 184.0 * (u ** 0.95) + 7.0 * math.sin(yv / 88.0) * math.sin(math.pi * u)
        return xv, yv, zv

    _build_escarpment_strip(m, 8, 26, _west_crag, CLIFF, uv_scale=160.0, ao_strength=0.26)
    _build_escarpment_strip(m, 7, 26, _west_talus, GRASS, uv_scale=192.0, ao_strength=0.20)

    # --- 3D. South Escarpment [X in -1180..+1080, Y in -1700..-1410] (sculpted cleanly behind Nagy-Rondella) ---
    def _south_crag(u: float, v: float):
        xv = -1180.0 + u * (1080.0 - (-1180.0))
        yv = -1565.0 + v * (-1410.0 - (-1565.0)) - 14.0 * math.sin(xv / 72.0) * math.sin(math.pi * v)
        zv = -244.0 + 226.0 * (v ** 1.10) + 12.0 * math.cos(xv / 60.0) * math.sin(math.pi * v)
        return xv, yv, zv

    def _south_talus(u: float, v: float):
        xv = -1240.0 + u * (1140.0 - (-1240.0))
        yv = -1710.0 + v * (-1545.0 - (-1710.0)) - 10.0 * math.cos(xv / 90.0) * math.sin(math.pi * v)
        zv = -412.0 + 178.0 * (v ** 0.96) + 7.0 * math.sin(xv / 84.0) * math.sin(math.pi * v)
        return xv, yv, zv

    _build_escarpment_strip(m, 22, 8, _south_crag, CLIFF, uv_scale=160.0, ao_strength=0.26)
    _build_escarpment_strip(m, 22, 7, _south_talus, GRASS, uv_scale=192.0, ao_strength=0.20)

    # --- 3E. North Escarpment [X in -1180..+1080, Y in +1410..+1700] ---
    def _north_crag(u: float, v: float):
        xv = -1180.0 + u * (1080.0 - (-1180.0))
        yv = 1410.0 + v * (1565.0 - 1410.0) + 14.0 * math.sin(xv / 70.0) * math.sin(math.pi * v)
        zv = -18.0 - 224.0 * (v ** 0.88) + 12.0 * math.sin(xv / 62.0) * math.sin(math.pi * v)
        return xv, yv, zv

    def _north_talus(u: float, v: float):
        xv = -1240.0 + u * (1140.0 - (-1240.0))
        yv = 1545.0 + v * (1710.0 - 1545.0) + 10.0 * math.cos(xv / 88.0) * math.sin(math.pi * v)
        zv = -234.0 - 178.0 * (v ** 1.04) + 7.0 * math.cos(xv / 80.0) * math.sin(math.pi * v)
        return xv, yv, zv

    _build_escarpment_strip(m, 22, 8, _north_crag, CLIFF, uv_scale=160.0, ao_strength=0.26)
    _build_escarpment_strip(m, 22, 7, _north_talus, GRASS, uv_scale=192.0, ao_strength=0.20)

    # --- 3F. Clark Ádám tér & Neo-Classical Budai Váralagút Tunnel Portal (X ≈ 1120, Y ≈ -220) ---
    # Clark Ádám tér roundabout flowerbed & limestone curb ring (cx=1300, cy=-220)
    m.add_revolved_mesh(
        1300.0, -220.0,
        [(46.0, -412.0), (46.0, -404.0), (40.0, -403.0)],
        TRIM, segments=18, uv_scale=64.0, lm_patch_tiles=3, cap_top=False,
    )
    m.add_revolved_mesh(
        1300.0, -220.0,
        [(40.0, -403.0), (24.0, -399.0), (1.0, -397.5)],
        GRASS, segments=18, uv_scale=96.0, lm_patch_tiles=3, cap_top=True,
    )

    # Neo-Classical Tunnel Portal Facade (Adam Clark, 1857) centered at Y = -220.0, X = 1116..1134
    # Left & right rusticated portal piers around the arched tunnel mouth [Y=-246..-194]
    _s0_box(m, 1044.0, -290.0, -412.0, 1116.0, -246.0, -252.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=96.0)
    _s0_box(m, 1044.0, -194.0, -412.0, 1116.0, -150.0, -252.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=96.0)
    # Upper spandrel wall above tunnel arch [Z=-304..-252]
    _s0_box(m, 1044.0, -246.0, -304.0, 1116.0, -194.0, -252.0, STONE, visible_faces=("nx", "px", "nz"), tex_scale=96.0)
    # Deep dark recessed tunnel bore [X=1086..1116, Y=-246..-194, Z=-412..-304]
    _s0_box(m, 1044.0, -246.0, -412.0, 1086.0, -194.0, -304.0, WIN, visible_faces=("px",), tex_scale=64.0)
    _s0_box(m, 1086.0, -246.0, -412.0, 1116.0, -242.0, -304.0, GOTHIC, visible_faces=("px", "py"), tex_scale=64.0)
    _s0_box(m, 1086.0, -198.0, -412.0, 1116.0, -194.0, -304.0, GOTHIC, visible_faces=("px", "ny"), tex_scale=64.0)
    # Arched tunnel intrados haunch wedges + proud central keystone
    _s0_wedge(m, 1086.0, -242.0, -322.0, 1116.0, -226.0, -304.0, "-y", TRIM, mat_sides=TRIM)
    _s0_wedge(m, 1086.0, -214.0, -322.0, 1116.0, -198.0, -304.0, "+y", TRIM, mat_sides=TRIM)
    _s0_box(m, 1116.0, -225.0, -310.0, 1122.0, -215.0, -292.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0)
    # 4 Giant Doric Fluted Pilasters proud of X=1116 [X=1116..1126, Z=-412..-252]
    for py0, py1 in ((-286.0, -272.0), (-262.0, -248.0), (-192.0, -178.0), (-168.0, -154.0)):
        _s0_box(m, 1116.0, py0, -412.0, 1126.0, py1, -252.0, COL, visible_faces=("px", "ny", "py"), tex_scale=64.0)
    # Monumental Entablature, Triglyph Frieze, Overhanging Cornice & Attic Crest [Z=-252..-206]
    _s0_box(m, 1044.0, -292.0, -252.0, 1128.0, -148.0, -234.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=64.0)
    _s0_box(m, 1042.0, -296.0, -234.0, 1136.0, -144.0, -224.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)
    _s0_box(m, 1108.0, -266.0, -224.0, 1128.0, -174.0, -208.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)
    _s0_box(m, 1128.0, -234.0, -222.0, 1132.0, -206.0, -204.0, TRIM, visible_faces=("px", "ny", "py", "pz"), tex_scale=32.0)

    # --- 3G. Budavári Sikló Funicular Track, Stepped Retaining Walls & 2 Wooden Carriages (Y ≈ -80..+40) ---
    # Inclined stone viaduct ramp [X=972..1336, Y=-66..+26, Z=-410..-36]
    _s0_wedge(m, 972.0, -66.0, -410.0, 1336.0, 26.0, -36.0, "-x", ASHLAR, mat_sides="caulk", mat_high_back=STONE, mat_bottom="caulk", tex_scale=96.0)
    # Stepped limestone cheek retaining walls flanking the incline [Y=-80..-66 & Y=+26..+40]
    n_steps_siklo = 6
    dx_sk = (1336.0 - 972.0) / n_steps_siklo
    for ks in range(n_steps_siklo):
        sx0 = round(972.0 + ks * dx_sk, 1)
        sx1 = round(972.0 + (ks + 1) * dx_sk, 1)
        zt = round(-30.0 - (ks * 0.86 / n_steps_siklo) * 356.0, 1)
        vis_s = ("px", "ny", "py", "pz") if ks > 0 else ("nx", "px", "ny", "py", "pz")
        _s0_box(m, sx0, -80.0, -412.0, sx1, -66.0, zt, STONE, mats={"pz": TRIM}, visible_faces=vis_s, tex_scale=64.0)
        _s0_box(m, sx0,  26.0, -412.0, sx1,  40.0, zt, STONE, mats={"pz": TRIM}, visible_faces=vis_s, tex_scale=64.0)

    # Twin parallel wrought-iron funicular track ribbons ascending the viaduct
    for ry_tr in (-43.0, 3.0):
        rail_pts = [
            (1332.0, ry_tr, -404.0),
            (1212.0, ry_tr, -281.0),
            (1092.0, ry_tr, -158.0),
            ( 976.0, ry_tr,  -38.0),
        ]
        m.add_ribbon_extrusion(rail_pts, width=4.0, height=3.5, material=IRON, uv_scale=48.0, lm_patch_tiles=2)

    # Lower Sikló Neo-Renaissance entrance pavilion at Clark Ádám tér
    m.add_rotated_building(
        cx=1372.0, cy=-20.0, z0=-412.0,
        length=52.0, depth=104.0, h_wall=72.0, h_roof=22.0, yaw_deg=0.0,
        mat_wall=OCHRE, mat_roof=COPPER, mat_trim=TRIM, roof_type="hipped",
    )

    # Two ascending stepped wooden funicular carriages passing mid-slope (Zero Z-fight!)
    for cx_car, cy_car, cz_car in ((1112.0, 3.0, -172.0), (1196.0, -43.0, -258.0)):
        _s0_box(m, cx_car - 28.0, cy_car - 13.0, cz_car, cx_car + 28.0, cy_car + 13.0, cz_car + 26.0, OAK, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)
        _s0_box(m, cx_car - 24.0, cy_car - 12.0, cz_car + 26.0, cx_car + 24.0, cy_car + 12.0, cz_car + 38.0, WIN, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0)
        _s0_box(m, cx_car - 30.0, cy_car - 15.0, cz_car + 38.0, cx_car + 30.0, cy_car + 15.0, cz_car + 43.0, COPPER, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)

    # --- 3H. Várkert Bazár (Miklós Ybl Neo-Renaissance Arcades, Loggias & Gloriette Pavilions, Y ≈ -1150..-420) ---
    pavilions_y = [(-1150.0, -1054.0), (-834.0, -736.0), (-516.0, -420.0)]
    for py0, py1 in pavilions_y:
        ym = 0.5 * (py0 + py1)
        _s0_box(m, 1252.0, py0, -412.0, 1376.0, py1, -332.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=96.0)
        _s0_box(m, 1256.0, py0 + 2.0, -332.0, 1372.0, py1 - 2.0, -262.0, OCHRE, mats={"px": CREAM}, visible_faces=("nx", "px", "ny", "py"), tex_scale=96.0)
        _s0_box(m, 1252.0, py0 - 2.0, -262.0, 1378.0, py1 + 2.0, -254.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)
        m.add_revolved_mesh(
            1315.0, ym,
            [(48.0, -254.0), (42.0, -234.0), (26.0, -214.0), (9.0, -204.0), (1.0, -196.0)],
            COPPER, segments=8, uv_scale=64.0, lm_patch_tiles=3, cap_top=True,
        )

    # Two Neo-Renaissance Arcaded Retaining Loggia Wings strictly between the 3 pavilions
    for wy0, wy1 in ((-1054.0, -834.0), (-736.0, -516.0)):
        _s0_box(m, 1252.0, wy0, -412.0, 1344.0, wy1, -306.0, OCHRE, mats={"nx": ASHLAR, "px": WIN}, visible_faces=("nx", "px"), tex_scale=96.0)
        for py_col in np.linspace(wy0 + 18.0, wy1 - 28.0, 6):
            _s0_box(m, 1344.0, float(py_col), -412.0, 1352.0, float(py_col) + 10.0, -306.0, COL, visible_faces=("px", "ny", "py"), tex_scale=48.0)
        _s0_box(m, 1252.0, wy0, -306.0, 1354.0, wy1, -296.0, TRIM, visible_faces=("nx", "px", "nz", "pz"), tex_scale=64.0)
        _s0_box(m, 1346.0, wy0 + 2.0, -296.0, 1354.0, wy1 - 2.0, -284.0, STONE, visible_faces=("nx", "px", "pz"), tex_scale=48.0)

    # --- 3I. Circular 20-Segment Medieval Nagy-Rondella Cannon Bastion (cx=-120, cy=-1540, Z=-380..-36) ---
    # Strictly outside playable Y >= -1408 (max radius = 124 -> max Y = -1416 < -1408!)
    rondella_wall_profile = [
        (124.0, -380.0),
        (119.0, -260.0),
        (113.0,  -88.0),  # Battered medieval ashlar drum
        (117.5,  -82.0),  # Stone torus cordon moulding
        (117.5,  -76.0),
        (113.0,  -72.0),
        (113.0,  -36.0),  # Curved medieval cannon parapet
        (102.0,  -36.0),  # Parapet coping top
    ]
    m.add_revolved_mesh(
        -120.0, -1540.0, rondella_wall_profile, GOTHIC,
        segments=20, uv_scale=128.0, lm_patch_tiles=6, cap_bottom=False, cap_top=False,
    )
    # Recessed circular flagstone cannon platform inside the parapet rim
    m.add_revolved_mesh(
        -120.0, -1540.0,
        [(102.0, -36.0), (101.0, -52.0), (2.0, -52.0)],
        FLAG, segments=20, uv_scale=96.0, lm_patch_tiles=4, cap_top=True,
    )


# =============================================================================
# 4. THREE ICONIC 1943 DANUBE BRIDGES WITH SMOOTH CATENARIES & CURVED ARCHES
# =============================================================================

def _build_three_1943_danube_bridges(m: CoD2MapBuilder):
    # -------------------------------------------------------------------------
    # 4A. SZÉCHENYI CHAIN BRIDGE (Széchenyi Lánchíd, Y ≈ -220.0)
    # -------------------------------------------------------------------------
    cy_cb = -220.0
    cb_y0, cb_y1 = cy_cb - 56.0, cy_cb + 56.0  # [-276 .. -164]
    xb_cb, xp_cb = _danube_banks(cy_cb)        # ~1480, ~2500

    # Buda & Pest Stone Abutments + 4 Sculpted Stone Lions on Moulded Pedestals
    for ax0, ax1, face_dir in ((xb_cb - 52.0, xb_cb + 12.0, 1.0), (xp_cb - 12.0, xp_cb + 52.0, -1.0)):
        _s0_box(m, ax0, cb_y0 - 20.0, -410.0, ax1, cb_y1 + 20.0, -228.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=96.0)
        mx = 0.5 * (ax0 + ax1)
        for ly0, ly1 in ((cb_y0 - 18.0, cb_y0 - 2.0), (cb_y1 + 2.0, cb_y1 + 18.0)):
            lym = 0.5 * (ly0 + ly1)
            # Moulded limestone lion pedestal [Z=-228..-196]
            _s0_box(m, mx - 20.0, ly0, -228.0, mx + 20.0, ly1, -196.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0)
            # Sculpted reclining stone lion (torso + raised chest/mane + head facing toward bridge center)
            _s0_box(m, mx - 15.0, lym - 5.5, -196.0, mx + 15.0, lym + 5.5, -184.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
            hx0 = (mx + 3.0) if face_dir > 0 else (mx - 15.0)
            hx1 = (mx + 15.0) if face_dir > 0 else (mx - 3.0)
            _s0_box(m, hx0, lym - 6.0, -184.0, hx1, lym + 6.0, -173.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)

    # Continuous Bridge Roadway Deck [X=xb_cb-40 .. xp_cb+40, Z=-228..-204]
    _s0_box(
        m, xb_cb - 40.0, cb_y0, -228.0, xp_cb + 40.0, cb_y1, -204.0,
        OAK, mats={"pz": FLAG, "nz": IRON},
        visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=96.0,
    )

    # 2 Monumental Neo-Classical Stone River Pylons with Arched Roadway Portals
    p1_x0, p1_x1 = 1732.0, 1808.0
    p2_x0, p2_x1 = 2172.0, 2248.0
    for px0, px1 in ((p1_x0, p1_x1), (p2_x0, p2_x1)):
        # Cutwater river pier base + upstream/downstream triangular ice-breakers [Z=-436..-228]
        _s0_box(m, px0 - 14.0, cb_y0 - 20.0, -436.0, px1 + 14.0, cb_y1 + 20.0, -228.0, ASHLAR, visible_faces=("nx", "px", "pz"), tex_scale=112.0)
        _s0_wedge(m, px0 - 14.0, cb_y1 + 20.0, -436.0, px1 + 14.0, cb_y1 + 46.0, -228.0, "-y", ASHLAR, mat_sides=ASHLAR)
        _s0_wedge(m, px0 - 14.0, cb_y0 - 46.0, -436.0, px1 + 14.0, cb_y0 - 20.0, -228.0, "+y", ASHLAR, mat_sides=ASHLAR)
        # Outer & central pier legs framing twin arched portals above roadway [Z=-204..-56]
        for ly_a, ly_b in ((cb_y0 - 14.0, cb_y0 + 8.0), (cy_cb - 8.0, cy_cb + 8.0), (cb_y1 - 8.0, cb_y1 + 14.0)):
            _s0_box(m, px0, ly_a, -204.0, px1, ly_b, -56.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=96.0)
        # Arched portal intrados wedges inside the two carriageway lanes
        for lane_y0, lane_y1 in ((cb_y0 + 8.0, cy_cb - 8.0), (cy_cb + 8.0, cb_y1 - 8.0)):
            _s0_wedge(m, px0 + 2.0, lane_y0, -76.0, px1 - 2.0, lane_y0 + 12.0, -56.0, "-y", TRIM, mat_sides=TRIM)
            _s0_wedge(m, px0 + 2.0, lane_y1 - 12.0, -76.0, px1 - 2.0, lane_y1, -56.0, "+y", TRIM, mat_sides=TRIM)
        # Classical entablature attic, dentil cornice & chain-saddle capstones [Z=-56..+36]
        _s0_box(m, px0 - 4.0, cb_y0 - 18.0, -56.0, px1 + 4.0, cb_y1 + 18.0, 12.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=96.0)
        _s0_box(m, px0 - 10.0, cb_y0 - 24.0, 12.0, px1 + 10.0, cb_y1 + 24.0, 26.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=64.0)
        _s0_box(m, px0 + 6.0, cb_y0 - 14.0, 26.0, px1 - 6.0, cb_y1 + 14.0, 38.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)

    # Stiffening Iron Truss Parapets strictly partitioned between the 2 stone pylons
    for sx0, sx1 in ((xb_cb - 36.0, p1_x0), (p1_x1, p2_x0), (p2_x1, xp_cb + 36.0)):
        _s0_box(m, sx0, cb_y0, -204.0, sx1, cb_y0 + 6.0, -188.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)
        _s0_box(m, sx0, cb_y1 - 6.0, -204.0, sx1, cb_y1, -188.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)

    # Smooth Continuous Parabolic Suspension Chains (add_ribbon_extrusion) + Vertical Hanger Rods
    for y_chain in (cb_y0 + 3.0, cb_y1 - 3.0):
        # Center main parabolic chain [p1_x1 .. p2_x0]
        main_pts = []
        for k in range(21):
            t = k / 20.0
            xv = p1_x1 + t * (p2_x0 - p1_x1)
            zv = 30.0 - 204.0 * 4.0 * t * (1.0 - t)
            main_pts.append((round(xv, 1), y_chain, round(zv, 1)))
            if 1 <= k <= 19 and (k % 2 == 1) and (zv - 8.0) > -186.0:
                _s0_box(m, xv - 1.4, y_chain - 1.4, -188.0, xv + 1.4, y_chain + 1.4, zv - 4.0, IRON, visible_faces=("nx", "px", "ny", "py"), tex_scale=24.0)
        m.add_ribbon_extrusion(main_pts, width=5.5, height=6.5, material=IRON, uv_scale=48.0, lm_patch_tiles=3)

        # Buda side-span parabolic half-chain [xb_cb-24 .. p1_x0]
        buda_side_pts = []
        for k in range(11):
            t = k / 10.0
            xv = (xb_cb - 24.0) + t * (p1_x0 - (xb_cb - 24.0))
            zv = -200.0 + 230.0 * (t ** 1.35)
            buda_side_pts.append((round(xv, 1), y_chain, round(zv, 1)))
            if 2 <= k <= 9 and (k % 2 == 0) and (zv - 8.0) > -186.0:
                _s0_box(m, xv - 1.3, y_chain - 1.3, -188.0, xv + 1.3, y_chain + 1.3, zv - 4.0, IRON, visible_faces=("nx", "px", "ny", "py"), tex_scale=24.0)
        m.add_ribbon_extrusion(buda_side_pts, width=5.0, height=6.0, material=IRON, uv_scale=48.0, lm_patch_tiles=2)

        # Pest side-span parabolic half-chain [p2_x1 .. xp_cb+24]
        pest_side_pts = []
        for k in range(11):
            t = k / 10.0
            xv = p2_x1 + t * ((xp_cb + 24.0) - p2_x1)
            zv = -200.0 + 230.0 * ((1.0 - t) ** 1.35)
            pest_side_pts.append((round(xv, 1), y_chain, round(zv, 1)))
            if 1 <= k <= 8 and (k % 2 == 0) and (zv - 8.0) > -186.0:
                _s0_box(m, xv - 1.3, y_chain - 1.3, -188.0, xv + 1.3, y_chain + 1.3, zv - 4.0, IRON, visible_faces=("nx", "px", "ny", "py"), tex_scale=24.0)
        m.add_ribbon_extrusion(pest_side_pts, width=5.0, height=6.0, material=IRON, uv_scale=48.0, lm_patch_tiles=2)

    # -------------------------------------------------------------------------
    # 4B. 150° V-BENT MARGARET BRIDGE (Margit híd, Y ≈ +2360.0)
    # -------------------------------------------------------------------------
    # Authentic 150° V-bend apex at the southern tip of Margaret Island (15° southward angle per wing)
    xb_mg, xp_mg = _danube_banks(2290.0)
    p_buda = (xb_mg - 26.0, 2282.0)
    p_apex = (0.5 * (xb_mg + xp_mg) - 8.0, 2416.0)
    p_pest = (xp_mg + 26.0, 2282.0)

    # V-Bent Bridge Deck & Iron Parapet Ribbons + Short Spur onto Margaret Island
    deck_v_pts = [
        (p_buda[0], p_buda[1], -232.0),
        (0.5 * (p_buda[0] + p_apex[0]), 0.5 * (p_buda[1] + p_apex[1]), -225.0),
        (p_apex[0], p_apex[1], -220.0),
        (0.5 * (p_apex[0] + p_pest[0]), 0.5 * (p_apex[1] + p_pest[1]), -225.0),
        (p_pest[0], p_pest[1], -232.0),
    ]
    m.add_ribbon_extrusion(deck_v_pts, width=76.0, height=16.0, material=FLAG, uv_scale=128.0, lm_patch_tiles=4, haze_mix=0.18, haze_rgb=HAZE_RGB)
    for dy_par in (-35.0, 35.0):
        par_pts = [(px, py + dy_par, pz + 11.0) for (px, py, pz) in deck_v_pts]
        m.add_ribbon_extrusion(par_pts, width=5.0, height=9.0, material=IRON, uv_scale=64.0, lm_patch_tiles=3, haze_mix=0.18, haze_rgb=HAZE_RGB)

    # Connecting island branch spur from V-apex onto Margaret Island southern tip
    m.add_ribbon_extrusion(
        [(p_apex[0], p_apex[1] + 10.0, -224.0), (p_apex[0], 2468.0, -310.0), (p_apex[0], 2520.0, -406.0)],
        width=54.0, height=14.0, material=STONE, uv_scale=96.0, lm_patch_tiles=2, haze_mix=0.20, haze_rgb=HAZE_RGB,
    )

    # Central Island Wing Pier + 4 River Piers + 6 Curved Steel Arch Ribs (3 per Danube branch!)
    for wing_a, wing_b in ((p_buda, p_apex), (p_apex, p_pest)):
        for bay in range(3):
            f0 = bay / 3.0
            f1 = (bay + 1) / 3.0
            xa, ya = wing_a[0] + f0 * (wing_b[0] - wing_a[0]), wing_a[1] + f0 * (wing_b[1] - wing_a[1])
            xb_s, yb_s = wing_a[0] + f1 * (wing_b[0] - wing_a[0]), wing_a[1] + f1 * (wing_b[1] - wing_a[1])
            za_deck = -232.0 + 12.0 * (f0 if wing_a == p_buda else (1.0 - f0))
            zb_deck = -232.0 + 12.0 * (f1 if wing_a == p_buda else (1.0 - f1))

            # Stone river pier at intermediate division f1 (bay 0 and bay 1)
            if bay < 2:
                _s0_box(m, xb_s - 18.0, yb_s - 48.0, -436.0, xb_s + 18.0, yb_s + 48.0, zb_deck - 8.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=96.0)

            # Curved parabolic steel arch ribs (upstream & downstream twin ribs for crisp 3D depth)
            for rib_off, rib_mat in ((-28.0, OCHRE), (28.0, IRON)):
                arch_pts = []
                for k in range(11):
                    u = k / 10.0
                    rx = xa + u * (xb_s - xa)
                    ry = ya + u * (yb_s - ya) + rib_off
                    z_crown = 0.5 * (za_deck + zb_deck) - 12.0
                    rz = (z_crown - 106.0) + 106.0 * (1.0 - (2.0 * u - 1.0) ** 2)
                    arch_pts.append((round(rx, 1), round(ry, 1), round(rz, 1)))
                m.add_ribbon_extrusion(arch_pts, width=7.0, height=9.0, material=rib_mat, uv_scale=64.0, lm_patch_tiles=2, haze_mix=0.18, haze_rgb=HAZE_RGB)

    # Central V-apex monumental stone pier (with Emil Picault prow pier base)
    _s0_box(m, p_apex[0] - 28.0, p_apex[1] - 54.0, -436.0, p_apex[0] + 28.0, p_apex[1] + 44.0, -228.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=96.0)

    # -------------------------------------------------------------------------
    # 4C. 1943 WHITE ELIZABETH SUSPENSION BRIDGE (Régi Erzsébet híd, Y ≈ -1760.0)
    # -------------------------------------------------------------------------
    cy_eb = -1760.0
    eb_y0, eb_y1 = cy_eb - 38.0, cy_eb + 38.0
    xb_eb, xp_eb = _danube_banks(cy_eb)

    # Uninterrupted single-span white stiffening truss roadway deck [Z=-232..-210]
    _s0_box(
        m, xb_eb - 34.0, eb_y0, -232.0, xp_eb + 34.0, eb_y1, -210.0,
        CREAM, mats={"pz": FLAG},
        visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=96.0,
    )

    # Pre-1945 Ornate Pale-Cream Steel-Frame Eclectic Portal Towers on Buda & Pest Banks
    eb_p1_x = xb_eb + 34.0
    eb_p2_x = xp_eb - 34.0
    for px_c in (eb_p1_x, eb_p2_x):
        # Stone bank pier base [Z=-436..-232]
        _s0_box(m, px_c - 26.0, eb_y0 - 20.0, -436.0, px_c + 26.0, eb_y1 + 20.0, -232.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=96.0)
        # Twin tall ornate steel-frame portal legs [Z=-232..+8]
        for ly0, ly1 in ((eb_y0 - 16.0, eb_y0 - 1.0), (eb_y1 + 1.0, eb_y1 + 16.0)):
            _s0_box(m, px_c - 18.0, ly0, -232.0, px_c + 18.0, ly1, 8.0, CREAM, visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0)
            # Finial spire caps on each portal tower leg [Z=+8..+28]
            _s0_box(m, px_c - 14.0, ly0 + 2.0, 8.0, px_c + 14.0, ly1 - 2.0, 24.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0)
        # Upper ornate cross-braced steel portal architrave & lattice transom [Z=-46..+4]
        _s0_box(m, px_c - 16.0, eb_y0 - 1.0, -46.0, px_c + 16.0, eb_y1 + 1.0, -28.0, CREAM, visible_faces=("nx", "px", "nz", "pz"), tex_scale=64.0)
        _s0_box(m, px_c - 14.0, eb_y0 - 1.0, -14.0, px_c + 14.0, eb_y1 + 1.0, 4.0, CREAM, visible_faces=("nx", "px", "nz", "pz"), tex_scale=64.0)

    # Smooth Continuous Parabolic Suspension Chains & Vertical Hangers
    for y_ec in (eb_y0 - 6.0, eb_y1 + 6.0):
        eb_main_pts = []
        for k in range(23):
            t = k / 22.0
            xv = (eb_p1_x + 16.0) + t * ((eb_p2_x - 16.0) - (eb_p1_x + 16.0))
            zv = 14.0 - 208.0 * 4.0 * t * (1.0 - t)
            eb_main_pts.append((round(xv, 1), y_ec, round(zv, 1)))
            if 1 <= k <= 21 and (k % 2 == 1) and (zv - 6.0) > -208.0:
                _s0_box(m, xv - 1.2, y_ec - 1.2, -210.0, xv + 1.2, y_ec + 1.2, zv - 3.0, CREAM, visible_faces=("nx", "px", "ny", "py"), tex_scale=24.0)
        m.add_ribbon_extrusion(eb_main_pts, width=5.0, height=6.0, material=CREAM, uv_scale=48.0, lm_patch_tiles=3, haze_mix=0.14, haze_rgb=HAZE_RGB)

        # Landward anchor backstay chains
        m.add_ribbon_extrusion(
            [(xb_eb - 52.0, y_ec, -214.0), (xb_eb - 10.0, y_ec, -108.0), (eb_p1_x - 16.0, y_ec, 14.0)],
            width=4.5, height=5.5, material=CREAM, uv_scale=48.0, lm_patch_tiles=2, haze_mix=0.14, haze_rgb=HAZE_RGB,
        )
        m.add_ribbon_extrusion(
            [(eb_p2_x + 16.0, y_ec, 14.0), (xp_eb + 10.0, y_ec, -108.0), (xp_eb + 52.0, y_ec, -214.0)],
            width=4.5, height=5.5, material=CREAM, uv_scale=48.0, lm_patch_tiles=2, haze_mix=0.14, haze_rgb=HAZE_RGB,
        )


# =============================================================================
# 5. GELLÉRT HILL (44×36) + CITADELLA & 3 OVERLAPPING BUDA MOUNTAIN RANGES
# =============================================================================

def _gellert_base_elevation(xv: float, yv: float) -> float:
    """Smooth organic whaleback elevation function for Gellért Hill (Z = -412 .. +336)."""
    # Summit ridge axis running WNW -> ESE from (160, -2710) to (890, -2710)
    xc_ridge = max(180.0, min(900.0, xv))
    yc_ridge = -2710.0 - 0.08 * (xc_ridge - 540.0)

    dx = xv - xc_ridge
    dy = yv - yc_ridge

    # Asymmetric flanks: steeper toward the eastern Danube cliff (dx > 0) & northern Elizabeth Bridge scarp
    sx = 380.0 if dx > 0.0 else 640.0
    sy = 540.0 if dy > 0.0 else 680.0
    r2 = (dx / sx) ** 2 + (dy / sy) ** 2

    # Flattened summit plateau table for the 1943 Citadella (Z ≈ +330..+336)
    dome = math.exp(-0.92 * (r2 ** 1.18))
    # Secondary western Hegyalja / Gellérthegy spur
    spur_d2 = ((xv + 80.0) / 480.0) ** 2 + ((yv + 2580.0) / 520.0) ** 2
    spur = 0.28 * math.exp(-1.1 * spur_d2)

    undul = 11.0 * math.sin(xv / 135.0) * math.cos(yv / 155.0) * max(0.0, 1.0 - 0.35 * r2) * min(1.0, r2 * 2.5)
    h_norm = min(1.0, dome + spur * (1.0 - 0.7 * dome))
    z = -412.0 + 748.0 * h_norm + undul
    return max(-412.0, min(336.0, z))


def _build_gellert_hill_citadella_and_buda_mountains(m: CoD2MapBuilder):
    # --- 5A. Gellért Hill Exact 44×36 SmoothMesh Heightfield (budavar_park_grass, Z = -412..+336) ---
    nx_g, ny_g = 44, 36
    xg_g = np.zeros((nx_g, ny_g), dtype=np.float64)
    yg_g = np.zeros((nx_g, ny_g), dtype=np.float64)
    zg_g = np.zeros((nx_g, ny_g), dtype=np.float64)

    ys_g = np.linspace(-3800.0, -1680.0, ny_g)
    us_g = np.linspace(0.0, 1.0, nx_g)
    for j, yv in enumerate(ys_g):
        xb, _ = _danube_banks(float(yv))
        x_east = min(1485.0, xb - 34.0)
        for i, u in enumerate(us_g):
            xv = -400.0 + u * (x_east - (-400.0))
            rv = math.hypot(xv, float(yv))
            yv_c = float(yv) if rv <= MAX_R_SAFE else float(yv) * (MAX_R_SAFE / rv)
            xg_g[i, j] = xv
            yg_g[i, j] = yv_c
            # Force clean zero-step transition down to -412 along outer perimeter edges
            edge_u = _smoothstep(u / 0.08) * _smoothstep((1.0 - u) / 0.07)
            edge_v = _smoothstep((j / (ny_g - 1)) / 0.09) * _smoothstep((1.0 - j / (ny_g - 1)) / 0.09)
            edge_m = edge_u * edge_v
            z_raw = _gellert_base_elevation(xv, yv_c)
            zg_g[i, j] = -412.0 + edge_m * (z_raw - (-412.0))

    xg_g, yg_g, zg_g = _ensure_positive_jacobian(xg_g, yg_g, zg_g)
    m.add_terrain_heightfield(
        xg_g, yg_g, zg_g, GRASS,
        uv_scale=224.0, lm_patch_tiles=12,
        haze_rgb=HAZE_RGB, haze_start_r=1750.0, haze_end_r=4380.0,
        max_haze=0.28, ao_strength=0.24, max_radius=4370.0,
    )

    # --- 5B. Overlapping Sheer Eastern White Dolomite Cliff Face (budavar_cliff_rock, plunging to X ≈ +1475) ---
    nx_c, ny_c = 16, 32
    xg_c = np.zeros((nx_c, ny_c), dtype=np.float64)
    yg_c = np.zeros((nx_c, ny_c), dtype=np.float64)
    zg_c = np.zeros((nx_c, ny_c), dtype=np.float64)
    ys_c = np.linspace(-3480.0, -1760.0, ny_c)
    us_c = np.linspace(0.0, 1.0, nx_c)

    for j, yv in enumerate(ys_c):
        xb, _ = _danube_banks(float(yv))
        x_toe = min(1480.0, xb - 32.0)
        v_frac = j / (ny_c - 1)
        v_env = math.sin(math.pi * v_frac) ** 0.75
        for i, u in enumerate(us_c):
            xv = 940.0 + u * (x_toe - 940.0)
            z_hill = _gellert_base_elevation(xv, float(yv))
            # Dramatic jagged dolomite crag ribs protruding +12..+34u proud of the eastern grassy flank
            crag_arch = math.sin(math.pi * min(1.0, max(0.0, (u - 0.06) / 0.88))) ** 0.8
            crag_ribs = (
                26.0 * crag_arch * v_env
                + 14.0 * crag_arch * v_env * math.sin(float(yv) / 58.0 + 3.0 * u)
                + 8.0 * crag_arch * v_env * math.cos(float(yv) / 27.0 - 4.0 * u)
            )
            # Tuck inner/outer margins 6u below grass so cliff bursts organically out of the mountain!
            tuck = -8.0 * (1.0 - _smoothstep(u / 0.12) * _smoothstep((1.0 - u) / 0.10) * _smoothstep(v_frac / 0.10) * _smoothstep((1.0 - v_frac) / 0.10))
            xg_c[i, j] = xv
            yg_c[i, j] = float(yv)
            zg_c[i, j] = max(-411.5, z_hill + crag_ribs + tuck)

    xg_c, yg_c, zg_c = _ensure_positive_jacobian(xg_c, yg_c, zg_c)
    m.add_terrain_heightfield(
        xg_c, yg_c, zg_c, CLIFF,
        uv_scale=176.0, lm_patch_tiles=8,
        haze_rgb=HAZE_RGB, haze_start_r=1750.0, haze_end_r=4380.0,
        max_haze=0.24, ao_strength=0.30, max_radius=4370.0,
    )

    # --- 5C. 1943 Habsburg Citadella on Gellért Summit (Z = +328..+392, NO 1947 Statue!) ---
    # 18-Segment Semicircular Western Artillery Rondella [cx=220, cy=-2715]
    cit_west_prof = [
        (114.0, 314.0),
        (106.0, 376.0),
        (110.0, 381.0),
        (107.0, 392.0),
        ( 2.0,  386.0),
    ]
    m.add_revolved_mesh(
        220.0, -2715.0, cit_west_prof, STONE,
        segments=18, phi_start_deg=90.0, phi_end_deg=270.0,
        uv_scale=96.0, lm_patch_tiles=4, cap_top=True, haze_mix=0.14, haze_rgb=HAZE_RGB,
    )
    # 18-Segment Semicircular Eastern Danube Rondella [cx=860, cy=-2745]
    cit_east_prof = [
        (98.0, 314.0),
        (90.0, 374.0),
        (94.0, 379.0),
        (91.0, 390.0),
        ( 2.0, 384.0),
    ]
    m.add_revolved_mesh(
        860.0, -2745.0, cit_east_prof, STONE,
        segments=18, phi_start_deg=-90.0, phi_end_deg=90.0,
        uv_scale=96.0, lm_patch_tiles=4, cap_top=True, haze_mix=0.14, haze_rgb=HAZE_RGB,
    )
    # Battered limestone fortress curtain walls connecting the two semicircular rondellas
    _s0_box(m, 224.0, -2824.0, 316.0, 856.0, -2636.0, 382.0, STONE, mats={"pz": FLAG}, visible_faces=("ny", "py", "pz"), tex_scale=112.0)
    _s0_box(m, 226.0, -2828.0, 382.0, 854.0, -2814.0, 390.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=64.0)
    _s0_box(m, 226.0, -2646.0, 382.0, 854.0, -2632.0, 390.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=64.0)

    # --- 5D. 3 Overlapping Continuous Forested Buda Mountain Ranges (Progressive Haze 0.16 -> 0.30 -> 0.46) ---
    def _build_polar_mountain_range(
        r_min: float, r_max: float,
        th_deg_min: float, th_deg_max: float,
        nr: int, nth: int,
        peaks: list[tuple[float, float, float, float, float]],  # (r_pk, th_deg_pk, h_above_base, sig_r, sig_th_deg)
        max_haze: float,
    ):
        xg = np.zeros((nr, nth), dtype=np.float64)
        yg = np.zeros((nr, nth), dtype=np.float64)
        zg = np.zeros((nr, nth), dtype=np.float64)
        rs = np.linspace(r_min, r_max, nr)
        ths = np.linspace(math.radians(th_deg_min), math.radians(th_deg_max), nth)
        for i, rv in enumerate(rs):
            u_r = i / (nr - 1)
            env_r = _smoothstep(u_r / 0.16) * _smoothstep((1.0 - u_r) / 0.18)
            for j, th in enumerate(ths):
                u_t = j / (nth - 1)
                env_t = _smoothstep(u_t / 0.12) * _smoothstep((1.0 - u_t) / 0.12)
                xv = rv * math.cos(th)
                yv = rv * math.sin(th)
                th_d = math.degrees(th)
                h_sum = 0.0
                for r_pk, th_pk, h_pk, sr, sth in peaks:
                    d2 = ((rv - r_pk) / sr) ** 2 + ((th_d - th_pk) / sth) ** 2
                    h_sum += h_pk * math.exp(-0.95 * d2)
                ridge_noise = (
                    22.0 * math.sin(xv / 240.0 + 0.6) * math.cos(yv / 260.0)
                    + 12.0 * math.cos(xv / 115.0 - yv / 130.0)
                )
                z_val = -412.0 + env_r * env_t * max(0.0, h_sum + ridge_noise)
                xg[i, j] = xv
                yg[i, j] = yv
                zg[i, j] = z_val

        xg, yg, zg = _ensure_positive_jacobian(xg, yg, zg)
        m.add_terrain_heightfield(
            xg, yg, zg, GRASS,
            uv_scale=256.0, lm_patch_tiles=10,
            haze_rgb=HAZE_RGB, haze_start_r=1700.0, haze_end_r=4400.0,
            max_haze=max_haze, ao_strength=0.22, max_radius=4370.0,
        )

    # Ridge 1 (Foreground SW–NW): Sas-hegy, Naphegy & Kis-Sváb-hegy (R ≈ 1880..2720, Z up to +260, max_haze=0.16)
    _build_polar_mountain_range(
        r_min=1880.0, r_max=2740.0, th_deg_min=126.0, th_deg_max=238.0,
        nr=15, nth=36,
        peaks=[
            (2320.0, 218.0, 635.0, 260.0, 14.0),  # Sas-hegy (Z ≈ +223)
            (2180.0, 196.0, 565.0, 240.0, 13.0),  # Naphegy / Orbánhegy spur (Z ≈ +153)
            (2360.0, 166.0, 610.0, 250.0, 14.0),  # Márton-hegy
            (2340.0, 146.0, 672.0, 260.0, 14.0),  # Kis-Sváb-hegy (Z ≈ +260)
        ],
        max_haze=0.16,
    )

    # Ridge 2 (Midground W–NW): Svábhegy & János-hegy (R ≈ 2660..3660, Z up to +530, max_haze=0.30)
    _build_polar_mountain_range(
        r_min=2660.0, r_max=3660.0, th_deg_min=128.0, th_deg_max=224.0,
        nr=17, nth=38,
        peaks=[
            (3140.0, 204.0, 760.0, 320.0, 15.0),  # Széchenyi-hegy / Normafa
            (3180.0, 182.0, 845.0, 330.0, 14.0),  # Svábhegy (Z ≈ +433)
            (3220.0, 160.0, 942.0, 340.0, 14.0),  # János-hegy Summit (Z ≈ +530!)
            (3160.0, 142.0, 740.0, 300.0, 13.0),  # Hunyad-orom
        ],
        max_haze=0.30,
    )

    # Concentric 4-Tier Circular Neo-Romanesque Erzsébet-kilátó on János-hegy Summit (R=3220, az=160°)
    jh_th = math.radians(160.0)
    jh_cx = round(3220.0 * math.cos(jh_th), 1)  # -3025.8
    jh_cy = round(3220.0 * math.sin(jh_th), 1)  # +1101.3
    kilato_profile = [
        (88.0, 496.0),  # Seated solidly into the +526 summit crown
        (80.0, 548.0),  # Tier 1 wide battered circular stone terrace
        (84.0, 553.0),
        (60.0, 555.0),
        (56.0, 584.0),  # Tier 2 circular arcaded gallery
        (60.0, 588.0),
        (40.0, 590.0),
        (37.0, 618.0),  # Tier 3 slender belvedere drum
        (41.0, 622.0),
        (23.0, 624.0),
        (21.0, 648.0),  # Tier 4 crowning watch-turret
        (24.0, 652.0),
        (14.0, 666.0),
        ( 1.0, 682.0),  # Conical Neo-Romanesque finial tip
    ]
    m.add_revolved_mesh(
        jh_cx, jh_cy, kilato_profile, STONE,
        segments=16, uv_scale=64.0, lm_patch_tiles=4,
        cap_bottom=False, cap_top=True, haze_mix=0.28, haze_rgb=HAZE_RGB,
    )

    # Ridge 3 (Far NW–N): Rózsadomb & Hármashatár-hegy (R ≈ 2860..4250, Z up to +440, max_haze=0.46)
    _build_polar_mountain_range(
        r_min=2860.0, r_max=4250.0, th_deg_min=76.0, th_deg_max=152.0,
        nr=15, nth=36,
        peaks=[
            (3220.0, 134.0, 695.0, 340.0, 14.0),  # Gugger-hegy /Rózsadomb upper ridge (Z ≈ +283)
            (3660.0, 114.0, 852.0, 390.0, 15.0),  # Hármashatár-hegy Summit (Z ≈ +440!)
            (3740.0,  92.0, 770.0, 380.0, 14.0),  # Tábor-hegy / Csúcs-hegy sweeping toward Óbuda
        ],
        max_haze=0.46,
    )


# =============================================================================
# 6. 24-SEG PARLIAMENT & BASILICA + 128 STREET-ROTATED HISTORIC BUDAPEST BLOCKS
# =============================================================================

def _build_parliament_and_basilica(m: CoD2MapBuilder):
    # -------------------------------------------------------------------------
    # 6A. HUNGARIAN PARLIAMENT (Országház, cx=2760, cy=+1080, Z=-412..+172)
    # -------------------------------------------------------------------------
    pcx, pcy = 2760.0, 1080.0
    # Riverfront Neo-Gothic Stone Terrace Podium [Z=-412..-378]
    _s0_box(m, pcx - 188.0, pcy - 490.0, -412.0, pcx + 188.0, pcy + 490.0, -378.0, STONE, mats={"pz": FLAG}, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=128.0)

    # North & South Neo-Gothic Chamber Arcade Wings (Upper & Lower Houses)
    for wy in (pcy - 285.0, pcy + 285.0):
        m.add_rotated_building(
            cx=pcx, cy=wy, z0=-378.0,
            length=332.0, depth=212.0, h_wall=128.0, h_roof=44.0, yaw_deg=90.0,
            mat_wall=STONE, mat_roof=ROOF, mat_trim=TRIM,
            roof_type="hipped", courtyard=True, haze_mix=0.08, haze_rgb=HAZE_RGB,
        )

    # End Corner Risalit Pavilions [cy = pcy - 465 & pcy + 465]
    for ry in (pcy - 466.0, pcy + 466.0):
        m.add_rotated_building(
            cx=pcx, cy=ry, z0=-378.0,
            length=232.0, depth=46.0, h_wall=136.0, h_roof=46.0, yaw_deg=0.0,
            mat_wall=GOTHIC, mat_roof=COPPER, mat_trim=TRIM,
            roof_type="mansard", courtyard=False, haze_mix=0.08, haze_rgb=HAZE_RGB,
        )

    # Central Crossing Hall Mass [Y=966..1194, Z=-378..-212]
    _s0_box(m, pcx - 134.0, pcy - 114.0, -378.0, pcx + 134.0, pcy + 114.0, -212.0, GOTHIC, mats={"pz": ROOF}, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=112.0)

    # 16 Slender Neo-Gothic Stone Pinnacles (8 Danube riverfront buttress spires + 8 tambour ring pinnacles)
    danube_pin_ys = [660.0, 745.0, 830.0, 915.0, 1245.0, 1330.0, 1415.0, 1500.0]
    for py in danube_pin_ys:
        m.add_revolved_mesh(
            pcx - 114.0, py,
            [(9.0, -252.0), (7.5, -196.0), (9.0, -192.0), (4.5, -166.0), (0.8, -144.0)],
            TRIM, segments=8, uv_scale=48.0, lm_patch_tiles=2, cap_top=True, haze_mix=0.08, haze_rgb=HAZE_RGB,
        )
    for k in range(8):
        ang = math.radians(22.5 + 45.0 * k)
        rx = pcx + 112.0 * math.cos(ang)
        ry = pcy + 112.0 * math.sin(ang)
        m.add_revolved_mesh(
            rx, ry,
            [(10.0, -212.0), (8.0, -134.0), (9.5, -128.0), (5.0, -94.0), (0.8, -64.0)],
            STONE, segments=8, uv_scale=48.0, lm_patch_tiles=2, cap_top=True, haze_mix=0.08, haze_rgb=HAZE_RGB,
        )

    # Twin Tall Neo-Gothic Lancet Spires flanking the central dome facing the Danube
    for ty in (pcy - 116.0, pcy + 116.0):
        m.add_revolved_mesh(
            pcx - 106.0, ty,
            [(18.0, -212.0), (16.0, -68.0), (18.5, -62.0), (10.0, 12.0), (4.0, 62.0), (0.8, 92.0)],
            COPPER, segments=10, uv_scale=64.0, lm_patch_tiles=3, cap_top=True, haze_mix=0.08, haze_rgb=HAZE_RGB,
        )

    # Circular 24-Segment Colonnaded Tambour Drum [Z=-212..-68]
    m.add_revolved_mesh(
        pcx, pcy,
        [(102.0, -212.0), (97.0, -146.0), (101.0, -140.0), (92.0, -76.0), (98.0, -68.0)],
        STONE, segments=24, uv_scale=96.0, lm_patch_tiles=6, haze_mix=0.08, haze_rgb=HAZE_RGB,
    )
    # Smooth Parabolic 24-Segment Neo-Gothic Terracotta/Red Ribbed Dome [Z=-68..+94]
    parl_dome_prof = [
        (96.0, -68.0),
        (93.0, -42.0),
        (86.0, -14.0),
        (76.0,  14.0),
        (62.0,  40.0),
        (45.0,  64.0),
        (27.0,  82.0),
        (16.0,  94.0),
    ]
    m.add_revolved_mesh(
        pcx, pcy, parl_dome_prof, ROOF,
        segments=24, uv_scale=112.0, lm_patch_tiles=6, haze_mix=0.08, haze_rgb=HAZE_RGB,
    )
    # Neo-Gothic Lantern & Slender Finial Spire reaching realistic 96m eye-level Z = +172.0!
    m.add_revolved_mesh(
        pcx, pcy,
        [(18.0, 94.0), (14.5, 120.0), (17.5, 124.0), (8.5, 146.0), (3.2, 162.0), (0.8, 172.0)],
        COPPER, segments=16, uv_scale=48.0, lm_patch_tiles=3, cap_top=True, haze_mix=0.08, haze_rgb=HAZE_RGB,
    )

    # -------------------------------------------------------------------------
    # 6B. ST. STEPHEN'S BASILICA (Szent István-bazilika, cx=3160, cy=+80, Z=-412..+168)
    # -------------------------------------------------------------------------
    bcx, bcy = 3160.0, 80.0
    # Neo-Classical Greek-Cross Body (disjoint central crossing + 4 projecting arms -> Zero Z-fight!)
    _s0_box(m, bcx - 98.0, bcy - 98.0, -412.0, bcx + 98.0, bcy + 98.0, -244.0, CREAM, mats={"pz": COPPER}, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=128.0)
    # West Classical Front Portico + East Sanctuary Apse + North/South Transepts
    m.add_rotated_building(bcx - 134.0, bcy, -412.0, 68.0, 148.0, 148.0, 34.0, 0.0, STONE, COPPER, TRIM, "gable", False, 0.14, HAZE_RGB)
    m.add_rotated_building(bcx + 132.0, bcy, -412.0, 64.0, 136.0, 144.0, 32.0, 0.0, CREAM, COPPER, TRIM, "hipped", False, 0.14, HAZE_RGB)
    m.add_rotated_building(bcx, bcy - 132.0, -412.0, 140.0, 64.0, 146.0, 34.0, 0.0, CREAM, COPPER, TRIM, "gable", False, 0.14, HAZE_RGB)
    m.add_rotated_building(bcx, bcy + 132.0, -412.0, 140.0, 64.0, 146.0, 34.0, 0.0, CREAM, COPPER, TRIM, "gable", False, 0.14, HAZE_RGB)

    # Twin Western Bell Towers with Curved Neo-Renaissance Copper Cupolas
    for bty in (bcy - 108.0, bcy + 108.0):
        _s0_box(m, bcx - 166.0, bty - 28.0, -412.0, bcx - 110.0, bty + 28.0, -176.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=96.0)
        m.add_revolved_mesh(
            bcx - 138.0, bty,
            [(26.0, -176.0), (24.0, -84.0), (27.0, -78.0), (23.0, -44.0), (14.0, -18.0), (5.0, 2.0), (0.8, 18.0)],
            COPPER, segments=12, uv_scale=64.0, lm_patch_tiles=3, cap_top=True, haze_mix=0.14, haze_rgb=HAZE_RGB,
        )

    # Circular 24-Segment Colonnaded Tambour Drum [Z=-244..-62]
    m.add_revolved_mesh(
        bcx, bcy,
        [(94.0, -244.0), (88.0, -166.0), (93.0, -158.0), (84.0, -72.0), (90.0, -62.0)],
        STONE, segments=24, uv_scale=96.0, lm_patch_tiles=6, haze_mix=0.14, haze_rgb=HAZE_RGB,
    )
    # Hemispherical 24-Segment Patinated Copper Dome [Z=-62..+102]
    bas_dome_prof = []
    for k in range(9):
        ang = 0.5 * math.pi * (k / 8.0) * 0.90
        rr = 88.0 * math.cos(ang)
        zz = -62.0 + 166.0 * math.sin(ang)
        bas_dome_prof.append((round(max(15.0, rr), 1), round(zz, 1)))
    m.add_revolved_mesh(
        bcx, bcy, bas_dome_prof, COPPER,
        segments=24, uv_scale=112.0, lm_patch_tiles=6, haze_mix=0.14, haze_rgb=HAZE_RGB,
    )
    # Lantern Cupola & Finial reaching Z = +168.0!
    m.add_revolved_mesh(
        bcx, bcy,
        [(17.0, 102.0), (14.0, 132.0), (16.5, 136.0), (10.0, 150.0), (3.0, 162.0), (0.8, 168.0)],
        COPPER, segments=16, uv_scale=48.0, lm_patch_tiles=3, cap_top=True, haze_mix=0.14, haze_rgb=HAZE_RGB,
    )


def _add_baroque_spire_revolved(
    m: CoD2MapBuilder,
    cx: float, cy: float, z_base: float, height: float, r_base: float,
    haze_mix: float = 0.08,
):
    """Authentic Central-European double-curved Baroque onion/bell copper church spire."""
    prof = [
        (r_base * 1.05, z_base),
        (r_base * 0.88, z_base + 0.16 * height),
        (r_base * 1.18, z_base + 0.34 * height),  # Lower Baroque onion bulb swell
        (r_base * 0.52, z_base + 0.52 * height),  # Open lantern waist constriction
        (r_base * 0.48, z_base + 0.66 * height),
        (r_base * 0.72, z_base + 0.76 * height),  # Upper secondary bulb
        (r_base * 0.22, z_base + 0.90 * height),
        (0.8,           z_base + height),
    ]
    m.add_revolved_mesh(
        cx, cy, prof, COPPER,
        segments=12, uv_scale=64.0, lm_patch_tiles=3,
        cap_bottom=False, cap_top=True, haze_mix=haze_mix, haze_rgb=HAZE_RGB,
    )


def _build_128_rotated_budapest_blocks(m: CoD2MapBuilder):
    """
    Places 128 non-overlapping street-rotated historic Budapest courtyard, mansard, hipped & gable blocks:
      - Víziváros: 26 blocks (yaw = -18°..+14°) + twin-spired Baroque Szent Anna-templom
      - Tabán: 16 picturesque blocks (yaw = -28°..+24°) + Tabáni Alexandriai Szent Katalin-templom
      - Krisztinaváros: 20 blocks (yaw = -22°..+18°) + Krisztinavárosi Havas Boldogasszony-templom
      - 4-Row Pest Urban Sea: 66 blocks (h_wall = 110..162u, strictly R <= 4220u, haze_mix = 0.08 -> 0.34)
        featuring Gresham Palace (+ Art Nouveau cupolas), MTA Palace, Pesti Vigadó & Belvárosi Plébániatemplom!
    """
    WALL_PAL = (CITY, OCHRE, CREAM, ASHLAR)

    # -------------------------------------------------------------------------
    # A. VÍZIVÁROS (26 blocks, yaw = -18°..+14°) + Twin-Spired Szent Anna-templom
    # -------------------------------------------------------------------------
    # Twin-spired Baroque Szent Anna-templom at Batthyány tér (cx=1332, cy=1080, opposite Parliament!)
    m.add_rotated_building(
        cx=1322.0, cy=1080.0, z0=-412.0,
        length=146.0, depth=94.0, h_wall=126.0, h_roof=38.0, yaw_deg=-6.0,
        mat_wall=OCHRE, mat_roof=ROOF, mat_trim=TRIM,
        roof_type="gable", courtyard=False, haze_mix=0.06, haze_rgb=HAZE_RGB,
    )
    # Oval Baroque nave cupola + Twin eastern Batthyány tér bell towers & onion spires
    m.add_revolved_mesh(
        1310.0, 1080.0,
        [(30.0, -250.0), (28.0, -222.0), (20.0, -202.0), (6.0, -190.0), (0.8, -182.0)],
        COPPER, segments=12, uv_scale=64.0, lm_patch_tiles=3, cap_top=True, haze_mix=0.06, haze_rgb=HAZE_RGB,
    )
    for sy_off in (-32.0, 32.0):
        tx, ty = 1384.0, 1080.0 + sy_off
        _s0_box(m, tx - 16.0, ty - 16.0, -412.0, tx + 16.0, ty + 16.0, -230.0, OCHRE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)
        _add_baroque_spire_revolved(m, tx, ty, -230.0, 104.0, 17.0, haze_mix=0.06)

    # 15 blocks along Fő utca & Bem rakpart (Y = +110 .. +2160, parted cleanly around Szent Anna Y=1080)
    fo_utca_ys = [
        130.0, 275.0, 420.0, 570.0, 720.0, 880.0,
        1275.0, 1430.0, 1585.0, 1740.0, 1895.0, 2050.0,
        2210.0, 2540.0, 2740.0,
    ]
    for idx, vy in enumerate(fo_utca_ys):
        xb, _ = _danube_banks(vy)
        cx_v = xb - 118.0 - (idx % 2) * 22.0
        yaw_v = max(-18.0, min(14.0, -14.0 + 26.0 * (idx / max(1, len(fo_utca_ys) - 1)) + ((idx % 3) - 1) * 3.5))
        rtype = ("hipped", "mansard", "gable")[idx % 3]
        m.add_rotated_building(
            cx=round(cx_v, 1), cy=vy, z0=-412.0,
            length=112.0 + (idx % 3) * 14.0, depth=84.0 + (idx % 2) * 14.0,
            h_wall=116.0 + (idx % 4) * 10.0, h_roof=36.0 + (idx % 3) * 5.0,
            yaw_deg=round(yaw_v, 1),
            mat_wall=WALL_PAL[idx % 4], mat_roof=(ROOF if idx % 3 != 1 else COPPER),
            mat_trim=TRIM, roof_type=rtype, courtyard=(idx % 3 == 1),
            haze_mix=0.06 + 0.08 * _smoothstep((vy - 1200.0) / 1800.0), haze_rgb=HAZE_RGB,
        )

    # 11 blocks curving westward along Csalogány utca & Margit körút (North Víziváros, Y = 1760..2260)
    north_vizi_specs = [
        ( 980.0, 1790.0, 148.0, 96.0, -16.0, "hipped",  True),
        ( 760.0, 1830.0, 152.0, 92.0, -12.0, "mansard", True),
        ( 530.0, 1850.0, 144.0, 94.0,  -8.0, "gable",   False),
        ( 290.0, 1840.0, 156.0, 96.0,  -3.0, "hipped",  True),
        (  50.0, 1825.0, 148.0, 92.0,   4.0, "mansard", False),
        (-190.0, 1815.0, 146.0, 94.0,   9.0, "hipped",  True),
        (-440.0, 1805.0, 142.0, 90.0,  13.0, "gable",   False),
        ( 860.0, 2110.0, 164.0, 102.0,-14.0, "mansard", True),
        ( 560.0, 2140.0, 158.0, 98.0,  -6.0, "hipped",  True),
        ( 240.0, 2150.0, 162.0, 96.0,   5.0, "mansard", True),
        ( -80.0, 2130.0, 154.0, 94.0,  12.0, "hipped",  False),
    ]
    for idx, (vx, vy, vl, vd, vyaw, vr, vc) in enumerate(north_vizi_specs):
        m.add_rotated_building(
            cx=vx, cy=vy, z0=-412.0,
            length=vl, depth=vd, h_wall=122.0 + (idx % 4) * 8.0, h_roof=38.0 + (idx % 2) * 6.0,
            yaw_deg=vyaw, mat_wall=WALL_PAL[(idx + 1) % 4],
            mat_roof=(COPPER if vr == "mansard" else ROOF), mat_trim=TRIM,
            roof_type=vr, courtyard=vc, haze_mix=0.10, haze_rgb=HAZE_RGB,
        )

    # -------------------------------------------------------------------------
    # B. TABÁN (16 picturesque blocks, yaw = -28°..+24°) + Szent Katalin-templom
    # -------------------------------------------------------------------------
    # Baroque Tabáni Alexandriai Szent Katalin-templom (cx=910, cy=-1590, facing Döbrentei tér)
    m.add_rotated_building(
        cx=910.0, cy=-1590.0, z0=-412.0,
        length=132.0, depth=78.0, h_wall=114.0, h_roof=36.0, yaw_deg=-16.0,
        mat_wall=OCHRE, mat_roof=ROOF, mat_trim=TRIM, roof_type="gable", haze_mix=0.07, haze_rgb=HAZE_RGB,
    )
    _s0_box(m, 962.0, -1624.0, -412.0, 998.0, -1588.0, -242.0, OCHRE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)
    _add_baroque_spire_revolved(m, 980.0, -1606.0, -242.0, 108.0, 18.0, haze_mix=0.07)

    taban_specs = [
        (1170.0, -1520.0, 118.0, 82.0, -24.0, "hipped", False),
        ( 690.0, -1650.0, 116.0, 78.0, -20.0, "gable",  False),
        ( 490.0, -1730.0, 122.0, 82.0, -14.0, "hipped", False),
        ( 280.0, -1770.0, 118.0, 76.0,  -6.0, "gable",  False),
        (  60.0, -1810.0, 124.0, 80.0,   4.0, "hipped", False),
        (-160.0, -1830.0, 116.0, 78.0,  14.0, "gable",  False),
        (-380.0, -1790.0, 126.0, 82.0,  22.0, "hipped", True),
        (-610.0, -1760.0, 120.0, 78.0,  24.0, "gable",  False),
        (-840.0, -1740.0, 128.0, 84.0,  18.0, "hipped", False),
        (-1070.0,-1720.0, 124.0, 82.0,  10.0, "hipped", True),
        (1140.0, -1960.0, 126.0, 84.0, -28.0, "mansard",False),
        ( 740.0, -1930.0, 120.0, 80.0, -18.0, "hipped", False),
        ( 390.0, -1980.0, 114.0, 76.0,  -8.0, "gable",  False),
        ( -40.0, -2020.0, 118.0, 78.0,   8.0, "hipped", False),
        (-480.0, -2000.0, 122.0, 80.0,  19.0, "gable",  False),
        (-890.0, -1970.0, 126.0, 84.0, -12.0, "hipped", True),
    ]
    for idx, (tx, ty, tl, td, tyaw, tr, tc) in enumerate(taban_specs):
        m.add_rotated_building(
            cx=tx, cy=ty, z0=-412.0,
            length=tl, depth=td, h_wall=96.0 + (idx % 4) * 9.0, h_roof=34.0 + (idx % 3) * 4.0,
            yaw_deg=tyaw, mat_wall=(OCHRE if idx % 2 == 0 else CREAM),
            mat_roof=ROOF, mat_trim=TRIM, roof_type=tr, courtyard=tc,
            haze_mix=0.08, haze_rgb=HAZE_RGB,
        )

    # -------------------------------------------------------------------------
    # C. KRISZTINAVÁROS (20 blocks, yaw = -22°..+18°) + Havas Boldogasszony-templom
    # -------------------------------------------------------------------------
    # Krisztinavárosi Havas Boldogasszony-templom at Krisztina tér (cx=-1610, cy=-320)
    m.add_rotated_building(
        cx=-1610.0, cy=-320.0, z0=-412.0,
        length=148.0, depth=88.0, h_wall=122.0, h_roof=38.0, yaw_deg=12.0,
        mat_wall=CREAM, mat_roof=ROOF, mat_trim=TRIM, roof_type="gable", haze_mix=0.09, haze_rgb=HAZE_RGB,
    )
    _s0_box(m, -1536.0, -334.0, -412.0, -1498.0, -296.0, -234.0, CREAM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)
    _add_baroque_spire_revolved(m, -1517.0, -315.0, -234.0, 110.0, 19.0, haze_mix=0.09)

    # Row 1 along Attila út / Alagút utca (10 blocks) & Row 2 along Krisztina körút beyond Vérmező (10 blocks)
    krisztina_specs = [
        (-1460.0, -1380.0, 144.0, 92.0, -18.0, "hipped",  True),
        (-1480.0, -1130.0, 148.0, 90.0, -12.0, "mansard", False),
        (-1470.0,  -880.0, 142.0, 88.0,  -6.0, "hipped",  True),
        (-1460.0,  -620.0, 146.0, 92.0,   4.0, "gable",   False),
        (-1460.0,   -60.0, 150.0, 94.0,  10.0, "hipped",  True),
        (-1470.0,   200.0, 144.0, 90.0,   6.0, "mansard", False),
        (-1480.0,   460.0, 152.0, 94.0,  -4.0, "hipped",  True),
        (-1470.0,   730.0, 146.0, 90.0, -10.0, "gable",   False),
        (-1450.0,  1000.0, 148.0, 92.0, -16.0, "hipped",  True),
        (-1420.0,  1270.0, 144.0, 90.0, -22.0, "mansard", False),
        # Outer Krisztina körút boulevard row framing the green Vérmező meadow
        (-1820.0, -1240.0, 158.0, 98.0, -16.0, "mansard", True),
        (-1840.0,  -950.0, 154.0, 96.0,  -9.0, "hipped",  True),
        (-1850.0,  -650.0, 152.0, 94.0,  -2.0, "hipped",  False),
        (-1860.0,   -30.0, 160.0, 98.0,   8.0, "mansard", True),
        (-1850.0,   270.0, 156.0, 96.0,  14.0, "hipped",  True),
        (-1840.0,   570.0, 152.0, 94.0,  18.0, "gable",   False),
        (-1830.0,   870.0, 158.0, 98.0,  11.0, "mansard", True),
        (-1800.0,  1170.0, 154.0, 96.0,   3.0, "hipped",  True),
        (-1740.0,  1470.0, 150.0, 94.0,  -8.0, "hipped",  False),
        (-1520.0,  1690.0, 156.0, 96.0, -19.0, "mansard", True),
    ]
    for idx, (kx, ky, kl, kd, kyaw, kr, kc) in enumerate(krisztina_specs):
        m.add_rotated_building(
            cx=kx, cy=ky, z0=-412.0,
            length=kl, depth=kd, h_wall=116.0 + (idx % 4) * 9.0, h_roof=36.0 + (idx % 3) * 5.0,
            yaw_deg=kyaw, mat_wall=WALL_PAL[idx % 4],
            mat_roof=(COPPER if kr == "mansard" else ROOF), mat_trim=TRIM,
            roof_type=kr, courtyard=kc, haze_mix=(0.09 if idx < 10 else 0.13), haze_rgb=HAZE_RGB,
        )

    # -------------------------------------------------------------------------
    # D. 4-ROW PEST URBAN SEA (66 blocks, h_wall = 110..162u, strictly R <= 4220u!)
    # -------------------------------------------------------------------------
    # --- Hero Riverfront Palaces & Belvárosi Plébániatemplom (Row 1, haze_mix = 0.08..0.14) ---
    # 1. Gresham Palace (1906 Art Nouveau masterpiece facing Chain Bridge at cy = -220!)
    _, xp_gr = _danube_banks(-220.0)
    gx_c = xp_gr + 190.0  # ~2690.0
    m.add_rotated_building(
        cx=gx_c, cy=-220.0, z0=-410.0,
        length=236.0, depth=172.0, h_wall=154.0, h_roof=48.0, yaw_deg=90.0,
        mat_wall=CREAM, mat_roof=COPPER, mat_trim=TRIM,
        roof_type="mansard", courtyard=True, haze_mix=0.08, haze_rgb=HAZE_RGB,
    )
    # Gresham Palace Art Nouveau central tower & twin corner mansard cupolas
    m.add_revolved_mesh(
        gx_c - 72.0, -220.0,
        [(24.0, -212.0), (21.0, -184.0), (24.0, -178.0), (16.0, -158.0), (5.0, -144.0), (0.8, -134.0)],
        COPPER, segments=10, uv_scale=48.0, lm_patch_tiles=2, cap_top=True, haze_mix=0.08, haze_rgb=HAZE_RGB,
    )
    for gy_cup in (-316.0, -124.0):
        m.add_revolved_mesh(
            gx_c - 70.0, gy_cup,
            [(18.0, -214.0), (16.0, -194.0), (11.0, -178.0), (0.8, -166.0)],
            COPPER, segments=10, uv_scale=48.0, lm_patch_tiles=2, cap_top=True, haze_mix=0.08, haze_rgb=HAZE_RGB,
        )

    # 2. MTA Palace (Hungarian Academy of Sciences, Neo-Renaissance, cy = +60)
    m.add_rotated_building(
        cx=gx_c - 6.0, cy=60.0, z0=-410.0,
        length=204.0, depth=156.0, h_wall=146.0, h_roof=42.0, yaw_deg=89.0,
        mat_wall=STONE, mat_roof=COPPER, mat_trim=TRIM,
        roof_type="hipped", courtyard=False, haze_mix=0.08, haze_rgb=HAZE_RGB,
    )

    # 3. Pesti Vigadó (Romantic Moorish-Romanesque Concert Hall on Dunakorzó, cy = -860)
    _, xp_vg = _danube_banks(-860.0)
    m.add_rotated_building(
        cx=xp_vg + 186.0, cy=-860.0, z0=-410.0,
        length=216.0, depth=158.0, h_wall=148.0, h_roof=46.0, yaw_deg=91.0,
        mat_wall=OCHRE, mat_roof=COPPER, mat_trim=TRIM,
        roof_type="mansard", courtyard=False, haze_mix=0.09, haze_rgb=HAZE_RGB,
    )

    # 4. Belvárosi Plébániatemplom (Inner-City Parish Church facing Elizabeth Bridge, cy = -1590)
    _, xp_bp = _danube_banks(-1590.0)
    bpx = xp_bp + 176.0
    m.add_rotated_building(
        cx=bpx + 20.0, cy=-1590.0, z0=-410.0,
        length=168.0, depth=96.0, h_wall=134.0, h_roof=40.0, yaw_deg=4.0,
        mat_wall=CREAM, mat_roof=ROOF, mat_trim=TRIM,
        roof_type="gable", courtyard=False, haze_mix=0.11, haze_rgb=HAZE_RGB,
    )
    for by_tw in (-1624.0, -1556.0):
        _s0_box(m, bpx - 80.0, by_tw - 16.0, -410.0, bpx - 46.0, by_tw + 16.0, -234.0, CREAM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)
        _add_baroque_spire_revolved(m, bpx - 63.0, by_tw, -234.0, 98.0, 17.0, haze_mix=0.11)

    # Remaining 14 Row-1 Pest Riverfront Blocks along Dunakorzó, Lipótváros & Ferencváros (total Row 1 = 18 blocks)
    row1_ys = [
        -2960.0, -2700.0, -2440.0, -2180.0, -1930.0,
        -1340.0, -1110.0, -550.0,
         330.0,
        1750.0, 2010.0, 2270.0, 2540.0, 2810.0,
    ]
    for idx, py in enumerate(row1_ys):
        _, xp = _danube_banks(py)
        yaw_r1 = 90.0 + _danube_bank_yaw_deg(py, "pest") + ((idx % 3) - 1) * 3.0
        h_dist = _smoothstep((abs(py) - 800.0) / 2400.0)
        m.add_rotated_building(
            cx=round(xp + 190.0 + (idx % 2) * 16.0, 1), cy=py, z0=-410.0,
            length=192.0 + (idx % 3) * 18.0, depth=148.0 + (idx % 2) * 16.0,
            h_wall=134.0 + (idx % 4) * 7.0, h_roof=40.0 + (idx % 3) * 4.0,
            yaw_deg=round(yaw_r1, 1),
            mat_wall=WALL_PAL[idx % 4], mat_roof=(COPPER if idx % 2 == 0 else ROOF),
            mat_trim=TRIM, roof_type=("mansard" if idx % 2 == 0 else "hipped"),
            courtyard=(idx % 3 != 2),
            haze_mix=round(0.08 + 0.08 * h_dist, 3), haze_rgb=HAZE_RGB,
        )

    # --- Row 2: Inner Lipótváros & Belváros Courtyard Blocks (18 blocks, X ≈ 3040..3160, haze_mix = 0.16..0.21) ---
    # Parted cleanly around St. Stephen's Basilica (Y in [-160..+320]) & Parliament East Plaza (Y in [+540..+1600] pushed to X=3140)
    row2_ys = [
        -2640.0, -2360.0, -2080.0, -1800.0, -1520.0, -1240.0, -960.0, -680.0, -400.0,
         430.0,   720.0,  1080.0,  1440.0,  1740.0,  2020.0,  2300.0,  2560.0,  2810.0,
    ]
    for idx, py in enumerate(row2_ys):
        _, xp = _danube_banks(py)
        behind_parl = 1.0 if 520.0 <= py <= 1620.0 else 0.0
        cx_r2 = xp + 530.0 + behind_parl * 130.0 + (idx % 2) * 24.0
        # Radial Haussmannian boulevard rotation (Andrássy út / Bajcsy / Üllői radial grid)
        yaw_r2 = 86.0 + 14.0 * math.sin(py / 1100.0) + ((idx % 3) - 1) * 6.0
        m.add_rotated_building(
            cx=round(cx_r2, 1), cy=py, z0=-409.5,
            length=204.0 + (idx % 3) * 16.0, depth=162.0 + (idx % 2) * 18.0,
            h_wall=128.0 + (idx % 5) * 8.0, h_roof=38.0 + (idx % 3) * 5.0,
            yaw_deg=round(yaw_r2, 1),
            mat_wall=WALL_PAL[(idx + 1) % 4], mat_roof=(ROOF if idx % 3 != 0 else COPPER),
            mat_trim=TRIM, roof_type=("mansard", "hipped", "gable")[idx % 3],
            courtyard=(idx % 2 == 0),
            haze_mix=0.17, haze_rgb=HAZE_RGB,
        )

    # --- Row 3: Terézváros, Andrássy út & Erzsébetváros (18 blocks, X ≈ 3420..3560, strictly R <= 4220, haze_mix = 0.25) ---
    row3_ys = np.linspace(-2160.0, 2120.0, 18)
    for idx, py_f in enumerate(row3_ys):
        py = round(float(py_f), 1)
        cx_r3 = 3450.0 + (idx % 3) * 32.0
        # Radial avenue angles (e.g. Andrássy út ~ +22°, Rákóczi út ~ -8°, Üllői út ~ -24°)
        yaw_r3 = (22.0 if 150.0 <= py <= 950.0 else (-18.0 if py < -700.0 else 84.0 + ((idx % 4) - 1.5) * 9.0))
        m.add_rotated_building(
            cx=cx_r3, cy=py, z0=-409.0,
            length=196.0 + (idx % 2) * 22.0, depth=158.0 + (idx % 3) * 14.0,
            h_wall=120.0 + (idx % 4) * 10.0, h_roof=38.0 + (idx % 2) * 6.0,
            yaw_deg=round(yaw_r3, 1),
            mat_wall=WALL_PAL[(idx + 2) % 4], mat_roof=(COPPER if idx % 3 == 1 else ROOF),
            mat_trim=TRIM, roof_type=("hipped", "mansard", "hipped")[idx % 3],
            courtyard=(idx % 3 != 2),
            haze_mix=0.25, haze_rgb=HAZE_RGB,
        )

    # --- Row 4: Nagykörút Outer Urban Horizon (12 blocks, X ≈ 3820..3900, Y in [-1440..+1440] -> max R_corner <= 4195 <= 4220!) ---
    row4_ys = np.linspace(-1440.0, 1440.0, 12)
    for idx, py_f in enumerate(row4_ys):
        py = round(float(py_f), 1)
        cx_r4 = 3835.0 + (idx % 2) * 34.0
        yaw_r4 = 88.0 + 12.0 * math.cos(py / 700.0) + ((idx % 3) - 1) * 7.0
        m.add_rotated_building(
            cx=cx_r4, cy=py, z0=-408.5,
            length=194.0 + (idx % 2) * 18.0, depth=156.0,
            h_wall=114.0 + (idx % 4) * 11.0, h_roof=36.0 + (idx % 2) * 6.0,
            yaw_deg=round(yaw_r4, 1),
            mat_wall=WALL_PAL[(idx + 3) % 4], mat_roof=(ROOF if idx % 2 == 0 else COPPER),
            mat_trim=TRIM, roof_type=("hipped" if idx % 2 == 0 else "mansard"),
            courtyard=(idx % 2 == 1),
            haze_mix=0.34, haze_rgb=HAZE_RGB,
        )


# =============================================================================
# MASTER ENTRY POINT FOR SECTOR 0
# =============================================================================

def build_sector_0_budapest_surroundings(m: CoD2MapBuilder):
    """Constructs the complete v1.4 Organic 3D Budapest Panorama Diorama & 64-seg Horizon Ring."""
    m.set_sector(0)

    # 1. Expanded ±4864.0 Sealed Structural Skybox Shell (Z = -640..+1820) + Sub-bedrock Pedestal
    _build_skybox_shell(m)

    # 2. Curved S-Bend Danube, Curved Stone Embankments, Valley Skirts, Margaret Island & 1943 Vessels
    _build_danube_quays_and_valley_skirts(m)
    _build_margaret_island_and_vessels(m)

    # 3. Organic Castle Hill Escarpment, Váralagút Portal, Sikló, Várkert Bazár & Circular Nagy-Rondella
    _build_castle_hill_escarpment_and_landmarks(m)

    # 4. Three Iconic 1943 Danube Bridges (Chain Bridge, 150° V-Bent Margaret Bridge, White Elizabeth Bridge)
    _build_three_1943_danube_bridges(m)

    # 5. Organic SmoothMesh Gellért Hill (44×36) + Cliff + 1943 Citadella & 3 Buda Mountain Ranges + Erzsébet-kilátó
    _build_gellert_hill_citadella_and_buda_mountains(m)

    # 6. Proportional 24-Seg Revolved Parliament & Basilica + 128 Street-Rotated Historic Budapest Blocks
    _build_parliament_and_basilica(m)
    _build_128_rotated_budapest_blocks(m)

    # 7. 64-Segment Sky-Fused Cylindrical Horizon Ring at R = 4450.0 (Z = -440..+760)
    m.add_cylindrical_horizon_ring(
        radius=4450.0,
        z_bottom=-440.0,
        z_top=760.0,
        segments=64,
        vista_materials=(
            "budavar_vista_east",
            "budavar_vista_south",
            "budavar_vista_west",
            "budavar_vista_north",
        ),
    )
