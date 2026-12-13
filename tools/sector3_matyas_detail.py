#!/usr/bin/python3
"""
Sector 3 High-Detail ("Lego-Level") Gothic Micro-Architecture Module for mp_budavar (CoD2 1.3)
Spatial Scope: X in [-1020..-284], Y in [+432..+1324], Z in [0..+788]
  - Mátyás-templom (Church of Our Lady of Buda):
      * 40u Structural Gothic sealing hull (content flag 0) with physically punctured/recessed stained-glass lancet windows & combat sniper windows
      * 12 Multi-stage stepped Gothic wall buttresses with sloped limestone weatherings & crocketed pinnacle spires
      * Deeply recessed 3-order Gothic Mária-kapu Portal (East facade) with 6 nook-shaft colonnettes, sculpted Wimperg gable & relief tympanum
      * South Gothic Vestry Portal + 8-step micro-detailed stone staircase (clear of Sector 6 Kazamata North stairwell!)
      * Interior Gothic Nave: 6 clustered compound piers (4 engaged shafts + bases + capitals), transverse & longitudinal Gothic vault ribs + ceiling bosses
      * Raised 2-step Sanctuary, carved High Altar mensa & 3-spire Gothic Reredos altarpiece
      * Playable L-shaped Royal Oratory Gallery (Z=176) with 14-step stone staircase & pierced Gothic stone tracery balustrade
      * Iconic Zsolnay Glazed Diamond-Tiled Steep Gable Roof with corbelled stone eaves, 3 sculpted dormer gablets & ridge cresting
      * Soaring 5-stage Mátyás Gothic Bell Tower (SW corner, Z=304..788) with corner pinnacles, belfry lancets, octagonal spire & iron cross
      * Framed 1943 Hungarian "Légoltalmi Hirdetmény" poster & District I enamel street plaque ("I. SZENTHÁROMSÁG TÉR")
All decorative micro-brushes carry CoD2 detail flag 134217728 with 'caulk' on unseen touching faces (Zero Z-Fighting).
"""

from d3dbsp_compiler import CoD2MapBuilder


def _add_gothic_buttress(
    m: CoD2MapBuilder,
    face_dir: str,       # 'px' (East wall), 'nx' (West wall), 'ny' (South wall), 'py' (North wall)
    wall_pos: float,     # Wall exterior coordinate
    center_u: float,     # Center coordinate along wall
    z_base: float,       # Bottom Z (usually 64.0)
    z_eave: float = 288.0,
    max_proj: float = 34.0,
    half_w: float = 15.0,
    with_pinnacle: bool = True,
):
    """
    Constructs a 3-stage stepped Gothic stone buttress strictly outside `wall_pos`:
    - Stage 1 [z_base .. z_base+76]: full projection `max_proj`, capped with sloped weathering wedge
    - Stage 2 [z_base+84 .. z_base+156]: stepped back by 10u, capped with sloped weathering wedge
    - Stage 3 [z_base+164 .. z_eave]: stepped back another 10u, topped with crocketed Gothic pinnacle spire!
    """
    WALL_CH = "mtl_caen_wall_ext_church_01"
    TRIM_CH = "mtl_caen_trim_ext_church_01"
    STONE   = "budavar_soskut_stone"

    stages = [
        (z_base, z_base + 76.0, max_proj, half_w),
        (z_base + 84.0, z_base + 156.0, max_proj - 10.0, half_w - 1.5),
        (z_base + 164.0, z_eave, max_proj - 20.0, half_w - 3.0),
    ]

    for idx, (za, zb, proj, hw) in enumerate(stages):
        u0, u1 = center_u - hw, center_u + hw
        if face_dir == "px":
            x0, x1 = wall_pos, wall_pos + proj
            m.add_detail_box(x0, u0, za, x1, u1, zb, WALL_CH, visible_faces=("px", "ny", "py"), tex_scale=64.0)
            if idx < 2:
                # Sloped drip weathering connecting stage idx to idx+1
                m.add_sloped_wedge(x0, u0 - 1.0, zb, x1 + 2.0, u1 + 1.0, zb + 8.0, "-x", TRIM_CH, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=False)
            else:
                m.add_detail_box(x0, u0 - 2.0, zb, x1 + 2.0, u1 + 2.0, zb + 6.0, TRIM_CH, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
                if with_pinnacle:
                    # Stepped Gothic Pinnacle Spire [zb+6 .. zb+62]
                    px_c = x0 + 0.5 * proj
                    m.add_detail_box(px_c - 6.0, center_u - 6.0, zb + 6.0, px_c + 6.0, center_u + 6.0, zb + 30.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
                    m.add_detail_box(px_c - 4.0, center_u - 4.0, zb + 30.0, px_c + 4.0, center_u + 4.0, zb + 48.0, TRIM_CH, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
                    m.add_detail_box(px_c - 2.0, center_u - 2.0, zb + 48.0, px_c + 2.0, center_u + 2.0, zb + 62.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
        elif face_dir == "nx":
            x0, x1 = wall_pos - proj, wall_pos
            m.add_detail_box(x0, u0, za, x1, u1, zb, WALL_CH, visible_faces=("nx", "ny", "py"), tex_scale=64.0)
            if idx < 2:
                m.add_sloped_wedge(x0 - 2.0, u0 - 1.0, zb, x1, u1 + 1.0, zb + 8.0, "+x", TRIM_CH, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=False)
            else:
                m.add_detail_box(x0 - 2.0, u0 - 2.0, zb, x1, u1 + 2.0, zb + 6.0, TRIM_CH, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
                if with_pinnacle:
                    px_c = x1 - 0.5 * proj
                    m.add_detail_box(px_c - 6.0, center_u - 6.0, zb + 6.0, px_c + 6.0, center_u + 6.0, zb + 30.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
                    m.add_detail_box(px_c - 4.0, center_u - 4.0, zb + 30.0, px_c + 4.0, center_u + 4.0, zb + 48.0, TRIM_CH, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
                    m.add_detail_box(px_c - 2.0, center_u - 2.0, zb + 48.0, px_c + 2.0, center_u + 2.0, zb + 62.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
        elif face_dir == "ny":
            y0, y1 = wall_pos - proj, wall_pos
            m.add_detail_box(u0, y0, za, u1, y1, zb, WALL_CH, visible_faces=("nx", "px", "ny"), tex_scale=64.0)
            if idx < 2:
                m.add_sloped_wedge(u0 - 1.0, y0 - 2.0, zb, u1 + 1.0, y1, zb + 8.0, "+y", TRIM_CH, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=False)
            else:
                m.add_detail_box(u0 - 2.0, y0 - 2.0, zb, u1 + 2.0, y1, zb + 6.0, TRIM_CH, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
                if with_pinnacle:
                    py_c = y1 - 0.5 * proj
                    m.add_detail_box(center_u - 6.0, py_c - 6.0, zb + 6.0, center_u + 6.0, py_c + 6.0, zb + 30.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
                    m.add_detail_box(center_u - 4.0, py_c - 4.0, zb + 30.0, center_u + 4.0, py_c + 4.0, zb + 48.0, TRIM_CH, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
        elif face_dir == "py":
            y0, y1 = wall_pos, wall_pos + proj
            m.add_detail_box(u0, y0, za, u1, y1, zb, WALL_CH, visible_faces=("nx", "px", "py"), tex_scale=64.0)
            if idx < 2:
                m.add_sloped_wedge(u0 - 1.0, y0, zb, u1 + 1.0, y1 + 2.0, zb + 8.0, "-y", TRIM_CH, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=False)
            else:
                m.add_detail_box(u0 - 2.0, y0, zb, u1 + 2.0, y1 + 2.0, zb + 6.0, TRIM_CH, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
                if with_pinnacle:
                    py_c = y0 + 0.5 * proj
                    m.add_detail_box(center_u - 6.0, py_c - 6.0, zb + 6.0, center_u + 6.0, py_c + 6.0, zb + 30.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
                    m.add_detail_box(center_u - 4.0, py_c - 4.0, zb + 30.0, center_u + 4.0, py_c + 4.0, zb + 48.0, TRIM_CH, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)


def _add_gothic_stained_window_x(
    m: CoD2MapBuilder,
    x_ext: float, x_int: float,  # x_ext=-992, x_int=-952 (West wall)
    y0: float, y1: float,
    z0: float, z1: float,
    mat_glass: str = "mtl_caen_window_ext_stainglass_01",
):
    """
    Fills a physically punctured West Church wall opening [y0..y1, z0..z1] with:
    - Exterior protruding sloped limestone sill + interior reveal sill
    - 2 slender Gothic stone vertical mullions + mid horizontal transom
    - Stepped Gothic pointed tracery head + recessed luminous stained glass pane (both sides!)
    - Exterior hood-mold dripstone arch strictly outside x_ext!
    """
    TRIM = "mtl_caen_trim_ext_church_01"
    STONE = "budavar_soskut_stone"
    x_mid = 0.5 * (x_ext + x_int)  # -972.0
    ym = 0.5 * (y0 + y1)
    span = y1 - y0

    # Exterior protruding sloped sill strictly outside x_ext [x_ext-6..x_ext, z0-6..z0]
    m.add_detail_box(x_ext - 6.0, y0 - 6.0, z0 - 6.0, x_ext, y1 + 6.0, z0 - 2.0, TRIM, visible_faces=("nx", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_sloped_wedge(x_ext - 6.0, y0 - 6.0, z0 - 2.0, x_ext, y1 + 6.0, z0 + 2.0, "+x", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=False)
    # Interior reveal sill liner strictly inside [x_ext..x_int, y0..y1, z0..z0+3]
    m.add_detail_box(x_ext, y0, z0, x_int, y1, z0 + 3.0, TRIM, visible_faces=("nx", "px", "pz"), tex_scale=32.0, collide=True)

    # Recessed Stained Glass Pane at center of 40u wall [x_mid-2..x_mid+2, y0..y1, z0+3..z1]
    m.add_box(x_mid - 2.0, y0, z0 + 3.0, x_mid + 2.0, y1, z1, mat_all="caulk", mats={"nx": mat_glass, "px": mat_glass}, tex_scale=96.0, unlit=True, detail=True)

    # 2 Vertical Gothic Stone Mullions on both exterior & interior faces of glass!
    for my in (y0 + span / 3.0, y0 + 2.0 * span / 3.0):
        m.add_detail_box(x_ext + 4.0, my - 2.5, z0 + 3.0, x_mid - 2.0, my + 2.5, z1 - 14.0, TRIM, visible_faces=("nx", "ny", "py"), tex_scale=32.0, collide=False)
        m.add_detail_box(x_mid + 2.0, my - 2.5, z0 + 3.0, x_int - 4.0, my + 2.5, z1 - 14.0, TRIM, visible_faces=("px", "ny", "py"), tex_scale=32.0, collide=False)

    # Horizontal Stone Transom Bar at mid-height (split cleanly between mullions!)
    zt = round(z0 + 0.52 * (z1 - z0))
    m1 = y0 + span / 3.0
    m2 = y0 + 2.0 * span / 3.0
    for seg_y0, seg_y1 in ((y0, m1 - 2.5), (m1 + 2.5, m2 - 2.5), (m2 + 2.5, y1)):
        m.add_detail_box(x_ext + 6.0, seg_y0, zt - 2.0, x_mid - 2.0, seg_y1, zt + 2.0, TRIM, visible_faces=("nx", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(x_mid + 2.0, seg_y0, zt - 2.0, x_int - 6.0, seg_y1, zt + 2.0, TRIM, visible_faces=("px", "nz", "pz"), tex_scale=32.0, collide=False)

    # Stepped Pointed Gothic Tracery Head inside opening [z1-14..z1]
    m.add_detail_box(x_ext + 4.0, y0, z1 - 14.0, x_mid - 2.0, y1, z1, TRIM, visible_faces=("nx", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(x_mid + 2.0, y0, z1 - 14.0, x_int - 4.0, y1, z1, TRIM, visible_faces=("px", "nz"), tex_scale=32.0, collide=False)
    # Exterior Pointed Gothic Hood Molding strictly outside x_ext [x_ext-4..x_ext, z1..z1+10]
    m.add_detail_box(x_ext - 4.0, y0 - 6.0, z1, x_ext, ym - 6.0, z1 + 6.0, TRIM, visible_faces=("nx", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(x_ext - 4.0, ym + 6.0, z1, x_ext, y1 + 6.0, z1 + 6.0, TRIM, visible_faces=("nx", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(x_ext - 5.0, ym - 6.0, z1 - 2.0, x_ext, ym + 6.0, z1 + 12.0, STONE, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)


def _add_gothic_stained_window_y(
    m: CoD2MapBuilder,
    y_int: float, y_ext: float,  # y_int=1272, y_ext=1312 (North Apse wall)
    x0: float, x1: float,
    z0: float, z1: float,
    mat_glass: str = "mtl_caen_window_ext_stainglass_02",
):
    """Monumental North Apse 3-Mullion Gothic Stained-Glass Window strictly inside [x0..x1, y_int..y_ext, z0..z1]."""
    TRIM = "mtl_caen_trim_ext_church_01"
    STONE = "budavar_soskut_stone"
    y_mid = 0.5 * (y_int + y_ext)
    xm = 0.5 * (x0 + x1)
    span = x1 - x0

    # Exterior sloped sill [y_ext..y_ext+6] + interior reveal sill liner [y_int..y_ext, z0..z0+3]
    m.add_detail_box(x0 - 8.0, y_ext, z0 - 6.0, x1 + 8.0, y_ext + 6.0, z0 - 2.0, TRIM, visible_faces=("nx", "px", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_sloped_wedge(x0 - 8.0, y_ext, z0 - 2.0, x1 + 8.0, y_ext + 6.0, z0 + 2.0, "-y", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=False)
    m.add_detail_box(x0, y_int, z0, x1, y_ext, z0 + 3.0, TRIM, visible_faces=("ny", "py", "pz"), tex_scale=32.0, collide=True)

    # Recessed Stained Glass Pane at center of wall
    m.add_box(x0, y_mid - 2.0, z0 + 3.0, x1, y_mid + 2.0, z1, mat_all="caulk", mats={"ny": mat_glass, "py": mat_glass}, tex_scale=96.0, unlit=True, detail=True)

    # 3 Vertical Stone Mullions dividing the apse window into 4 lancets!
    mxs = [x0 + span * 0.25, x0 + span * 0.50, x0 + span * 0.75]
    for mx in mxs:
        m.add_detail_box(mx - 2.5, y_int + 4.0, z0 + 3.0, mx + 2.5, y_mid - 2.0, z1 - 16.0, TRIM, visible_faces=("nx", "px", "ny"), tex_scale=32.0, collide=False)
        m.add_detail_box(mx - 2.5, y_mid + 2.0, z0 + 3.0, mx + 2.5, y_ext - 4.0, z1 - 16.0, TRIM, visible_faces=("nx", "px", "py"), tex_scale=32.0, collide=False)

    # Gothic Tracery Head & Exterior Hood Molding
    m.add_detail_box(x0, y_int + 4.0, z1 - 16.0, x1, y_mid - 2.0, z1, TRIM, visible_faces=("ny", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(x0, y_mid + 2.0, z1 - 16.0, x1, y_ext - 4.0, z1, TRIM, visible_faces=("py", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(x0 - 8.0, y_ext, z1, xm - 7.0, y_ext + 4.0, z1 + 6.0, TRIM, visible_faces=("nx", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(xm + 7.0, y_ext, z1, x1 + 8.0, y_ext + 4.0, z1 + 6.0, TRIM, visible_faces=("px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(xm - 7.0, y_ext, z1 - 2.0, xm + 7.0, y_ext + 6.0, z1 + 14.0, STONE, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=32.0, collide=False)


def _add_clustered_gothic_pier(m: CoD2MapBuilder, cx: float, cy: float, z0: float, z1: float):
    """
    Constructs a clustered Gothic interior Nave Pier (square core + 4 engaged vertical colonnette shafts
    + 2-tier stepped plinth + carved foliate capital & abacus) strictly within Z[z0..z1].
    """
    COL   = "mtl_caen_column_stone_01"
    COL2  = "mtl_caen_column_stone_02"
    STONE = "budavar_soskut_stone"
    TRIM  = "mtl_caen_trim_church_int_01"

    # 2-tier stepped octagonal-style stone plinth [z0..z0+14] (colliding jumpable/steppable ledges!)
    m.add_detail_box(cx - 22.0, cy - 22.0, z0, cx + 22.0, cy + 22.0, z0 + 8.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    m.add_detail_box(cx - 18.0, cy - 18.0, z0 + 8.0, cx + 18.0, cy + 18.0, z0 + 14.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=True)
    # Core square stone pier [z0+14 .. z1-20]
    m.add_detail_box(cx - 12.0, cy - 12.0, z0 + 14.0, cx + 12.0, cy + 12.0, z1 - 20.0, COL, visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0)
    # 4 Engaged Gothic Half-Colonnettes on N/S/E/W faces [z0+14 .. z1-20]
    m.add_detail_box(cx - 16.0, cy - 4.0, z0 + 14.0, cx - 12.0, cy + 4.0, z1 - 20.0, COL2, visible_faces=("nx", "ny", "py"), tex_scale=32.0, collide=False)
    m.add_detail_box(cx + 12.0, cy - 4.0, z0 + 14.0, cx + 16.0, cy + 4.0, z1 - 20.0, COL2, visible_faces=("px", "ny", "py"), tex_scale=32.0, collide=False)
    m.add_detail_box(cx - 4.0, cy - 16.0, z0 + 14.0, cx + 4.0, cy - 12.0, z1 - 20.0, COL2, visible_faces=("nx", "px", "ny"), tex_scale=32.0, collide=False)
    m.add_detail_box(cx - 4.0, cy + 12.0, z0 + 14.0, cx + 4.0, cy + 16.0, z1 - 20.0, COL2, visible_faces=("nx", "px", "py"), tex_scale=32.0, collide=False)
    # Carved Foliate Capital + Abacus [z1-20 .. z1] (pz caulked against ceiling slab at z1!)
    m.add_detail_box(cx - 17.0, cy - 17.0, z1 - 20.0, cx + 17.0, cy + 17.0, z1 - 10.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(cx - 20.0, cy - 20.0, z1 - 10.0, cx + 20.0, cy + 20.0, z1, STONE, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)


def _add_gothic_oratory_balustrade_y(m: CoD2MapBuilder, x0: float, x1: float, y0: float, y1: float, z_floor: float, height: float = 35.0):
    """Pierced Gothic stone tracery balustrade along Y for the Royal Oratory Gallery (35u jumpable height!)."""
    TRIM = "mtl_caen_trim_ext_church_01"
    COL  = "mtl_caen_column_stone_01"
    STONE = "budavar_soskut_stone"
    xm = 0.5 * (x0 + x1)
    z_pl = z_floor + 8.0
    z_cap = z_floor + height - 6.0
    z_top = z_floor + height

    m.add_detail_box(x0, y0, z_floor, x1, y1, z_pl, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    m.add_detail_box(x0, y0, z_pl, x1, y0 + 14.0, z_cap, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0, collide=True)
    m.add_detail_box(x0, y1 - 14.0, z_pl, x1, y1, z_cap, STONE, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0, collide=True)
    iy0, iy1 = y0 + 14.0, y1 - 14.0
    m.add_detail_box(x0 + 1.0, iy0, z_cap - 5.0, x1 - 1.0, iy1, z_cap, TRIM, visible_faces=("nx", "px", "nz"), tex_scale=32.0, collide=False)
    n_bays = max(2, int(round((iy1 - iy0) / 28.0)))
    bw = (iy1 - iy0) / n_bays
    for i in range(1, n_bays):
        cy = round(iy0 + i * bw, 1)
        m.add_detail_box(xm - 3.0, cy - 3.0, z_pl, xm + 3.0, cy + 3.0, z_cap - 5.0, COL, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=False)
    m.add_detail_box(x0 - 2.0, y0 - 2.0, z_cap, x1 + 2.0, y1 + 2.0, z_top, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=True)
    m.add_box(x0, y0, z_pl, x1, y1, z_cap, mat_all="clip_player", render=False, detail=True)


def build_sector_3_matyas_church(m: CoD2MapBuilder):
    """
    Builds Sector 3: Mátyás-templom (Exterior Gothic Facades, 12 Stepped Buttresses,
    Mária-kapu Portal, Recessed Stained-Glass Windows, Interior Nave & Sanctuary Altar,
    Playable Royal Oratory Gallery, Zsolnay Glazed Tile Roof & 5-Stage Bell Tower).
    """
    m.set_sector(3)

    WALL   = "mtl_caen_wall_ext_church_01"
    TRIM   = "mtl_caen_trim_ext_church_01"
    TRIM_I = "mtl_caen_trim_church_int_01"
    FRESCO = "budavar_matyas_fresco"
    FLOOR  = "mtl_caen_floor_hexagontiles_01"
    FL_INT = "mtl_caen_floor_int_church_01"
    STONE  = "budavar_soskut_stone"
    ASHLAR = "budavar_palota_ashlar"
    COL    = "mtl_caen_column_stone_01"
    ZSOLN  = "budavar_zsolnay_tiles"
    WOOD   = "duhoc_wood_beam1"
    ST_TOP = "mtl_caen_stair_run_church_01"
    ST_RIS = "mtl_caen_stair_rise_church_01"

    # =========================================================================
    # 1. STRUCTURAL CHURCH PODIUM & 40u GOTHIC WALL HULLS (contentFlags = 0)
    # =========================================================================
    # Raised Church Podium Floor [X=-992..-320, Y=560..1312, Z=0..64] (nz caulk on Z=0, px caulk against Bastion!)
    m.add_box(-992.0, 560.0, 0.0, -320.0, 1312.0, 64.0, mat_all=WALL, mats={"nz": "caulk", "px": "caulk", "pz": FLOOR}, tex_scale=96.0)

    # --- 1A. WEST OUTER WALL [X=-992..-952, Y=560..1312, Z=64..288] ---
    # Physically punctured with 3 tall Gothic Stained-Glass Lancet Windows at Y[668..740], Y[892..964], Y[1116..1188], Z[116..260]!
    m.add_box(-992.0, 560.0, 64.0, -952.0, 1312.0, 116.0, mat_all=WALL, mats={"nz": "caulk", "px": FRESCO}, tex_scale=96.0)
    m.add_box(-992.0, 560.0, 260.0, -952.0, 1312.0, 288.0, mat_all=WALL, mats={"pz": "caulk", "px": FRESCO}, tex_scale=96.0)
    w_piers = [(560.0, 668.0), (740.0, 892.0), (964.0, 1116.0), (1188.0, 1312.0)]
    for wy0, wy1 in w_piers:
        m.add_box(-992.0, wy0, 116.0, -952.0, wy1, 260.0, mat_all=WALL, mats={"nz": "caulk", "pz": "caulk", "px": FRESCO}, tex_scale=96.0)
    for win_y0, win_y1 in ((668.0, 740.0), (892.0, 964.0), (1116.0, 1188.0)):
        _add_gothic_stained_window_x(m, -992.0, -952.0, win_y0, win_y1, 116.0, 260.0, "mtl_caen_window_ext_stainglass_01")

    # --- 1B. NORTH APSE WALL [X=-952..-360, Y=1272..1312, Z=64..288] (strictly between X=-952 & X=-360 -> ZERO corner Z-fight!) ---
    # Physically punctured with Monumental Sanctuary Lancet Window at X[-720..-552], Z[120..268]!
    m.add_box(-952.0, 1272.0, 64.0, -360.0, 1312.0, 120.0, mat_all=WALL, mats={"nz": "caulk", "nx": "caulk", "px": "caulk", "ny": FRESCO}, tex_scale=96.0)
    m.add_box(-952.0, 1272.0, 268.0, -360.0, 1312.0, 288.0, mat_all=WALL, mats={"pz": "caulk", "nx": "caulk", "px": "caulk", "ny": FRESCO}, tex_scale=96.0)
    m.add_box(-952.0, 1272.0, 120.0, -720.0, 1312.0, 268.0, mat_all=WALL, mats={"nz": "caulk", "pz": "caulk", "nx": "caulk", "ny": FRESCO}, tex_scale=96.0)
    m.add_box(-552.0, 1272.0, 120.0, -360.0, 1312.0, 268.0, mat_all=WALL, mats={"nz": "caulk", "pz": "caulk", "px": "caulk", "ny": FRESCO}, tex_scale=96.0)
    _add_gothic_stained_window_y(m, 1272.0, 1312.0, -720.0, -552.0, 120.0, 268.0, "mtl_caen_window_ext_stainglass_02")

    # --- 1C. EAST COURTYARD WALL [X=-360..-320, Y=560..1312, Z=64..288] ---
    # Ground Mária-kapu Portal opening at Y[784..912], Z[64..168] (128u wide x 104u high!)
    # Upper Royal Oratory Combat Windows at Y[624..712] and Y[996..1084], Z[210..268] (36u jumpable sill Z=212 above Z=176 gallery!)
    m.add_box(-360.0, 560.0, 64.0, -320.0, 784.0, 168.0, mat_all=WALL, mats={"nz": "caulk", "pz": "caulk", "nx": FRESCO}, tex_scale=96.0)
    m.add_box(-360.0, 912.0, 64.0, -320.0, 1312.0, 168.0, mat_all=WALL, mats={"nz": "caulk", "pz": "caulk", "nx": FRESCO}, tex_scale=96.0)
    # Continuous mid-story belt wall [Y=560..1312, Z=168..210]
    m.add_box(-360.0, 560.0, 168.0, -320.0, 1312.0, 210.0, mat_all=WALL, mats={"pz": "caulk", "nx": FRESCO}, tex_scale=96.0)
    # Upper Oratory Window Band [Z=210..268] punctured at Y[624..712] & Y[996..1084]
    for ey0, ey1 in ((560.0, 624.0), (712.0, 996.0), (1084.0, 1312.0)):
        m.add_box(-360.0, ey0, 210.0, -320.0, ey1, 268.0, mat_all=WALL, mats={"nz": "caulk", "pz": "caulk", "nx": FRESCO}, tex_scale=96.0)
    # Continuous upper frieze band [Y=560..1312, Z=268..288]
    m.add_box(-360.0, 560.0, 268.0, -320.0, 1312.0, 288.0, mat_all=WALL, mats={"pz": "caulk", "nx": FRESCO}, tex_scale=96.0)

    # 3D Gothic Window Dressings around the 2 Playable East Royal Oratory Sniper Windows [X=-320]
    for oy0, oy1 in ((624.0, 712.0), (996.0, 1084.0)):
        om = 0.5 * (oy0 + oy1)
        # Exterior protruding stone sill [X=-320..-314, Z=206..210] + 2 corbels [Z=200..206]
        m.add_detail_box(-320.0, oy0 - 6.0, 206.0, -314.0, oy1 + 6.0, 210.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
        m.add_detail_box(-320.0, oy0 - 2.0, 200.0, -316.0, oy0 + 4.0, 206.0, STONE, visible_faces=("px", "ny", "py", "nz"), tex_scale=16.0, collide=False)
        m.add_detail_box(-320.0, oy1 - 4.0, 200.0, -316.0, oy1 + 2.0, 206.0, STONE, visible_faces=("px", "ny", "py", "nz"), tex_scale=16.0, collide=False)
        # Collidable reveal sill liner inside combat opening [X=-360..-320, Z=210..212 -> +36u above Z=176 gallery!]
        m.add_detail_box(-360.0, oy0, 210.0, -320.0, oy1, 212.0, TRIM, visible_faces=("nx", "px", "pz"), tex_scale=32.0, collide=True)
        # Exterior jambs + pointed Gothic hood mold + keystone
        m.add_detail_box(-320.0, oy0 - 5.0, 210.0, -317.0, oy0, 268.0, TRIM, visible_faces=("px", "ny", "py"), tex_scale=32.0, collide=False)
        m.add_detail_box(-320.0, oy1, 210.0, -317.0, oy1 + 5.0, 268.0, TRIM, visible_faces=("px", "ny", "py"), tex_scale=32.0, collide=False)
        m.add_detail_box(-320.0, oy0 - 7.0, 268.0, -316.0, om - 5.0, 274.0, TRIM, visible_faces=("px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-320.0, om + 5.0, 268.0, -316.0, oy1 + 7.0, 274.0, TRIM, visible_faces=("px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-320.0, om - 5.0, 266.0, -314.0, om + 5.0, 278.0, STONE, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)

    # --- 1D. SOUTH VESTRY WALL [X=-952..-360, Y=560..600, Z=64..288] ---
    # Doorway shifted cleanly to X[-492..-388], Z[64..164] (104u wide x 100u high!) -> 100% clear of Sector 6 Kazamata North Parapet (X<=-496)!
    m.add_box(-952.0, 560.0, 64.0, -492.0, 600.0, 288.0, mat_all=WALL, mats={"nz": "caulk", "pz": "caulk", "nx": "caulk", "py": FRESCO}, tex_scale=96.0)
    m.add_box(-388.0, 560.0, 64.0, -360.0, 600.0, 288.0, mat_all=WALL, mats={"nz": "caulk", "pz": "caulk", "px": "caulk", "py": FRESCO}, tex_scale=96.0)
    m.add_box(-492.0, 560.0, 164.0, -388.0, 600.0, 288.0, mat_all=WALL, mats={"pz": "caulk", "py": FRESCO}, tex_scale=96.0)

    # Exterior Gothic South Vestry Steps [X=-490..-390, Y=432..560, Z=0..64] + Stepped Gothic Cheek Walls!
    m.add_stairs(-490.0, 432.0, -390.0, 560.0, 0.0, 64.0, "+y", ST_TOP, ST_RIS, WALL, step_height=8.0, nosing=2.0, caulk_sides=("nx", "px"))
    for ch_x0, ch_x1 in ((-506.0, -490.0), (-390.0, -374.0)):
        m.add_detail_box(ch_x0, 428.0, 0.0, ch_x1, 492.0, 32.0, WALL, visible_faces=("nx", "px", "ny"), tex_scale=48.0, collide=True)
        m.add_sloped_wedge(ch_x0 - 2.0, 428.0, 32.0, ch_x1 + 2.0, 492.0, 36.0, "+y", TRIM, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=True)
        m.add_detail_box(ch_x0, 492.0, 0.0, ch_x1, 560.0, 66.0, WALL, visible_faces=("nx", "px", "ny"), tex_scale=48.0, collide=True)
        m.add_sloped_wedge(ch_x0 - 2.0, 492.0, 66.0, ch_x1 + 2.0, 560.0, 70.0, "+y", TRIM, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=True)
    # South Vestry Stepped Gothic Portal Surround [Y=552..560, Z=64..196]
    m.add_detail_box(-500.0, 554.0, 64.0, -492.0, 560.0, 164.0, TRIM, visible_faces=("nx", "px", "ny"), tex_scale=32.0, collide=False)
    m.add_detail_box(-388.0, 554.0, 64.0, -380.0, 560.0, 164.0, TRIM, visible_faces=("nx", "px", "ny"), tex_scale=32.0, collide=False)
    m.add_detail_box(-502.0, 552.0, 164.0, -378.0, 560.0, 174.0, TRIM, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_gable_roof(-496.0, 552.0, -384.0, 560.0, 174.0, 206.0, "y", TRIM, STONE, tex_scale=32.0, detail=True)

    # =========================================================================
    # 2. DEEPLY RECESSED 3-ORDER GOTHIC MÁRIA-KAPU PORTAL (EAST FACADE X=-320)
    #    Portal Opening: Y[784..912], Z[64..168] -> Rich 3D Gothic Porch X[-320..-292]!
    # =========================================================================
    # 3 Concentric Stepped Gothic Jambs & 6 Engaged Nook-Shaft Colonnettes (strictly outside X=-320 -> X[-320..-294]!)
    for side_s, y_edge in ((-1.0, 784.0), (1.0, 912.0)):
        for order_i, (xo0, xo1, ow) in enumerate(((-320.0, -312.0, 8.0), (-312.0, -304.0, 8.0), (-304.0, -296.0, 8.0))):
            if side_s < 0:
                jy0 = y_edge - (order_i + 1) * ow
                jy1 = y_edge - order_i * ow
            else:
                jy0 = y_edge + order_i * ow
                jy1 = y_edge + (order_i + 1) * ow
            # Order pier [Z=64..168]
            m.add_detail_box(xo0, jy0, 64.0, xo1, jy1, 168.0, TRIM if order_i % 2 else ASHLAR, visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
            # Slender Gothic colonnette tucked into step corner
            cx_n = xo1
            cy_n = jy1 - 2.0 if side_s < 0 else jy0 + 2.0
            m.add_detail_box(cx_n, cy_n - 2.0, 64.0, cx_n + 3.0, cy_n + 2.0, 76.0, STONE, visible_faces=("px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
            m.add_detail_box(cx_n, cy_n - 1.5, 76.0, cx_n + 2.5, cy_n + 1.5, 158.0, COL, visible_faces=("px", "ny", "py"), tex_scale=32.0, collide=False)
            m.add_detail_box(cx_n, cy_n - 2.5, 158.0, cx_n + 3.5, cy_n + 2.5, 168.0, TRIM, visible_faces=("px", "ny", "py", "nz"), tex_scale=16.0, collide=False)

    # Stepped Pointed Archivolt Tympanum & Sculpted Wimperg Gable Pediment [X=-320..-294, Y=760..936, Z=168..248]
    m.add_detail_box(-320.0, 760.0, 168.0, -296.0, 936.0, 180.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=False)
    # Recessed gothic relief tympanum block [Z=180..202]
    m.add_detail_box(-320.0, 774.0, 180.0, -304.0, 922.0, 202.0, STONE, visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
    # Pointed Wimperg Gable Canopy over Mária-kapu [Z=202..246]
    m.add_gable_roof(-320.0, 764.0, -298.0, 932.0, 202.0, 248.0, "x", TRIM, STONE, tex_scale=48.0, detail=True)
    # Finial Cross crowning Mária-kapu gable [Z=248..272]
    m.add_detail_box(-311.0, 846.0, 248.0, -307.0, 850.0, 272.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-311.0, 840.0, 258.0, -307.0, 846.0, 261.0, STONE, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-311.0, 850.0, 258.0, -307.0, 856.0, 261.0, STONE, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    # Portal step-in stone threshold & interior haunch brackets
    m.add_detail_box(-360.0, 784.0, 156.0, -320.0, 796.0, 168.0, TRIM, visible_faces=("nx", "px", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(-360.0, 900.0, 156.0, -320.0, 912.0, 168.0, TRIM, visible_faces=("nx", "px", "ny", "nz"), tex_scale=32.0, collide=False)

    # =========================================================================
    # 3. 12 MULTI-STAGE STEPPED GOTHIC BUTTRESSES & EXTERIOR WATER-TABLE PLINTHS
    # =========================================================================
    # 5 East Courtyard Buttresses (X=-320 -> -286) + Colliding Stepped Buttress Base Plinths [X=-286..-278, Z=64..83]!
    for by in (588.0, 744.0, 952.0, 1116.0, 1284.0):
        _add_gothic_buttress(m, "px", -320.0, by, 64.0, 288.0, max_proj=34.0, half_w=15.0, with_pinnacle=True)
        m.add_detail_box(-286.0, by - 16.0, 64.0, -278.0, by + 16.0, 80.0, ASHLAR, visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=True)
        m.add_sloped_wedge(-286.0, by - 16.0, 80.0, -278.0, by + 16.0, 83.0, "-x", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=True)
    # 4 West Buttresses (X=-992 -> -1020, inside player clip X=-1024!)
    for by in (604.0, 816.0, 1040.0, 1260.0):
        _add_gothic_buttress(m, "nx", -992.0, by, 64.0, 288.0, max_proj=28.0, half_w=14.0, with_pinnacle=True)
    # 2 North Apse Buttresses flanking the Sanctuary Window
    for bx in (-752.0, -520.0):
        _add_gothic_buttress(m, "py", 1312.0, bx, 64.0, 288.0, max_proj=26.0, half_w=14.0, with_pinnacle=True)
    # 2 South Buttresses on South Nave Wall
    for bx in (-752.0, -536.0):
        _add_gothic_buttress(m, "ny", 560.0, bx, 0.0, 288.0, max_proj=26.0, half_w=14.0, with_pinnacle=True)

    # Colliding Jumpable Exterior Base Plinths + Sloped Water-Table Drips between East Buttresses [X=-320..-310, Z=64..86 -> +22u!]
    for py0, py1 in ((603.0, 729.0), (967.0, 1101.0), (1131.0, 1269.0)):
        m.add_detail_box(-320.0, py0, 64.0, -310.0, py1, 84.0, ASHLAR, visible_faces=("px",), tex_scale=48.0, collide=True)
        m.add_sloped_wedge(-320.0, py0, 84.0, -310.0, py1, 86.0, "-x", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=True)
    # Colliding Jumpable South Wall Base Plinth [Y=550..560, Z=0..22] + Sloped Drip [Z=22..24 -> +24u!] between South Buttresses
    for px0, px1, v_sp in (((-988.0, -766.0, ("nx", "ny")), (-738.0, -550.0, ("ny",)), (-372.0, -322.0, ("nx", "px", "ny")))):
        m.add_detail_box(px0, 550.0, 0.0, px1, 560.0, 22.0, ASHLAR, visible_faces=v_sp, tex_scale=48.0, collide=True)
        m.add_sloped_wedge(px0, 550.0, 22.0, px1, 560.0, 24.0, "+y", STONE, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=True)
    # Horizontal String-Course Molding across East bays [Z=174..180]
    for py0, py1 in ((603.0, 729.0), (967.0, 1101.0), (1131.0, 1269.0)):
        m.add_detail_box(-320.0, py0, 174.0, -316.0, py1, 180.0, TRIM, visible_faces=("px", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)

    # Framed 1943 Hungarian Poster ("Légoltalmi Hirdetmény") on South Church Wall [X=-688..-616, Y=560]
    m.add_detail_box(-692.0, 557.0, 72.0, -688.0, 560.0, 160.0, WOOD, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-616.0, 557.0, 72.0, -612.0, 560.0, 160.0, WOOD, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-688.0, 557.0, 72.0, -616.0, 560.0, 76.0, WOOD, visible_faces=("ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-688.0, 557.0, 156.0, -616.0, 560.0, 160.0, WOOD, visible_faces=("ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_decal_panel("ny", 558.5, -688.0, -616.0, 76.0, 156.0, "budavar_poster_legoltalom")

    # Framed District I Enamel Street Sign ("I. SZENTHÁROMSÁG TÉR") on South-East Church Corner [X=-368..-324, Y=560]
    m.add_detail_box(-370.0, 557.5, 118.0, -322.0, 560.0, 120.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-370.0, 557.5, 144.0, -322.0, 560.0, 146.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_decal_panel("ny", 558.5, -368.0, -324.0, 120.0, 144.0, "budavar_sign_utcatabla", (0.02, 0.03, 0.98, 0.31))

    # =========================================================================
    # 4. INTERIOR GOTHIC NAVE: CLUSTERED PIERS, VAULT RIBS, SANCTUARY & ORATORY
    # =========================================================================
    # 6 Clustered Gothic Nave Piers (clear of spawns (-640,928), (-640,1088), (-432,864)!)
    pier_ys = (748.0, 956.0, 1132.0)
    for py_p in pier_ys:
        _add_clustered_gothic_pier(m, -748.0, py_p, 64.0, 288.0)
        _add_clustered_gothic_pier(m, -524.0, py_p, 64.0, 288.0)
        # Overhead Transverse Gothic Ceiling Vault Rib spanning East-West [Z=272..288] (split cleanly between piers!)
        m.add_detail_box(-952.0, py_p - 6.0, 272.0, -768.0, py_p + 6.0, 288.0, TRIM_I, visible_faces=("ny", "py", "nz"), tex_scale=48.0, collide=False)
        m.add_detail_box(-728.0, py_p - 6.0, 272.0, -544.0, py_p + 6.0, 288.0, TRIM_I, visible_faces=("ny", "py", "nz"), tex_scale=48.0, collide=False)
        m.add_detail_box(-504.0, py_p - 6.0, 272.0, -360.0, py_p + 6.0, 288.0, TRIM_I, visible_faces=("ny", "py", "nz"), tex_scale=48.0, collide=False)
        # Carved Gothic Ceiling Boss Keystone at Nave centerline (X=-636)
        m.add_detail_box(-646.0, py_p - 10.0, 266.0, -626.0, py_p + 10.0, 272.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=16.0, collide=False)

    # Longitudinal Nave Arcade Arch Ribs connecting the 3 pier bays along X=-748 and X=-524 [Z=264..288]
    for ay0, ay1 in ((600.0, 728.0), (768.0, 936.0), (976.0, 1112.0), (1152.0, 1272.0)):
        for px_l in (-748.0, -524.0):
            m.add_detail_box(px_l - 7.0, ay0, 268.0, px_l + 7.0, ay1, 288.0, TRIM_I, visible_faces=("nx", "px", "nz"), tex_scale=48.0, collide=False)
            # Pointed Gothic springer haunches at ends of each arcade bay
            m.add_detail_box(px_l - 7.0, ay0, 256.0, px_l + 7.0, ay0 + 14.0, 268.0, TRIM_I, visible_faces=("nx", "px", "py", "nz"), tex_scale=32.0, collide=False)
            m.add_detail_box(px_l - 7.0, ay1 - 14.0, 256.0, px_l + 7.0, ay1, 268.0, TRIM_I, visible_faces=("nx", "px", "ny", "nz"), tex_scale=32.0, collide=False)

    # --- Raised 2-Step Northern Sanctuary, Carved High Altar & 3-Spire Gothic Reredos [Y=1160..1272] ---
    # Step 1 [Z=64..72] & Step 2 [Z=72..80] (8u rise -> smooth CoD2 climb!)
    m.add_detail_box(-760.0, 1160.0, 64.0, -512.0, 1272.0, 72.0, FL_INT, visible_faces=("nx", "px", "ny", "pz"), tex_scale=64.0, collide=True)
    m.add_detail_box(-740.0, 1176.0, 72.0, -532.0, 1272.0, 80.0, FL_INT, visible_faces=("nx", "px", "ny", "pz"), tex_scale=64.0, collide=True)
    # High Altar Mensa Table [X=-696..-576, Y=1208..1250, Z=80..116] (+36u jumpable marble slab above Z=80 Sanctuary!)
    m.add_detail_box(-692.0, 1210.0, 80.0, -580.0, 1248.0, 110.0, "mtl_caen_church_altartablefront", visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0, collide=True)
    m.add_detail_box(-698.0, 1206.0, 110.0, -574.0, 1252.0, 116.0, STONE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=True)
    # Carved 3-Spire Gothic Reredos Retable behind High Altar [X=-686..-586, Y=1252..1268, Z=80..228] (leaves 34u side gaps to Z=123 apse sill!)
    m.add_detail_box(-686.0, 1252.0, 80.0, -586.0, 1268.0, 152.0, WOOD, visible_faces=("nx", "px", "ny", "pz"), tex_scale=48.0, collide=True)
    for rx, rh in ((-668.0, 198.0), (-636.0, 224.0), (-604.0, 198.0)):
        m.add_detail_box(rx - 12.0, 1254.0, 152.0, rx + 12.0, 1266.0, rh - 18.0, TRIM, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=False)
        m.add_detail_box(rx - 7.0, 1256.0, rh - 18.0, rx + 7.0, 1264.0, rh - 6.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(rx - 3.0, 1258.0, rh - 6.0, rx + 3.0, 1262.0, rh + 6.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    # Flanking Carved Sanctuary Candelabra Pillars
    for cand_x in (-718.0, -554.0):
        m.add_detail_box(cand_x - 6.0, 1222.0, 80.0, cand_x + 6.0, 1234.0, 132.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)

    # Carved Oak Church Pews (3D carved oak detail brushes + 38u crouch cover, clear of spawns!)
    for pew_y in (696.0, 816.0, 1020.0):
        m.add_church_pew(-636.0, pew_y, 64.0)

    # --- Playable L-Shaped Royal Oratory Gallery (Z = +176) ---
    # 14-step micro-detailed interior stone stairs [X=-948..-784, Y=604..664, Z=64..176] (8u rise, 2u nosing!)
    # v1.4: first step moved 48u off the west wall (flat landing X[-960..-912]); stair ends on the gallery at X=-744.
    m.add_stairs(-912.0, 600.0, -744.0, 664.0, 64.0, 176.0, "+x", ST_TOP, ST_RIS, STONE, step_height=8.0, nosing=2.0, caulk_sides=("ny",))
    # Invisible guard along the open north side of the stair flight (no falling off / no clipping into the nave)
    m.add_box(-912.0, 664.0, 64.0, -744.0, 668.0, 240.0, mat_all="clip_player", render=False, detail=True)
    # Structural Gallery Slabs [Z=164..176] (South wing X[-784..-360], Y[600..688]; East wing X[-488..-360], Y[688..1136])
    m.add_box(-744.0, 600.0, 164.0, -360.0, 688.0, 176.0, mat_all=STONE, mats={"pz": FL_INT, "ny": "caulk", "px": "caulk"}, tex_scale=64.0)
    m.add_box(-488.0, 688.0, 164.0, -360.0, 1136.0, 176.0, mat_all=STONE, mats={"pz": FL_INT, "ny": "caulk", "px": "caulk"}, tex_scale=64.0)
    # Molded Corbel Brackets supporting the cantilevered Oratory Gallery soffit [Z=148..164]
    for cy_b in (720.0, 840.0, 960.0, 1080.0):
        m.add_detail_box(-488.0, cy_b - 6.0, 152.0, -472.0, cy_b + 6.0, 164.0, TRIM_I, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    for cx_b in (-728.0, -636.0, -524.0):
        m.add_detail_box(cx_b - 6.0, 672.0, 152.0, cx_b + 6.0, 688.0, 164.0, TRIM_I, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)

    # Pierced Gothic Stone Balustrade along the East Oratory Gallery [X=-488..-474, Y=688..1134, Z=176..211] (35u jumpable!)
    _add_gothic_oratory_balustrade_y(m, -488.0, -474.0, 688.0, 1134.0, 176.0, height=35.0)
    # South Gallery Guard Balustrade [X=-744..-490, Y=672..688, Z=176..211] (35u jumpable!)
    m.add_detail_box(-742.0, 674.0, 176.0, -492.0, 686.0, 184.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    for gx_c in range(-724, -504, 32):
        m.add_detail_box(float(gx_c), 677.0, 184.0, float(gx_c + 6), 683.0, 205.0, COL, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=False)
    m.add_detail_box(-744.0, 672.0, 205.0, -490.0, 688.0, 211.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=True)
    m.add_box(-742.0, 674.0, 176.0, -492.0, 686.0, 211.0, mat_all="clip_player", render=False, detail=True)
    # Outer-edge anti-escape clip on east-wall gallery sniper windows (leaves 34u-deep inner sill X[-360..-326] jumpable!)
    for wy0, wy1 in ((624.0, 712.0), (996.0, 1084.0)):
        m.add_box(-326.0, wy0, 212.0, -320.0, wy1, 268.0, mat_all="clip_player", render=False, detail=True)

    # Interior Warm Gothic Chandelier Lighting (suspended from ceiling at Z=288)
    m.add_chandelier_prop(-636.0,  860.0, 288.0, drop=44.0)
    m.add_chandelier_prop(-636.0, 1100.0, 288.0, drop=44.0)
    m.add_point_light((-636.0, 860.0, 224.0),  (1.0, 0.86, 0.62), 420.0)
    m.add_point_light((-636.0, 1180.0, 204.0), (1.0, 0.84, 0.56), 360.0)
    m.add_point_light((-424.0, 880.0, 224.0),  (1.0, 0.88, 0.68), 260.0)

    # =========================================================================
    # 5. ZSOLNAY GLAZED DIAMOND-TILED ROOF, EAVES, DORMERS & MÁTYÁS BELL TOWER
    # =========================================================================
    # Structural Ceiling Vault Deck [X=-992..-320, Y=560..1312, Z=288..304]
    m.add_box(-992.0, 560.0, 288.0, -320.0, 1312.0, 304.0, mat_all=WALL, mats={"nz": FRESCO}, tex_scale=96.0)
    # Overhanging Corbelled Stone Eave Cornices along East & West sides [Z=296..304]
    m.add_detail_box(-320.0, 556.0, 296.0, -312.0, 1316.0, 304.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(-1000.0, 556.0, 296.0, -992.0, 1316.0, 304.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    # Iconic Steep Zsolnay Glazed Diamond-Tile Gable Roof [X=-1004..-308, Y=552..1320, Z=304..496]!
    m.add_gable_roof(-1004.0, 552.0, -308.0, 1320.0, 304.0, 496.0, "y", ZSOLN, WALL, tex_scale=128.0, detail=False)

    # Ornate Gothic Stone Ridge Cresting Finials along the Zsolnay Roof Ridge [X=-660..-652, Z=496..514]
    for r_y in range(584, 1300, 64):
        m.add_detail_box(-660.0, float(r_y), 494.0, -652.0, float(r_y + 24), 506.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-658.0, float(r_y + 8), 506.0, -654.0, float(r_y + 16), 516.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)

    # 3 Sculpted Gothic Dormer Gablets projecting from the East slope of the Zsolnay Roof facing Fisherman's Bastion!
    for dy_g in (688.0, 920.0, 1144.0):
        m.add_detail_box(-416.0, dy_g - 24.0, 304.0, -340.0, dy_g + 24.0, 364.0, WALL, visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
        m.add_detail_box(-340.0, dy_g - 12.0, 314.0, -336.0, dy_g + 12.0, 352.0, "mtl_black_window", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_gable_roof(-424.0, dy_g - 28.0, -334.0, dy_g + 28.0, 364.0, 396.0, "x", ZSOLN, TRIM, tex_scale=48.0, detail=True)

    # --- SOARING 5-STAGE MÁTYÁS GOTHIC BELL TOWER (SW CORNER: X[-992..-796], Y[560..756], Z=304..788) ---
    # Stage 1: Lower Square Belfry Shaft [Z=304..444]
    m.add_box(-992.0, 560.0, 304.0, -796.0, 756.0, 444.0, mat_all=WALL, mats={"nz": "caulk"}, tex_scale=96.0)
    # 4 Corner Tower Buttress Strips on Stage 1 [Z=304..444]
    for tx, ty, vfx, vfy in ((-998.0, 554.0, "nx", "ny"), (-796.0, 554.0, "px", "ny"), (-998.0, 744.0, "nx", "py"), (-796.0, 744.0, "px", "py")):
        m.add_detail_box(tx, ty, 304.0, tx + 6.0 if vfx == "nx" else tx + 6.0, ty + 18.0, 444.0, TRIM, visible_faces=(vfx, "ny", "py"), tex_scale=48.0, collide=False)
    # Overhanging Belfry String-Course Balcony Ring [Z=444..456]
    m.add_detail_box(-1002.0, 550.0, 444.0, -786.0, 766.0, 456.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)

    # Stage 2: Upper Louvered Belfry Lantern [X=-976..-812, Y=576..740, Z=456..544] + 4 Corner Gothic Pinnacle Turrets!
    m.add_box(-976.0, 576.0, 456.0, -812.0, 740.0, 544.0, mat_all=WALL, mats={"nz": "caulk"}, tex_scale=96.0)
    # Recessed dark louvered belfry lancets on East & South faces of Stage 2
    for ly_b in (614.0, 678.0):
        m.add_detail_box(-812.0, ly_b, 468.0, -808.0, ly_b + 24.0, 526.0, "mtl_black_window", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-812.0, ly_b - 4.0, 526.0, -806.0, ly_b + 28.0, 532.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    for lx_b in (-954.0, -890.0):
        m.add_detail_box(lx_b, 572.0, 468.0, lx_b + 24.0, 576.0, 526.0, "mtl_black_window", visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(lx_b - 4.0, 570.0, 526.0, lx_b + 28.0, 576.0, 532.0, TRIM, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)

    # 4 Soaring Corner Gothic Pinnacle Turrets flanking the Bell Tower Lantern [Z=456..592] (strictly clear of Y=552 gable & Y=576..740 lantern!)
    for pcx, pcy in ((-990.0, 564.0), (-798.0, 564.0), (-990.0, 752.0), (-798.0, 752.0)):
        m.add_detail_box(pcx - 10.0, pcy - 10.0, 456.0, pcx + 10.0, pcy + 10.0, 540.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False)
        m.add_conical_roof(pcx, pcy, 540.0, 594.0, 14.0, 6, TRIM, tex_scale=48.0)

    # Stage 3: Corbelled Spire Crown Ring [Z=544..558] + 8-Sided Soaring Gothic Stone Spire [Z=558..764] + Cross Finial [Z=764..792]!
    m.add_detail_box(-984.0, 568.0, 544.0, -804.0, 748.0, 558.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)
    m.add_conical_roof(-894.0, 658.0, 558.0, 764.0, 102.0, 8, STONE, tex_scale=96.0)
    # Split Gothic Cross Finial (Zero Z-Fight!)
    m.add_detail_box(-896.0, 656.0, 760.0, -892.0, 660.0, 792.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-906.0, 656.0, 776.0, -896.0, 660.0, 779.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-892.0, 656.0, 776.0, -882.0, 660.0, 779.0, "duhoc_metal_bunkertrim", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
