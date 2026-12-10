#!/usr/bin/python3
"""
Sector 0: Multi-Layered 360° 3D Out-of-Bounds Budapest Panorama Diorama (1943-Accurate)
-------------------------------------------------------------------------------------
Constructs 4 physical non-colliding depth layers around playable Castle Hill:
  Layer 0: Expanded sealed skybox [-4608..+4608, -4608..+4608, -640..+1920] + non-overlapping 360° terrain partition
  Layer 1: Castle Hill dolomite cliffs, Várkert Bazár arcade, Budavári Sikló funicular, Nagy-Rondella,
           Víziváros + twin-spired Szent Anna-templom, Tabán + parish church, Krisztinaváros & Vérmező
  Layer 2: Sunlit 3D Danube river, Buda/Pest stone quays, 1943 paddle steamer, monumental 3D Széchenyi Chain Bridge
           (twin arched stone pylons + 3D parabolic chains & hangers), Margaret Bridge + wooded Margaret Island
           & Water Tower (North), 1943 single-span Elizabeth Suspension Bridge (South)
  Layer 3: Full 3D Neo-Gothic Hungarian Parliament (Országház), 3D St. Stephen's Basilica, Dunakorzó palaces
           (Gresham, MTA, Vigadó), 24+ deep Pest skyline blocks; South 3D Gellért Hill cliffs + 1943 Citadella;
           West 3 overlapping 3D forested Buda Hill ridges + János-hegy Erzsébet-kilátó lookout tower
  Layer 4: Seamless 16-sided cylindrical atmospheric horizon ring at R=4250 with cyclic edge cross-blending
           and top sky dissolve into sky_toujane.

ALL decorative Sector 0 meshes strictly enforce collide=False, detail=True, casts_shadow=False and ZERO Z-fighting.
"""

import math
from d3dbsp_compiler import CoD2MapBuilder, QuadFace


# Shorter local aliases mapped to guaranteed self-contained budavar_* custom assets
STONE   = "budavar_soskut_stone"
ASHLAR  = "budavar_palota_ashlar"
GOTHIC  = "budavar_gothic_ashlar"
TRIM    = "budavar_trim_limestone"
CLIFF   = "budavar_cliff_rock"
COPPER  = "budavar_copper_slate"
ROOF    = "budavar_terracotta_roof"
OCHRE   = "budavar_baroque_ochre"
CREAM   = "budavar_baroque_cream"
CITY    = "budavar_city_facade"
GRASS   = "budavar_park_grass"
FLAG    = "budavar_paving_flagstone"
IRON    = "budavar_wrought_iron"
OAK     = "budavar_dark_oak"
WATER   = "budavar_danube_water"
COL     = "budavar_column_fluted"
WIN     = "budavar_window_dark"


def _add_city_block(
    m: CoD2MapBuilder,
    x0: float, y0: float, x1: float, y1: float,
    z_ground: float, h_wall: float, h_roof: float,
    mat_wall: str = CITY, mat_roof: str = ROOF,
    ridge_axis: str = "y", with_chimneys: bool = True,
):
    """Non-colliding 3D historic Budapest house/palace block with cornice, pitched roof & chimneys."""
    z_eave = z_ground + h_wall
    z_ridge = z_eave + h_roof
    # Main facade box (bottom caulked on z_ground, top caulked under roof)
    m.add_detail_box(
        x0, y0, z_ground, x1, y1, z_eave - 6.0,
        mat_wall, visible_faces=("nx", "px", "ny", "py"),
        tex_scale=160.0, collide=False, casts_shadow=False,
    )
    # Overhanging stone cornice belt [z_eave-6..z_eave] (proud by 4u all around)
    m.add_detail_box(
        x0 - 4.0, y0 - 4.0, z_eave - 6.0, x1 + 4.0, y1 + 4.0, z_eave,
        TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"),
        tex_scale=64.0, collide=False, casts_shadow=False,
    )
    # Real 3D pitched gable roof
    m.add_gable_roof(
        x0 - 2.0, y0 - 2.0, x1 + 2.0, y1 + 2.0, z_eave, z_ridge,
        ridge_axis, mat_roof, mat_gable=mat_wall, tex_scale=128.0,
        detail=True, collide=False, casts_shadow=False,
    )
    if with_chimneys and (x1 - x0) >= 80.0 and (y1 - y0) >= 80.0:
        cx = round(0.5 * (x0 + x1))
        cy = round(0.5 * (y0 + y1))
        if ridge_axis == "y":
            cy_c = round(y0 + 0.25 * (y1 - y0))
            m.add_detail_box(
                cx - 6.0, cy_c - 6.0, z_ridge - 4.0, cx + 6.0, cy_c + 6.0, z_ridge + 22.0,
                CREAM, visible_faces=("nx", "px", "ny", "py", "pz"),
                tex_scale=32.0, collide=False, casts_shadow=False,
            )
        else:
            cx_c = round(x0 + 0.25 * (x1 - x0))
            m.add_detail_box(
                cx_c - 6.0, cy - 6.0, z_ridge - 4.0, cx_c + 6.0, cy + 6.0, z_ridge + 22.0,
                CREAM, visible_faces=("nx", "px", "ny", "py", "pz"),
                tex_scale=32.0, collide=False, casts_shadow=False,
            )


def _add_church_landmark(
    m: CoD2MapBuilder,
    cx: float, cy: float, z_ground: float,
    nave_hx: float, nave_hy: float, h_nave: float,
    twin_towers: bool = False, dome_radius: float = 0.0,
    mat_wall: str = OCHRE, mat_spire: str = COPPER,
):
    """3D landmark church (nave + facade gable/pediment + single or twin baroque spires)."""
    _add_city_block(m, cx - nave_hx, cy - nave_hy, cx + nave_hx, cy + nave_hy, z_ground, h_nave, 42.0, mat_wall=mat_wall, mat_roof=ROOF, ridge_axis="x", with_chimneys=False)
    z_top_nave = z_ground + h_nave
    if twin_towers:
        for sy_s in (-nave_hy * 0.56, nave_hy * 0.56):
            tx0, tx1 = cx - nave_hx - 24.0, cx - nave_hx
            ty0, ty1 = cy + sy_s - 20.0, cy + sy_s + 20.0
            t_top = z_top_nave + 84.0
            m.add_detail_box(tx0, ty0, z_ground, tx1, ty1, t_top, mat_wall, visible_faces=("nx", "px", "ny", "py"), tex_scale=128.0, collide=False, casts_shadow=False)
            m.add_detail_box(tx0 - 3.0, ty0 - 3.0, t_top, tx1 + 3.0, ty1 + 3.0, t_top + 10.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
            m.add_conical_roof(0.5 * (tx0 + tx1), 0.5 * (ty0 + ty1), t_top + 10.0, t_top + 96.0, 26.0, 8, mat_spire, tex_scale=64.0, collide=False, casts_shadow=False)
    else:
        tx0, tx1 = cx - nave_hx - 32.0, cx - nave_hx
        ty0, ty1 = cy - 24.0, cy + 24.0
        t_top = z_top_nave + 96.0
        m.add_detail_box(tx0, ty0, z_ground, tx1, ty1, t_top, mat_wall, visible_faces=("nx", "px", "ny", "py"), tex_scale=128.0, collide=False, casts_shadow=False)
        m.add_detail_box(tx0 - 3.0, ty0 - 3.0, t_top, tx1 + 3.0, ty1 + 3.0, t_top + 10.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
        m.add_conical_roof(0.5 * (tx0 + tx1), 0.5 * (ty0 + ty1), t_top + 10.0, t_top + 108.0, 30.0, 8, mat_spire, tex_scale=64.0, collide=False, casts_shadow=False)
    if dome_radius > 0.0:
        d_z0 = z_top_nave + 42.0
        dr = dome_radius * 0.78
        m.add_detail_box(cx - dr, cy - dr, z_top_nave, cx + dr, cy + dr, d_z0, CREAM, visible_faces=("nx", "px", "ny", "py"), tex_scale=96.0, collide=False, casts_shadow=False)
        m.add_conical_roof(cx, cy, d_z0, d_z0 + dome_radius * 1.6, dome_radius, 10, mat_spire, tex_scale=96.0, collide=False, casts_shadow=False)


def _add_stepped_suspension_cable(
    m: CoD2MapBuilder,
    x_start: float, x_end: float, y_center: float,
    z_a: float, z_b: float, z_sag: float,
    n_seg: int, half_w: float = 2.5, thick: float = 5.0,
    with_hangers: bool = True, z_deck_top: float = -188.0,
):
    """Builds a 3D parabolic catenary suspension chain + vertical iron hanger rods with ZERO overlap."""
    dx = (x_end - x_start) / n_seg
    for i in range(n_seg):
        sx0 = round(x_start + i * dx, 1)
        sx1 = round(x_start + (i + 1) * dx, 1)
        t0 = i / n_seg
        t1 = (i + 1) / n_seg
        # Linear blend + upward-opening parabolic curve
        z0 = (1.0 - t0) * z_a + t0 * z_b - z_sag * 4.0 * t0 * (1.0 - t0)
        z1 = (1.0 - t1) * z_a + t1 * z_b - z_sag * 4.0 * t1 * (1.0 - t1)
        zm = 0.5 * (z0 + z1)
        z_bot = round(zm - 0.5 * thick, 1)
        z_top = round(zm + 0.5 * thick, 1)
        m.add_detail_box(
            sx0, y_center - half_w, z_bot, sx1, y_center + half_w, z_top,
            IRON, visible_faces=("nx", "px", "ny", "py", "nz", "pz"),
            tex_scale=32.0, collide=False, casts_shadow=False,
        )
        if with_hangers and (z_bot - z_deck_top) > 6.0:
            hx = round(0.5 * (sx0 + sx1), 1)
            m.add_detail_box(
                hx - 1.5, y_center - 1.5, z_deck_top, hx + 1.5, y_center + 1.5, z_bot,
                IRON, visible_faces=("nx", "px", "ny", "py"),
                tex_scale=24.0, collide=False, casts_shadow=False,
            )


def _add_gellert_or_buda_hill_tier(
    m: CoD2MapBuilder,
    x0: float, y0: float, x1: float, y1: float,
    z_bot: float, z_top: float,
    slope_east: float = 0.0, slope_west: float = 0.0,
    slope_north: float = 0.0, slope_south: float = 0.0,
    mat_top: str = GRASS, mat_side: str = GRASS, mat_east: str = GRASS,
):
    """Non-overlapping core plateau + optional 3D sloped mountain flanks (strictly disjoint XY rectangles)."""
    m.add_detail_box(
        x0, y0, z_bot, x1, y1, z_top,
        mat_side, mats={"pz": mat_top, "px": mat_east, "nz": "caulk"},
        visible_faces=("nx", "px", "ny", "py", "pz"),
        tex_scale=256.0, collide=False, casts_shadow=False,
    )
    if slope_east > 0.0:
        m.add_sloped_wedge(
            x1, y0, z_bot, x1 + slope_east, y1, z_top,
            "-x", mat_east, mat_sides=mat_east, mat_high_back="caulk", mat_bottom="caulk",
            tex_scale=256.0, detail=True, collide=False, casts_shadow=False,
        )
    if slope_west > 0.0:
        m.add_sloped_wedge(
            x0 - slope_west, y0, z_bot, x0, y1, z_top,
            "+x", mat_side, mat_sides=mat_side, mat_high_back="caulk", mat_bottom="caulk",
            tex_scale=256.0, detail=True, collide=False, casts_shadow=False,
        )
    if slope_north > 0.0:
        m.add_sloped_wedge(
            x0, y1, z_bot, x1, y1 + slope_north, z_top,
            "-y", mat_side, mat_sides=mat_side, mat_high_back="caulk", mat_bottom="caulk",
            tex_scale=256.0, detail=True, collide=False, casts_shadow=False,
        )
    if slope_south > 0.0:
        m.add_sloped_wedge(
            x0, y0 - slope_south, z_bot, x1, y0, z_top,
            "+y", mat_side, mat_sides=mat_side, mat_high_back="caulk", mat_bottom="caulk",
            tex_scale=256.0, detail=True, collide=False, casts_shadow=False,
        )


def build_sector_0_budapest_surroundings(m: CoD2MapBuilder):
    m.set_sector(0)

    # =========================================================================
    # LAYER 0: OUTER SEALED SKYBOX SHELL & NON-OVERLAPPING 360° TERRAIN PARTITION
    # =========================================================================
    SX, SY, SZ0, SZ1 = 4608.0, 4608.0, -640.0, 1920.0
    WALL = 32.0
    m.add_box(-SX - WALL, -SY - WALL, SZ0 - WALL, SX + WALL, SY + WALL, SZ0, mat_all="caulk", mats={"pz": GRASS}, tex_scale=256.0, unlit=True)
    m.add_box(-SX - WALL, -SY - WALL, SZ1, SX + WALL, SY + WALL, SZ1 + WALL, mat_all="caulk", mats={"nz": "sky_toujane"}, unlit=True)
    m.add_box(-SX - WALL, -SY - WALL, SZ0, -SX, SY + WALL, SZ1, mat_all="caulk", mats={"px": "sky_toujane"}, unlit=True)
    m.add_box(SX, -SY - WALL, SZ0, SX + WALL, SY + WALL, SZ1, mat_all="caulk", mats={"nx": "sky_toujane"}, unlit=True)
    m.add_box(-SX, -SY - WALL, SZ0, SX, -SY, SZ1, mat_all="caulk", mats={"py": "sky_toujane"}, unlit=True)
    m.add_box(-SX, SY, SZ0, SX, SY + WALL, SZ1, mat_all="caulk", mats={"ny": "sky_toujane"}, unlit=True)

    # Exact non-overlapping XY terrain slabs across [-4260..+4260, -4150..+4150] at Z=-448..-416
    # East Buda Embankment / Várkert / Víziváros [X=1044..1436]
    m.add_detail_box(1044.0, -4150.0, -448.0, 1436.0, 4150.0, -416.0, GRASS, visible_faces=("pz",), tex_scale=256.0, collide=False, casts_shadow=False)
    # Buda Quay Wall [X=1436..1496, Z=-456..-412]
    m.add_detail_box(1436.0, -4150.0, -456.0, 1496.0, 4150.0, -412.0, STONE, mats={"pz": FLAG}, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=128.0, collide=False, casts_shadow=False)
    # Sunlit Blue-Jade Danube River [X=1496..2544, Z=-456..-440, unlit=True]
    m.add_detail_box(1496.0, -4150.0, -456.0, 2544.0, 4150.0, -440.0, "caulk", mats={"pz": WATER}, tex_scale=256.0, collide=False, casts_shadow=False, unlit=True)
    # Pest Quay Wall [X=2544..2604, Z=-456..-412]
    m.add_detail_box(2544.0, -4150.0, -456.0, 2604.0, 4150.0, -412.0, STONE, mats={"pz": FLAG}, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=128.0, collide=False, casts_shadow=False)
    # East Pest Urban Plain [X=2604..4260, Z=-448..-416]
    m.add_detail_box(2604.0, -4150.0, -448.0, 4260.0, 4150.0, -416.0, FLAG, mats={"pz": FLAG}, visible_faces=("pz",), tex_scale=256.0, collide=False, casts_shadow=False)
    # South Tabán & Gellért Foothill Plain [X=-2140..1044, Y=-4150..-1492]
    m.add_detail_box(-2140.0, -4150.0, -448.0, 1044.0, -1492.0, -416.0, GRASS, visible_faces=("pz",), tex_scale=256.0, collide=False, casts_shadow=False)
    # West Krisztinaváros & Vérmező Plain [X=-2140..-1140, Y=-1492..+1492]
    m.add_detail_box(-2140.0, -1492.0, -448.0, -1140.0, 1492.0, -416.0, GRASS, visible_faces=("pz",), tex_scale=256.0, collide=False, casts_shadow=False)
    # North Víziváros & Margit-körút Plain [X=-2140..1044, Y=+1492..+4150]
    m.add_detail_box(-2140.0, 1492.0, -448.0, 1044.0, 4150.0, -416.0, GRASS, visible_faces=("pz",), tex_scale=256.0, collide=False, casts_shadow=False)
    # Far West Buda Hills Forest Plain [X=-4260..-2140, Y=-4150..+4150]
    m.add_detail_box(-4260.0, -4150.0, -448.0, -2140.0, 4150.0, -416.0, GRASS, visible_faces=("pz",), tex_scale=256.0, collide=False, casts_shadow=False)

    # =========================================================================
    # LAYER 1: CASTLE HILL DOLOMITE CLIFFS, VÁRKERT BAZÁR, SIKLÓ, NAGY-RONDELLA & LOWER BUDA
    # =========================================================================
    # Solid rocky Castle Hill bedrock pedestal below Sector 0 bedrock [Z=-416..-192]
    m.add_detail_box(-1056.0, -1408.0, -416.0, 960.0, 1408.0, -192.0, CLIFF, visible_faces=("nx", "ny", "py"), tex_scale=256.0, collide=False, casts_shadow=False)
    # Perimeter retaining dolomite cliff escarpments strictly clear of playable Z>=0 faces
    # East Castle Cliff [X=960..1044, Y=-1492..+1492, Z=-416..-2.0] (top 2u below Sector 2/4 pilasters!)
    m.add_detail_box(960.0, -1492.0, -416.0, 1044.0, 1492.0, -2.0, CLIFF, mats={"pz": GRASS}, visible_faces=("px", "ny", "py", "pz"), tex_scale=224.0, collide=False, casts_shadow=False)
    # South Cliff [X=-1140..+960, Y=-1492..-1408, Z=-416..-16.0]
    m.add_detail_box(-1140.0, -1492.0, -416.0, 960.0, -1408.0, -16.0, CLIFF, mats={"pz": GRASS}, visible_faces=("nx", "ny", "pz"), tex_scale=224.0, collide=False, casts_shadow=False)
    # West Cliff [X=-1140..-1056, Y=-1408..+1408, Z=-416..-16.0]
    m.add_detail_box(-1140.0, -1408.0, -416.0, -1056.0, 1408.0, -16.0, CLIFF, mats={"pz": GRASS}, visible_faces=("nx", "pz"), tex_scale=224.0, collide=False, casts_shadow=False)
    # North Cliff [X=-1140..+960, Y=+1408..+1492, Z=-416..-16.0]
    m.add_detail_box(-1140.0, 1408.0, -416.0, 960.0, 1492.0, -16.0, CLIFF, mats={"pz": GRASS}, visible_faces=("nx", "py", "pz"), tex_scale=224.0, collide=False, casts_shadow=False)

    # Sloped Lower Grassy Hillside Terrace east of Cliff [X=1044..1244, Z=-416..-160]
    # Split cleanly around Sikló track Y in [-452..-348]!
    m.add_sloped_wedge(1044.0, -1492.0, -416.0, 1244.0, -452.0, -160.0, "-x", GRASS, mat_sides=CLIFF, mat_high_back=CLIFF, mat_bottom="caulk", tex_scale=256.0, collide=False, casts_shadow=False)
    m.add_sloped_wedge(1044.0, -348.0,  -416.0, 1244.0, 1492.0, -160.0, "-x", GRASS, mat_sides=CLIFF, mat_high_back=CLIFF, mat_bottom="caulk", tex_scale=256.0, collide=False, casts_shadow=False)

    # --- 1A. Budavári Sikló (1870 Stepped Castle Hill Funicular Track & Coaches) [X=1044..1416, Y=-452..-348] ---
    # Inclined stone viaduct ramp (wedge) + upper/lower stations + twin iron rails + 2 stepped coaches
    m.add_sloped_wedge(1044.0, -448.0, -416.0, 1368.0, -352.0, -64.0, "-x", ASHLAR, mat_sides=STONE, mat_high_back=STONE, mat_bottom="caulk", tex_scale=128.0, collide=False, casts_shadow=False)
    # Clark Ádám tér lower Sikló Neo-Renaissance station portal [X=1368..1432, Y=-452..-348, Z=-416..-300]
    _add_city_block(m, 1368.0, -452.0, 1432.0, -348.0, -416.0, 88.0, 24.0, mat_wall=STONE, mat_roof=COPPER, ridge_axis="y", with_chimneys=False)
    # 2 Stepped Funicular Cars passing at mid-slope
    m.add_detail_box(1168.0, -432.0, -256.0, 1228.0, -404.0, -216.0, OAK, mats={"pz": COPPER}, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
    m.add_detail_box(1224.0, -396.0, -288.0, 1284.0, -368.0, -248.0, OAK, mats={"pz": COPPER}, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)

    # --- 1B. Várkert Bazár (Ybl Miklós Neo-Renaissance Castle Garden Arcade) [X=1248..1420, Y=-1340..-500] ---
    # Split arcaded Neo-Renaissance retaining wings cleanly between the 3 pavilions [Z=-416..-296]
    for ry0, ry1, pil_ys in ((-1240.0, -970.0, (-1212, -1156, -1100, -1044)), (-870.0, -600.0, (-842, -786, -730, -674))):
        m.add_detail_box(1248.0, ry0, -416.0, 1340.0, ry1, -296.0, ASHLAR, mats={"px": OCHRE, "pz": FLAG}, visible_faces=("nx", "px", "pz"), tex_scale=128.0, collide=False, casts_shadow=False)
        for vy in pil_ys:
            m.add_detail_box(1340.0, float(vy), -416.0, 1348.0, float(vy + 14), -296.0, TRIM, visible_faces=("px", "ny", "py", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
    # Central Várkert Gloriette Pavilion & Flanking Corner Pavilions with copper pyramid domes
    for vy0, vy1 in ((-1340.0, -1240.0), (-970.0, -870.0), (-600.0, -500.0)):
        vx0, vx1 = 1248.0, 1368.0
        m.add_detail_box(vx0, vy0, -416.0, vx1, vy1, -248.0, OCHRE, mats={"nx": ASHLAR}, visible_faces=("nx", "px", "ny", "py"), tex_scale=128.0, collide=False, casts_shadow=False)
        m.add_conical_roof(0.5 * (vx0 + vx1), 0.5 * (vy0 + vy1), -248.0, -196.0, 74.0, 4, COPPER, tex_scale=96.0, collide=False, casts_shadow=False)

    # --- 1C. Nagy-Rondella Medieval Southern Bastion Drum & Lower Fortress Bastions ---
    # Nagy-Rondella projecting South below Royal Palace [X=180..480, Y=-1690..-1492, Z=-416..-96]
    m.add_detail_box(180.0, -1690.0, -416.0, 480.0, -1492.0, -112.0, ASHLAR, mats={"pz": FLAG}, visible_faces=("nx", "px", "ny", "pz"), tex_scale=160.0, collide=False, casts_shadow=False)
    m.add_detail_box(176.0, -1694.0, -112.0, 484.0, -1492.0, -96.0, TRIM, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=64.0, collide=False, casts_shadow=False)
    m.add_conical_roof(330.0, -1592.0, -96.0, -28.0, 175.0, 12, ROOF, tex_scale=128.0, collide=False, casts_shadow=False)

    # --- 1D. Víziváros 3D Rooftops & Twin-Spired Szent Anna-templom (Batthyány tér) ---
    vizivaros_blocks = [
        (1256, -240, 1396,  -80, -416, 136, 44, CREAM, ROOF, "y"),
        (1260,  -40, 1404,  140, -416, 152, 48, OCHRE, ROOF, "y"),
        (1256,  180, 1392,  340, -416, 128, 40, CITY,  ROOF, "x"),
        (1264,  380, 1408,  560, -416, 148, 46, CITY,  ROOF, "y"),
        (1260,  600, 1400,  780, -416, 142, 44, CREAM, COPPER, "y"),
        (1256,  820, 1396,  980, -416, 156, 46, OCHRE, ROOF, "y"),
        (1264, 1340, 1408, 1540, -416, 144, 44, CITY,  ROOF, "y"),
        (1256, 1580, 1400, 1780, -416, 138, 42, CREAM, ROOF, "x"),
        (1140, 1820, 1380, 2060, -416, 148, 46, CITY,  ROOF, "y"),
        (1080, 2100, 1360, 2320, -416, 160, 48, OCHRE, ROOF, "y"),
    ]
    for bx0, by0, bx1, by1, bz, bh, br, bmw, bmr, rax in vizivaros_blocks:
        _add_city_block(m, float(bx0), float(by0), float(bx1), float(by1), float(bz), float(bh), float(br), bmw, bmr, rax)
    # Iconic Twin-Spired Baroque Szent Anna-templom at Batthyány tér (X~1330, Y~1160)
    _add_church_landmark(m, 1340.0, 1160.0, -416.0, nave_hx=68.0, nave_hy=96.0, h_nave=156.0, twin_towers=True, dome_radius=56.0, mat_wall=OCHRE, mat_spire=COPPER)

    # --- 1E. South Tabán & North/West Buda Lower-Town Roofs & Parish Spires ---
    _add_church_landmark(m, -220.0, -1760.0, -416.0, nave_hx=72.0, nave_hy=52.0, h_nave=132.0, twin_towers=False, mat_wall=OCHRE, mat_spire=COPPER)
    for hx0, hy0, hx1, hy1, m_w, rax in (
        (-780, -1840, -580, -1700, CREAM, "x"),
        (-520, -1860, -340, -1720, OCHRE, "x"),
        (-1060, -1780, -860, -1620, CITY, "y"),
        (-1380, -1880, -1140, -1680, CREAM, "x"),
    ):
        _add_city_block(m, float(hx0), float(hy0), float(hx1), float(hy1), -416.0, 126.0, 42.0, mat_wall=m_w, mat_roof=ROOF, ridge_axis=rax)

    # West Krisztinaváros townhouses & Krisztinavárosi Templom overlooking Vérmező meadow [X=-2050..-1220]
    _add_church_landmark(m, -1720.0, -520.0, -416.0, nave_hx=76.0, nave_hy=54.0, h_nave=144.0, twin_towers=False, mat_wall=CREAM, mat_spire=COPPER)
    krisztina_blocks = [
        (-1460, -1380, -1240, -1200, CITY,  "y"),
        (-1480, -1120, -1240,  -920, OCHRE, "y"),
        (-1460,  -840, -1240,  -640, CREAM, "y"),
        (-1500,  -360, -1260,  -140, CITY,  "y"),
        (-1480,   -60, -1240,   160, OCHRE, "y"),
        (-1460,   240, -1240,   460, CREAM, "y"),
        (-1520,   540, -1260,   760, CITY,  "y"),
        (-1480,   840, -1240,  1060, OCHRE, "y"),
        (-1880,  -980, -1620,  -740, CITY,  "x"),
        (-1880,  -220, -1640,    20, CREAM, "x"),
        (-1860,   380, -1600,   640, CITY,  "y"),
        (-1880,   920, -1620,  1180, OCHRE, "x"),
    ]
    for hx0, hy0, hx1, hy1, mw, rax in krisztina_blocks:
        _add_city_block(m, float(hx0), float(hy0), float(hx1), float(hy1), -416.0, 148.0, 48.0, mat_wall=mw, mat_roof=ROOF, ridge_axis=rax)

    # North Víziváros / Margit-körút cityscape [Y=1560..2280]
    north_buda_blocks = [
        (-960, 1620, -720, 1820, CITY,  "x"),
        (-620, 1640, -380, 1840, OCHRE, "x"),
        (-280, 1620,  -40, 1820, CREAM, "x"),
        (  80, 1640,  340, 1860, CITY,  "x"),
        ( 460, 1620,  720, 1840, OCHRE, "x"),
        (-860, 1940, -560, 2180, CREAM, "y"),
        (-400, 1960, -100, 2200, CITY,  "x"),
        ( 120, 1960,  440, 2200, OCHRE, "y"),
        ( 560, 1940,  880, 2180, CITY,  "x"),
    ]
    for hx0, hy0, hx1, hy1, mw, rax in north_buda_blocks:
        _add_city_block(m, float(hx0), float(hy0), float(hx1), float(hy1), -416.0, 152.0, 48.0, mat_wall=mw, mat_roof=ROOF, ridge_axis=rax)

    # =========================================================================
    # LAYER 2: 3D DANUBE STEAMER, SZÉCHENYI CHAIN BRIDGE, MARGARET BRIDGE/ISLAND & ELIZABETH BRIDGE
    # =========================================================================
    # --- 2A. 1943 Danube Steam Paddleboat cruising Northbound [X=1936..2000, Y=340..660] ---
    m.add_detail_box(1940.0, 340.0, -440.0, 1996.0, 620.0, -414.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
    m.add_detail_box(1952.0, 620.0, -440.0, 1984.0, 668.0, -416.0, IRON, visible_faces=("nx", "px", "py", "pz"), tex_scale=32.0, collide=False, casts_shadow=False)
    m.add_detail_box(1946.0, 380.0, -414.0, 1990.0, 580.0, -384.0, CREAM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
    m.add_detail_box(1930.0, 456.0, -432.0, 1946.0, 504.0, -396.0, OAK, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False, casts_shadow=False)
    m.add_detail_box(1990.0, 456.0, -432.0, 2006.0, 504.0, -396.0, OAK, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False, casts_shadow=False)
    m.add_detail_box(1956.0, 468.0, -384.0, 1980.0, 500.0, -360.0, CREAM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False, casts_shadow=False)
    m.add_detail_box(1962.0, 476.0, -360.0, 1974.0, 488.0, -318.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=24.0, collide=False, casts_shadow=False)

    # --- 2B. MONUMENTAL 3D SZÉCHENYI CHAIN BRIDGE (Széchenyi Lánchíd) [Y=-288..-152, X=1436..2604] ---
    CB_Y0, CB_Y1 = -280.0, -160.0
    for ax0, ax1 in ((1436.0, 1496.0), (2544.0, 2604.0)):
        m.add_detail_box(ax0, CB_Y0 - 20.0, -412.0, ax1, CB_Y1 + 20.0, -228.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=96.0, collide=False, casts_shadow=False)
        for ly0, ly1 in ((CB_Y0 - 18.0, CB_Y0 - 2.0), (CB_Y1 + 2.0, CB_Y1 + 18.0)):
            m.add_detail_box(ax0 + 12.0, ly0, -228.0, ax1 - 12.0, ly1, -188.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
    # Continuous Roadway Bridge Deck [X=1440..2600, Y=CB_Y0..CB_Y1, Z=-228..-204]
    m.add_detail_box(1440.0, CB_Y0, -228.0, 2600.0, CB_Y1, -204.0, OAK, mats={"pz": FLAG, "nz": IRON}, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=96.0, collide=False, casts_shadow=False)
    # Stiffening Iron Girder Parapets strictly partitioned around the 2 Stone River Pylons (X in 1440..1720, 1800..2240, 2320..2600)!
    for sx0, sx1 in ((1440.0, 1720.0), (1800.0, 2240.0), (2320.0, 2600.0)):
        m.add_detail_box(sx0, CB_Y0, -204.0, sx1, CB_Y0 + 6.0, -188.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0, collide=False, casts_shadow=False)
        m.add_detail_box(sx0, CB_Y1 - 6.0, -204.0, sx1, CB_Y1, -188.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0, collide=False, casts_shadow=False)

    # Twin Classical Stone River Pylons (Arched Portal Gates at X=1720..1800 and X=2240..2320)
    for px0, px1 in ((1720.0, 1800.0), (2240.0, 2320.0)):
        m.add_detail_box(px0 - 16.0, CB_Y0 - 24.0, -440.0, px1 + 16.0, CB_Y1 + 24.0, -228.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=128.0, collide=False, casts_shadow=False)
        for py_a, py_b in ((CB_Y0 - 14.0, CB_Y0 + 6.0), (-228.0, -212.0), (CB_Y1 - 6.0, CB_Y1 + 14.0)):
            m.add_detail_box(px0, py_a, -204.0, px1, py_b, -56.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=96.0, collide=False, casts_shadow=False)
        m.add_detail_box(px0 - 4.0, CB_Y0 - 18.0, -56.0, px1 + 4.0, CB_Y1 + 18.0, 12.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=96.0, collide=False, casts_shadow=False)
        m.add_detail_box(px0 - 8.0, CB_Y0 - 22.0,  12.0, px1 + 8.0, CB_Y1 + 22.0, 32.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=64.0, collide=False, casts_shadow=False)

    # Twin 3D Parabolic Suspension Chains & Vertical Hangers
    for cy_ch in (CB_Y0 + 2.0, CB_Y1 - 2.0):
        _add_stepped_suspension_cable(m, 1804.0, 2236.0, cy_ch, 12.0, 12.0, z_sag=190.0, n_seg=10, half_w=3.0, thick=6.0, with_hangers=True, z_deck_top=-188.0)
        _add_stepped_suspension_cable(m, 1460.0, 1716.0, cy_ch, -192.0, 12.0, z_sag=32.0, n_seg=6, half_w=3.0, thick=5.5, with_hangers=True, z_deck_top=-188.0)
        _add_stepped_suspension_cable(m, 2324.0, 2580.0, cy_ch, 12.0, -192.0, z_sag=32.0, n_seg=6, half_w=3.0, thick=5.5, with_hangers=True, z_deck_top=-188.0)

    # --- 2C. North: 3D Margaret Bridge (Margit híd) & Wooded Margaret Island (Margit-sziget) ---
    for mp_x in (1600.0, 1810.0, 2020.0, 2230.0, 2440.0):
        m.add_detail_box(mp_x - 20.0, 2372.0, -440.0, mp_x + 20.0, 2468.0, -248.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=96.0, collide=False, casts_shadow=False)
    m.add_detail_box(1496.0, 2380.0, -248.0, 2544.0, 2460.0, -224.0, STONE, mats={"pz": FLAG}, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=128.0, collide=False, casts_shadow=False)
    m.add_detail_box(1860.0, 2540.0, -440.0, 2180.0, 3960.0, -412.0, GRASS, mats={"nx": STONE, "px": STONE, "ny": STONE}, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=256.0, collide=False, casts_shadow=False)
    for my0, my1, mx0, mx1, mz in ((2660, 3120, 1910, 2130, -356), (3360, 3840, 1900, 2140, -348)):
        m.add_detail_box(float(mx0), float(my0), -412.0, float(mx1), float(my1), float(mz), GRASS, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=192.0, collide=False, casts_shadow=False)
    m.add_detail_box(1984.0, 3204.0, -412.0, 2056.0, 3276.0, -160.0, CREAM, visible_faces=("nx", "px", "ny", "py"), tex_scale=96.0, collide=False, casts_shadow=False)
    m.add_detail_box(1972.0, 3192.0, -160.0, 2068.0, 3288.0, -132.0, OCHRE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=64.0, collide=False, casts_shadow=False)
    m.add_conical_roof(2020.0, 3240.0, -132.0, -64.0, 56.0, 8, COPPER, tex_scale=64.0, collide=False, casts_shadow=False)

    # --- 2D. South: 1943 Single-Span Elizabeth Suspension Bridge (Erzsébet híd) [Y=-2190..-2110] ---
    m.add_detail_box(1496.0, -2186.0, -236.0, 2544.0, -2114.0, -212.0, CREAM, mats={"pz": FLAG, "ny": IRON, "py": IRON}, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=128.0, collide=False, casts_shadow=False)
    for ex0, ex1 in ((1520.0, 1568.0), (2472.0, 2520.0)):
        m.add_detail_box(ex0 - 8.0, -2200.0, -440.0, ex1 + 8.0, -2100.0, -236.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=96.0, collide=False, casts_shadow=False)
        for ey0, ey1 in ((-2204.0, -2186.0), (-2114.0, -2096.0)):
            m.add_detail_box(ex0, ey0, -212.0, ex1, ey1, -40.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=96.0, collide=False, casts_shadow=False)
        m.add_detail_box(ex0 - 4.0, -2206.0, -40.0, ex1 + 4.0, -2094.0, -12.0, COPPER, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=64.0, collide=False, casts_shadow=False)
    for cy_eb in (-2190.0, -2110.0):
        _add_stepped_suspension_cable(m, 1572.0, 2468.0, cy_eb, -24.0, -24.0, z_sag=168.0, n_seg=8, half_w=3.0, thick=5.0, with_hangers=True, z_deck_top=-212.0)

    # =========================================================================
    # LAYER 3: 3D PEST MONUMENTS (ORSZÁGHÁZ, BAZILIKA, DUNAKORZÓ), GELLÉRT HILL + CITADELLA & BUDA HILLS
    # =========================================================================
    # --- 3A. FULL 3D NEO-GOTHIC HUNGARIAN PARLIAMENT (Országház) [X=2628..3040, Y=740..1860] ---
    PCY = 1300.0
    m.add_detail_box(2628.0, 740.0, -416.0, 3040.0, 1860.0, -368.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=160.0, collide=False, casts_shadow=False)
    # Disjoint Arcade Wings [Y=856..1176 & Y=1424..1744] + Disjoint Corner Risalits [Y=764..856 & Y=1744..1836]
    for wy0, wy1, ry0, ry1 in ((856.0, 1176.0, 764.0, 856.0), (1424.0, 1744.0, 1744.0, 1836.0)):
        _add_city_block(m, 2660.0, wy0, 3000.0, wy1, -368.0, 200.0, 64.0, mat_wall=GOTHIC, mat_roof=ROOF, ridge_axis="y", with_chimneys=False)
        m.add_detail_box(2644.0, ry0, -368.0, 3016.0, ry1, -148.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=128.0, collide=False, casts_shadow=False)
        ry_mid = 0.5 * (ry0 + ry1)
        m.add_conical_roof(2668.0, ry_mid, -148.0, -56.0, 48.0, 6, COPPER, tex_scale=64.0, collide=False, casts_shadow=False)
        m.add_conical_roof(2992.0, ry_mid, -148.0, -56.0, 48.0, 6, COPPER, tex_scale=64.0, collide=False, casts_shadow=False)
    # 6 Neo-Gothic Danube Buttress Pinnacles strictly along the two wing facades [X=2648..2660]
    for pin_y in (916.0, 1012.0, 1108.0, 1492.0, 1588.0, 1684.0):
        m.add_detail_box(2648.0, pin_y - 8.0, -368.0, 2660.0, pin_y + 8.0, -128.0, TRIM, visible_faces=("nx", "ny", "py", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
        m.add_conical_roof(2654.0, pin_y, -128.0, -68.0, 14.0, 4, TRIM, tex_scale=32.0, collide=False, casts_shadow=False)
    # Central Parliament Crossing Mass [X=2648..3012, Y=1176..1424, Z=-368..-112]
    m.add_detail_box(2648.0, 1176.0, -368.0, 3012.0, 1424.0, -112.0, GOTHIC, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=160.0, collide=False, casts_shadow=False)
    # Flanking Twin Tall Neo-Gothic Lancet Towers [Y=1144..1180 & Y=1420..1456, X=2652..2688, Z=-112..+108 + Spires -> +198]
    for ty0, ty1 in ((1140.0, 1176.0), (1424.0, 1460.0)):
        m.add_detail_box(2652.0, ty0, -112.0, 2688.0, ty1, 108.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0, collide=False, casts_shadow=False)
        m.add_conical_roof(2670.0, 0.5 * (ty0 + ty1), 108.0, 204.0, 26.0, 4, COPPER, tex_scale=48.0, collide=False, casts_shadow=False)
    # Multi-tiered Central Tambour Drum & Iconically Soaring Neo-Gothic Red/Copper Ribbed Dome [Z=-112..+328!]
    m.add_detail_box(2724.0, 1196.0, -112.0, 2932.0, 1404.0, 28.0, GOTHIC, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=96.0, collide=False, casts_shadow=False)
    m.add_conical_roof(2828.0, PCY, 28.0, 240.0, 128.0, 12, ROOF, tex_scale=128.0, collide=False, casts_shadow=False)
    m.add_detail_box(2810.0, PCY - 18.0, 224.0, 2846.0, PCY + 18.0, 268.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
    m.add_conical_roof(2828.0, PCY, 268.0, 336.0, 24.0, 8, COPPER, tex_scale=48.0, collide=False, casts_shadow=False)

    # --- 3B. 3D ST. STEPHEN'S BASILICA (Szent István-bazilika) [X=3260..3600, Y=-60..+280] ---
    BCX, BCY = 3430.0, 110.0
    m.add_detail_box(3260.0, -60.0, -416.0, 3600.0, 280.0, -184.0, CREAM, mats={"nx": STONE}, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=160.0, collide=False, casts_shadow=False)
    # Colonnaded Tambour Drum [Z=-184..-24] + Grand Copper Renaissance Dome [Z=-24..+188] + Lantern [Z=188..244]
    m.add_detail_box(3334.0, 14.0, -184.0, 3526.0, 206.0, -24.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=96.0, collide=False, casts_shadow=False)
    m.add_conical_roof(BCX, BCY, -24.0, 188.0, 112.0, 12, COPPER, tex_scale=128.0, collide=False, casts_shadow=False)
    m.add_detail_box(BCX - 18.0, BCY - 18.0, 174.0, BCX + 18.0, BCY + 18.0, 214.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
    m.add_conical_roof(BCX, BCY, 214.0, 248.0, 24.0, 8, COPPER, tex_scale=48.0, collide=False, casts_shadow=False)
    # Twin West Bell Towers facing the Danube [X=3256..3316, Y=-64..-4 & Y=+224..+284]
    for ty0, ty1 in ((-64.0, -4.0), (224.0, 284.0)):
        m.add_detail_box(3256.0, ty0, -184.0, 3316.0, ty1, 36.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0, collide=False, casts_shadow=False)
        m.add_conical_roof(3286.0, 0.5 * (ty0 + ty1), 36.0, 144.0, 36.0, 8, COPPER, tex_scale=64.0, collide=False, casts_shadow=False)

    # --- 3C. PEST DUNAKORZÓ PALACES & MULTI-ROW INNER-CITY 3D SKYLINE ---
    # Front-Row Embankment Landmarks (Gresham Palace, MTA Academy, Pesti Vigadó, Belvárosi Templom)
    _add_city_block(m, 2640.0,  -380.0, 2860.0,   -40.0, -416.0, 204.0, 62.0, mat_wall=CITY,  mat_roof=COPPER, ridge_axis="y")
    _add_city_block(m, 2640.0,    40.0, 2860.0,   380.0, -416.0, 196.0, 56.0, mat_wall=CREAM, mat_roof=COPPER, ridge_axis="y")
    _add_city_block(m, 2640.0, -1040.0, 2860.0,  -680.0, -416.0, 188.0, 54.0, mat_wall=OCHRE, mat_roof=ROOF,   ridge_axis="y")
    _add_city_block(m, 2640.0, -1520.0, 2860.0, -1120.0, -416.0, 176.0, 52.0, mat_wall=CITY,  mat_roof=ROOF,   ridge_axis="y")
    _add_church_landmark(m, 2740.0, -1880.0, -416.0, nave_hx=76.0, nave_hy=64.0, h_nave=152.0, twin_towers=True, mat_wall=CREAM, mat_spire=COPPER)
    _add_city_block(m, 2640.0, -2960.0, 2880.0, -2420.0, -416.0, 184.0, 56.0, mat_wall=CITY,  mat_roof=ROOF,   ridge_axis="y")
    _add_city_block(m, 2640.0,  2040.0, 2880.0,  2340.0, -416.0, 188.0, 56.0, mat_wall=CITY,  mat_roof=ROOF,   ridge_axis="y")
    _add_city_block(m, 2640.0,  2560.0, 2880.0,  3100.0, -416.0, 182.0, 54.0, mat_wall=CREAM, mat_roof=ROOF,   ridge_axis="y")

    # 2nd & 3rd Urban Depth Rows [X=2980..3940] across Y=[-3200..+3200] for deep urban skyline parallax
    pest_rows = [
        (3020, -2700, 3260, -2200, 196, CITY,  ROOF,   "y"),
        (3020, -1900, 3260, -1380, 208, OCHRE, COPPER, "y"),
        (3000, -1240, 3220,  -720, 212, CITY,  ROOF,   "y"),
        (3000,  -560, 3200,  -120, 204, CREAM, COPPER, "y"),
        (3020,   420, 3240,   700, 192, CITY,  ROOF,   "x"),
        (3120,  2020, 3380,  2540, 210, CITY,  ROOF,   "y"),
        (3120,  2660, 3400,  3200, 196, OCHRE, COPPER, "y"),
        (3440, -2600, 3760, -1980, 216, CREAM, ROOF,   "x"),
        (3440, -1720, 3760, -1100, 224, CITY,  COPPER, "y"),
        (3440,  -920, 3740,  -380, 218, OCHRE, ROOF,   "y"),
        (3440,   520, 3760,  1120, 226, CITY,  COPPER, "y"),
        (3440,  1280, 3760,  1880, 214, CREAM, ROOF,   "y"),
        (3480,  2080, 3800,  2740, 220, CITY,  ROOF,   "x"),
        (3840, -1800, 4080, -1100, 232, CITY,  COPPER, "y"),
        (3840,  -840, 4080,  -120, 236, OCHRE, ROOF,   "y"),
        (3840,   140, 4080,   880, 228, CITY,  COPPER, "y"),
        (3840,  1120, 4080,  1840, 224, CREAM, ROOF,   "y"),
    ]
    for px0, py0, px1, py1, ph, pw, pr, rax in pest_rows:
        _add_city_block(m, float(px0), float(py0), float(px1), float(py1), -416.0, float(ph), 58.0, mat_wall=pw, mat_roof=pr, ridge_axis=rax)

    # --- 3D. SOUTH: TOWERING 3D GELLÉRT HILL CLIFFS & 1943 HABSBURG CITADELLA [Y=-3880..-2040] ---
    # 3 Terraced Mountain Tiers rising from Z=-416 to Z=+336 with sheer eastern dolomite cliffs facing the Danube!
    _add_gellert_or_buda_hill_tier(m, -480.0, -3420.0, 1020.0, -2380.0, -416.0, -160.0, slope_east=380.0, slope_west=420.0, slope_north=320.0, slope_south=440.0, mat_top=GRASS, mat_side=GRASS, mat_east=CLIFF)
    _add_gellert_or_buda_hill_tier(m, -180.0, -3140.0,  940.0, -2500.0, -160.0,  112.0, slope_east=140.0, slope_west=260.0, slope_north=160.0, slope_south=240.0, mat_top=GRASS, mat_side=GRASS, mat_east=CLIFF)
    _add_gellert_or_buda_hill_tier(m,   40.0, -2960.0,  890.0, -2580.0,  112.0,  336.0, slope_east=120.0, slope_west=180.0, slope_north=120.0, slope_south=160.0, mat_top=STONE, mat_side=CLIFF, mat_east=CLIFF)

    # Crowning 1943 Habsburg Citadella Fortress on Gellért Summit [Z=336..424] (NO 1947 Liberty Statue!)
    m.add_detail_box(160.0, -2880.0, 336.0, 820.0, -2640.0, 412.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=128.0, collide=False, casts_shadow=False)
    # Western Semicircular Artillery Rondella Bastion [X=80..160, Y=-2860..-2660, Z=336..426]
    m.add_detail_box(80.0, -2860.0, 336.0, 160.0, -2660.0, 426.0, STONE, visible_faces=("nx", "ny", "py", "pz"), tex_scale=96.0, collide=False, casts_shadow=False)
    # Eastern Fortress Bastion Observation Bastion [X=820..884, Y=-2840..-2680, Z=336..428]
    m.add_detail_box(820.0, -2840.0, 336.0, 884.0, -2680.0, 428.0, TRIM, visible_faces=("px", "ny", "py", "pz"), tex_scale=96.0, collide=False, casts_shadow=False)

    # --- 3E. WEST: 3 OVERLAPPING 3D FORESTED BUDA HILL RIDGES + JÁNOS-HEGY ERZSÉBET-KILÁTÓ ---
    # Ridge 1 (Foreground Kis-Sváb-hegy / Sas-hegy spur) [X=-2740..-2160, Z=-416..+88]
    _add_gellert_or_buda_hill_tier(m, -2740.0, -1480.0, -2380.0,  -480.0, -416.0,   64.0, slope_east=220.0, slope_north=180.0, slope_south=240.0, mat_top=GRASS, mat_side=GRASS, mat_east=GRASS)
    _add_gellert_or_buda_hill_tier(m, -2740.0,   120.0, -2360.0,  1280.0, -416.0,   92.0, slope_east=220.0, slope_north=220.0, slope_south=180.0, mat_top=GRASS, mat_side=GRASS, mat_east=GRASS)
    # Ridge 2 (Midground Svábhegy & Rózsadomb massif) [X=-3360..-2740, Z=-416..+320]
    _add_gellert_or_buda_hill_tier(m, -3360.0, -2400.0, -2960.0,  -200.0, -416.0,  260.0, slope_east=220.0, slope_south=360.0, mat_top=GRASS, mat_side=GRASS, mat_east=GRASS)
    _add_gellert_or_buda_hill_tier(m, -3360.0,   200.0, -2960.0,  2200.0, -416.0,  312.0, slope_east=220.0, slope_north=360.0, slope_south=240.0, mat_top=GRASS, mat_side=GRASS, mat_east=GRASS)
    # Ridge 3 (Background Towering János-hegy & Normafa) [X=-3960..-3360, Z=-416..+560]
    _add_gellert_or_buda_hill_tier(m, -3960.0, -1800.0, -3560.0,   -40.0, -416.0,  460.0, slope_east=200.0, slope_south=420.0, mat_top=GRASS, mat_side=GRASS, mat_east=GRASS)
    _add_gellert_or_buda_hill_tier(m, -3960.0,   -40.0, -3560.0,  1800.0, -416.0,  560.0, slope_east=200.0, slope_north=440.0, mat_top=GRASS, mat_side=GRASS, mat_east=GRASS)

    # Crowning Neo-Romanesque White Stone János-hegy Erzsébet-kilátó Lookout Tower [X=-3760..-3620, Y=360..500, Z=560..712]
    m.add_detail_box(-3760.0, 360.0, 560.0, -3620.0, 500.0, 616.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0, collide=False, casts_shadow=False)
    m.add_detail_box(-3736.0, 384.0, 616.0, -3644.0, 476.0, 668.0, CREAM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0, collide=False, casts_shadow=False)
    m.add_detail_box(-3714.0, 406.0, 668.0, -3666.0, 454.0, 712.0, TRIM,  visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False, casts_shadow=False)
    m.add_conical_roof(-3690.0, 430.0, 712.0, 754.0, 30.0, 8, COPPER, tex_scale=48.0, collide=False, casts_shadow=False)

    # =========================================================================
    # LAYER 4: SEAMLESS 16-SIDED CYLINDRICAL ATMOSPHERIC HORIZON RING (R = 4250u)
    # =========================================================================
    # Compass order clockwise starting at +45° NE: East (0..3), South (4..7), West (8..11), North (12..15)
    R_RING = 4250.0
    Z_BOT = -450.0
    Z_TOP =  960.0
    Z_SKIRT = -640.0
    cardinal_mats = [
        "budavar_vista_east",
        "budavar_vista_south",
        "budavar_vista_west",
        "budavar_vista_north",
    ]
    for k in range(16):
        a_hi = math.radians(45.0 - k * 22.5)
        a_lo = math.radians(45.0 - (k + 1) * 22.5)
        xL, yL = round(R_RING * math.cos(a_hi), 1), round(R_RING * math.sin(a_hi), 1)
        xR, yR = round(R_RING * math.cos(a_lo), 1), round(R_RING * math.sin(a_lo), 1)
        a_mid = 0.5 * (a_hi + a_lo)
        nrm = (-math.cos(a_mid), -math.sin(a_mid), 0.0)

        vmat = cardinal_mats[k // 4]
        sub = k % 4
        u0 = 0.25 * sub
        u1 = 0.25 * (sub + 1)
        # Main skyline backdrop panel (top 28% smoothly dissolves into sunny sky_toujane blue)
        m.faces.append(QuadFace(
            verts=[(xL, yL, Z_BOT), (xR, yR, Z_BOT), (xR, yR, Z_TOP), (xL, yL, Z_TOP)],
            normal=nrm,
            material=vmat,
            uvs=[(u0, 1.0), (u1, 1.0), (u1, 0.0), (u0, 0.0)],
            unlit=True,
            casts_shadow=False,
            sector_id=0,
        ))
        # Lower green earth skirt closing Z=-640..-450 cleanly with zero void gap
        m.faces.append(QuadFace(
            verts=[(xL, yL, Z_SKIRT), (xR, yR, Z_SKIRT), (xR, yR, Z_BOT), (xL, yL, Z_BOT)],
            normal=nrm,
            material=GRASS,
            uvs=[(0.0, 1.0), (2.0, 1.0), (2.0, 0.0), (0.0, 0.0)],
            unlit=True,
            casts_shadow=False,
            sector_id=0,
        ))
