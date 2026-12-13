#!/usr/bin/python3
"""
Sector 4 High-Detail ("Lego-Level") Micro-Architecture Module for mp_budavar (CoD2 1.3)
Spatial Scope: X in [-500..+984], Y in [-488..+544], Z in [0..+252]
  - Raised East Danube Panorama Rampart & Turul Terrace (X[672..960], Y[-448..+544], Z=0..112):
      * Battered ashlar plinths, sloped limestone weatherings, lesene pilasters & overhanging coping
      * Micro-detailed North & West access staircases (8u rise, 2u nosing) with stepped cheek walls & carved newel posts
      * East crenellated parapet (42u crouch height above Z=40 deck) with 7 merlons + sloped caps + 6 projecting Danube gargoyles
      * Multi-tier Neo-Baroque Turul Monument pedestal with corner colonnettes & 3D outstretched-wing Bronze Turul Bird
      * Timber-braced WWII sandbag parapet redoubt & carved stone overlook benches
  - Monumental Neo-Baroque Habsburg-kapu & 3D Wrought-Iron Fence Line (Y[-484..-440], Z=0..248):
      * 4 Rusticated Neo-Baroque Gate Piers with ashlar bands, overhanging cornices & sculpted stone finial urns
      * 3D Wrought-Iron Triumphal Gate Arch Transom with individual vertical spear pickets & central Baroque crest
      * West & East Dwarf Ashlar Cover Walls (44u crouch height) crowned with individual 3D wrought-iron fence spears & rails
      * Framed 1943 Hungarian "Tungsram" poster & District I enamel street sign ("I. SZENT GYÖRGY TÉR")
All decorative micro-brushes carry CoD2 detail flag 134217728 with 'caulk' on unseen touching faces (Zero Z-Fighting).
"""

from d3dbsp_compiler import CoD2MapBuilder


def _add_habsburg_gate_pier(
    m: CoD2MapBuilder,
    x0: float, x1: float,
    y0: float, y1: float,
    z_top: float,
    with_urn: bool = True,
):
    """
    Constructs a Neo-Baroque rusticated Buda Castle stone gate pier (structural core flag 0 +
    Lego-level rustication plinths, horizontal ashlar quoins, cornice & carved Baroque stone finial urn).
    """
    ASHLAR = "budavar_palota_ashlar"
    STONE  = "budavar_soskut_stone"
    TRIM   = "mtl_caen_trim_ext_church_01"
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)

    # Structural core shaft [Z=0..z_top] (nz caulked on Z=0 plateau!)
    m.add_box(x0, y0, 0.0, x1, y1, z_top, mat_all=ASHLAR, mats={"nz": "caulk"}, tex_scale=64.0)

    # 1. Protruding 4u Base Plinth [Z=0..28] + Sloped Drip [Z=28..32] strictly outside shaft (collide=True -> 32u jumpable!)
    m.add_detail_box(x0 - 4.0, y0 - 4.0, 0.0, x0, y1 + 4.0, 28.0, STONE, visible_faces=("nx", "ny", "py"), tex_scale=48.0, collide=True)
    m.add_detail_box(x1, y0 - 4.0, 0.0, x1 + 4.0, y1 + 4.0, 28.0, STONE, visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=True)
    m.add_detail_box(x0, y0 - 4.0, 0.0, x1, y0, 28.0, STONE, visible_faces=("ny",), tex_scale=48.0, collide=True)
    m.add_detail_box(x0, y1, 0.0, x1, y1 + 4.0, 28.0, STONE, visible_faces=("py",), tex_scale=48.0, collide=True)
    # Drip cap ring [Z=28..32]
    m.add_detail_box(x0 - 3.0, y0 - 3.0, 28.0, x0, y1 + 3.0, 32.0, TRIM, visible_faces=("nx", "ny", "py", "pz"), tex_scale=32.0, collide=True)
    m.add_detail_box(x1, y0 - 3.0, 28.0, x1 + 3.0, y1 + 3.0, 32.0, TRIM, visible_faces=("px", "ny", "py", "pz"), tex_scale=32.0, collide=True)
    m.add_detail_box(x0, y0 - 3.0, 28.0, x1, y0, 32.0, TRIM, visible_faces=("ny", "pz"), tex_scale=32.0, collide=True)
    m.add_detail_box(x0, y1, 28.0, x1, y1 + 3.0, 32.0, TRIM, visible_faces=("py", "pz"), tex_scale=32.0, collide=True)

    # 2. Alternating Horizontal Rusticated Ashlar Bands on East/West edges [Z=44..z_top-20]
    rz = 48.0
    while rz + 12.0 <= z_top - 18.0:
        m.add_detail_box(x0 - 2.0, y0 + 2.0, rz, x0, y1 - 2.0, rz + 10.0, STONE, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(x1, y0 + 2.0, rz, x1 + 2.0, y1 - 2.0, rz + 10.0, STONE, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        rz += 28.0

    # 3. Overhanging 2-Tier Baroque Cornice Entablature Cap [z_top .. z_top+14]
    m.add_detail_box(x0 - 4.0, y0 - 4.0, z_top, x1 + 4.0, y1 + 4.0, z_top + 6.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0)
    m.add_detail_box(x0 - 7.0, y0 - 7.0, z_top + 6.0, x1 + 7.0, y1 + 7.0, z_top + 14.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)

    # 4. Sculpted 3D Neo-Baroque Limestone Finial Urn on Pedestal [z_top+14 .. z_top+46]
    if with_urn:
        zu = z_top + 14.0
        m.add_detail_box(cx - 12.0, cy - 12.0, zu, cx + 12.0, cy + 12.0, zu + 6.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(cx - 6.0, cy - 6.0, zu + 6.0, cx + 6.0, cy + 6.0, zu + 12.0, TRIM, visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
        m.add_detail_box(cx - 10.0, cy - 10.0, zu + 12.0, cx + 10.0, cy + 10.0, zu + 24.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(cx - 6.0, cy - 6.0, zu + 24.0, cx + 6.0, cy + 6.0, zu + 28.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(cx - 3.0, cy - 3.0, zu + 28.0, cx + 3.0, cy + 3.0, zu + 34.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)


def _add_wrought_iron_fence_wing_x(
    m: CoD2MapBuilder,
    x0: float, x1: float,
    y_center: float,
    z_floor: float = 0.0,
    plinth_h: float = 36.0,
    fence_top: float = 132.0,
):
    """
    Constructs a Neo-Baroque Habsburg-kapu ashlar dwarf wall (36u jumpable stone coping ledge!) topped by
    genuine 3D individual wrought-iron spear pickets, horizontal rails, and iron intermediate posts.
    """
    ASHLAR = "budavar_palota_ashlar"
    STONE  = "budavar_soskut_stone"
    TRIM   = "mtl_caen_trim_ext_church_01"
    IRON   = "duhoc_metal_bunkertrim"

    # 1. Structural 36u Dwarf Ashlar Wall [Z=z_floor..z_floor+plinth_h-4] + wide overhanging molded coping [y_center+-14, plinth_h-4..plinth_h]
    z_cap0 = z_floor + plinth_h - 4.0
    z_cap1 = z_floor + plinth_h
    m.add_box(x0, y_center - 11.0, z_floor, x1, y_center + 11.0, z_cap0, mat_all=ASHLAR, mats={"nz": "caulk", "pz": "caulk", "nx": "caulk", "px": "caulk"}, tex_scale=64.0)
    m.add_detail_box(x0, y_center - 14.0, z_cap0, x1, y_center + 14.0, z_cap1, STONE, visible_faces=("ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=True)
    # Lower base plinth trim along North & South faces [Z=0..12]
    m.add_detail_box(x0 + 4.0, y_center - 13.0, z_floor, x1 - 4.0, y_center - 11.0, z_floor + 12.0, TRIM, visible_faces=("ny", "pz"), tex_scale=32.0, collide=True)
    m.add_detail_box(x0 + 4.0, y_center + 11.0, z_floor, x1 - 4.0, y_center + 13.0, z_floor + 12.0, TRIM, visible_faces=("py", "pz"), tex_scale=32.0, collide=True)

    # 2. 3D Wrought-Iron Horizontal Rails [bottom z_cap1+8..+11, top fence_top-14..-11]
    z_rb0, z_rb1 = z_cap1 + 8.0, z_cap1 + 11.0
    z_rt0, z_rt1 = fence_top - 16.0, fence_top - 13.0
    # Split rails cleanly between vertical spear bars -> Wait: easier & Zero Z-Fight if rails are 4u thick (y-2..y+2)
    # while vertical spears sit strictly between z_cap1..z_rb0, z_rb1..z_rt0, and z_rt1..fence_top, OR offset by 0.5u in Y!
    # Best Zero-Z-Fight pattern: horizontal rails span full x0..x1 at Y[y_center-2.5 .. y_center+2.5],
    # and vertical spear bars are split cleanly into 3 non-overlapping Z segments around the 2 rails!
    m.add_detail_box(x0, y_center - 2.5, z_rb0, x1, y_center + 2.5, z_rb1, IRON, visible_faces=("ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(x0, y_center - 2.5, z_rt0, x1, y_center + 2.5, z_rt1, IRON, visible_faces=("ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)

    # Individual 3D Wrought-Iron Vertical Spear Pickets every 18u + spearhead finials!
    span = x1 - x0
    n_bars = max(4, int(round(span / 18.0)))
    step = span / n_bars
    for i in range(1, n_bars):
        bx = round(x0 + i * step, 1)
        is_post = (i % 6 == 0)
        hw = 2.5 if is_post else 1.2
        # Lower stub [z_cap1..z_rb0]
        m.add_detail_box(bx - hw, y_center - hw, z_cap1, bx + hw, y_center + hw, z_rb0, IRON, visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
        # Main vertical picket [z_rb1..z_rt0]
        m.add_detail_box(bx - hw, y_center - hw, z_rb1, bx + hw, y_center + hw, z_rt0, IRON, visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
        # Upper finial spearhead [z_rt1..fence_top (+6 for posts)]
        ft = fence_top + (8.0 if is_post else 0.0)
        m.add_detail_box(bx - hw, y_center - hw, z_rt1, bx + hw, y_center + hw, ft - 5.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(bx - (hw + 1.0), y_center - hw, ft - 5.0, bx + (hw + 1.0), y_center + hw, ft, TRIM if is_post else IRON, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)

    # Thin 3u invisible player-clip on the iron bars (leaves crisp 12.5u-deep jumpable stone coping ledges at Z=36 on BOTH sides!)
    m.add_box(x0, y_center - 1.5, z_cap1, x1, y_center + 1.5, fence_top, mat_all="clip_player", render=False, detail=True)


def build_sector_4_rampart_habsburg(m: CoD2MapBuilder):
    """
    Builds Sector 4: Raised Danube Panorama Rampart, Turul Terrace & Sculpted Bronze Turul Monument,
    plus Monumental Neo-Baroque Habsburg-kapu & 3D Wrought-Iron Fence Line.
    """
    m.set_sector(4)

    STONE  = "budavar_soskut_stone"
    ASHLAR = "budavar_palota_ashlar"
    WALL   = "duhoc_stone_wall"
    TRIM   = "mtl_caen_trim_ext_church_01"
    FLOOR  = "mtl_caen_floor_ext_01"
    ST_TOP = "mtl_caen_stair_run_ext_01"
    ST_RIS = "mtl_caen_stair_rise_ext_01"
    IRON   = "duhoc_metal_bunkertrim"
    BRONZE = "mtl_caen_roof_slatebluegray_01"
    WOOD   = "duhoc_wood_beam1"

    # =========================================================================
    # 1. RAISED TURUL BASTION TERRACE DECK (X[672..928], Y[-448..+256], Z=0..40)
    #    Stopped strictly at X=928 (px caulked against East Rampart Wall) -> ZERO Z-Fight!
    # =========================================================================
    m.add_box(
        672.0, -448.0, 0.0,
        928.0, 256.0, 40.0,
        mat_all=WALL,
        mats={"nz": "caulk", "px": "caulk", "pz": FLOOR},
        tex_scale=128.0,
    )

    # Layered West Terrace Retaining Wall along X=672 (split cleanly around West Staircase Y[-128..0]!)
    for wy0, wy1 in ((-444.0, -144.0), (16.0, 252.0)):
        # Colliding 10u protruding base plinth [X=662..672, Z=0..14..17] -> step onto Z=17 & jump onto Z=40 terrace!
        m.add_detail_box(662.0, wy0, 0.0, 672.0, wy1, 14.0, ASHLAR, visible_faces=("nx", "ny", "py"), tex_scale=48.0, collide=True)
        m.add_sloped_wedge(662.0, wy0, 14.0, 672.0, wy1, 17.0, "+x", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=True)
        # Vertical lesene pilasters every ~64u [Z=17..34]
        span_w = wy1 - wy0
        n_p = max(2, int(round(span_w / 64.0)) + 1)
        for pi in range(n_p):
            py = round(wy0 + (span_w - 10.0) * (pi / max(1, n_p - 1)), 1)
            m.add_detail_box(668.0, py, 17.0, 672.0, py + 10.0, 34.0, TRIM, visible_faces=("nx", "ny", "py"), tex_scale=32.0, collide=False)
        # Overhanging molded terrace coping slab [X=667..672, Z=34..40]
        m.add_detail_box(667.0, wy0 - 1.0, 34.0, 672.0, wy1 + 1.0, 40.0, STONE, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)

    # South Terrace Retaining Wall along Y=-448 [X=672..928, Z=0..40] (colliding 10u base plinth Z=0..14..17 + coping!)
    m.add_detail_box(674.0, -458.0, 0.0, 926.0, -448.0, 14.0, ASHLAR, visible_faces=("nx", "px", "ny"), tex_scale=48.0, collide=True)
    m.add_sloped_wedge(674.0, -458.0, 14.0, 926.0, -448.0, 17.0, "+y", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=True)
    m.add_detail_box(672.0, -453.0, 34.0, 928.0, -448.0, 40.0, STONE, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)

    # Low Stone Terrace Edge Curbs / Protective Parapet along South Edge [X=674..840, Y=-448..-436, Z=40..76] (+36u jumpable!)
    m.add_detail_box(674.0, -448.0, 40.0, 840.0, -436.0, 70.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0, collide=True)
    m.add_detail_box(672.0, -450.0, 70.0, 842.0, -434.0, 76.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=True)

    # --- Micro-Detailed Access Staircases up to Turul Terrace (8u rise, 2u nosing!) ---
    # (A) North Promenade Stairs [X=688..912, Y=256..348, Z=0..40, climbing -Y] + Stepped Side Cheek Walls & Newels
    m.add_stairs(688.0, 256.0, 912.0, 348.0, 0.0, 40.0, "-y", ST_TOP, ST_RIS, WALL, step_height=8.0, nosing=2.0, caulk_sides=("nx", "px"))
    for nx0, nx1 in ((672.0, 688.0), (912.0, 928.0)):
        m.add_detail_box(nx0, 256.0, 0.0, nx1, 348.0, 46.0, ASHLAR, visible_faces=("nx", "px", "py"), tex_scale=48.0)
        m.add_sloped_wedge(nx0 - 1.0, 256.0, 46.0, nx1 + 1.0, 348.0, 54.0, "-y", TRIM, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0)
        # Carved Foot Newel Post [Y=349..367]
        m.add_detail_box(nx0 - 1.0, 349.0, 0.0, nx1 + 1.0, 367.0, 42.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0)
        m.add_detail_box(nx0 - 3.0, 347.0, 42.0, nx1 + 3.0, 369.0, 48.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)

    # (B) West Tárnok Approach Stairs [X=592..672, Y=-128..0, Z=0..40, climbing +X] + Flanking Carved Newels
    m.add_stairs(592.0, -128.0, 672.0, 0.0, 0.0, 40.0, "+x", ST_TOP, ST_RIS, WALL, step_height=8.0, nosing=2.0, caulk_sides=("ny", "py"))
    for sy0, sy1 in ((-144.0, -128.0), (0.0, 16.0)):
        m.add_detail_box(592.0, sy0, 0.0, 672.0, sy1, 44.0, ASHLAR, visible_faces=("nx", "ny", "py"), tex_scale=48.0)
        m.add_sloped_wedge(592.0, sy0 - 1.0, 44.0, 672.0, sy1 + 1.0, 52.0, "+x", TRIM, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0)

    # =========================================================================
    # 2. EAST DANUBE CRENELLATED RAMPART WALL & GARGOYLES (X[928..960], Y[-448..+544])
    # =========================================================================
    # Main structural sealing rampart wall [Z=0..76] (+36u jumpable above Z=40 deck! Outer X=960..992 perimeter clip prevents falling off!)
    m.add_box(928.0, -448.0, 0.0, 960.0, 544.0, 76.0, mat_all=WALL, mats={"nz": "caulk", "py": "caulk"}, tex_scale=96.0)
    # Molded inner & outer parapet coping cornices strictly outside X[928..960] [Z=70..76]
    m.add_detail_box(925.0, -446.0, 70.0, 928.0, 542.0, 76.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=True)
    m.add_detail_box(960.0, -446.0, 70.0, 964.0, 542.0, 76.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    # Exterior cliff-side stone buttress strips & 6 projecting Danube rainwater gargoyle spouts along X=960
    for gy in (-380.0, -220.0, -60.0, 100.0, 260.0, 420.0):
        m.add_detail_box(960.0, gy - 8.0, 0.0, 965.0, gy + 8.0, 66.0, ASHLAR, visible_faces=("px", "ny", "py", "pz"), tex_scale=48.0, collide=False)
        m.add_detail_box(964.0, gy - 4.0, 68.0, 978.0, gy + 4.0, 74.0, STONE, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(978.0, gy - 3.0, 70.0, 984.0, gy + 3.0, 75.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)

    # 7 Carved Crenellated Rampart Merlons [Z=76..102] with overhanging sloped stone weatherings [Z=102..108 -> +32u jumpable above parapet!]
    for my in (-320.0, -184.0, -48.0, 88.0, 224.0, 360.0, 472.0):
        m.add_detail_box(928.0, my - 22.0, 76.0, 960.0, my + 22.0, 102.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0, collide=True)
        m.add_sloped_wedge(926.0, my - 24.0, 102.0, 962.0, my + 24.0, 108.0, "-x", TRIM, mat_sides=STONE, mat_high_back=STONE, mat_bottom="caulk", tex_scale=32.0, collide=True)

    # =========================================================================
    # 3. SCULPTED 3D TURUL MONUMENT OF BUDA CASTLE (X[844..928], Y[-440..-356], Z=40..218)
    # =========================================================================
    TCX, TCY = 886.0, -398.0
    # Tier 1: Carved base plinth [Z=40..54] (+14u steppable/jumpable!)
    m.add_detail_box(846.0, -438.0, 40.0, 926.0, -358.0, 54.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    # Tier 2: Stepped upper plinth [Z=54..76] (+36u jumpable from Z=40 terrace, +22u from Tier 1, 74u headroom below cornice!)
    m.add_detail_box(852.0, -432.0, 54.0, 920.0, -364.0, 76.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    # Tier 3: Tall Neo-Baroque rusticated obelisk shaft [Z=76..150] + 4 corner engaged colonnettes
    m.add_detail_box(860.0, -424.0, 76.0, 912.0, -372.0, 150.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0, collide=True)
    for dx_c, dy_c in ((-28.0, -28.0), (24.0, -28.0), (-28.0, 24.0), (24.0, 24.0)):
        m.add_detail_box(TCX + dx_c, TCY + dy_c, 76.0, TCX + dx_c + 4.0, TCY + dy_c + 4.0, 150.0, TRIM, visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
    # Hungarian Coat-of-Arms Relief Plaque facing West toward Tárnok utca
    m.add_detail_box(857.0, -412.0, 90.0, 860.0, -384.0, 130.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    # Tier 4: Overhanging Baroque Cornice [Z=150..162] + Bronze Perch Orb [Z=162..172]
    m.add_detail_box(852.0, -432.0, 150.0, 920.0, -364.0, 162.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
    m.add_detail_box(872.0, -412.0, 162.0, 900.0, -384.0, 172.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
    # Tier 5: 3D Sculpted Bronze Turul Mythical Falcon with Outstretched Wings & Sword of Attila [Z=172..218]!
    # Torso & Chest
    m.add_detail_box(876.0, -408.0, 172.0, 896.0, -388.0, 202.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
    # Crowned Eagle Head & Hooked Beak facing East over the Danube (+X)
    m.add_detail_box(880.0, -404.0, 202.0, 894.0, -392.0, 214.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(894.0, -401.0, 205.0, 902.0, -395.0, 210.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    # Outstretched Sweeping Bronze Wings (North & South spans, stepped upward like real Buda Castle Turul!)
    m.add_detail_box(880.0, -436.0, 188.0, 890.0, -408.0, 206.0, BRONZE, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(881.0, -456.0, 198.0, 889.0, -436.0, 218.0, BRONZE, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(880.0, -388.0, 188.0, 890.0, -360.0, 206.0, BRONZE, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(881.0, -360.0, 198.0, 889.0, -340.0, 218.0, BRONZE, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    # Sword of Attila gripped horizontally in the Turul's talons [Z=168..172]
    m.add_detail_box(862.0, -400.0, 168.0, 872.0, -396.0, 172.0, IRON, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(900.0, -400.0, 168.0, 916.0, -396.0, 172.0, IRON, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)

    # Tactical WWII Sandbag Redoubt & Timber-Braced Parapet Cover on Turul Terrace (+36u jumpable clip Z=40..76!)
    m.add_misc_model("military_sandbag_longsection", (752, -88, 40), (0, 90, 0))
    m.add_box(728.0, -144.0, 40.0, 776.0, -32.0, 76.0, mat_all="clip", render=False, detail=True)
    # Carved stone bench overlooking the Danube (+21u jumpable Z=40..61!)
    m.add_detail_box(720.0, -256.0, 40.0, 744.0, -200.0, 56.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=True)
    m.add_detail_box(718.0, -258.0, 56.0, 746.0, -198.0, 61.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
    m.add_misc_model("prop_streetlamp_off", (728, 212, 40), (0, 0, 0))
    m.add_misc_model("prop_streetlamp_off", (728, -320, 40), (0, 0, 0))

    # =========================================================================
    # 4. MONUMENTAL NEO-BAROQUE HABSBURG-KAPU & 3D WROUGHT-IRON FENCE LINE
    #    Y[-480..-444], spanning X[-496..+648] separating Tárnok Hub from Hunyadi Courtyard!
    # =========================================================================
    # 4 Rusticated Neo-Baroque Gate Piers with Urns (strictly disjoint from transom & fence wings!)
    _add_habsburg_gate_pier(m, -496.0, -408.0, -480.0, -444.0, 176.0, with_urn=True)
    _add_habsburg_gate_pier(m, -168.0, -112.0, -480.0, -444.0, 208.0, with_urn=True)
    _add_habsburg_gate_pier(m,  176.0,  232.0, -480.0, -444.0, 208.0, with_urn=True)
    _add_habsburg_gate_pier(m,  592.0,  648.0, -480.0, -444.0, 192.0, with_urn=True)

    # 3D Wrought-Iron Triumphal Gate Arch Transom strictly between X[-112..+176], Z[174..208] (cleanly below Z=208..222 pier cornices -> ZERO Z-Fight!)
    m.add_detail_box(-112.0, -468.0, 174.0, 176.0, -456.0, 180.0, IRON, visible_faces=("ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(-112.0, -468.0, 202.0, 176.0, -456.0, 208.0, IRON, visible_faces=("ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    # 13 Vertical Iron Transom Bars [Z=180..202] + Central Gilded Baroque Crown Medallion [X=8..56, Z=208..240]
    for tx in range(-96, 168, 22):
        m.add_detail_box(float(tx), -464.0, 180.0, float(tx + 3), -460.0, 202.0, IRON, visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
    # Central Habsburg Baroque Crest Arch & Finial above Gate Transom [X=8..56, Z=208..240]
    m.add_detail_box(8.0, -467.0, 208.0, 56.0, -457.0, 220.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(20.0, -466.0, 220.0, 44.0, -458.0, 230.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(30.0, -464.0, 230.0, 34.0, -460.0, 240.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)

    # West & East Wrought-Iron Balustrade Fence Wings on 36u Jumpable Stone Coping Ledges!
    _add_wrought_iron_fence_wing_x(m, -408.0, -168.0, -462.0, 0.0, plinth_h=36.0, fence_top=132.0)
    _add_wrought_iron_fence_wing_x(m,  232.0,  592.0, -462.0, 0.0, plinth_h=36.0, fence_top=132.0)

    # 3D Wrought-Iron Gate Leaf at West Gate Jamb (inset +2u clear of pier rustication, leaves 224u lane open!)
    m.add_wrought_iron_gate(-106.0, -46.0, -462.0, 0.0, height=112.0)

    # Framed 1943 Hungarian "Tungsram" Poster on North face of West Habsburg Pier [X=-488..-416, Y=-444]
    m.add_detail_box(-491.0, -444.0, 34.0, -488.0, -441.5, 114.0, WOOD, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-416.0, -444.0, 34.0, -413.0, -441.5, 114.0, WOOD, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-488.0, -444.0, 34.0, -416.0, -441.5, 37.0, WOOD, visible_faces=("py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-488.0, -444.0, 111.0, -416.0, -441.5, 114.0, WOOD, visible_faces=("py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_decal_panel("py", -442.5, -488.0, -416.0, 37.0, 111.0, "budavar_poster_tungsram")

    # Framed District I Enamel Street Sign ("I. SZENT GYÖRGY TÉR") on North face of East Arch Pier [X=180..228, Y=-444]
    m.add_detail_box(178.0, -444.0, 102.0, 230.0, -441.5, 104.0, IRON, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(178.0, -444.0, 124.0, 230.0, -441.5, 126.0, IRON, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_decal_panel("py", -442.5, 180.0, 228.0, 104.0, 124.0, "budavar_sign_utcatabla", (0.02, 0.69, 0.98, 0.97))
