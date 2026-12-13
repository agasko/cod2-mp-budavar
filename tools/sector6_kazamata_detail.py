#!/usr/bin/python3
"""
Sector 6 High-Detail ("Lego-Level") Underground Vault Micro-Architecture Module for mp_budavar (CoD2 1.3)
Spatial Scope: X in [-1024..-224], Y in [-672..+608], Z in [-128..+52]
  - Budavári Kazamata / Várbarlang (Medieval Castle Hill Limestone & Brick Catacomb):
      * Cleanly disjoint structural earth/brick perimeter walls (content flag 0, Zero Z-Fight!)
      * 5 Transverse Segmented Brick Vault Ribs with protruding stone footings, wall piers, stepped arch springers & proud limestone keystones
      * Continuous protruding stone footing plinths along East & West catacomb walls
      * Heavy WWII Timber Air-Raid Shelter Shoring Frames (vertical posts, top beam caps & diagonal knee-brace wedges)
      * 3 Framed Brick Lantern & Ammo Alcoves with warm point lighting
      * 3D Cast-Iron Floor Drainage Grate Channel running down the center of the tunnel
      * Unobstructed HQ Radio R3 (-624, 0, -128) flanked by timber-battened supply crates & battle-damaged brick rubble cover
      * 3 Micro-Detailed 16-Step Connecting Stairwells (8u rise, 2u nosing) with ground-level carved limestone/ashlar guard parapets & newel posts
All decorative micro-brushes carry CoD2 detail flag 134217728 with 'caulk' on unseen touching faces (Zero Z-Fighting).
"""

from d3dbsp_compiler import CoD2MapBuilder


def _add_stairwell_parapet_frame(
    m: CoD2MapBuilder,
    x0: float, x1: float,
    y0: float, y1: float,
    open_side: str,  # '+y' (exits North at y1), '-y' (exits South at y0), or '+x' (exits East at x1)
    mat_wall: str = "budavar_soskut_stone",
    mat_cap: str  = "budavar_trim_limestone",
):
    """
    Constructs a 3-sided carved limestone/ashlar stairwell guard parapet (36.0u CoD2 1.3 jumpable height)
    with overhanging molded coping and entrance stone newel posts (<= 36.0u, all collide=True) around a Kazamata ground exit.
    """
    t = 14.0
    h = 36.0
    h_body = h - 6.0
    h_newel_body = h - 7.0

    if open_side == "+y":
        # South back wall sits cleanly on Z=0 at Y in [y0-t..y0], leaving Y >= y1 100% open!
        m.add_detail_box(x0, y0 - t, 0.0, x1, y0, h_body, mat_wall, visible_faces=("ny", "py"), tex_scale=48.0, collide=True)
        m.add_detail_box(x0 - t - 2.0, y0 - t - 2.0, h_body, x1 + t + 2.0, y0, h, mat_cap, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=True)
        # West flanking wall (split Z=0..6 on [y0..y1-16] to avoid Z-fighting Sector 1's Z=0..6 sidewalk at Y<=352, X<=-704!)
        m.add_detail_box(x0 - t, y0, 0.0, x0, y1 - 16.0, 6.0, mat_wall, visible_faces=("nx", "px"), tex_scale=48.0, collide=True)
        m.add_detail_box(x0 - t, y0 - t, 6.0, x0, y1 - 16.0, h_body, mat_wall, visible_faces=("nx", "px", "ny"), tex_scale=48.0, collide=True)
        # East flanking wall
        m.add_detail_box(x1, y0 - t, 0.0, x1 + t, y1 - 16.0, h_body, mat_wall, visible_faces=("nx", "px", "ny"), tex_scale=48.0, collide=True)
        # Flanking coping caps [Y=y0..y1-16]
        for px0, px1 in ((x0 - t - 2.0, x0 + 2.0), (x1 - 2.0, x1 + t + 2.0)):
            m.add_detail_box(px0, y0, h_body, px1, y1 - 16.0, h, mat_cap, visible_faces=("nx", "px", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=True)
        # Twin North entrance newel posts [Y=y1-16..y1, Z=0..36.0] (disjoint at Y=y1-16 -> Zero Z-Fight, leaves Y in [y1..560] 100% open!)
        for nx0, nx1, cx0, cx1 in (
            (x0 - t - 2.0, x0, x0 - t - 4.0, x0 + 2.0),
            (x1, x1 + t + 2.0, x1 - 2.0, x1 + t + 4.0),
        ):
            m.add_detail_box(nx0, y1 - 16.0, 0.0, nx1, y1, h_newel_body, mat_wall, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=True)
            m.add_detail_box(cx0, y1 - 16.0, h_newel_body, cx1, y1, h, mat_cap, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
        return

    if open_side == "+x":
        # West back wall sits cleanly on Z=0 at X in [x0-t..x0], leaving East landing X >= x1 100% open!
        m.add_detail_box(x0 - t, y0, 0.0, x0, y1, h_body, mat_wall, visible_faces=("nx", "px"), tex_scale=48.0, collide=True)
        m.add_detail_box(x0 - t - 2.0, y0 - t - 2.0, h_body, x0, y1 + t + 2.0, h, mat_cap, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=True)
        # South & North flanking parapet walls along [x0-t..x1-16]
        for py0, py1, cy0, cy1 in (
            (y0 - t, y0, y0 - t - 2.0, y0 + 2.0),
            (y1, y1 + t, y1 - 2.0, y1 + t + 2.0),
        ):
            m.add_detail_box(x0 - t, py0, 0.0, x1 - 16.0, py1, h_body, mat_wall, visible_faces=("nx", "ny", "py"), tex_scale=48.0, collide=True)
            m.add_detail_box(x0, cy0, h_body, x1 - 16.0, cy1, h, mat_cap, visible_faces=("ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=True)
        # Twin East entrance newel posts [X=x1-16..x1, Z=0..36.0] (disjoint at X=x1-16, clear of West Alley curbstones at X=-272..-264!)
        for ny0, ny1, cy0, cy1 in (
            (y0 - t - 2.0, y0, y0 - t - 4.0, y0 + 2.0),
            (y1, y1 + t + 2.0, y1 - 2.0, y1 + t + 4.0),
        ):
            m.add_detail_box(x1 - 16.0, ny0, 0.0, x1, ny1, h_newel_body, mat_wall, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=True)
            m.add_detail_box(x1 - 16.0, cy0, h_newel_body, x1, cy1, h, mat_cap, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
        return

    # open_side == "-y": Close North drop-off inside [y1-t..y1]; flanking walls run [y0..y1-t]
    side_y0, side_y1 = y0, y1 - t
    m.add_detail_box(x0 - t, y1 - t, 0.0, x1 + t, y1, h_body, mat_wall, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0, collide=True)
    m.add_detail_box(x0 - t - 2.0, y1 - t, h_body, x1 + t + 2.0, y1, h, mat_cap, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=True)
    m.add_detail_box(x0, y1 - t, -16.0, x1, y1, 0.0, mat_wall, visible_faces=("ny", "nz"), tex_scale=48.0, collide=True)

    # West & East flanking parapet walls [x0-t..x0] and [x1..x1+t] along disjoint [side_y0..side_y1]
    for px0, px1 in ((x0 - t, x0), (x1, x1 + t)):
        m.add_detail_box(px0, side_y0, 0.0, px1, side_y1, h_body, mat_wall, visible_faces=("nx", "px", "py"), tex_scale=48.0, collide=True)
        m.add_detail_box(px0 - 2.0, side_y0, h_body, px1 + 2.0, side_y1, h, mat_cap, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=True)

    # Twin Entrance Stone Newel Posts [Y=y0-16..y0, Z=0..36.0] flanking the open stair exit (disjoint at Y=y0 -> Zero Z-Fight!)
    for nx0, nx1 in ((x0 - t - 2.0, x0 + 2.0), (x1 - 2.0, x1 + t + 2.0)):
        m.add_detail_box(nx0, y0 - 16.0, 0.0, nx1, y0, h_newel_body, mat_wall, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=True)
        m.add_detail_box(nx0 - 2.0, y0 - 18.0, h_newel_body, nx1 + 2.0, y0, h, mat_cap, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)


def build_sector_6_kazamata(m: CoD2MapBuilder):
    """
    Builds Sector 6: Underground Budavári Kazamata vaulted brick/stone labyrinth (Z = -128..0)
    and all 3 micro-detailed connecting stairwells (North Church Plaza, Mid Burgher Cellar, South Hunyadi).
    """
    m.set_sector(6)

    BRICK  = "budavar_castle_brick"
    BRICK2 = "budavar_castle_brick"
    ARCH   = "budavar_castle_brick"
    STONE  = "budavar_soskut_stone"
    ASHLAR = "budavar_palota_ashlar"
    TRIM   = "budavar_trim_limestone"
    WOOD   = "budavar_dark_oak"
    IRON   = "budavar_wrought_iron"
    ST_IT  = "budavar_stair_tread"
    ST_IR  = "budavar_stair_riser"

    # =========================================================================
    # 1. CLEANLY DISJOINT STRUCTURAL KAZAMATA PERIMETER WALLS (contentFlags = 0)
    #    Main Hall Cavity: X[-800..-448], Y[-416..+352], Z[-128..-16]
    #    North Stairwell Funnel: X[-704..-544], Y[+352..+496]
    #    South Stairwell Funnel: X[-704..-544], Y[-608..-416]
    #    Mid Cellar Shaft:       X[-448..-280], Y[-120..-8] (hermetically sealed!)
    # =========================================================================
    # West Earth/Brick Perimeter Wall [X=-1024..-800, Y=-608..+544, Z=-128..-16]
    m.add_box(-1024.0, -608.0, -128.0, -800.0, 544.0, -16.0, mat_all=BRICK, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    # East South Perimeter Wall [X=-448..-224, Y=-608..-128, Z=-128..-16]
    m.add_box(-448.0, -608.0, -128.0, -224.0, -128.0, -16.0, mat_all=BRICK, mats={"nz": "caulk", "pz": "caulk", "py": "caulk"}, tex_scale=96.0)
    # East North Perimeter Wall [X=-448..-224, Y=0..+544, Z=-128..-16]
    m.add_box(-448.0, 0.0, -128.0, -224.0, 544.0, -16.0, mat_all=BRICK, mats={"nz": "caulk", "pz": "caulk", "ny": "caulk"}, tex_scale=96.0)
    # Hermetic Sub-Terrain Sealing Walls for Mid Cellar Stairwell [Z=-128..-16] (Fixes B-1 OOB leak!)
    m.add_box(-280.0, -120.0, -128.0, -224.0, -8.0, -16.0, mat_all="caulk", mats={"nx": BRICK}, tex_scale=96.0)
    m.add_box(-448.0, -128.0, -128.0, -280.0, -120.0, -16.0, mat_all="caulk", mats={"nx": BRICK, "py": BRICK}, tex_scale=96.0)
    m.add_box(-448.0, -8.0, -128.0, -280.0, 0.0, -16.0, mat_all="caulk", mats={"nx": BRICK, "ny": BRICK}, tex_scale=96.0)
    # North End Wall [X=-1024..-224, Y=+544..+608, Z=-128..-16]
    m.add_box(-1024.0, 544.0, -128.0, -224.0, 608.0, -16.0, mat_all=BRICK, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    # South End Wall [X=-1024..-224, Y=-672..-608, Z=-128..-16]
    m.add_box(-1024.0, -672.0, -128.0, -224.0, -608.0, -16.0, mat_all=BRICK, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)

    # Stairwell Side Funnel Walls framing North & South staircases cleanly inside X[-800..-704] and X[-544..-448]
    for fy0, fy1 in ((352.0, 544.0), (-608.0, -416.0)):
        m.add_box(-800.0, fy0, -128.0, -704.0, fy1, -16.0, mat_all=BRICK, mats={"nz": "caulk", "pz": "caulk", "nx": "caulk"}, tex_scale=96.0)
        m.add_box(-544.0, fy0, -128.0, -448.0, fy1, -16.0, mat_all=BRICK, mats={"nz": "caulk", "pz": "caulk", "px": "caulk"}, tex_scale=96.0)

    # =========================================================================
    # 2. 5 SEGMENTED BRICK VAULT RIBS, STONE FOOTINGS & KEYSTONES (detail 134217728)
    #    Note: Kept strictly between X[-800..-448] with ZERO coplanar overlaps!
    # =========================================================================
    rib_ys = (-336.0, -176.0, 24.0, 176.0, 312.0)
    for ky in rib_ys:
        # West & East Protruding Stone Pier Footings [Z=-128..-112]
        m.add_detail_box(-800.0, ky - 18.0, -128.0, -748.0, ky + 18.0, -112.0, STONE, visible_faces=("px", "ny", "py", "pz"), tex_scale=48.0)
        m.add_detail_box(-500.0, ky - 18.0, -128.0, -448.0, ky + 18.0, -112.0, STONE, visible_faces=("nx", "ny", "py", "pz"), tex_scale=48.0)
        # West & East Brick Wall Piers [Z=-112..-56] (stopped strictly at Z=-56 below arch springers!)
        m.add_detail_box(-800.0, ky - 15.0, -112.0, -754.0, ky + 15.0, -56.0, BRICK2, visible_faces=("px", "ny", "py"), tex_scale=64.0)
        m.add_detail_box(-494.0, ky - 15.0, -112.0, -448.0, ky + 15.0, -56.0, BRICK2, visible_faces=("nx", "ny", "py"), tex_scale=64.0)
        # Molded Stone Impost Caps [Z=-56..-50]
        m.add_detail_box(-800.0, ky - 17.0, -56.0, -750.0, ky + 17.0, -50.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-498.0, ky - 17.0, -56.0, -448.0, ky + 17.0, -50.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        # Stepped Vault Haunch Springers [Z=-50..-34]
        m.add_detail_box(-800.0, ky - 14.0, -50.0, -722.0, ky + 14.0, -34.0, ARCH, visible_faces=("px", "ny", "py", "nz"), tex_scale=48.0, collide=False)
        m.add_detail_box(-526.0, ky - 14.0, -50.0, -448.0, ky + 14.0, -34.0, ARCH, visible_faces=("nx", "ny", "py", "nz"), tex_scale=48.0, collide=False)
        # Continuous Overhead Vault Rib [X=-800..-448, Z=-34..-16] (split cleanly around central limestone keystone X[-634..-614]!)
        m.add_detail_box(-800.0, ky - 14.0, -34.0, -634.0, ky + 14.0, -16.0, ARCH, visible_faces=("ny", "py", "nz"), tex_scale=48.0, collide=False)
        m.add_detail_box(-614.0, ky - 14.0, -34.0, -448.0, ky + 14.0, -16.0, ARCH, visible_faces=("ny", "py", "nz"), tex_scale=48.0, collide=False)
        # Proud Central Limestone Vault Keystone [X=-634..-614, Z=-38..-16]
        m.add_detail_box(-634.0, ky - 16.0, -38.0, -614.0, ky + 16.0, -16.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)

    # Continuous Protruding Stone Wall Footing Ledges along West & East Kazamata Walls [Z=-128..-114] (14u stepable/jumpable plinths!)
    west_bays = [(-414.0, -354.0), (-318.0, -194.0), (-158.0, 6.0), (42.0, 158.0), (194.0, 294.0), (330.0, 350.0)]
    for by0, by1 in west_bays:
        m.add_detail_box(-800.0, by0, -128.0, -792.0, by1, -114.0, STONE, visible_faces=("px", "pz"), tex_scale=48.0, collide=True)
    east_bays = [(-414.0, -354.0), (-318.0, -194.0), (-158.0, -130.0), (42.0, 158.0), (194.0, 294.0), (330.0, 350.0)]
    for by0, by1 in east_bays:
        m.add_detail_box(-456.0, by0, -128.0, -448.0, by1, -114.0, STONE, visible_faces=("nx", "pz"), tex_scale=48.0, collide=True)

    # =========================================================================
    # 3. WWII TIMBER AIR-RAID SHORING FRAMES, LANTERN ALCOVES & FLOOR GRATE CHANNEL
    # =========================================================================
    # 2 Heavy Oak Mine/Bunker Shoring Frames bracing the catacomb ceiling at Y = -256 & Y = +100
    for sy_sh in (-256.0, 100.0):
        # Protruding Stone Post Footing Blocks [Z=-128..-114, 14u jumpable!] + Oak Posts [Z=-114..-28] + Overhead Cross-Timber [Z=-28..-16]
        m.add_detail_box(-792.0, sy_sh - 7.0, -128.0, -778.0, sy_sh + 7.0, -114.0, STONE, visible_faces=("px", "ny", "py", "pz"), tex_scale=32.0, collide=True)
        m.add_detail_box(-470.0, sy_sh - 7.0, -128.0, -456.0, sy_sh + 7.0, -114.0, STONE, visible_faces=("nx", "ny", "py", "pz"), tex_scale=32.0, collide=True)
        m.add_detail_box(-790.0, sy_sh - 5.0, -114.0, -780.0, sy_sh + 5.0, -28.0, WOOD, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=True)
        m.add_detail_box(-468.0, sy_sh - 5.0, -114.0, -458.0, sy_sh + 5.0, -28.0, WOOD, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=True)
        m.add_detail_box(-792.0, sy_sh - 6.0, -28.0, -456.0, sy_sh + 6.0, -16.0, WOOD, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
        # Stepped knee-brace corbel blocks
        m.add_detail_box(-780.0, sy_sh - 4.0, -44.0, -764.0, sy_sh + 4.0, -28.0, WOOD, visible_faces=("px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-484.0, sy_sh - 4.0, -44.0, -468.0, sy_sh + 4.0, -28.0, WOOD, visible_faces=("nx", "ny", "py", "nz"), tex_scale=32.0, collide=False)

    # 3 Framed Brick Wall Lantern Sconces & Warm Point Lights along West Wall [Y = -360, -64, +240]
    for ly in (-376.0, -64.0, 240.0):
        m.add_detail_box(-800.0, ly - 12.0, -70.0, -794.0, ly + 12.0, -66.0, STONE, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(-800.0, ly - 10.0, -42.0, -794.0, ly + 10.0, -38.0, STONE, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
        m.add_wall_lantern_prop(-794.0, ly, -54.0, side="+x")
        m.add_point_light((-736.0, ly, -56.0), (1.0, 0.78, 0.45), 320.0)
    # Extra warm lantern near Mid Cellar Stairs
    m.add_point_light((-460.0, -64.0, -56.0), (1.0, 0.80, 0.48), 260.0)

    # 3D Cast-Iron Drainage Floor Grate Channel down center of Kazamata [X=-638..-610, Y=-380..+320, Z=-128..-126.5]
    # Colliding border stone rails + flush Z=-126.5 clip_player over individual transverse iron bars for smooth solid footing!
    m.add_detail_box(-638.0, -380.0, -128.0, -634.0, 320.0, -126.5, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=True)
    m.add_detail_box(-614.0, -380.0, -128.0, -610.0, 320.0, -126.5, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=True)
    for gy_b in range(-372, 316, 20):
        m.add_detail_box(-634.0, float(gy_b), -128.0, -614.0, float(gy_b + 5), -126.8, IRON, visible_faces=("ny", "py", "pz"), tex_scale=16.0, collide=False)
    m.add_box(-634.0, -380.0, -128.0, -614.0, 320.0, -126.5, mat_all="clip_player", render=False, detail=True)

    # =========================================================================
    # 4. TACTICAL COVERS & RUBBLE (100% CLEAR OF HQ RADIO R3 AT (-624, 0, -128)
    #    AND DM SPAWNS (-624,-192,-124) & (-624,+224,-124)!)
    # =========================================================================
    # Timber-Battened Tactical Munitions Crate Cover West of Radio R3 [X=-748..-688, Y=-32..+32, Z=-128..-92 -> 36u jumpable cover!]
    m.add_detail_box(-748.0, -32.0, -128.0, -688.0, 32.0, -92.0, "dawnville2_wood_boards01", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    for cx_b, vfx in ((-750.0, "nx"), (-688.0, "px")):
        m.add_detail_box(cx_b, -32.0, -128.0, cx_b + 2.0, -26.0, -92.0, WOOD, visible_faces=(vfx, "ny", "py", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(cx_b,  26.0, -128.0, cx_b + 2.0,  32.0, -92.0, WOOD, visible_faces=(vfx, "ny", "py", "pz"), tex_scale=16.0, collide=False)

    # Fallen Broken Brick Masonry Rubble Cover on East-South side [X=-556..-496, Y=-116..-64, Z=-128..-100..-92 -> 28u/36u jumpable!]
    m.add_detail_box(-556.0, -116.0, -128.0, -496.0, -64.0, -100.0, BRICK2, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    m.add_detail_box(-546.0, -106.0, -100.0, -506.0, -74.0, -92.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=True)

    # WWII Fuel Barrels & Supply Crates (all <=36u jumpable with matching clip boxes, clear of all DM spawns & stairwells!)
    m.add_misc_model("prop_barrel_benzin", (-730, -210, -128), (0, 25, 0))
    m.add_box(-744.0, -224.0, -128.0, -716.0, -196.0, -93.0, mat_all="clip", render=False, detail=True)
    m.add_misc_model("prop_barrel_black",  (-516,  140, -128), (0, 140, 0))
    m.add_box(-530.0, 126.0, -128.0, -502.0, 154.0, -93.0, mat_all="clip", render=False, detail=True)
    m.add_misc_model("crate01",            (-725,  112, -128), (0, 10, 0))
    m.add_box(-749.0, 88.0, -128.0, -701.0, 136.0, -92.0, mat_all="clip", render=False, detail=True)

    # =========================================================================
    # 5. THREE MICRO-DETAILED 16-STEP CONNECTING STAIRWELLS (8u rise, 2u nosing)
    # =========================================================================
    # (A) North Stairwell emerging at Matthias Church Plaza [X=-704..-544, Y=+352..+496, Z=-128..0, climbing +Y]
    #     v1.4: ends on the 48u Z=0 landing slab Y[496..544] (no dead-end against the church podium).
    m.add_stairs(-704.0, 352.0, -544.0, 496.0, -128.0, 0.0, "+y", ST_IT, ST_IR, BRICK, step_height=8.0, nosing=2.0, caulk_sides=("nx", "px"))
    _add_stairwell_parapet_frame(m, -704.0, -544.0, 352.0, 496.0, open_side="+y", mat_wall=STONE, mat_cap=TRIM)
    # Solid caulk fill under the North landing slab (no hollow void behind the top step)
    m.add_box(-704.0, 496.0, -128.0, -544.0, 544.0, -16.0, mat_all="caulk", tex_scale=96.0)

    # (B) Mid Stairwell emerging inside the Tárnok utca Burgher House Cellar [X=-432..-280, Y=-120..-8, Z=-128..0, climbing +X]
    #     v1.4: correct axis (+X, run 152u / rise 128u, clip ramp nz 0.765) ending on the Z=0 alley landing X[-280..-224].
    m.add_stairs(-432.0, -120.0, -280.0, -8.0, -128.0, 0.0, "+x", ST_IT, ST_IR, BRICK, step_height=8.0, nosing=2.0, caulk_sides=("ny", "py"))
    _add_stairwell_parapet_frame(m, -432.0, -280.0, -120.0, -8.0, open_side="+x", mat_wall=STONE, mat_cap=TRIM)
    # Oak Cellar Entry Frame Beam overhead (inside the wall thickness only) X=-448..-432, Y=-128..0, Z=-26..-16
    m.add_detail_box(-448.0, -128.0, -26.0, -432.0, 0.0, -16.0, WOOD, visible_faces=("px", "nz"), tex_scale=48.0, collide=False)

    # (C) South Stairwell emerging at Hunyadi Vízhordó Entrance [X=-704..-544, Y=-608..-430, Z=-128..0, climbing -Y]
    m.add_stairs(-704.0, -608.0, -544.0, -430.0, -128.0, 0.0, "-y", ST_IT, ST_IR, BRICK, step_height=8.0, nosing=2.0, caulk_sides=("nx", "px"))
    _add_stairwell_parapet_frame(m, -704.0, -544.0, -608.0, -416.0, open_side="-y", mat_wall=ASHLAR, mat_cap=TRIM)
