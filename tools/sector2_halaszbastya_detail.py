#!/usr/bin/python3
"""
Sector 2 High-Detail ("Lego-Level") Micro-Architecture Module for mp_budavar (CoD2 1.3)
Spatial Scope: X in [-320..+960], Y in [+356..+1344], Z in [0..+588]
  - Halászbástya (Fisherman's Bastion) Raised Sóskút Limestone Terrace, Battered Plinths & Blind-Arcade Retaining Wall
  - Ceremonial 8m-Wide Schulek Staircase + Stepped Pierced Neo-Romanesque Balustrades + Twin Árpád Chieftain Guard Monuments
  - Western Square Staircase + Carved Newel Posts & Pierced Terrace Parapets (exact 42u CoD2 crouch cover)
  - Neo-Romanesque Double Arcade Cloister along Danube East Edge:
      * Paired twin limestone colonnettes on molded plinths, attic bases & cushion capitals
      * 3D stepped stone archivolts with sloped intrados wedges & proud keystones
      * Transverse vaulted ceiling ribs, Lombard corbel-frieze cornice & walkable upper crenellated promenade
  - Enterable Northern Main Chieftain Tower (Északi Hétvezér-Főtorony, 2-Story Playable Interior & Lookout):
      * 32u structural hull (content flag 0) with deeply recessed twin-lancet Romanesque windows & stepped West portal
      * Ground guardroom/café hall with cruciform compound Romanesque pier, radiating cross-vault ceiling ribs & wall corbels
      * 18-step micro-detailed interior stone staircase (8u rise, 2u nosing) + carved stairwell balustrade
      * Upper panoramic lookout gallery (12 perimeter colonnettes + stepped archivolts) + 12-sided conical spire with 4 dormer lucarnes & finial
      * Draped WWII Axis banners on 3D iron/timber brackets
  - Northern Bastion Curtain Wall (5 recessed lookout firing embrasures + Lombard corbel table) & Western Conical Watch-Turret
  - Szent István Equestrian Monument (Bomb Site A Centerpiece):
      * 4-tier Neo-Romanesque carved limestone podium, corner colonnettes, recessed relief frames & sculpted 3D bronze horse + King St. Stephen + Apostolic Double Cross
All sealing hulls use structural flag 0; all decorative micro-brushes carry CoD2 detail flag 134217728 with 'caulk' on unseen faces (Zero Z-Fighting).
"""

import math
from d3dbsp_compiler import CoD2MapBuilder


def _add_pierced_balustrade_x(
    m: CoD2MapBuilder,
    x0: float, x1: float,
    y_center: float,
    z_floor: float,
    height: float = 42.0,
    half_thick: float = 8.0,
    mat_stone: str = "budavar_soskut_stone",
    mat_col: str = "mtl_caen_column_stone_01",
    mat_trim: str = "mtl_caen_trim_ext_church_01",
):
    """
    Constructs a pierced Neo-Romanesque stone balustrade running along X (total height = 42u crouch cover):
    - Bottom molded plinth rail (8u high)
    - Individual carved colonnettes (base + 6x6 shaft + cushion capital) every 24u + arched spandrel blocks
    - Overhanging 2u-proud molded stone coping slab (6u high)
    - Invisible player/bullet clip core so cover protection is 100% solid while sightlines pass between colonnettes!
    """
    y0, y1 = y_center - half_thick, y_center + half_thick
    z_plinth = z_floor + 8.0
    z_cap_bot = z_floor + height - 6.0
    z_top = z_floor + height

    # 1. Bottom plinth rail (nz caulked on terrace floor)
    m.add_detail_box(
        x0, y0, z_floor, x1, y1, z_plinth,
        mat_stone,
        visible_faces=("nx", "px", "ny", "py", "pz"),
        tex_scale_xy=(64.0, 32.0),
    )

    # 2. End piers (14u wide) at x0 and x1
    pier_w = 14.0
    if x1 - x0 >= 44.0:
        m.add_detail_box(x0, y0, z_plinth, x0 + pier_w, y1, z_cap_bot, mat_stone, visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0)
        m.add_detail_box(x1 - pier_w, y0, z_plinth, x1, y1, z_cap_bot, mat_stone, visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0)
        ix0, ix1 = x0 + pier_w, x1 - pier_w
    else:
        ix0, ix1 = x0, x1

    # 3. Pierced colonnettes + mini-arch spandrel lintels strictly between ix0..ix1 and z_plinth..z_cap_bot
    span = ix1 - ix0
    n_bays = max(1, int(round(span / 24.0)))
    bay_w = span / n_bays
    z_spandrel = z_cap_bot - 6.0

    # Continuous upper mini-arch spandrel bar (z_spandrel .. z_cap_bot)
    m.add_detail_box(
        ix0, y_center - (half_thick - 1.0), z_spandrel,
        ix1, y_center + (half_thick - 1.0), z_cap_bot,
        mat_trim,
        visible_faces=("ny", "py", "nz"),
        tex_scale_xy=(64.0, 32.0),
        collide=False,
    )

    # Individual colonnettes at bay divisions + mini arch corbel drops
    for i in range(n_bays + 1):
        cx = round(ix0 + i * bay_w, 1)
        if i > 0 and i < n_bays:
            # Base (4u high)
            m.add_detail_box(
                cx - 5.0, y_center - 5.0, z_plinth,
                cx + 5.0, y_center + 5.0, z_plinth + 4.0,
                mat_stone, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False,
            )
            # Shaft (6x6u)
            m.add_detail_box(
                cx - 3.0, y_center - 3.0, z_plinth + 4.0,
                cx + 3.0, y_center + 3.0, z_spandrel - 4.0,
                mat_col, visible_faces=("nx", "px", "ny", "py"), tex_scale_xy=(32.0, 64.0), collide=False,
            )
            # Cushion Capital (4u high)
            m.add_detail_box(
                cx - 5.0, y_center - 5.0, z_spandrel - 4.0,
                cx + 5.0, y_center + 5.0, z_spandrel,
                mat_trim, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False,
            )
        if i < n_bays:
            # Left & right arch springer blocks under each mini-bay
            bx0 = round(ix0 + i * bay_w, 1) + (0.0 if i == 0 else 3.0)
            bx1 = round(ix0 + (i + 1) * bay_w, 1) - (0.0 if i == n_bays - 1 else 3.0)
            if bx1 - bx0 >= 10.0:
                m.add_detail_box(
                    bx0, y_center - 4.0, z_spandrel - 3.0,
                    bx0 + 3.0, y_center + 4.0, z_spandrel,
                    mat_stone, visible_faces=("px", "ny", "py", "nz"), tex_scale=32.0, collide=False,
                )
                m.add_detail_box(
                    bx1 - 3.0, y_center - 4.0, z_spandrel - 3.0,
                    bx1, y_center + 4.0, z_spandrel,
                    mat_stone, visible_faces=("nx", "ny", "py", "nz"), tex_scale=32.0, collide=False,
                )

    # 4. Overhanging 2u-proud top coping rail (z_cap_bot .. z_top)
    m.add_detail_box(
        x0 - 2.0, y0 - 2.0, z_cap_bot,
        x1 + 2.0, y1 + 2.0, z_top,
        mat_stone,
        visible_faces=("nx", "px", "ny", "py", "nz", "pz"),
        tex_scale_xy=(64.0, 32.0),
    )

    # Smooth player collision core across balustrade height
    m.add_box(x0, y0, z_plinth, x1, y1, z_cap_bot, mat_all="clip_player", render=False, detail=True)


def _add_pierced_balustrade_y(
    m: CoD2MapBuilder,
    x_center: float,
    y0: float, y1: float,
    z_floor: float,
    height: float = 42.0,
    half_thick: float = 8.0,
    mat_stone: str = "budavar_soskut_stone",
    mat_col: str = "mtl_caen_column_stone_01",
    mat_trim: str = "mtl_caen_trim_ext_church_01",
):
    """Pierced Neo-Romanesque stone balustrade running along Y."""
    x0, x1 = x_center - half_thick, x_center + half_thick
    z_plinth = z_floor + 8.0
    z_cap_bot = z_floor + height - 6.0
    z_top = z_floor + height

    m.add_detail_box(
        x0, y0, z_floor, x1, y1, z_plinth,
        mat_stone, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale_xy=(64.0, 32.0),
    )
    pier_w = 14.0
    if y1 - y0 >= 44.0:
        m.add_detail_box(x0, y0, z_plinth, x1, y0 + pier_w, z_cap_bot, mat_stone, visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0)
        m.add_detail_box(x0, y1 - pier_w, z_plinth, x1, y1, z_cap_bot, mat_stone, visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0)
        iy0, iy1 = y0 + pier_w, y1 - pier_w
    else:
        iy0, iy1 = y0, y1

    span = iy1 - iy0
    n_bays = max(1, int(round(span / 24.0)))
    bay_w = span / n_bays
    z_spandrel = z_cap_bot - 6.0

    m.add_detail_box(
        x_center - (half_thick - 1.0), iy0, z_spandrel,
        x_center + (half_thick - 1.0), iy1, z_cap_bot,
        mat_trim, visible_faces=("nx", "px", "nz"), tex_scale_xy=(64.0, 32.0), collide=False,
    )

    for i in range(n_bays + 1):
        cy = round(iy0 + i * bay_w, 1)
        if 0 < i < n_bays:
            m.add_detail_box(x_center - 5.0, cy - 5.0, z_plinth, x_center + 5.0, cy + 5.0, z_plinth + 4.0, mat_stone, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
            m.add_detail_box(x_center - 3.0, cy - 3.0, z_plinth + 4.0, x_center + 3.0, cy + 3.0, z_spandrel - 4.0, mat_col, visible_faces=("nx", "px", "ny", "py"), tex_scale_xy=(32.0, 64.0), collide=False)
            m.add_detail_box(x_center - 5.0, cy - 5.0, z_spandrel - 4.0, x_center + 5.0, cy + 5.0, z_spandrel, mat_trim, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)

    m.add_detail_box(
        x0 - 2.0, y0 - 2.0, z_cap_bot,
        x1 + 2.0, y1 + 2.0, z_top,
        mat_stone, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 32.0),
    )
    m.add_box(x0, y0, z_plinth, x1, y1, z_cap_bot, mat_all="clip_player", render=False, detail=True)


def _add_paired_cloister_column(
    m: CoD2MapBuilder,
    x_center: float,
    y_center: float,
    z_base: float,
    z_impost_top: float,
    mat_stone: str = "budavar_soskut_stone",
    mat_col: str = "mtl_caen_column_stone_01",
    mat_trim: str = "mtl_caen_trim_ext_church_01",
):
    """
    Constructs Frigyes Schulek's signature Halászbástya Twin Paired Neo-Romanesque Colonnettes
    (two side-by-side shafts along X sharing a carved sub-plinth & cushion-capital impost block!):
    Total X footprint: [x_center - 14 .. x_center + 14], Y: [y_center - 10 .. y_center + 10]
    """
    # 1. Shared rectangular sub-plinth (z_base .. z_base + 6, nz caulked on floor/parapet)
    z1 = z_base + 6.0
    m.add_detail_box(
        x_center - 14.0, y_center - 10.0, z_base,
        x_center + 14.0, y_center + 10.0, z1,
        mat_stone, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0,
    )
    # 2. Individual Attic torus bases for West & East twin shafts (z1 .. z1 + 4)
    z2 = z1 + 4.0
    z_cap_bot = z_impost_top - 12.0
    z_abacus_bot = z_impost_top - 5.0

    for sx in (x_center - 7.0, x_center + 7.0):
        # Attic base (10x10u)
        m.add_detail_box(
            sx - 5.0, y_center - 5.0, z1,
            sx + 5.0, y_center + 5.0, z2,
            mat_trim, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False,
        )
        # Carved limestone shaft (7x7u -> 2u gap between the twin shafts!)
        m.add_detail_box(
            sx - 3.5, y_center - 3.5, z2,
            sx + 3.5, y_center + 3.5, z_cap_bot,
            mat_col, visible_faces=("nx", "px", "ny", "py"), tex_scale_xy=(32.0, 64.0), collide=False,
        )
        # Mid-shaft Romanesque annulet ring (1u proud band at mid-height)
        zm = round(0.5 * (z2 + z_cap_bot))
        m.add_detail_box(
            sx - 4.5, y_center - 4.5, zm - 1.5,
            sx + 4.5, y_center + 4.5, zm + 1.5,
            mat_trim, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False,
        )
        # Cushion capital bell (11x11u, z_cap_bot .. z_abacus_bot)
        m.add_detail_box(
            sx - 5.5, y_center - 5.5, z_cap_bot,
            sx + 5.5, y_center + 5.5, z_abacus_bot,
            mat_trim, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False,
        )

    # 3. Shared Carved Abacus Impost Block (z_abacus_bot .. z_impost_top, 30x22u)
    m.add_detail_box(
        x_center - 15.0, y_center - 11.0, z_abacus_bot,
        x_center + 15.0, y_center + 11.0, z_impost_top,
        mat_stone, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0,
    )
    # Clean collision column for the twin pair
    m.add_box(x_center - 13.0, y_center - 9.0, z1, x_center + 13.0, y_center + 9.0, z_abacus_bot, mat_all="clip", render=False, detail=True)


def _add_romanesque_arch_span_y(
    m: CoD2MapBuilder,
    x0: float, x1: float,
    y_open_min: float, y_open_max: float,
    z_spring: float, z_top: float,
    proud_dir: str = "both",  # 'nx', 'px', or 'both'
    mat_stone: str = "budavar_soskut_stone",
    mat_trim: str = "mtl_caen_trim_ext_church_01",
):
    """
    Builds a 3D Neo-Romanesque arched spandrel & stepped archivolt across [y_open_min .. y_open_max]
    strictly within Z in [z_spring .. z_top] (nz of z_top touches deck soffit -> caulked!).
    Uses sloped intrados wedges + stepped voussoir trim + proud central keystone!
    """
    span = y_open_max - y_open_min
    ym = round(0.5 * (y_open_min + y_open_max), 1)
    ks_half = 5.0
    crown_h = 8.0
    z_crown_intrados = z_top - crown_h

    # Left & right sloped arch haunches (intrados rises from z_spring at ends to z_crown_intrados near center)
    haunch_w = round(0.32 * span, 1)
    yl_end = y_open_min + haunch_w
    yr_start = y_open_max - haunch_w

    # Haunch wedges:
    # Left haunch: high back at y_open_min? Wait: at y_open_min the arch drops DOWN to z_spring, and at yl_end it rises UP to z_crown_intrados!
    # Wait: add_sloped_wedge has sloped TOP face (+Z normal), whereas an arch intrados faces DOWNWARD (-Z normal)!
    # So we construct crisp stepped fine-grid Romanesque arch voussoirs (4-unit steps) with zero coplanar overlap!
    steps = 3
    step_dy = round(haunch_w / steps, 1)
    step_dz = round((z_crown_intrados - z_spring) / steps, 1)

    for s in range(steps):
        z_bot_s = round(z_spring + s * step_dz, 1)
        # Left stepped haunch block [y_open_min + s*step_dy .. y_open_min + (s+1)*step_dy, z_bot_s .. z_crown_intrados]
        ys0 = round(y_open_min + s * step_dy, 1)
        ys1 = round(y_open_min + (s + 1) * step_dy, 1)
        vis_l = ["nx", "px", "nz", "py"]
        if s == 0:
            vis_l = ["nx", "px", "nz", "py"]  # ny touches column/impost -> caulk!
        m.add_detail_box(x0, ys0, z_bot_s, x1, ys1, z_crown_intrados, mat_stone, visible_faces=tuple(vis_l), tex_scale=48.0, collide=False)

        # Right stepped haunch block
        yr0 = round(y_open_max - (s + 1) * step_dy, 1)
        yr1 = round(y_open_max - s * step_dy, 1)
        vis_r = ["nx", "px", "nz", "ny"]
        m.add_detail_box(x0, yr0, z_bot_s, x1, yr1, z_crown_intrados, mat_stone, visible_faces=tuple(vis_r), tex_scale=48.0, collide=False)

    # Top spandrel beam [y_open_min .. y_open_max, z_crown_intrados .. z_top], split around central keystone if proud
    m.add_detail_box(
        x0, y_open_min, z_crown_intrados,
        x1, ym - ks_half, z_top,
        mat_stone, visible_faces=("nx", "px", "nz"), tex_scale=64.0,
    )
    m.add_detail_box(
        x0, ym + ks_half, z_crown_intrados,
        x1, y_open_max, z_top,
        mat_stone, visible_faces=("nx", "px", "nz"), tex_scale=64.0,
    )

    # Proud Carved Central Keystone (protrudes 2u on visible side(s), drops 2u below crown intrados!)
    kx0 = x0 - 2.0 if proud_dir in ("nx", "both") else x0
    kx1 = x1 + 2.0 if proud_dir in ("px", "both") else x1
    vis_ks = ["ny", "py", "nz"]
    if proud_dir in ("nx", "both"):
        vis_ks.append("nx")
    if proud_dir in ("px", "both"):
        vis_ks.append("px")
    m.add_detail_box(
        kx0, ym - ks_half, z_crown_intrados - 2.0,
        kx1, ym + ks_half, z_top,
        mat_trim, visible_faces=tuple(vis_ks), tex_scale=32.0, collide=False,
    )

    # Proud 2u outer archivolt hood-molding band above the haunches (strictly outside x0 / x1!)
    if proud_dir in ("nx", "both"):
        m.add_detail_box(
            x0 - 2.0, y_open_min + 2.0, z_top - 4.0,
            x0, ym - ks_half, z_top,
            mat_trim, visible_faces=("nx", "ny", "nz"), tex_scale_xy=(64.0, 16.0), collide=False,
        )
        m.add_detail_box(
            x0 - 2.0, ym + ks_half, z_top - 4.0,
            x0, y_open_max - 2.0, z_top,
            mat_trim, visible_faces=("nx", "py", "nz"), tex_scale_xy=(64.0, 16.0), collide=False,
        )
    if proud_dir in ("px", "both"):
        m.add_detail_box(
            x1, y_open_min + 2.0, z_top - 4.0,
            x1 + 2.0, ym - ks_half, z_top,
            mat_trim, visible_faces=("px", "ny", "nz"), tex_scale_xy=(64.0, 16.0), collide=False,
        )
        m.add_detail_box(
            x1, ym + ks_half, z_top - 4.0,
            x1 + 2.0, y_open_max - 2.0, z_top,
            mat_trim, visible_faces=("px", "py", "nz"), tex_scale_xy=(64.0, 16.0), collide=False,
        )


def _add_arpad_guard_monument(
    m: CoD2MapBuilder,
    cx: float, cy: float, z_ground: float,
    mat_stone: str = "budavar_soskut_stone",
    mat_trim: str = "mtl_caen_trim_ext_church_01",
    mat_bronze: str = "mtl_caen_roof_slatebluegray_01",
):
    """
    Constructs an Árpád-age Chieftain Warrior Monumental Pedestal & Statue Silhouette
    flanking the ceremonial Schulek Staircase (footprint 52x44u, height 132u).
    """
    # Tier 1: Base step [z_ground .. z_ground + 10] (nz caulked)
    m.add_detail_box(cx - 26.0, cy - 22.0, z_ground, cx + 26.0, cy + 22.0, z_ground + 10.0, mat_stone, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0)
    # Tier 2: Molded pedestal shaft [z+10 .. z+48] with 4 corner colonnettes
    m.add_detail_box(cx - 20.0, cy - 16.0, z_ground + 10.0, cx + 20.0, cy + 16.0, z_ground + 48.0, mat_stone, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0)
    for dx, vfx in ((-20.0, "nx"), (16.0, "px")):
        for dy, vfy in ((-16.0, "ny"), (12.0, "py")):
            # Corner colonnette protruding 2u outside shaft
            ox0 = cx + (dx - 2.0 if dx < 0 else dx + 4.0)
            ox1 = cx + (dx if dx < 0 else dx + 6.0)
            m.add_detail_box(ox0, cy + dy, z_ground + 12.0, ox1, cy + dy + 4.0, z_ground + 46.0, mat_trim, visible_faces=(vfx, "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    # Tier 3: Overhanging pedestal cornice [z+48 .. z+56]
    m.add_detail_box(cx - 24.0, cy - 20.0, z_ground + 48.0, cx + 24.0, cy + 20.0, z_ground + 56.0, mat_trim, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)
    # Tier 4: Sculpted limestone/bronze Magyar Chieftain Warrior with Kite Shield & Spear! [z+56 .. z+128]
    # Plinth block
    m.add_detail_box(cx - 14.0, cy - 12.0, z_ground + 56.0, cx + 14.0, cy + 12.0, z_ground + 64.0, mat_stone, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
    # Warrior legs & cloak body
    m.add_detail_box(cx - 9.0, cy - 7.0, z_ground + 64.0, cx + 9.0, cy + 7.0, z_ground + 106.0, mat_bronze, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
    # Conical Magyar helmeted head
    m.add_detail_box(cx - 5.0, cy - 5.0, z_ground + 106.0, cx + 5.0, cy + 5.0, z_ground + 118.0, mat_bronze, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(cx - 2.0, cy - 2.0, z_ground + 118.0, cx + 2.0, cy + 2.0, z_ground + 125.0, mat_stone, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    # Carved Magyar kite shield resting in front (-Y facing Tárnok utca / stairs)
    m.add_detail_box(cx - 7.0, cy - 10.0, z_ground + 64.0, cx + 7.0, cy - 7.0, z_ground + 94.0, mat_trim, visible_faces=("nx", "px", "ny", "pz"), tex_scale=32.0, collide=False)
    # Vertical chieftain lance / spear shaft on right side
    m.add_detail_box(cx + 9.0, cy - 2.0, z_ground + 64.0, cx + 11.0, cy + 2.0, z_ground + 134.0, "duhoc_wood_beam1", visible_faces=("px", "ny", "py", "pz"), tex_scale_xy=(16.0, 64.0), collide=False)


def _add_banner_with_3d_bracket_x(
    m: CoD2MapBuilder,
    face_dir: str,   # 'nx' (West-facing wall) or 'px' (East-facing wall)
    x_wall: float,
    y_center: float,
    z_bot: float, z_top: float,
    half_w: float = 24.0,
):
    """Mounts a draped WWII Wehrmacht Balkenkreuz banner on a 3D iron/wood pole bracket 3u proud of the wall."""
    if face_dir == "nx":
        xb0, xb1 = x_wall - 6.0, x_wall
        xp0, xp1 = x_wall - 5.0, x_wall - 2.0
        x_decal = x_wall - 2.5
        v_br = ("nx", "ny", "py", "nz", "pz")
    else:
        xb0, xb1 = x_wall, x_wall + 6.0
        xp0, xp1 = x_wall + 2.0, x_wall + 5.0
        x_decal = x_wall + 2.5
        v_br = ("px", "ny", "py", "nz", "pz")

    # Left & right iron wall-corbel brackets
    m.add_detail_box(xb0, y_center - half_w - 4.0, z_top, xb1, y_center - half_w, z_top + 4.0, "duhoc_metal_bunkertrim", visible_faces=v_br, tex_scale=16.0, collide=False)
    m.add_detail_box(xb0, y_center + half_w, z_top, xb1, y_center + half_w + 4.0, z_top + 4.0, "duhoc_metal_bunkertrim", visible_faces=v_br, tex_scale=16.0, collide=False)
    # Horizontal wooden crossbar + finial knobs
    m.add_detail_box(xp0, y_center - half_w - 8.0, z_top + 1.0, xp1, y_center + half_w + 8.0, z_top + 3.0, "duhoc_wood_beam1", visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    # Thin cloth backing brush + crisp banner face
    m.add_decal_panel(face_dir, x_decal, y_center - half_w, y_center + half_w, z_bot, z_top + 1.0, "budavar_banner_axis")


def build_sector_2_halaszbastya(m: CoD2MapBuilder):
    """
    Builds Sector 2: Halászbástya Terrace, Schulek Staircase, Danube Double Arcade Cloister,
    Enterable 2-Story Main Chieftain Tower, Northern Bastion Turret & Szent István Monument (Bomb A).
    """
    m.set_sector(2)

    STONE = "budavar_soskut_stone"
    ASHLAR = "budavar_palota_ashlar"
    COL = "mtl_caen_column_stone_01"
    COL2 = "mtl_caen_column_stone_02"
    TRIM = "mtl_caen_trim_ext_church_01"
    TRIM2 = "mtl_caen_trim_ext_01"
    FLOOR_EXT = "mtl_caen_floor_ext_01"
    FLOOR_INT = "mtl_caen_floor_int_stone_01"
    STAIR_TOP = "mtl_caen_stair_run_ext_01"
    STAIR_RISE = "mtl_caen_stair_rise_ext_01"
    BRONZE = "mtl_caen_roof_slatebluegray_01"
    WOOD = "duhoc_wood_beam1"

    # =========================================================================
    # 1. STRUCTURAL TERRACE DECK (Z = 0 .. 64) & LAYERED SOUTH RETAINING WALL
    # =========================================================================
    # Main structural sealing deck (contentFlags = 0, nz='caulk' on Z=0 plateau!)
    m.add_box(
        -320.0, 544.0, 0.0,
        960.0, 1344.0, 64.0,
        mat_all=STONE,
        mats={"nz": "caulk", "pz": FLOOR_EXT},
        tex_scale=128.0,
    )

    # Eliminate flat South Retaining Wall (Y = 544.0, Z = 0..64) across the 3 exposed wall segments:
    #   Seg A: X[-320..-216] (West of Western Stairs cheek wall)
    #   Seg B: X[88..220]    (Between Western Stairs cheek & Schulek Stairs cheek)
    #   Seg C: X[612..924]   (East of Schulek Stairs cheek over to Danube Rampart at X=928)
    retaining_segs = [(-316.0, -216.0), (88.0, 220.0), (612.0, 924.0)]
    for sx0, sx1 in retaining_segs:
        # Battered base plinth [Y=538..544, Z=0..18] (nz caulked, py caulked against Y=544 wall)
        m.add_detail_box(sx0, 538.0, 0.0, sx1, 544.0, 18.0, ASHLAR, visible_faces=("nx", "px", "ny"), tex_scale_xy=(64.0, 32.0))
        # Sloped 4u limestone drip weathering [Y=538..544, Z=18..22] ('-y' -> high at Y=544, low at Y=538!)
        m.add_sloped_wedge(sx0, 538.0, 18.0, sx1, 544.0, 22.0, "-y", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=64.0)
        # Vertical Neo-Romanesque lesene pilasters [Y=540..544, Z=22..52] every ~56u
        span_s = sx1 - sx0
        n_pil = max(2, int(round(span_s / 56.0)) + 1)
        for pi in range(n_pil):
            px = round(sx0 + (span_s - 10.0) * (pi / max(1, n_pil - 1)), 1)
            m.add_detail_box(px, 540.0, 22.0, px + 10.0, 544.0, 52.0, TRIM, visible_faces=("nx", "px", "ny"), tex_scale_xy=(32.0, 64.0), collide=False)
            # Corbelled Lombard blind-arch dentils between pilasters [Z=46..52]
            if pi < n_pil - 1:
                nx_p = round(sx0 + (span_s - 10.0) * ((pi + 1) / max(1, n_pil - 1)), 1)
                mid_x = round(0.5 * (px + 10.0 + nx_p), 1)
                if nx_p - (px + 10.0) >= 18.0:
                    m.add_detail_box(px + 10.0, 541.0, 48.0, nx_p, 544.0, 52.0, TRIM, visible_faces=("ny", "nz"), tex_scale_xy=(64.0, 16.0), collide=False)
                    m.add_detail_box(mid_x - 3.0, 541.0, 44.0, mid_x + 3.0, 544.0, 48.0, STONE, visible_faces=("nx", "px", "ny", "nz"), tex_scale=16.0, collide=False)

        # Overhanging 2-tier terrace string-course & coping cornice [Z=52..58 and Z=58..64]
        # Note: Z=64 pz is proud of Y=544 (Y in 536..544), so ZERO overlap with main deck Y>=544!
        m.add_detail_box(sx0 - 1.0, 539.0, 52.0, sx1 + 1.0, 544.0, 58.0, TRIM, visible_faces=("nx", "px", "ny", "nz"), tex_scale_xy=(64.0, 16.0), collide=False)
        m.add_detail_box(sx0 - 2.0, 536.0, 58.0, sx1 + 2.0, 544.0, 64.0, STONE, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale_xy=(64.0, 32.0))

    # Pierced Neo-Romanesque Balustrades along South Terrace Edge (Z = 64 .. 106 -> 42u crouch cover!):
    _add_pierced_balustrade_x(m, -284.0, -196.0, 554.0, 64.0, height=42.0)
    _add_pierced_balustrade_x(m, 68.0, 222.0, 554.0, 64.0, height=42.0)
    _add_pierced_balustrade_x(m, 610.0, 788.0, 554.0, 64.0, height=42.0)

    # =========================================================================
    # 2. CEREMONIAL 8m SCHULEK STAIRCASE & WESTERN SQUARE STAIRCASE (Z = 0 .. 64)
    # =========================================================================
    # Ceremonial Schulek Staircase [X=256..576, Y=384..544, Z=0..64] (caulk nx/px against cheek walls!)
    # Divide into Left & Right 148u flights separated by a 24u central carved stone spine balustrade!
    m.add_stairs(256.0, 384.0, 404.0, 544.0, 0.0, 64.0, "+y", STAIR_TOP, STAIR_RISE, STONE, step_height=8.0, nosing=2.0, caulk_sides=("nx", "px"))
    m.add_stairs(428.0, 384.0, 576.0, 544.0, 0.0, 64.0, "+y", STAIR_TOP, STAIR_RISE, STONE, step_height=8.0, nosing=2.0, caulk_sides=("nx", "px"))

    # Central Stepped Stone Spine dividing the Schulek Stairs [X=404..428, Y=380..544]
    for tier in range(4):
        ty0 = 384.0 + tier * 40.0
        ty1 = ty0 + 40.0
        tz_top = 34.0 + tier * 16.0
        vis_sp = ("nx", "px", "ny", "pz") if tier == 0 else ("nx", "px", "ny")
        m.add_detail_box(404.0, ty0, 0.0, 428.0, ty1, tz_top, STONE, visible_faces=vis_sp, tex_scale=64.0)
        # Molded sloped coping cap on each stepped flight of the central spine
        m.add_sloped_wedge(402.0, ty0 - 2.0, tz_top, 430.0, ty1, tz_top + 10.0, "+y", TRIM, mat_sides=STONE, mat_high_back=(STONE if tier == 3 else "caulk"), mat_bottom="caulk", tex_scale=48.0)
    # Lantern pedestal finial at foot of central spine [X=400..432, Y=364..384, Z=0..56]
    m.add_detail_box(400.0, 364.0, 0.0, 432.0, 384.0, 46.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0)
    m.add_detail_box(398.0, 362.0, 46.0, 434.0, 386.0, 52.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)

    # Flanking Stepped Neo-Romanesque Cheek Balustrades [West: X=220..256, East: X=576..612, Y=384..544]
    for cx0, cx1, out_face in ((220.0, 256.0, "nx"), (576.0, 612.0, "px")):
        for tier in range(4):
            ty0 = 384.0 + tier * 40.0
            ty1 = ty0 + 40.0
            tz_wall = 42.0 + tier * 16.0
            # Structural/detail stepped cheek block (py at Y=544 touches terrace -> caulk except above Z=64!)
            m.add_detail_box(cx0, ty0, 0.0, cx1, ty1, min(tz_wall, 64.0), STONE, visible_faces=("nx", "px", "ny"), tex_scale=64.0)
            if tz_wall > 64.0:
                v_up = ("nx", "px", "ny", "py") if tier == 3 else ("nx", "px", "ny")
                m.add_detail_box(cx0, ty0, 64.0, cx1, ty1, tz_wall, STONE, visible_faces=v_up, tex_scale=64.0)
            # Outer recessed blind-arch panel molding (proud 3u pilaster strips on outer face)
            px0, px1 = (cx0 - 3.0, cx0) if out_face == "nx" else (cx1, cx1 + 3.0)
            m.add_detail_box(px0, ty0 + 4.0, 8.0, px1, ty0 + 12.0, tz_wall - 4.0, TRIM, visible_faces=(out_face, "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
            # Overhanging 2u-proud sloped ramp coping on top of each stepped cheek tier!
            m.add_sloped_wedge(cx0 - 2.0, ty0 - 2.0, tz_wall, cx1 + 2.0, ty1, tz_wall + 10.0, "+y", TRIM, mat_sides=STONE, mat_high_back=(STONE if tier == 3 else "caulk"), mat_bottom="caulk", tex_scale=48.0)

    # Twin Árpád-Age Magyar Chieftain Monuments at Foot of Schulek Staircase!
    _add_arpad_guard_monument(m, 238.0, 362.0, 0.0, STONE, TRIM, BRONZE)
    _add_arpad_guard_monument(m, 594.0, 362.0, 0.0, STONE, TRIM, BRONZE)

    # Raised Cut-Limestone Stair Apron & Individual Curbstones at Foot of Schulek Stairs [X=266..396 & 436..566, Y=362..380, Z=0..2]
    m.add_detail_box(266.0, 362.0, 0.0, 396.0, 380.0, 2.0, FLOOR_EXT, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0, collide=False)
    m.add_detail_box(436.0, 362.0, 0.0, 566.0, 380.0, 2.0, FLOOR_EXT, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0, collide=False)
    for k_base in (266.0, 436.0):
        for ki in range(5):
            kx0 = k_base + ki * 26.0
            m.add_detail_box(kx0, 358.0, 0.0, kx0 + 24.0, 362.0, 3.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)

    # Western Square Staircase up to Szent István Courtyard [X=-192..+64, Y=416..544, Z=0..64]
    m.add_stairs(-192.0, 416.0, 64.0, 544.0, 0.0, 64.0, "+y", STAIR_TOP, STAIR_RISE, STONE, step_height=8.0, nosing=2.0, caulk_sides=("nx", "px"))
    # Cut curbstones along foot of Western Square Stairs [X=-188..60, Y=406..412, Z=0..3]
    for wki in range(10):
        wkx0 = -188.0 + wki * 25.0
        m.add_detail_box(wkx0, 406.0, 0.0, wkx0 + 23.0, 412.0, 3.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)

    # Stepped cheek walls + carved pyramidal newel posts for Western Square Stairs [X=-216..-192 & X=64..88]
    for wx0, wx1 in ((-216.0, -192.0), (64.0, 88.0)):
        # Foot newel post [Y=400..421, cap Y=398..423, Z=0..56] -> strictly disjoint from sy0=424!
        m.add_detail_box(wx0, 400.0, 0.0, wx1, 421.0, 44.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0)
        m.add_detail_box(wx0 - 2.0, 398.0, 44.0, wx1 + 2.0, 423.0, 50.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)
        m.add_detail_box(wx0 + 3.0, 402.0, 50.0, wx1 - 3.0, 419.0, 56.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
        # 3 stepped cheek segments [Y=424..544]
        for st_i in range(3):
            sy0 = 424.0 + st_i * 40.0
            sy1 = sy0 + 40.0
            sz_top = 48.0 + st_i * 18.0
            m.add_detail_box(wx0, sy0, 0.0, wx1, sy1, min(sz_top, 64.0), STONE, visible_faces=("nx", "px", "ny"), tex_scale=64.0)
            if sz_top > 64.0:
                m.add_detail_box(wx0, sy0, 64.0, wx1, sy1, sz_top, STONE, visible_faces=("nx", "px", "ny", "py") if st_i == 2 else ("nx", "px", "ny"), tex_scale=64.0)
            m.add_sloped_wedge(wx0 - 2.0, sy0, sz_top, wx1 + 2.0, sy1, sz_top + 8.0, "+y", TRIM, mat_sides=STONE, mat_high_back=(STONE if st_i == 2 else "caulk"), mat_bottom="caulk", tex_scale=48.0)

    # =========================================================================
    # 3. NEO-ROMANESQUE DOUBLE ARCADE CLOISTER ALONG DANUBE (X[792..960], Y[544..1056])
    # =========================================================================
    # Structural East Danube Parapet [X=928..960, Y=544..1056, Z=64..106] (42u crouch cover looking at Parliament!)
    m.add_box(928.0, 544.0, 64.0, 960.0, 1056.0, 106.0, mat_all=STONE, mats={"nz": "caulk"}, tex_scale=64.0)
    # Molded overhanging inner/outer parapet coping ledge strictly outside [928..960] -> zero Z-fight!
    m.add_detail_box(925.0, 546.0, 100.0, 928.0, 1054.0, 106.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(960.0, 546.0, 100.0, 964.0, 1054.0, 106.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    # Exterior cliff-side Lombard blind-arch belt along X=960 [Z=56..64] + vertical pilaster strips [Z=68..98]
    m.add_detail_box(960.0, 546.0, 56.0, 965.0, 1056.0, 64.0, TRIM, visible_faces=("px", "ny", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    for cpy in range(556, 1045, 48):
        m.add_detail_box(960.0, float(cpy - 4), 66.0, 963.0, float(cpy + 4), 98.0, ASHLAR, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)

    # 6 Paired Twin Neo-Romanesque Column Stations along Y = 556 .. 1044
    col_ys = [556.0, 654.0, 752.0, 850.0, 948.0, 1044.0]
    for cy in col_ys:
        # Outer Danube paired twin colonnettes (standing on Z=106 parapet up to Z=168 impost)
        _add_paired_cloister_column(m, 944.0, cy, 106.0, 168.0, STONE, COL, TRIM)
        # Inner Courtyard paired twin colonnettes (standing on Z=64 terrace up to Z=168 impost)
        _add_paired_cloister_column(m, 810.0, cy, 64.0, 168.0, STONE, COL, TRIM)

        # Transverse Vaulted Stone Ceiling Rib spanning across the Cloister Walkway [X=825..929, Y=cy-8..cy+8, Z=182..192]
        m.add_detail_box(825.0, cy - 8.0, 182.0, 929.0, cy + 8.0, 192.0, TRIM, visible_faces=("ny", "py", "nz"), tex_scale=48.0, collide=False)
        # Stepped rib springer brackets at X=825..837 and X=917..929 [Z=172..182]
        m.add_detail_box(825.0, cy - 6.0, 172.0, 837.0, cy + 6.0, 182.0, STONE, visible_faces=("px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
        m.add_detail_box(917.0, cy - 6.0, 172.0, 929.0, cy + 6.0, 182.0, STONE, visible_faces=("nx", "ny", "py", "nz"), tex_scale=32.0, collide=False)

    # 5 Stepped Neo-Romanesque Archivolts spanning between the 6 column stations (Z = 168 .. 192) on BOTH West & East arcades!
    for idx_c, cy in enumerate(col_ys):
        v_end = ["nx", "px"]
        if idx_c == 0:
            v_end.append("ny")
        if idx_c == len(col_ys) - 1:
            v_end.append("py")
        m.add_detail_box(796.0, cy - 11.0, 168.0, 824.0, cy + 11.0, 192.0, STONE, visible_faces=tuple(v_end), tex_scale=48.0)
        m.add_detail_box(930.0, cy - 11.0, 168.0, 958.0, cy + 11.0, 192.0, STONE, visible_faces=tuple(v_end), tex_scale=48.0)
        # Carved Heraldic Coat-of-Arms Spandrel Shield facing Courtyard [X=792..796, Z=172..188]
        m.add_detail_box(792.0, cy - 6.0, 174.0, 796.0, cy + 6.0, 188.0, ASHLAR, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(790.5, cy - 3.5, 176.0, 792.0, cy + 3.5, 186.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)

        if idx_c < len(col_ys) - 1:
            y_open0 = cy + 11.0
            y_open1 = col_ys[idx_c + 1] - 11.0
            _add_romanesque_arch_span_y(m, 796.0, 824.0, y_open0, y_open1, 168.0, 192.0, proud_dir="nx", mat_stone=STONE, mat_trim=TRIM)
            _add_romanesque_arch_span_y(m, 930.0, 958.0, y_open0, y_open1, 168.0, 192.0, proud_dir="px", mat_stone=STONE, mat_trim=TRIM)

    # Warm wrought-iron cloister lanterns & point lights inside the Cloister Arcade
    for ly in (605.0, 801.0, 996.0):
        m.add_chandelier_prop(876.0, ly, 192.0, drop=20.0)
    m.add_point_light((876.0, 650.0, 164.0), (1.0, 0.88, 0.65), 240.0)
    m.add_point_light((876.0, 950.0, 164.0), (1.0, 0.88, 0.65), 240.0)

    # Structural Cloister Vaulted Walkway Roof / Upper Promenade Deck [X=792..960, Y=544..1056, Z=192..208]
    m.add_box(
        792.0, 544.0, 192.0,
        960.0, 1056.0, 208.0,
        mat_all=STONE,
        mats={"pz": FLOOR_EXT, "nz": "mtl_caen_ceiling_01", "py": "caulk"},
        tex_scale=96.0,
    )

    # Lombard Corbel-Table Cornice along West & East edges of Cloister Deck [Z=192..208] + 6 Projecting Danube Gargoyle Waterspouts!
    m.add_detail_box(787.0, 542.0, 202.0, 792.0, 1056.0, 208.0, TRIM, visible_faces=("nx", "ny", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(960.0, 542.0, 202.0, 965.0, 1056.0, 208.0, TRIM, visible_faces=("px", "ny", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    for dent_y in range(552, 1052, 24):
        m.add_detail_box(789.0, float(dent_y), 196.0, 792.0, float(dent_y + 8), 202.0, STONE, visible_faces=("nx", "ny", "py", "nz"), tex_scale=16.0, collide=False)
        m.add_detail_box(960.0, float(dent_y), 196.0, 963.0, float(dent_y + 8), 202.0, STONE, visible_faces=("px", "ny", "py", "nz"), tex_scale=16.0, collide=False)
    for gy_sp in col_ys:
        m.add_detail_box(965.0, gy_sp - 4.0, 198.0, 976.0, gy_sp + 4.0, 204.0, STONE, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(976.0, gy_sp - 3.0, 200.0, 983.0, gy_sp + 3.0, 205.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)

    # Walkable Upper Cloister Promenade Parapets (accessible straight from Main Tower 2nd Floor at Z=208!):
    # East Crenellated Danube Parapet [X=936..960, Y=544..1056, Z=208..250] (42u crouch height!) + Merlons with sloped stone caps!
    m.add_box(936.0, 544.0, 208.0, 960.0, 1056.0, 250.0, mat_all=STONE, mats={"nz": "caulk", "py": "caulk"}, tex_scale=64.0)
    for my in range(568, 1036, 80):
        m.add_detail_box(936.0, float(my), 250.0, 960.0, float(my + 36), 266.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0)
        m.add_sloped_wedge(934.0, float(my - 2), 266.0, 962.0, float(my + 38), 272.0, "-x", TRIM, mat_sides=STONE, mat_high_back=STONE, mat_bottom="caulk", tex_scale=32.0)
    # South End Pierced Balustrade closing the Upper Cloister Promenade [X=796..936, Y=544..560, Z=208..250]
    _add_pierced_balustrade_x(m, 812.0, 934.0, 552.0, 208.0, height=42.0)
    # West Courtyard-Facing Pierced Neo-Romanesque Balustrade along Upper Cloister Promenade [X=792..808, Y=560..1052, Z=208..250]
    _add_pierced_balustrade_y(m, 800.0, 562.0, 1052.0, 208.0, height=42.0)

    # Draped Wehrmacht Banner hanging from the Upper Cloister Balustrade facing Szent István Courtyard!
    _add_banner_with_3d_bracket_x(m, "nx", 792.0, 801.0, 116.0, 198.0, half_w=22.0)

    # =========================================================================
    # 4. ENTERABLE MAIN CHIEFTAIN TOWER (ÉSZAKI HÉTVEZÉR-FŐTORONY)
    #    Footprint: X[576..960], Y[1056..1344], Ground Z=64..192, Upper Z=208..348, Spire Z=348..584
    # =========================================================================
    # --- 4A. Ground-Story Structural Hull (contentFlags = 0) with Recessed Embrasures & Portals ---
    # North Wall [X=576..960, Y=1312..1344, Z=64..192] punctured with 2 arched lookout windows at X[648..712] & X[832..896], Z[112..172]
    m.add_box(576.0, 1312.0, 64.0, 960.0, 1344.0, 112.0, mat_all=STONE, mats={"nz": "caulk"}, tex_scale=96.0)
    m.add_box(576.0, 1312.0, 172.0, 960.0, 1344.0, 192.0, mat_all=STONE, mats={"pz": "caulk"}, tex_scale=96.0)
    m.add_box(576.0, 1312.0, 112.0, 648.0, 1344.0, 172.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    m.add_box(712.0, 1312.0, 112.0, 832.0, 1344.0, 172.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    m.add_box(896.0, 1312.0, 112.0, 960.0, 1344.0, 172.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)

    # 3D Window Dressing inside the 2 North Embrasures (sill, jamb liners, central Romanesque colonnette, stepped lintel!)
    for wx0, wx1 in ((648.0, 712.0), (832.0, 896.0)):
        wm = 0.5 * (wx0 + wx1)
        # Exterior protruding stone sill [Y=1344..1349, Z=108..112] + corbels
        m.add_detail_box(wx0 - 6.0, 1344.0, 108.0, wx1 + 6.0, 1349.0, 112.0, TRIM, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
        m.add_detail_box(wx0 - 2.0, 1344.0, 102.0, wx0 + 4.0, 1348.0, 108.0, STONE, visible_faces=("nx", "px", "py", "nz"), tex_scale=16.0, collide=False)
        m.add_detail_box(wx1 - 4.0, 1344.0, 102.0, wx1 + 2.0, 1348.0, 108.0, STONE, visible_faces=("nx", "px", "py", "nz"), tex_scale=16.0, collide=False)
        # Reveal sill liner inside opening [Y=1314..1344, Z=112..114]
        m.add_detail_box(wx0, 1314.0, 112.0, wx1, 1344.0, 114.0, TRIM, visible_faces=("ny", "py", "pz"), tex_scale=32.0, collide=False)
        # Central dividing Romanesque colonnette inside opening [X=wm-4..wm+4, Y=1324..1332, Z=114..168]
        m.add_detail_box(wm - 5.0, 1323.0, 114.0, wm + 5.0, 1333.0, 118.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(wm - 3.0, 1325.0, 118.0, wm + 3.0, 1331.0, 164.0, COL, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=False)
        m.add_detail_box(wm - 5.5, 1322.5, 164.0, wm + 5.5, 1333.5, 168.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=16.0, collide=False)
        # Twin arch tympanum bar inside top of opening [Z=168..172]
        m.add_detail_box(wx0, 1320.0, 168.0, wx1, 1336.0, 172.0, TRIM, visible_faces=("ny", "py", "nz"), tex_scale=32.0, collide=False)
        # Exterior hood mold + keystone [Y=1344..1348, Z=172..180]
        m.add_detail_box(wx0 - 6.0, 1344.0, 172.0, wm - 5.0, 1348.0, 178.0, TRIM, visible_faces=("nx", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(wm + 5.0, 1344.0, 172.0, wx1 + 6.0, 1348.0, 178.0, TRIM, visible_faces=("px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(wm - 5.0, 1344.0, 170.0, wm + 5.0, 1350.0, 181.0, ASHLAR, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=32.0, collide=False)

    # East Wall [X=928..960, Y=1056..1312, Z=64..192] with Twin Panoramic Romanesque Arches at Y[1096..1168] & Y[1200..1272], Z[108..172]
    m.add_box(928.0, 1056.0, 64.0, 960.0, 1312.0, 108.0, mat_all=STONE, mats={"nz": "caulk", "py": "caulk"}, tex_scale=96.0)
    m.add_box(928.0, 1056.0, 172.0, 960.0, 1312.0, 192.0, mat_all=STONE, mats={"pz": "caulk", "py": "caulk"}, tex_scale=96.0)
    m.add_box(928.0, 1056.0, 108.0, 960.0, 1096.0, 172.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    m.add_box(928.0, 1272.0, 108.0, 960.0, 1312.0, 172.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk", "py": "caulk"}, tex_scale=96.0)
    # Central Carved Twin-Column Pier between the two East Panoramic Arches [X=930..958, Y=1168..1200, Z=108..172]
    _add_paired_cloister_column(m, 944.0, 1184.0, 108.0, 172.0, STONE, COL, TRIM)

    # Exterior East Window Sills, Archivolts & Keystones on X=960 (strictly X >= 960 -> zero overlap!)
    for ey0, ey1 in ((1096.0, 1168.0), (1200.0, 1272.0)):
        em = 0.5 * (ey0 + ey1)
        m.add_detail_box(960.0, ey0 - 4.0, 104.0, 965.0, ey1 + 4.0, 108.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
        m.add_detail_box(960.0, ey0 - 4.0, 172.0, 964.0, em - 5.0, 178.0, TRIM, visible_faces=("px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(960.0, em + 5.0, 172.0, 964.0, ey1 + 4.0, 178.0, TRIM, visible_faces=("px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(960.0, em - 5.0, 170.0, 966.0, em + 5.0, 181.0, ASHLAR, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)

    # South Wall Segment [X=576..792, Y=1056..1088, Z=64..192] with 96u-wide Romanesque Archway at X[636..732], Z[64..168]
    # Note: X[792..928] at Y=1056 is open straight into the Danube Cloister Walkway!
    m.add_box(576.0, 1056.0, 64.0, 636.0, 1088.0, 192.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    m.add_box(732.0, 1056.0, 64.0, 792.0, 1088.0, 192.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    m.add_box(636.0, 1056.0, 168.0, 732.0, 1088.0, 192.0, mat_all=STONE, mats={"pz": "caulk"}, tex_scale=96.0)
    # South Portal Stepped Jambs & Keystone on Y=1056 (strictly Y in 1051..1056)
    m.add_detail_box(628.0, 1052.0, 64.0, 636.0, 1056.0, 168.0, TRIM, visible_faces=("nx", "px", "ny"), tex_scale_xy=(32.0, 64.0), collide=False)
    m.add_detail_box(732.0, 1052.0, 64.0, 740.0, 1056.0, 168.0, TRIM, visible_faces=("nx", "px", "ny"), tex_scale_xy=(32.0, 64.0), collide=False)
    m.add_detail_box(626.0, 1051.0, 168.0, 678.0, 1056.0, 176.0, TRIM, visible_faces=("nx", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(690.0, 1051.0, 168.0, 742.0, 1056.0, 176.0, TRIM, visible_faces=("px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(678.0, 1049.0, 166.0, 690.0, 1056.0, 180.0, ASHLAR, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)

    # West Wall [X=576..608, Y=1088..1312, Z=64..192] with Grand Courtyard Portal at Y[1128..1224], Z[64..172] (96u x 108u!)
    m.add_box(576.0, 1088.0, 64.0, 608.0, 1128.0, 192.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk", "ny": "caulk"}, tex_scale=96.0)
    m.add_box(576.0, 1224.0, 64.0, 608.0, 1312.0, 192.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk", "py": "caulk"}, tex_scale=96.0)
    m.add_box(576.0, 1128.0, 172.0, 608.0, 1224.0, 192.0, mat_all=STONE, mats={"pz": "caulk"}, tex_scale=96.0)

    # Grand Stepped Neo-Romanesque West Courtyard Portal Micro-Architecture (strictly X in 564..576 -> outside X=576!)
    # Outer order jamb piers [X=570..576] + engaged nook-shaft colonnettes [X=566..570]
    for py_j0, py_j1, ny_sh0, ny_sh1 in ((1114.0, 1128.0, 1120.0, 1126.0), (1224.0, 1238.0, 1226.0, 1232.0)):
        m.add_detail_box(570.0, py_j0, 64.0, 576.0, py_j1, 172.0, ASHLAR, visible_faces=("nx", "ny", "py"), tex_scale=48.0, collide=False)
        # Nook-shaft base, column & cushion capital
        m.add_detail_box(565.0, ny_sh0 - 1.0, 64.0, 570.0, ny_sh1 + 1.0, 74.0, STONE, visible_faces=("nx", "ny", "py", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(566.0, ny_sh0, 74.0, 570.0, ny_sh1, 162.0, COL, visible_faces=("nx", "ny", "py"), tex_scale_xy=(32.0, 64.0), collide=False)
        m.add_detail_box(564.5, ny_sh0 - 1.5, 162.0, 570.0, ny_sh1 + 1.5, 172.0, TRIM, visible_faces=("nx", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    # Stepped Portal Archivolt Lintel, Gabled Neo-Romanesque Hood & Keystone [Z=172..190, strictly below Z=192 belt!]
    m.add_detail_box(568.0, 1112.0, 172.0, 576.0, 1170.0, 182.0, TRIM, visible_faces=("nx", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(568.0, 1182.0, 172.0, 576.0, 1240.0, 182.0, TRIM, visible_faces=("nx", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(564.0, 1170.0, 169.0, 576.0, 1182.0, 188.0, ASHLAR, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    # Stepped haunch brackets inside portal corners [Y=1128..1140 & Y=1212..1224, Z=160..172]
    m.add_detail_box(576.0, 1128.0, 160.0, 608.0, 1138.0, 172.0, TRIM, visible_faces=("nx", "px", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(576.0, 1214.0, 160.0, 608.0, 1224.0, 172.0, TRIM, visible_faces=("nx", "px", "ny", "nz"), tex_scale=32.0, collide=False)

    # Exterior Tower Base Plinths & Corner Pilasters (strictly between Z=64..190, split below Z=192 belt cornice!)
    # West facade plinth [X=572..576, Y=1060..1114 and Y=1238..1340, Z=64..88] + sloped drip [Z=88..92]
    m.add_detail_box(572.0, 1060.0, 64.0, 576.0, 1114.0, 88.0, ASHLAR, visible_faces=("nx", "ny"), tex_scale=48.0, collide=False)
    m.add_sloped_wedge(572.0, 1060.0, 88.0, 576.0, 1114.0, 92.0, "+x", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=False)
    m.add_detail_box(572.0, 1238.0, 64.0, 576.0, 1296.0, 88.0, ASHLAR, visible_faces=("nx", "py"), tex_scale=48.0, collide=False)
    m.add_sloped_wedge(572.0, 1238.0, 88.0, 576.0, 1296.0, 92.0, "+x", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=False)

    # Corner Buttress Pilasters on SW (X=576, Y=1056), NW (X=576, Y=1344), NE (X=960, Y=1344) [Z=92..192]
    m.add_detail_box(570.0, 1050.0, 64.0, 576.0, 1076.0, 192.0, ASHLAR, visible_faces=("nx", "ny", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(960.0, 1316.0, 64.0, 966.0, 1350.0, 192.0, ASHLAR, visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(576.0, 1344.0, 64.0, 604.0, 1350.0, 192.0, ASHLAR, visible_faces=("nx", "px", "py"), tex_scale=48.0, collide=False)

    # Draped WWII Axis Banner on West Facade of Main Chieftain Tower overlooking Szent István Statue!
    _add_banner_with_3d_bracket_x(m, "nx", 576.0, 1272.0, 102.0, 186.0, half_w=20.0)

    # --- 4B. Ground Hall Interior Micro-Architecture (Cruciform Compound Pier + Vault Ribs + Staircase) ---
    # Central Carved Romanesque Compound Pier centered at (768, 1196), Z=64..192:
    # Step 1 base [X=750..786, Y=1178..1214, Z=64..72]
    m.add_detail_box(750.0, 1178.0, 64.0, 786.0, 1214.0, 72.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0)
    # Step 2 attic base [X=753..783, Y=1181..1211, Z=72..78]
    m.add_detail_box(753.0, 1181.0, 72.0, 783.0, 1211.0, 78.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
    # Core square pier shaft [X=756..780, Y=1184..1208, Z=78..176]
    m.add_detail_box(756.0, 1184.0, 78.0, 780.0, 1208.0, 176.0, COL, visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0)
    # 4 Engaged Cruciform Half-Shafts on N/S/E/W faces of the central pier [Z=78..176]
    m.add_detail_box(752.0, 1191.0, 78.0, 756.0, 1201.0, 176.0, COL2, visible_faces=("nx", "ny", "py"), tex_scale=32.0, collide=False)
    m.add_detail_box(780.0, 1191.0, 78.0, 784.0, 1201.0, 176.0, COL2, visible_faces=("px", "ny", "py"), tex_scale=32.0, collide=False)
    m.add_detail_box(763.0, 1180.0, 78.0, 773.0, 1184.0, 176.0, COL2, visible_faces=("nx", "px", "ny"), tex_scale=32.0, collide=False)
    m.add_detail_box(763.0, 1208.0, 78.0, 773.0, 1212.0, 176.0, COL2, visible_faces=("nx", "px", "py"), tex_scale=32.0, collide=False)
    # Carved Cushion Capital & Abacus Block [Z=176..192, nz visible, pz touches ceiling at Z=192 -> caulk!]
    m.add_detail_box(751.0, 1179.0, 176.0, 785.0, 1213.0, 184.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(748.0, 1176.0, 184.0, 788.0, 1216.0, 192.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)

    # Radiating Stone Cross-Vault Ceiling Ribs [Z=184..192] & Wall Corbel Brackets inside Ground Hall
    # East rib (788 -> 928)
    m.add_detail_box(788.0, 1190.0, 184.0, 928.0, 1202.0, 192.0, TRIM, visible_faces=("ny", "py", "nz"), tex_scale=48.0, collide=False)
    m.add_detail_box(920.0, 1190.0, 174.0, 928.0, 1202.0, 184.0, STONE, visible_faces=("nx", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    # West rib (608 -> 748)
    m.add_detail_box(608.0, 1190.0, 184.0, 748.0, 1202.0, 192.0, TRIM, visible_faces=("ny", "py", "nz"), tex_scale=48.0, collide=False)
    m.add_detail_box(608.0, 1190.0, 174.0, 616.0, 1202.0, 184.0, STONE, visible_faces=("px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    # South rib (1088 -> 1176)
    m.add_detail_box(762.0, 1088.0, 184.0, 774.0, 1176.0, 192.0, TRIM, visible_faces=("nx", "px", "nz"), tex_scale=48.0, collide=False)
    m.add_detail_box(762.0, 1088.0, 174.0, 774.0, 1096.0, 184.0, STONE, visible_faces=("nx", "px", "py", "nz"), tex_scale=32.0, collide=False)

    # Café / Guardroom Props & Ornate Chandelier inside Ground Hall (clear of spawns & stairs!)
    m.add_wooden_table(878.0, 1128.0, 64.0, half_w=26.0, half_d=18.0)   # v1.4: moved off the stair top landing
    m.add_wooden_chair(878.0, 1158.0, 64.0)
    m.add_chandelier_prop(768.0, 1152.0, 192.0, drop=28.0)
    m.add_point_light((768.0, 1160.0, 156.0), (1.0, 0.88, 0.68), 300.0)

    # Interior Stone Staircase climbing to Upper Panoramic Lookout [X=648..864, Y=1248..1312, Z=64..208] (18 steps x 8u = 144u!)
    # v1.4: 40u flat landing X[608..648] before the first step; 64u top landing X[864..928].
    m.add_stairs(648.0, 1248.0, 864.0, 1312.0, 64.0, 208.0, "+x", STAIR_TOP, STAIR_RISE, STONE, step_height=8.0, nosing=2.0, caulk_sides=("py",))

    # --- 4C. Upper Tower Floor Slab (Z = 192 .. 208) & Exterior Mid-Tower Lombard Belt Cornice ---
    # Structural floor slabs framing stairwell cutout [X=648..864, Y=1248..1312]
    m.add_box(576.0, 1056.0, 192.0, 960.0, 1248.0, 208.0, mat_all=STONE, mats={"pz": FLOOR_EXT, "nz": "mtl_caen_ceiling_01"}, tex_scale=96.0)
    m.add_box(864.0, 1248.0, 192.0, 960.0, 1344.0, 208.0, mat_all=STONE, mats={"pz": FLOOR_EXT, "nz": "mtl_caen_ceiling_01"}, tex_scale=96.0)
    # Structural collar strips on West & North of stairwell at Z=192..208
    m.add_box(576.0, 1248.0, 192.0, 648.0, 1344.0, 208.0, mat_all=STONE, mats={"pz": FLOOR_EXT, "nz": "mtl_caen_ceiling_01"}, tex_scale=96.0)
    m.add_box(648.0, 1312.0, 192.0, 864.0, 1344.0, 208.0, mat_all=STONE, mats={"pz": FLOOR_EXT}, tex_scale=96.0)

    # Exterior 6u-Proud Molded Lombard Belt Cornice wrapping the Main Tower at Z=192..208!
    # West belt [X=570..576, Y=1050..1350], North belt [X=576..966, Y=1344..1350], East belt [X=960..966, Y=1056..1344], South-West belt [X=570..792, Y=1050..1056]
    m.add_detail_box(568.0, 1048.0, 200.0, 576.0, 1352.0, 208.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(576.0, 1344.0, 200.0, 968.0, 1352.0, 208.0, TRIM, visible_faces=("px", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(960.0, 1056.0, 200.0, 968.0, 1344.0, 208.0, TRIM, visible_faces=("px", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(576.0, 1048.0, 200.0, 787.0, 1056.0, 208.0, TRIM, visible_faces=("ny", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    # Corbel dentils along West & North belt [Z=193..200]
    for dy_d in range(1064, 1340, 24):
        m.add_detail_box(571.0, float(dy_d), 193.0, 576.0, float(dy_d + 10), 200.0, STONE, visible_faces=("nx", "ny", "py", "nz"), tex_scale=16.0, collide=False)
    for dx_d in range(608, 952, 24):
        m.add_detail_box(float(dx_d), 1344.0, 193.0, float(dx_d + 10), 1349.0, 200.0, STONE, visible_faces=("nx", "px", "py", "nz"), tex_scale=16.0, collide=False)

    # --- 4D. Upper Panoramic Lookout Gallery (Z = 208 .. 348) & 12-Sided Conical Stone Spire (Z = 348 .. 584) ---
    # Stairwell Safety Balustrade on 2nd Floor [X=608..824, Y=1234..1244, Z=208..246]
    _add_pierced_balustrade_x(m, 644.0, 860.0, 1242.0, 208.0, height=38.0, half_thick=6.0)
    m.add_box(648.0, 1236.0, 208.0, 864.0, 1248.0, 256.0, mat_all="clip_player", render=False, detail=True)
    # v1.4 anti-escape: invisible player clips on top of outer merlons/parapets & curtain walls
    m.add_box(936.0, 544.0, 250.0, 960.0, 1344.0, 328.0, mat_all="clip_player", render=False, detail=True)
    m.add_box(576.0, 1320.0, 250.0, 936.0, 1344.0, 328.0, mat_all="clip_player", render=False, detail=True)
    m.add_box(576.0, 1312.0, 112.0, 960.0, 1344.0, 172.0, mat_all="clip_player", render=False, detail=True)   # tower N windows
    m.add_box(-284.0, 1308.0, 106.0, 576.0, 1344.0, 240.0, mat_all="clip_player", render=False, detail=True)  # curtain embrasures + top

    # Perimeter 42u Crouch-Cover Stone Parapets around Upper Lookout Gallery [Z=208..250]:
    # Note: Leave South-East opening [X=816..936, Y=1056] open so players walk straight onto the Upper Cloister Promenade!
    m.add_box(576.0, 1320.0, 208.0, 960.0, 1344.0, 250.0, mat_all=STONE, mats={"nz": "caulk"}, tex_scale=64.0)
    m.add_box(936.0, 1056.0, 208.0, 960.0, 1320.0, 250.0, mat_all=STONE, mats={"nz": "caulk", "ny": "caulk", "py": "caulk"}, tex_scale=64.0)
    m.add_box(576.0, 1056.0, 208.0, 600.0, 1320.0, 250.0, mat_all=STONE, mats={"nz": "caulk", "py": "caulk"}, tex_scale=64.0)
    m.add_box(600.0, 1056.0, 208.0, 808.0, 1080.0, 250.0, mat_all=STONE, mats={"nz": "caulk", "nx": "caulk"}, tex_scale=64.0)

    # Overhanging molded stone coping ledges on outside of Upper Gallery Parapets [Z=246..250]
    m.add_detail_box(572.0, 1052.0, 245.0, 576.0, 1348.0, 250.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(576.0, 1344.0, 245.0, 964.0, 1348.0, 250.0, TRIM, visible_faces=("px", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(960.0, 1056.0, 245.0, 964.0, 1344.0, 250.0, TRIM, visible_faces=("px", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)

    # 12 Carved Neo-Romanesque Lookout Gallery Columns supporting the Conical Spire [Z=250..328]:
    # 4 corner compound piers + 8 intermediate columns with bases, shafts & cushion capitals!
    gallery_cols = [
        (588.0, 1068.0), (678.0, 1068.0), (796.0, 1068.0), (948.0, 1068.0),  # South side (leaves 808..936 wide open to cloister!)
        (948.0, 1152.0), (948.0, 1244.0), (948.0, 1332.0),                    # East side
        (856.0, 1332.0), (768.0, 1332.0), (678.0, 1332.0), (588.0, 1332.0),   # North side
        (588.0, 1244.0), (588.0, 1152.0),                                     # West side
    ]
    for gcx, gcy in gallery_cols:
        # Base [Z=250..256]
        m.add_detail_box(gcx - 10.0, gcy - 10.0, 250.0, gcx + 10.0, gcy + 10.0, 256.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
        # Shaft [Z=256..318]
        m.add_detail_box(gcx - 7.0, gcy - 7.0, 256.0, gcx + 7.0, gcy + 7.0, 318.0, COL, visible_faces=("nx", "px", "ny", "py"), tex_scale_xy=(32.0, 64.0))
        # Cushion Capital & Abacus [Z=318..328] (pz touches Z=328 ring beam -> caulk!)
        m.add_detail_box(gcx - 11.0, gcy - 11.0, 318.0, gcx + 11.0, gcy + 11.0, 328.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)

    # Stepped Gallery Archivolts along East & West sides [Z=308..328]
    for ay0, ay1 in ((1079.0, 1141.0), (1163.0, 1233.0), (1255.0, 1321.0)):
        _add_romanesque_arch_span_y(m, 580.0, 596.0, ay0, ay1, 308.0, 328.0, proud_dir="nx", mat_stone=STONE, mat_trim=TRIM)
        _add_romanesque_arch_span_y(m, 940.0, 956.0, ay0, ay1, 308.0, 328.0, proud_dir="px", mat_stone=STONE, mat_trim=TRIM)

    # Structural Spire Entablature Ring & Corbelled Eave Cornice [Z=328..348]
    m.add_box(578.0, 1058.0, 328.0, 958.0, 1342.0, 342.0, mat_all=STONE, mats={"nz": "mtl_caen_ceiling_01"}, tex_scale=96.0)
    # Interior Oak Ceiling Beams & Stone Corbels under Upper Lookout Spire Ring [Z=320..328]
    for b_y in (1108.0, 1200.0, 1292.0):
        m.add_detail_box(600.0, b_y - 5.0, 320.0, 936.0, b_y + 5.0, 328.0, WOOD, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
        m.add_detail_box(600.0, b_y - 6.0, 314.0, 610.0, b_y + 6.0, 320.0, STONE, visible_faces=("px", "ny", "py", "nz"), tex_scale=16.0, collide=False)
        m.add_detail_box(926.0, b_y - 6.0, 314.0, 936.0, b_y + 6.0, 320.0, STONE, visible_faces=("nx", "ny", "py", "nz"), tex_scale=16.0, collide=False)
    m.add_detail_box(570.0, 1050.0, 342.0, 966.0, 1350.0, 348.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0))
    # Dentil corbels around the Z=342 cornice soffit
    for d_x in range(588, 956, 28):
        m.add_detail_box(float(d_x), 1053.0, 336.0, float(d_x + 10), 1058.0, 342.0, STONE, visible_faces=("nx", "px", "ny", "nz"), tex_scale=16.0, collide=False)
        m.add_detail_box(float(d_x), 1342.0, 336.0, float(d_x + 10), 1347.0, 342.0, STONE, visible_faces=("nx", "px", "py", "nz"), tex_scale=16.0, collide=False)

    # Iconic Steep 12-Sided Conical Stone Spire of the Main Chieftain Tower [Z=348..556]!
    m.add_conical_roof(768.0, 1200.0, 348.0, 556.0, 206.0, 12, STONE, tex_scale=96.0)

    # 4 Cardinal Neo-Romanesque Stone Dormer Lucarnes / Gablets projecting from the base of the Conical Spire [Z=348..412]!
    # West Lucarne (facing Courtyard)
    m.add_detail_box(584.0, 1180.0, 348.0, 636.0, 1220.0, 392.0, STONE, visible_faces=("nx", "ny", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(580.0, 1188.0, 356.0, 584.0, 1212.0, 384.0, "mtl_black_window", visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_gable_roof(580.0, 1176.0, 640.0, 1224.0, 392.0, 414.0, "x", TRIM, STONE, tex_scale=48.0, detail=True)
    # East Lucarne (facing Parliament)
    m.add_detail_box(900.0, 1180.0, 348.0, 952.0, 1220.0, 392.0, STONE, visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(952.0, 1188.0, 356.0, 956.0, 1212.0, 384.0, "mtl_black_window", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_gable_roof(896.0, 1176.0, 956.0, 1224.0, 392.0, 414.0, "x", TRIM, STONE, tex_scale=48.0, detail=True)
    # South Lucarne
    m.add_detail_box(748.0, 1066.0, 348.0, 788.0, 1118.0, 392.0, STONE, visible_faces=("nx", "px", "ny"), tex_scale=48.0, collide=False)
    m.add_gable_roof(744.0, 1062.0, 792.0, 1122.0, 392.0, 414.0, "y", TRIM, STONE, tex_scale=48.0, detail=True)
    # North Lucarne
    m.add_detail_box(748.0, 1282.0, 348.0, 788.0, 1334.0, 392.0, STONE, visible_faces=("nx", "px", "py"), tex_scale=48.0, collide=False)
    m.add_gable_roof(744.0, 1278.0, 792.0, 1338.0, 392.0, 414.0, "y", TRIM, STONE, tex_scale=48.0, detail=True)

    # Spire Peak Stone Boss & Wrought-Iron Árpád Apostolic Cross Finial [Z=552..588] (arms split outside X[766..770] -> Zero Z-Fight!)
    m.add_detail_box(760.0, 1192.0, 550.0, 776.0, 1208.0, 562.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(766.0, 1198.0, 562.0, 770.0, 1202.0, 588.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(758.0, 1198.0, 572.0, 766.0, 1202.0, 575.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(770.0, 1198.0, 572.0, 778.0, 1202.0, 575.0, "duhoc_metal_bunkertrim", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(761.0, 1198.0, 580.0, 766.0, 1202.0, 583.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(770.0, 1198.0, 580.0, 775.0, 1202.0, 583.0, "duhoc_metal_bunkertrim", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)

    # =========================================================================
    # 5. NORTHERN BASTION RAMPART CURTAIN WALL & WESTERN CONICAL TURRET
    #    X[-284..+576], Y[1304..1344], Z = 64..388 (note: leaves X<-288 clear for Matthias buttresses!)
    # =========================================================================
    # Western Conical Watch-Turret [X=80..184, Y=1268..1344, Z=64..384]
    # Note: Allied spawns at (32,1184) and (160,1184) are at Y=1184 -> 84u clear of Y=1268!
    m.add_box(80.0, 1268.0, 64.0, 184.0, 1344.0, 196.0, mat_all=STONE, mats={"nz": "caulk"}, tex_scale=96.0)
    # Turret base plinth + sloped drip [Z=64..92]
    m.add_detail_box(76.0, 1264.0, 64.0, 188.0, 1268.0, 88.0, ASHLAR, visible_faces=("nx", "px", "ny"), tex_scale=48.0, collide=False)
    m.add_sloped_wedge(76.0, 1264.0, 88.0, 188.0, 1268.0, 92.0, "-y", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=False)
    m.add_detail_box(76.0, 1268.0, 64.0, 80.0, 1304.0, 88.0, ASHLAR, visible_faces=("nx", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(184.0, 1268.0, 64.0, 188.0, 1304.0, 88.0, ASHLAR, visible_faces=("px", "py"), tex_scale=48.0, collide=False)
    # Recessed narrow Romanesque slit window on South turret face [X=122..142, Z=116..164]
    m.add_detail_box(118.0, 1264.0, 112.0, 146.0, 1268.0, 116.0, TRIM, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(122.0, 1266.0, 116.0, 142.0, 1268.0, 164.0, "mtl_black_window", visible_faces=("ny",), tex_scale=32.0, collide=False)
    m.add_detail_box(116.0, 1263.0, 164.0, 148.0, 1268.0, 172.0, TRIM, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
    # Corbelled Turret Machicolation Ring [Z=196..212] + 10-Sided Slate Conical Spire [Z=212..380] + Finial
    m.add_detail_box(72.0, 1260.0, 196.0, 192.0, 1352.0, 212.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)
    for tcx in range(80, 188, 20):
        m.add_detail_box(float(tcx), 1263.0, 188.0, float(tcx + 8), 1268.0, 196.0, STONE, visible_faces=("nx", "px", "ny", "nz"), tex_scale=16.0, collide=False)
    m.add_conical_roof(132.0, 1306.0, 212.0, 376.0, 88.0, 10, BRONZE, tex_scale=96.0)
    m.add_detail_box(130.0, 1304.0, 374.0, 134.0, 1308.0, 396.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)

    # Northern Bastion Curtain Wall West of Turret [X=-284..80, Y=1308..1344, Z=64..168] & East of Turret [X=184..576, Y=1308..1344, Z=64..168]
    # Punctured with arched lookout embrasures (sill at Z=106 -> 42u crouch cover looking North toward Margaret Bridge!)
    # West Curtain [X=-284..80]: embrasures at X[-216..-156] and X[-64..-4]
    m.add_box(-284.0, 1308.0, 64.0, 80.0, 1344.0, 106.0, mat_all=STONE, mats={"nz": "caulk", "px": "caulk"}, tex_scale=96.0)
    m.add_box(-284.0, 1308.0, 152.0, 80.0, 1344.0, 168.0, mat_all=STONE, mats={"px": "caulk"}, tex_scale=96.0)
    m.add_box(-284.0, 1308.0, 106.0, -216.0, 1344.0, 152.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    m.add_box(-156.0, 1308.0, 106.0, -64.0, 1344.0, 152.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    m.add_box(-4.0, 1308.0, 106.0, 80.0, 1344.0, 152.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk", "px": "caulk"}, tex_scale=96.0)

    # East Curtain [X=184..576]: embrasures at X[248..308], X[368..428], X[480..532]
    m.add_box(184.0, 1308.0, 64.0, 576.0, 1344.0, 106.0, mat_all=STONE, mats={"nz": "caulk", "nx": "caulk", "px": "caulk"}, tex_scale=96.0)
    m.add_box(184.0, 1308.0, 152.0, 576.0, 1344.0, 168.0, mat_all=STONE, mats={"nx": "caulk", "px": "caulk"}, tex_scale=96.0)
    m.add_box(184.0, 1308.0, 106.0, 248.0, 1344.0, 152.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk", "nx": "caulk"}, tex_scale=96.0)
    m.add_box(308.0, 1308.0, 106.0, 368.0, 1344.0, 152.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    m.add_box(428.0, 1308.0, 106.0, 480.0, 1344.0, 152.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk"}, tex_scale=96.0)
    m.add_box(532.0, 1308.0, 106.0, 576.0, 1344.0, 152.0, mat_all=STONE, mats={"nz": "caulk", "pz": "caulk", "px": "caulk"}, tex_scale=96.0)

    # Embrasure Sills, Stepped Haunches & Keystones + Crenellated Merlons along Both North Curtains!
    for ex0, ex1 in ((-216.0, -156.0), (-64.0, -4.0), (248.0, 308.0), (368.0, 428.0), (480.0, 532.0)):
        em_x = 0.5 * (ex0 + ex1)
        m.add_detail_box(ex0 - 4.0, 1303.0, 102.0, ex1 + 4.0, 1308.0, 106.0, TRIM, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
        m.add_detail_box(ex0, 1308.0, 144.0, ex0 + 10.0, 1344.0, 152.0, TRIM, visible_faces=("px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
        m.add_detail_box(ex1 - 10.0, 1308.0, 144.0, ex1, 1344.0, 152.0, TRIM, visible_faces=("nx", "ny", "py", "nz"), tex_scale=32.0, collide=False)
        m.add_detail_box(em_x - 5.0, 1303.0, 150.0, em_x + 5.0, 1308.0, 162.0, ASHLAR, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)

    for seg_x0, seg_x1 in ((-284.0, 76.0), (188.0, 572.0)):
        # South-facing base plinth [Y=1304..1308, Z=64..84] + sloped drip [Z=84..88]
        m.add_detail_box(seg_x0, 1304.0, 64.0, seg_x1, 1308.0, 84.0, ASHLAR, visible_faces=("nx", "px", "ny"), tex_scale=48.0, collide=False)
        m.add_sloped_wedge(seg_x0, 1304.0, 84.0, seg_x1, 1308.0, 88.0, "-y", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=False)
        # Overhanging cornice [Z=168..174] + Crenellated Merlons [Z=174..192] with sloped caps!
        m.add_detail_box(seg_x0, 1304.0, 168.0, seg_x1, 1348.0, 174.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0))
        for mx in range(int(seg_x0) + 12, int(seg_x1) - 44, 68):
            m.add_detail_box(float(mx), 1308.0, 174.0, float(mx + 36), 1344.0, 190.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0)
            m.add_sloped_wedge(float(mx - 2), 1306.0, 190.0, float(mx + 38), 1346.0, 196.0, "+y", TRIM, mat_sides=STONE, mat_high_back=STONE, mat_bottom="caulk", tex_scale=32.0)

    # Framed 1943 Hungarian Poster ("Légoltalmi Hirdetmény") on South face of North Bastion Curtain Wall [X=200..236, Y=1308]
    m.add_detail_box(196.0, 1305.0, 92.0, 200.0, 1308.0, 148.0, WOOD, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(236.0, 1305.0, 92.0, 240.0, 1308.0, 148.0, WOOD, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(200.0, 1305.0, 92.0, 236.0, 1308.0, 96.0, WOOD, visible_faces=("ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(200.0, 1305.0, 144.0, 236.0, 1308.0, 148.0, WOOD, visible_faces=("ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_decal_panel("ny", 1306.5, 200.0, 236.0, 96.0, 144.0, "budavar_poster_legoltalom")

    # =========================================================================
    # 6. SZENT ISTVÁN LOVASSZOBOR MONUMENT (BOMB SITE A CENTERPIECE)
    #    Centered at (224, 888), keeping East Bombzone A [X=288..400, Y=832..944, Z=64..136]
    #    100% accessible with a dedicated 40u tactical TNT planting altar on the East step!
    # =========================================================================
    MCX, MCY = 220.0, 888.0

    # Tier 1: Two-stepped carved Sóskút limestone podium [Z=64..72 and Z=72..80]
    # Step 1 [X=132..308, Y=792..984, Z=64..72] (8u step -> players smoothly walk right onto Step 1 & Step 2!)
    m.add_detail_box(132.0, 792.0, 64.0, 308.0, 984.0, 72.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)
    # Step 2 [X=148..292, Y=808..968, Z=72..80]
    m.add_detail_box(148.0, 808.0, 72.0, 292.0, 968.0, 80.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)

    # Dedicated Bomb Site A Tactical Planting Ledge on East face [X=284..312, Y=856..920, Z=80..108] (inside bombzone X>=288!)
    m.add_detail_box(284.0, 856.0, 72.0, 312.0, 920.0, 106.0, ASHLAR, visible_faces=("px", "ny", "py", "pz"), tex_scale=48.0)
    m.add_detail_box(284.0, 854.0, 106.0, 314.0, 922.0, 110.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)

    # Tier 2: Neo-Romanesque Relief Pedestal [X=164..276, Y=824..952, Z=80..136]
    m.add_detail_box(164.0, 824.0, 80.0, 276.0, 952.0, 136.0, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0)
    # 4 Corner Engaged Colonnettes on Pedestal (strictly outside [164..276, 824..952])
    for pcx, pcy, vfx, vfy in (
        (160.0, 820.0, "nx", "ny"),
        (276.0, 820.0, "px", "ny"),
        (160.0, 948.0, "nx", "py"),
        (276.0, 948.0, "px", "py"),
    ):
        m.add_detail_box(pcx - 1.0, pcy - 1.0, 80.0, pcx + 5.0, pcy + 5.0, 86.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(pcx, pcy, 86.0, pcx + 4.0, pcy + 4.0, 130.0, COL, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=False)
        m.add_detail_box(pcx - 1.5, pcy - 1.5, 130.0, pcx + 5.5, pcy + 5.5, 136.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=16.0, collide=False)

    # 4 Carved Relief Panel Frames on N/S/E/W faces of Tier 2 [Z=90..126]
    # West & East relief panels
    m.add_detail_box(161.0, 844.0, 90.0, 164.0, 932.0, 126.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(276.0, 862.0, 112.0, 279.0, 914.0, 130.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    # South & North relief panels
    m.add_detail_box(182.0, 821.0, 90.0, 258.0, 824.0, 126.0, TRIM, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(182.0, 952.0, 90.0, 258.0, 955.0, 126.0, TRIM, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=32.0, collide=False)

    # Overhanging 2-Tier Pedestal Cornice [Z=136..148]
    m.add_detail_box(158.0, 818.0, 136.0, 282.0, 958.0, 142.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0)
    m.add_detail_box(154.0, 814.0, 142.0, 286.0, 962.0, 148.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)
    # v1.4 anti-exploit: invisible player clip hull around the upper statue tiers (no camping on the horse)
    m.add_box(154.0, 814.0, 110.0, 286.0, 962.0, 296.0, mat_all="clip_player", render=False, detail=True)

    # Tier 3: Upper Sculpted Limestone Plinth [X=180..260, Y=836..940, Z=148..194] + Bronze Base Cap [Z=194..200]
    m.add_detail_box(180.0, 836.0, 148.0, 260.0, 940.0, 194.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0)
    # Fluted pilaster strips on Tier 3
    for py_s in (844.0, 884.0, 924.0):
        m.add_detail_box(178.0, py_s, 152.0, 180.0, py_s + 8.0, 190.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(260.0, py_s, 152.0, 262.0, py_s + 8.0, 190.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(176.0, 832.0, 194.0, 264.0, 944.0, 200.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)

    # Tier 4: Micro-Sculpted 3D Bronze Equestrian Statue of King St. Stephen (facing South -Y, Z = 200 .. 296)!
    # 4 Bronze Horse Legs [Z=200..226]
    for lx in (202.0, 232.0):
        for ly in (852.0, 912.0):
            m.add_detail_box(lx, ly, 200.0, lx + 6.0, ly + 8.0, 226.0, BRONZE, visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
    # Horse Barrel Torso & Royal Saddlecloth [X=198..242, Y=848..924, Z=226..248]
    m.add_detail_box(198.0, 848.0, 226.0, 242.0, 924.0, 248.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)
    # Draped Saddlecloth Flanks [Z=218..244]
    m.add_detail_box(195.0, 868.0, 218.0, 198.0, 904.0, 244.0, TRIM, visible_faces=("nx", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(242.0, 868.0, 218.0, 245.0, 904.0, 244.0, TRIM, visible_faces=("px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    # Flowing Bronze Horse Tail at North end (+Y) [X=215..225, Y=924..934, Z=212..244]
    m.add_detail_box(215.0, 924.0, 212.0, 225.0, 934.0, 244.0, BRONZE, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    # Arched Horse Neck & Sculpted Horse Head at South end (-Y) [Z=244..268]
    m.add_detail_box(211.0, 842.0, 244.0, 229.0, 862.0, 264.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(213.0, 830.0, 250.0, 227.0, 842.0, 262.0, BRONZE, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=16.0, collide=False)
    # King St. Stephen's Seated Torso, Flowing Coronation Mantle & Holy Crown [Z=248..284]
    m.add_detail_box(206.0, 874.0, 248.0, 234.0, 902.0, 274.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
    # Coronation Mantle Cape [Y=902..910, Z=248..270]
    m.add_detail_box(208.0, 902.0, 248.0, 232.0, 910.0, 270.0, TRIM, visible_faces=("nx", "px", "py", "pz"), tex_scale=16.0, collide=False)
    # Head & Hungarian Holy Crown (Szent Korona) [Z=274..286]
    m.add_detail_box(214.0, 882.0, 274.0, 226.0, 894.0, 283.0, BRONZE, visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
    m.add_detail_box(213.0, 881.0, 283.0, 227.0, 895.0, 287.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    # Raised Right Arm holding the Tall Apostolic Double Cross (Apostoli kettőskereszt) [Z=248..300] (arms split outside X[199..202]!)
    m.add_detail_box(198.0, 884.0, 256.0, 206.0, 892.0, 270.0, BRONZE, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(199.0, 886.0, 248.0, 202.0, 889.0, 300.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(193.0, 886.0, 286.0, 199.0, 889.0, 289.0, STONE, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(202.0, 886.0, 286.0, 208.0, 889.0, 289.0, STONE, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(195.0, 886.0, 293.0, 199.0, 889.0, 296.0, STONE, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(202.0, 886.0, 293.0, 206.0, 889.0, 296.0, STONE, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)

    # =========================================================================
    # 7. COURTYARD MICRO-COVERS, CARVED STONE BENCHES & WWII EMPLACEMENTS
    #    (Every prop & brush verified 100% clear of all 14 Sector 2 spawns & triggers!)
    # =========================================================================
    # Carved Neo-Romanesque Limestone Courtyard Benches along West Edge (clear of church buttresses X>=-288!)
    for by_bench in (704.0, 992.0):
        # Bench seat [X=-256..-228, Y=by-28..by+28, Z=80..85] on 2 carved lion-paw supports [Z=64..80] + backrest [Z=85..106]
        m.add_detail_box(-252.0, by_bench - 24.0, 64.0, -232.0, by_bench - 16.0, 80.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0)
        m.add_detail_box(-252.0, by_bench + 16.0, 64.0, -232.0, by_bench + 24.0, 80.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0)
        m.add_detail_box(-256.0, by_bench - 28.0, 80.0, -226.0, by_bench + 28.0, 85.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)
        m.add_detail_box(-256.0, by_bench - 26.0, 85.0, -250.0, by_bench + 26.0, 106.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)

    # Crashed Civilian Coupe (west courtyard tactical cover at (-144, 1072, 64), verified core-MP XModel!)
    m.add_misc_model("civiliancar_damaged_blue", (-144, 1072, 64), (0, 32, 0))
    m.add_box(-184.0, 1028.0, 64.0, -104.0, 1116.0, 114.0, mat_all="clip", render=False, detail=True)

    # WWII Sandbag Firing Position & Timber-Braced Ammo Crate Stack East of Statue (defending/attacking Bomb A!)
    m.add_misc_model("military_sandbag_curvedsection", (432, 736, 64), (0, 270, 0))
    m.add_box(408.0, 712.0, 64.0, 468.0, 768.0, 106.0, mat_all="clip", render=False, detail=True)

    # Custom 3D Timber-Framed Supply Crate Cover #1 [West of Statue: X=64..108, Y=864..908, Z=64..108 -> 44u crouch cover!]
    m.add_detail_box(64.0, 864.0, 64.0, 108.0, 908.0, 108.0, "dawnville2_wood_boards01", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0)
    # Corner battens on crate #1
    for cx_b, vfx in ((62.0, "nx"), (108.0, "px")):
        m.add_detail_box(cx_b, 864.0, 64.0, cx_b + 2.0, 870.0, 108.0, WOOD, visible_faces=(vfx, "ny", "py", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(cx_b, 902.0, 64.0, cx_b + 2.0, 908.0, 108.0, WOOD, visible_faces=(vfx, "ny", "py", "pz"), tex_scale=16.0, collide=False)

    # Supply Crate Cover #2 [NE of Bombzone A: X=424..468, Y=936..980, Z=64..110]
    m.add_misc_model("crate02", (446, 958, 64), (0, 80, 0))
    m.add_box(422.0, 934.0, 64.0, 470.0, 982.0, 112.0, mat_all="clip", render=False, detail=True)

    # Ornate Cast-Iron Streetlamps on Carved Stone Plinths flanking the Staircase Tops!
    for lx_lamp in (84.0, 560.0):
        m.add_detail_box(lx_lamp - 12.0, 628.0, 64.0, lx_lamp + 12.0, 652.0, 74.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
        m.add_misc_model("prop_streetlamp_off", (lx_lamp, 640, 74), (0, 0, 0))
