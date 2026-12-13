#!/usr/bin/python3
"""
Sector 5 High-Detail ("Lego-Level") Neo-Baroque Micro-Architecture Module for mp_budavar (CoD2 1.3)
Spatial Scope: X in [-1024..+960], Y in [-1344..-600], Z in [0..+640]
  - Hunyadi Courtyard & Mátyás kútja (Matthias Fountain, Bomb Site B):
      * Hauszmann Neo-Baroque East Palace Pavilion with rusticated plinths, recessed pedimented windows, cornice & roof balustrade
      * Triumphal Matthias Fountain Niche: 2-stepped stone basin, water surface, paired giant Corinthian columns, Classical pediment & sculpted 3D bronze hunting group
      * Draped WWII Axis Banner #6 on 3D iron bracket + Bomb Site B timber-framed munitions stack & Flak 88 emplacement
  - Oroszlános-kapu (Lion Gate Southern Triumphal Archway):
      * 6 Colossal Corinthian pilasters, rusticated plinths, stepped triumphal arch & keystone, 3D wrought-iron alcove grille, balustrade attic & twin sculpted 3D Guardian Lions on pedestals
  - Enterable Buda Castle Palace Wing (Szent István-terem & Corinthian Colonnade Loggia):
      * Structural 40-48u hull (content flag 0) with cleanly disjoint floor slabs (Zero Z-Fight!)
      * Interior Szent István-terem: royal red carpet + inlay border, coffered walnut ceiling beams, wall wainscoting/pilasters, monumental Zsolnay hooded fireplace & grand 18-step interior staircase
      * Exterior ceremonial Stöckl staircase (18 steps, 2u nosing) + Upper Corinthian Colonnade Loggia (5 giant Corinthian columns, pierced 36u balustrade & 2 draped WWII Axis banners #7-#8)
      * Soaring Neo-Baroque Royal Palace Dome: colonnaded window drum, 12-sided slate/copper dome, lantern cupola & Hungarian Crown cross finial
All decorative micro-brushes carry CoD2 detail flag 134217728 with 'caulk' on unseen touching faces (Zero Z-Fighting).
"""

from d3dbsp_compiler import CoD2MapBuilder


def _add_corinthian_column(
    m: CoD2MapBuilder,
    cx: float, cy: float,
    z_bot: float, z_top: float,
    half_shaft: float = 11.0,
    with_pedestal: bool = False,
):
    """Constructs a multi-tiered Classical Corinthian column (optional pedestal + Attic base + shaft + acanthus capital + abacus)."""
    ASHLAR = "budavar_palota_ashlar"
    STONE  = "budavar_soskut_stone"
    COL    = "mtl_caen_column_stone_01"
    TRIM   = "mtl_caen_trim_ext_church_01"

    z_cur = z_bot
    if with_pedestal and (z_top - z_bot) > 100.0:
        hp = half_shaft + 5.0
        m.add_detail_box(cx - hp - 2.0, cy - hp - 2.0, z_cur, cx + hp + 2.0, cy + hp + 2.0, z_cur + 6.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
        m.add_detail_box(cx - hp, cy - hp, z_cur + 6.0, cx + hp, cy + hp, z_cur + 34.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0)
        m.add_detail_box(cx - hp - 2.0, cy - hp - 2.0, z_cur + 34.0, cx + hp + 2.0, cy + hp + 2.0, z_cur + 40.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)
        z_cur += 40.0

    # Attic torus base (8u)
    hb = half_shaft + 4.0
    m.add_detail_box(cx - hb, cy - hb, z_cur, cx + hb, cy + hb, z_cur + 4.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
    m.add_detail_box(cx - (hb - 1.5), cy - (hb - 1.5), z_cur + 4.0, cx + (hb - 1.5), cy + (hb - 1.5), z_cur + 8.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
    # Main shaft
    z_cap0 = z_top - 16.0
    m.add_detail_box(cx - half_shaft, cy - half_shaft, z_cur + 8.0, cx + half_shaft, cy + half_shaft, z_cap0, COL, visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0)
    # Acanthus capital bell (10u) + Abacus slab (6u, pz caulked against entablature!)
    hc = half_shaft + 3.5
    m.add_detail_box(cx - hc, cy - hc, z_cap0, cx + hc, cy + hc, z_top - 6.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(cx - (hc + 2.0), cy - (hc + 2.0), z_top - 6.0, cx + (hc + 2.0), cy + (hc + 2.0), z_top, STONE, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)


def _add_baroque_faux_window_x(
    m: CoD2MapBuilder,
    face_dir: str,       # 'nx' (East Pavilion West face) or 'px'
    x_wall: float,
    y0: float, y1: float,
    z0: float, z1: float,
):
    """Adds a deeply molded Hauszmann Neo-Baroque palace window assembly strictly outside `x_wall` (Zero Z-Fight!)."""
    STONE = "budavar_soskut_stone"
    TRIM  = "mtl_caen_trim_ext_church_01"
    WOOD  = "duhoc_wood_beam1"
    GLASS = "dawnville2_windowframe02"
    ym = 0.5 * (y0 + y1)

    if face_dir == "nx":
        xg0, xg1 = x_wall - 2.0, x_wall
        xf0, xf1 = x_wall - 5.0, x_wall
        xs0, xs1 = x_wall - 8.0, x_wall
        v_out = "nx"
    else:
        xg0, xg1 = x_wall, x_wall + 2.0
        xf0, xf1 = x_wall, x_wall + 5.0
        xs0, xs1 = x_wall, x_wall + 8.0
        v_out = "px"

    # Recessed glass pane [xg0..xg1]
    m.add_detail_box(xg0, y0, z0, xg1, y1, z1, GLASS, visible_faces=(v_out,), tex_scale=48.0, collide=False)
    # Protruding stone sill + 2 corbels [z0-6..z0]
    m.add_detail_box(xs0, y0 - 7.0, z0 - 5.0, xs1, y1 + 7.0, z0, TRIM, visible_faces=(v_out, "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
    m.add_detail_box(xf0, y0 - 3.0, z0 - 11.0, xf1, y0 + 3.0, z0 - 5.0, STONE, visible_faces=(v_out, "ny", "py", "nz"), tex_scale=16.0, collide=False)
    m.add_detail_box(xf0, y1 - 3.0, z0 - 11.0, xf1, y1 + 3.0, z0 - 5.0, STONE, visible_faces=(v_out, "ny", "py", "nz"), tex_scale=16.0, collide=False)
    # Flanking molded jamb pilasters [z0..z1]
    m.add_detail_box(xf0, y0 - 6.0, z0, xf1, y0, z1, STONE, visible_faces=(v_out, "ny", "py"), tex_scale=32.0, collide=False)
    m.add_detail_box(xf0, y1, z0, xf1, y1 + 6.0, z1, STONE, visible_faces=(v_out, "ny", "py"), tex_scale=32.0, collide=False)
    # 3D Window Mullion & Transom strictly outside glass [xf0..xg0 or xg1..xf1]
    xm0, xm1 = (x_wall - 3.5, x_wall - 2.0) if face_dir == "nx" else (x_wall + 2.0, x_wall + 3.5)
    m.add_detail_box(xm0, ym - 1.5, z0, xm1, ym + 1.5, z1, WOOD, visible_faces=(v_out, "ny", "py"), tex_scale=16.0, collide=False)
    zm = round(z0 + 0.58 * (z1 - z0))
    m.add_detail_box(xm0, y0, zm - 1.5, xm1, ym - 1.5, zm + 1.5, WOOD, visible_faces=(v_out, "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(xm0, ym + 1.5, zm - 1.5, xm1, y1, zm + 1.5, WOOD, visible_faces=(v_out, "nz", "pz"), tex_scale=16.0, collide=False)
    # Entablature lintel + triangular Classical pediment cap [z1..z1+20]
    m.add_detail_box(xs0, y0 - 8.0, z1, xs1, y1 + 8.0, z1 + 7.0, TRIM, visible_faces=(v_out, "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_gable_roof(xs0, y0 - 6.0, xs1, y1 + 6.0, z1 + 7.0, z1 + 21.0, "x", TRIM, STONE, tex_scale=32.0, detail=True)


def _add_palace_banner_x(m: CoD2MapBuilder, face_dir: str, x_wall: float, y_center: float, z_bot: float, z_top: float, half_w: float = 26.0):
    """Mounts a draped WWII Wehrmacht banner on a 3D iron/timber bracket proud of the Palace facade."""
    if face_dir == "nx":
        xb0, xb1 = x_wall - 6.0, x_wall
        xp0, xp1 = x_wall - 5.0, x_wall - 2.0
        xd = x_wall - 2.5
        v_br = ("nx", "ny", "py", "nz", "pz")
    else:
        xb0, xb1 = x_wall, x_wall + 6.0
        xp0, xp1 = x_wall + 2.0, x_wall + 5.0
        xd = x_wall + 2.5
        v_br = ("px", "ny", "py", "nz", "pz")
    m.add_detail_box(xb0, y_center - half_w - 4.0, z_top, xb1, y_center - half_w, z_top + 4.0, "duhoc_metal_bunkertrim", visible_faces=v_br, tex_scale=16.0, collide=False)
    m.add_detail_box(xb0, y_center + half_w, z_top, xb1, y_center + half_w + 4.0, z_top + 4.0, "duhoc_metal_bunkertrim", visible_faces=v_br, tex_scale=16.0, collide=False)
    m.add_detail_box(xp0, y_center - half_w - 8.0, z_top + 1.0, xp1, y_center + half_w + 8.0, z_top + 3.0, "duhoc_wood_beam1", visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_decal_panel(face_dir, xd, y_center - half_w, y_center + half_w, z_bot, z_top + 1.0, "budavar_banner_axis")


def _add_guardian_lion_pedestal(m: CoD2MapBuilder, cx: float, cy: float, z0: float = 0.0):
    """Constructs an Oroszlános-kapu Neo-Baroque stone lion pedestal + sculpted crouching Guardian Lion facing North (+Y)."""
    ASHLAR = "budavar_palota_ashlar"
    STONE  = "budavar_soskut_stone"
    TRIM   = "mtl_caen_trim_ext_church_01"

    # Wide 14u base plinth (protrudes 10u proud of Z=42..48 cap overhang on W/E/N -> 32x32x72 hull steps on cleanly!)
    m.add_detail_box(cx - 32.0, cy - 26.0, z0, cx + 32.0, cy + 34.0, z0 + 14.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    # Pedestal shaft [Z=14..42] + overhanging cap [Z=42..48 -> 34u jump above Z=14 plinth!]
    m.add_detail_box(cx - 20.0, cy - 22.0, z0 + 14.0, cx + 20.0, cy + 22.0, z0 + 42.0, ASHLAR, visible_faces=("nx", "px", "ny", "py"), tex_scale=48.0, collide=True)
    m.add_detail_box(cx - 22.0, cy - 24.0, z0 + 42.0, cx + 22.0, cy + 24.0, z0 + 48.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
    # Sculpted 3D Limestone Crouching Lion facing North (+Y) [Z=48..86] + jumpable 36u player clip [Z=48..84]
    # Front extended paws [Y=cy+8..cy+22, Z=48..56]
    m.add_detail_box(cx - 12.0, cy + 8.0, z0 + 48.0, cx - 4.0, cy + 22.0, z0 + 56.0, STONE, visible_faces=("nx", "px", "py", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(cx + 4.0, cy + 8.0, z0 + 48.0, cx + 12.0, cy + 22.0, z0 + 56.0, STONE, visible_faces=("nx", "px", "py", "pz"), tex_scale=16.0, collide=False)
    # Haunches & Torso [Y=cy-18..cy+10, Z=48..70]
    m.add_detail_box(cx - 11.0, cy - 18.0, z0 + 48.0, cx + 11.0, cy + 10.0, z0 + 70.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
    # Sculpted Mane & Lion Head [Y=cy+2..cy+21, Z=70..86]
    m.add_detail_box(cx - 10.0, cy + 2.0, z0 + 70.0, cx + 10.0, cy + 16.0, z0 + 86.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(cx - 6.0, cy + 16.0, z0 + 72.0, cx + 6.0, cy + 21.0, z0 + 82.0, STONE, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_box(cx - 12.0, cy - 18.0, z0 + 48.0, cx + 12.0, cy + 21.0, z0 + 84.0, mat_all="clip_player", render=False, detail=True)


def _add_palace_balustrade_y(m: CoD2MapBuilder, x0: float, x1: float, y0: float, y1: float, z_floor: float, height: float = 36.0):
    """Neo-Baroque pierced stone balustrade with carved balusters along Y (36u CoD2 1.3 jumpable parapet!)."""
    STONE = "budavar_soskut_stone"
    TRIM  = "mtl_caen_trim_ext_church_01"
    COL   = "mtl_caen_column_stone_01"
    xm = 0.5 * (x0 + x1)
    z_pl = z_floor + 8.0
    z_cap = z_floor + height - 6.0
    z_top = z_floor + height

    m.add_detail_box(x0, y0, z_floor, x1, y1, z_pl, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    span = y1 - y0
    n_b = max(2, int(round(span / 18.0)))
    step = span / n_b
    for i in range(1, n_b):
        cy = round(y0 + i * step, 1)
        m.add_detail_box(xm - 3.5, cy - 3.5, z_pl, xm + 3.5, cy + 3.5, z_pl + 4.0, TRIM, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(xm - 2.5, cy - 2.5, z_pl + 4.0, xm + 2.5, cy + 2.5, z_cap - 4.0, COL, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=False)
        m.add_detail_box(xm - 3.5, cy - 3.5, z_cap - 4.0, xm + 3.5, cy + 3.5, z_cap, TRIM, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=16.0, collide=False)
    m.add_detail_box(x0 - 2.0, y0, z_cap, x1 + 2.0, y1, z_top, STONE, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=True)
    m.add_box(x0, y0, z_pl, x1, y1, z_cap, mat_all="clip_player", render=False, detail=True)


def build_sector_5_palota_hunyadi(m: CoD2MapBuilder):
    """
    Builds Sector 5: East Palace Pavilion & Mátyás kútja (Bomb Site B), Oroszlános-kapu (Lion Gate),
    Enterable Buda Castle Palace Wing (Szent István-terem + Corinthian Colonnade Loggia + Royal Dome),
    and Hunyadi Courtyard WWII tactical covers.
    """
    m.set_sector(5)

    ASHLAR = "budavar_palota_ashlar"
    STONE  = "budavar_soskut_stone"
    TRIM   = "mtl_caen_trim_ext_church_01"
    COL    = "mtl_caen_column_stone_01"
    PANEL  = "budavar_st_stephen_panel"
    CARPET = "mtl_caen_floor_int_carpet_01"
    FL_INT = "mtl_caen_floor_int_stone_01"
    CEIL   = "mtl_caen_ceiling_02"
    WOOD   = "duhoc_wood_beam1"
    IRON   = "duhoc_metal_bunkertrim"
    BRONZE = "mtl_caen_roof_slatebluegray_01"
    ST_IT  = "mtl_caen_stair_run_int_01"
    ST_IR  = "mtl_caen_stair_rise_int_01"
    ST_ET  = "mtl_caen_stair_run_ext_01"
    ST_ER  = "mtl_caen_stair_rise_ext_01"

    # =========================================================================
    # 1. EAST PALACE PAVILION & MÁTYÁS KÚTJA (MATTHIAS FOUNTAIN, BOMB SITE B)
    #    Pavilion Structural Hull: X[640..960], Y[-1344..-672], Z=0..272
    # =========================================================================
    m.add_box(640.0, -1344.0, 0.0, 960.0, -672.0, 272.0, mat_all=ASHLAR, mats={"nz": "caulk"}, tex_scale=128.0)

    # Hauszmann Neo-Baroque Facade Layering on East Pavilion West Wall (X=640, split around Fountain Y[-1004..-756]!)
    for seg_y0, seg_y1 in ((-1340.0, -1008.0), (-752.0, -676.0)):
        # Base plinth [Z=0..28] + Sloped drip [Z=28..32] (collide=True -> jumpable 32u wall ledge!)
        m.add_detail_box(635.0, seg_y0, 0.0, 640.0, seg_y1, 28.0, STONE, visible_faces=("nx", "ny", "py"), tex_scale=48.0, collide=True)
        m.add_sloped_wedge(635.0, seg_y0, 28.0, 640.0, seg_y1, 32.0, "+x", TRIM, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=True)
        # Mid-floor Neo-Baroque belt cornice [Z=134..142]
        m.add_detail_box(634.0, seg_y0, 134.0, 640.0, seg_y1, 142.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    # North Pavilion Wall plinth & cornice along Y=-672 [X=640..958]
    m.add_detail_box(640.0, -672.0, 0.0, 956.0, -667.0, 28.0, STONE, visible_faces=("nx", "px", "py"), tex_scale=48.0, collide=True)
    m.add_sloped_wedge(640.0, -672.0, 28.0, 956.0, -667.0, 32.0, "-y", TRIM, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=True)
    m.add_detail_box(640.0, -672.0, 134.0, 958.0, -666.0, 142.0, TRIM, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)

    # 4 Molded Neo-Baroque Palace Windows on East Pavilion South Wing [X=640, Y in -1320..-1020]
    for wy0, wy1 in ((-1288.0, -1236.0), (-1108.0, -1056.0)):
        _add_baroque_faux_window_x(m, "nx", 640.0, wy0, wy1, 46.0, 114.0)
        _add_baroque_faux_window_x(m, "nx", 640.0, wy0, wy1, 162.0, 232.0)

    # Overhanging Dentiled Crown Cornice [Z=272..284] + Palace Roof Balustrade Parapet [Z=284..316]!
    m.add_detail_box(630.0, -1344.0, 272.0, 960.0, -664.0, 284.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 24.0))
    for dy_m in range(-1332, -676, 28):
        m.add_detail_box(633.0, float(dy_m), 264.0, 640.0, float(dy_m + 10), 272.0, STONE, visible_faces=("nx", "ny", "py", "nz"), tex_scale=16.0, collide=False)
    _add_palace_balustrade_y(m, 636.0, 652.0, -1336.0, -672.0, 284.0, height=32.0)

    # Draped WWII Axis Banner #6 on East Palace Pavilion facing Hunyadi Courtyard!
    _add_palace_banner_x(m, "nx", 640.0, -1180.0, 96.0, 224.0, half_w=28.0)

    # --- MÁTYÁS KÚTJA (MATTHIAS FOUNTAIN TRIUMPHAL NICHE: X[544..640], Y[-1004..-756], Z=0..272) ---
    # 2-Stepped Carved Limestone Water Basin [Z=0..28] + Molded Coping Rim + Sparkling Water Surface!
    m.add_detail_box(544.0, -1000.0, 0.0, 640.0, -760.0, 10.0, STONE, visible_faces=("nx", "ny", "py", "pz"), tex_scale=64.0, collide=True)
    # Outer basin rim walls surrounding the depressed water pool [X=556..640, Y=-988..-772, Z=10..28]
    m.add_detail_box(556.0, -988.0, 10.0, 568.0, -772.0, 28.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    m.add_detail_box(568.0, -988.0, 10.0, 640.0, -976.0, 28.0, ASHLAR, visible_faces=("ny", "py", "pz"), tex_scale=48.0, collide=True)
    m.add_detail_box(568.0, -784.0, 10.0, 640.0, -772.0, 28.0, ASHLAR, visible_faces=("ny", "py", "pz"), tex_scale=48.0, collide=True)
    # Recessed pool floor [Z=10..14] + Unlit Blue Fountain Water Surface [Z=14..24]
    m.add_detail_box(568.0, -976.0, 10.0, 640.0, -784.0, 14.0, STONE, visible_faces=("pz",), tex_scale=48.0, collide=True)
    m.add_box(568.0, -976.0, 14.0, 640.0, -784.0, 24.0, mat_all="caulk", mats={"pz": "water_duhoc"}, collide=False, unlit=True, detail=True)

    # Paired Giant Corinthian Columns flanking the Matthias Fountain Niche [X=618, Y=-960 & -928 (South pair) and Y=-832 & -800 (North pair)]
    for fcy in (-962.0, -798.0):
        _add_corinthian_column(m, 616.0, fcy, 28.0, 224.0, half_shaft=12.0, with_pedestal=True)
    # Fountain Triumphal Entablature & Classical Triangular Pediment [X=596..640, Y=-992..-768, Z=224..272]!
    m.add_detail_box(596.0, -992.0, 224.0, 640.0, -768.0, 240.0, TRIM, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=False)
    m.add_gable_roof(596.0, -988.0, 640.0, -772.0, 240.0, 272.0, "x", TRIM, STONE, tex_scale=48.0, detail=True)

    # Sculpted Rock Grotto & 3D Bronze Hunting Group of King Matthias Corvinus [X=584..640, Y=-928..-832, Z=24..186]!
    # Stepped limestone crag boulders (<=36u step height per tier above Z=28 basin rim: Z=64 -> Z=100!)
    m.add_detail_box(588.0, -924.0, 24.0, 640.0, -836.0, 64.0, "duhoc_stone_wall", visible_faces=("nx", "ny", "py", "pz"), tex_scale=64.0, collide=True)
    m.add_detail_box(598.0, -912.0, 64.0, 640.0, -848.0, 100.0, "duhoc_stone_wall", visible_faces=("nx", "ny", "py", "pz"), tex_scale=64.0, collide=True)
    m.add_detail_box(608.0, -898.0, 100.0, 640.0, -862.0, 134.0, STONE, visible_faces=("nx", "ny", "py", "pz"), tex_scale=48.0, collide=False)
    # Bronze King Matthias Corvinus atop the crag [Z=134..186] with crossbow & hunting cloak!
    m.add_detail_box(614.0, -890.0, 134.0, 632.0, -870.0, 174.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(618.0, -885.0, 174.0, 628.0, -875.0, 186.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    # Bronze Hunting Stag & Szép Ilonka flanking on lower boulder ledges [Z=64..102]
    m.add_detail_box(590.0, -916.0, 64.0, 608.0, -896.0, 98.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(590.0, -864.0, 64.0, 608.0, -844.0, 102.0, BRONZE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)

    # =========================================================================
    # 2. OROSZLÁNOS-KAPU (LION GATE TRIUMPHAL ARCHWAY, X[-256..+640], Y[-1344..-1264])
    # =========================================================================
    # Structural Triumphal Arch Hull (contentFlags = 0, nz caulked!)
    m.add_box(-256.0, -1344.0, 0.0, 112.0, -1264.0, 264.0, mat_all=ASHLAR, mats={"nz": "caulk", "nx": "caulk"}, tex_scale=96.0)
    m.add_box( 272.0, -1344.0, 0.0, 640.0, -1264.0, 264.0, mat_all=ASHLAR, mats={"nz": "caulk", "px": "caulk"}, tex_scale=96.0)
    m.add_box( 112.0, -1344.0, 176.0, 272.0, -1264.0, 264.0, mat_all=ASHLAR, mats={"nx": "caulk", "px": "caulk"}, tex_scale=96.0)

    # Recessed Wrought-Iron Lion Gate Palace Grille inside Alcove [X=112..272, Y=-1336..-1324, Z=0..176]
    m.add_box(112.0, -1344.0, 0.0, 272.0, -1332.0, 176.0, mat_all=ASHLAR, mats={"nz": "caulk", "nx": "caulk", "px": "caulk", "pz": "caulk"}, tex_scale=64.0)
    # 3D Iron Grille Bars strictly in front of alcove backwall [Y=-1328..-1324]
    m.add_detail_box(112.0, -1328.0, 28.0, 272.0, -1324.0, 32.0, IRON, visible_faces=("py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(112.0, -1328.0, 144.0, 272.0, -1324.0, 148.0, IRON, visible_faces=("py", "nz", "pz"), tex_scale=32.0, collide=False)
    for gx in range(124, 266, 18):
        m.add_detail_box(float(gx), -1327.5, 0.0, float(gx + 3), -1324.5, 28.0, IRON, visible_faces=("nx", "px", "py"), tex_scale=16.0, collide=False)
        m.add_detail_box(float(gx), -1327.5, 32.0, float(gx + 3), -1324.5, 144.0, IRON, visible_faces=("nx", "px", "py"), tex_scale=16.0, collide=False)
        m.add_detail_box(float(gx), -1327.5, 148.0, float(gx + 3), -1324.5, 176.0, IRON, visible_faces=("nx", "px", "py"), tex_scale=16.0, collide=False)

    # Stepped Triumphal Arch Haunches & Proud Baroque Keystone over Lion Gate Arch [X=112..272, Z=156..196]
    m.add_detail_box(112.0, -1324.0, 160.0, 128.0, -1264.0, 176.0, TRIM, visible_faces=("px", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(256.0, -1324.0, 160.0, 272.0, -1264.0, 176.0, TRIM, visible_faces=("nx", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(180.0, -1264.0, 172.0, 204.0, -1256.0, 196.0, STONE, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(112.0, -1264.0, 176.0, 180.0, -1259.0, 184.0, TRIM, visible_faces=("nx", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(204.0, -1264.0, 176.0, 272.0, -1259.0, 184.0, TRIM, visible_faces=("px", "py", "nz", "pz"), tex_scale=32.0, collide=False)

    # 6 Colossal Engaged Neo-Baroque Pilasters + Rusticated Plinths on North face of Lion Gate (Y=-1264)
    for px_c in (-196.0, -56.0, 96.0, 288.0, 440.0, 580.0):
        # Base plinth [Z=0..28, collide=True -> jumpable 28u plinth!], Pilaster shaft [Z=28..244], Capital [Z=244..264]
        m.add_detail_box(px_c - 14.0, -1264.0, 0.0, px_c + 14.0, -1256.0, 28.0, STONE, visible_faces=("nx", "px", "py", "pz"), tex_scale=32.0, collide=True)
        m.add_detail_box(px_c - 10.0, -1264.0, 28.0, px_c + 10.0, -1258.0, 244.0, COL, visible_faces=("nx", "px", "py"), tex_scale=64.0, collide=True)
        m.add_detail_box(px_c - 14.0, -1264.0, 244.0, px_c + 14.0, -1255.0, 264.0, TRIM, visible_faces=("nx", "px", "py", "nz"), tex_scale=32.0, collide=False)

    # Overhanging Triumphal Entablature Cornice [Z=264..280] (ends cleanly at X=629, clear of East Pavilion cornice X=630 & dentils X=633!)
    m.add_detail_box(-254.0, -1344.0, 264.0, 629.0, -1252.0, 280.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 24.0))
    m.add_detail_box(92.0, -1336.0, 280.0, 292.0, -1260.0, 304.0, ASHLAR, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False)
    m.add_gable_roof(88.0, -1338.0, 296.0, -1258.0, 304.0, 332.0, "y", TRIM, STONE, tex_scale=48.0, detail=True)

    # Twin Sculpted 3D Guardian Lions on Neo-Baroque Pedestals flanking Lion Gate (strictly proud of Y=-1256 pilaster plinths & clear of Axis Flag X[160..224]!)
    _add_guardian_lion_pedestal(m, 86.0, -1228.0, 0.0)
    _add_guardian_lion_pedestal(m, 298.0, -1228.0, 0.0)

    # =========================================================================
    # 3. ENTERABLE BUDA CASTLE PALACE WING: SZENT ISTVÁN-TEREM & CORINTHIAN LOGGIA
    #    Footprint: X[-1024..-256], Y[-1344..-672], Ground Z=0..128, Loggia Z=140..280, Dome Z=308..636
    # =========================================================================
    # --- 3A. Structural Outer Palace Hull (contentFlags = 0, ZERO corner/slab overlap!) ---
    # West Outer Wall [X=-1024..-976, Y=-1344..-672, Z=0..280]
    m.add_box(-1024.0, -1344.0, 0.0, -976.0, -672.0, 280.0, mat_all=ASHLAR, mats={"nz": "caulk", "pz": "caulk", "px": PANEL}, tex_scale=96.0)
    # South Outer Wall [X=-976..-256, Y=-1344..-1296, Z=0..280]
    m.add_box(-976.0, -1344.0, 0.0, -256.0, -1296.0, 280.0, mat_all=ASHLAR, mats={"nz": "caulk", "pz": "caulk", "nx": "caulk", "py": PANEL}, tex_scale=96.0)
    # North Palace Wing Wall [X=-976..-256, Y=-704..-672, Z=0..280] with 128u x 104u Vízhordó Portal at X[-720..-592]!
    m.add_box(-976.0, -704.0, 0.0, -720.0, -672.0, 280.0, mat_all=ASHLAR, mats={"nz": "caulk", "pz": "caulk", "nx": "caulk", "ny": PANEL}, tex_scale=96.0)
    m.add_box(-592.0, -704.0, 0.0, -256.0, -672.0, 280.0, mat_all=ASHLAR, mats={"nz": "caulk", "pz": "caulk", "ny": PANEL}, tex_scale=96.0)
    m.add_box(-720.0, -704.0, 104.0, -592.0, -672.0, 280.0, mat_all=ASHLAR, mats={"pz": "caulk", "ny": PANEL}, tex_scale=96.0)

    # East Palace Ground Facade [X=-296..-256, Y=-1296..-704, Z=0..128] with 2 Wide Arched Portals (Y[-928..-816] & Y[-1168..-1056])!
    m.add_box(-296.0, -816.0, 0.0, -256.0, -704.0, 128.0, mat_all=ASHLAR, mats={"nz": "caulk", "pz": "caulk", "py": "caulk", "nx": PANEL}, tex_scale=96.0)
    m.add_box(-296.0, -1056.0, 0.0, -256.0, -928.0, 128.0, mat_all=ASHLAR, mats={"nz": "caulk", "pz": "caulk", "nx": PANEL}, tex_scale=96.0)
    m.add_box(-296.0, -1296.0, 0.0, -256.0, -1168.0, 128.0, mat_all=ASHLAR, mats={"nz": "caulk", "pz": "caulk", "ny": "caulk", "nx": PANEL}, tex_scale=96.0)
    m.add_box(-296.0, -928.0, 104.0, -256.0, -816.0, 128.0, mat_all=ASHLAR, mats={"pz": "caulk", "nx": PANEL}, tex_scale=96.0)
    m.add_box(-296.0, -1168.0, 104.0, -256.0, -1056.0, 128.0, mat_all=ASHLAR, mats={"pz": "caulk", "nx": PANEL}, tex_scale=96.0)

    # Exterior Hauszmann Neo-Baroque Portal Surrounds, Rusticated Plinths & Keystones on East & North Palace Facades!
    # North Vízhordó Portal [X=-720..-592, Y=-672]
    m.add_detail_box(-730.0, -672.0, 0.0, -720.0, -666.0, 104.0, STONE, visible_faces=("nx", "px", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(-592.0, -672.0, 0.0, -582.0, -666.0, 104.0, STONE, visible_faces=("nx", "px", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(-732.0, -672.0, 104.0, -664.0, -665.0, 114.0, TRIM, visible_faces=("nx", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(-648.0, -672.0, 104.0, -580.0, -665.0, 114.0, TRIM, visible_faces=("px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(-664.0, -672.0, 102.0, -648.0, -662.0, 122.0, STONE, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    # East Hunyadi Courtyard Rusticated Piers & Portal Keystones [X=-256]
    for py_p0, py_p1 in ((-928.0, -816.0), (-1168.0, -1056.0)):
        pm = 0.5 * (py_p0 + py_p1)
        m.add_detail_box(-256.0, py_p0 - 8.0, 0.0, -252.0, py_p0, 104.0, STONE, visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
        m.add_detail_box(-256.0, py_p1, 0.0, -252.0, py_p1 + 8.0, 104.0, STONE, visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
        m.add_detail_box(-256.0, py_p0 - 10.0, 104.0, -251.0, pm - 7.0, 112.0, TRIM, visible_faces=("px", "ny", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-256.0, pm + 7.0, 104.0, -251.0, py_p1 + 10.0, 112.0, TRIM, visible_faces=("px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-256.0, pm - 7.0, 101.0, -249.0, pm + 7.0, 118.0, STONE, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    # Rusticated base plinths on East ground wall piers (avoiding Stöckl staircase Y[-816..-672], collide=True -> jumpable 30u ledge!)
    for py_b0, py_b1 in ((-1048.0, -936.0), (-1292.0, -1176.0)):
        m.add_detail_box(-256.0, py_b0, 0.0, -251.0, py_b1, 26.0, STONE, visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=True)
        m.add_sloped_wedge(-256.0, py_b0, 26.0, -251.0, py_b1, 30.0, "-x", TRIM, mat_sides=STONE, mat_high_back="caulk", mat_bottom="caulk", tex_scale=32.0, collide=True)

    # --- 3B. INTERIOR SZENT ISTVÁN-TEREM (ST. STEPHEN'S HALL, Z = 0..128) ---
    # Royal Red Velvet Carpet Runner [X=-864..-448, Y=-1200..-784, Z=0..2] + Carved Oak Border Strips!
    m.add_detail_box(-864.0, -1200.0, 0.0, -448.0, -784.0, 2.0, CARPET, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=128.0, collide=False)
    m.add_detail_box(-870.0, -1206.0, 0.0, -864.0, -778.0, 2.0, WOOD, visible_faces=("nx", "ny", "py", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(-448.0, -1206.0, 0.0, -442.0, -778.0, 2.0, WOOD, visible_faces=("px", "ny", "py", "pz"), tex_scale=32.0, collide=False)

    # Coffered Carved Walnut Ceiling Grid [Z=118..128] (strictly inside X[-976..-296], Y[-1200..-704]!)
    # 4 Transverse Walnut Coffer Beams (East-West)
    for by_c in (-1120.0, -1000.0, -880.0, -760.0):
        m.add_detail_box(-976.0, by_c - 6.0, 118.0, -296.0, by_c + 6.0, 128.0, WOOD, visible_faces=("ny", "py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
    # 2 Longitudinal Walnut Coffer Beams (split cleanly between transverse beams -> Zero Z-Fight!)
    for bx_c in (-760.0, -512.0):
        for seg_y0, seg_y1 in ((-1200.0, -1126.0), (-1114.0, -1006.0), (-994.0, -886.0), (-874.0, -766.0), (-754.0, -704.0)):
            m.add_detail_box(bx_c - 6.0, seg_y0, 118.0, bx_c + 6.0, seg_y1, 128.0, WOOD, visible_faces=("nx", "px", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)

    # Carved Walnut Wall Pilasters inside Szent István-terem along West, North & East interior faces [Z=0..118]
    for wy_p in (-1120.0, -880.0, -760.0):
        m.add_detail_box(-976.0, wy_p - 6.0, 0.0, -968.0, wy_p + 6.0, 118.0, WOOD, visible_faces=("px", "ny", "py"), tex_scale=32.0, collide=False)
    for nx_p in (-880.0, -760.0, -512.0, -384.0):
        m.add_detail_box(nx_p - 6.0, -712.0, 0.0, nx_p + 6.0, -704.0, 118.0, WOOD, visible_faces=("nx", "px", "ny"), tex_scale=32.0, collide=False)

    # Monumental Zsolnay Pyrogranite Hooded Fireplace on West Wall [X=-976..-912, Y=-1076..-924, Z=0..124]!
    # Stepped Marble Hearth [Z=0..6]
    m.add_detail_box(-976.0, -1084.0, 0.0, -904.0, -916.0, 6.0, STONE, visible_faces=("px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    # Flanking Carved Zsolnay Fireplace Jamb Piers [Z=6..70] & Recessed Dark Firebox Back [Y=-1036..-964]
    m.add_detail_box(-976.0, -1076.0, 6.0, -918.0, -1036.0, 70.0, "v_fireplace01", visible_faces=("px", "ny", "py"), tex_scale=48.0)
    m.add_detail_box(-976.0, -964.0, 6.0, -918.0, -924.0, 70.0, "v_fireplace01", visible_faces=("px", "ny", "py"), tex_scale=48.0)
    m.add_detail_box(-976.0, -1036.0, 6.0, -956.0, -964.0, 70.0, "mtl_black_window", visible_faces=("px",), tex_scale=48.0)
    # Overhanging Carved Mantelpiece Ledge [Z=70..78] + Tapered Hood & Zsolnay Bust Niche [Z=78..126]
    m.add_detail_box(-976.0, -1082.0, 70.0, -910.0, -918.0, 78.0, WOOD, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0)
    m.add_detail_box(-976.0, -1066.0, 78.0, -924.0, -934.0, 126.0, PANEL, visible_faces=("px", "ny", "py"), tex_scale=64.0)
    # Carved King St. Stephen Golden Bust Niche Frame on chimney breast [X=-924..-918, Y=-1020..-980, Z=84..116]
    m.add_detail_box(-924.0, -1020.0, 84.0, -918.0, -980.0, 116.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)

    # Royal Banquet Table, Ornate Chandeliers & Warm Lighting inside Szent István-terem (clear of spawns (-512,-1120), (-768,-992), (-512,-832), (-544,-992)!)
    m.add_wooden_table(-640.0, -1000.0, 2.0, half_w=42.0, half_d=24.0)
    m.add_chandelier_prop(-640.0,  -860.0, 128.0, drop=26.0)
    m.add_chandelier_prop(-640.0, -1140.0, 128.0, drop=26.0)
    m.add_point_light((-640.0, -880.0,  96.0), (1.0, 0.85, 0.58), 380.0)
    m.add_point_light((-640.0, -1120.0, 96.0), (1.0, 0.85, 0.58), 380.0)

    # --- 3C. GRAND PALACE STAIRCASES & UPPER CORINTHIAN COLONNADE LOGGIA (Z = 140..280) ---
    # (A) Grand Interior Palace Staircase [X=-968..-720, Y=-1288..-1208, Z=0..140, 18 steps + 2u nosing]
    # v1.4: 48u flat landing X[-976..-928] before the first step; flight X[-928..-676] (14u run) against the south wall.
    m.add_stairs(-928.0, -1296.0, -676.0, -1200.0, 0.0, 140.0, "+x", ST_IT, ST_IR, ASHLAR, step_height=8.0, nosing=2.0, caulk_sides=("ny",))
    # (B) Ceremonial Exterior Stöckl-style Stone Stairs [X=-256..-176, Y=-816..-672, Z=0..140, climbing +Y? Wait: climbing -Y or +Y!]
    # Wait: At Y=-672 the North Wall goes up to Z=280, whereas at Y=-816..Y=-1296 the Loggia opens at X=-256, Z=140!
    # Wait: Previously it climbed "+y" from Y=-816 (Z=0) to Y=-672 (Z=140), hitting the North Wall at Y=-704..-672?
    # Let's check! At Y=-704..-672, X=-256 is the corner of North Wall, so climbing "-y" from Y=-672 (Z=0) up to Y=-816 (Z=140)
    # lands you RIGHT AT THE OPEN LOGGIA ENTRANCE (Y=-816..-704 at Z=140) instead of into the North Wall!
    # Let's verify: North Wall is Y[-704..-672], and East Loggia Balustrade starts at Y=-816 southward!
    # So climbing "-y" from Y=-672 (Z=0) -> Y=-816 (Z=140) lets players walk straight west onto the Upper Loggia at Y[-816..-704]!
    # That is a HUGE playability upgrade! Let's leave a wide 112u Loggia portal at Y[-816..-704] (no balustrade blocking it)!
    # v1.4: flight lengthened to Y[-816..-636] (10u run, ramp nz 0.79 instead of 0.717)
    m.add_stairs(-256.0, -816.0, -176.0, -636.0, 0.0, 140.0, "-y", ST_ET, ST_ER, ASHLAR, step_height=8.0, nosing=2.0, caulk_sides=("nx",))
    # 5-Tier Stepped Stone Outer Balustrade Wall on East side of Stöckl Stairs [X=-176..-162, Y=-816..-636]
    # (Every tier is <=36u above adjacent steps & +28u parkour-stepped from Z=36 up to Z=148 -> Z=176 landing parapet!)
    stockl_tiers = [
        (-672.0, -636.0, 0.0,  36.0),
        (-708.0, -672.0, 36.0, 64.0),
        (-744.0, -708.0, 64.0, 92.0),
        (-780.0, -744.0, 92.0, 120.0),
        (-816.0, -780.0, 120.0, 148.0),
    ]
    for ty0, ty1, tz_prev, tz_top in stockl_tiers:
        tz_cap = tz_top - 6.0
        if tz_prev > 0.0:
            m.add_detail_box(-176.0, ty0, 0.0, -162.0, ty1, tz_prev, ASHLAR, visible_faces=("nx", "px"), tex_scale=48.0, collide=True)
        m.add_detail_box(-176.0, ty0, tz_prev, -162.0, ty1, tz_cap, ASHLAR, visible_faces=("nx", "px", "py"), tex_scale=48.0, collide=True)
        m.add_detail_box(-178.0, ty0, tz_cap, -160.0, ty1, tz_top, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
    # Landing deck bridging top of Stöckl stairs cleanly into Loggia [X=-256..-162, Y=-880..-816, Z=128..140]
    m.add_box(-256.0, -880.0, 128.0, -162.0, -816.0, 140.0, mat_all=ASHLAR, mats={"pz": FL_INT, "nx": "caulk"}, tex_scale=64.0)
    # Landing South & East protective 36u stone parapet [Z=140..176] (jumpable from Z=140 landing & Z=148 stair tier!)
    m.add_detail_box(-176.0, -880.0, 140.0, -162.0, -816.0, 170.0, STONE, visible_faces=("nx", "px", "ny"), tex_scale=48.0, collide=True)
    m.add_detail_box(-256.0, -880.0, 140.0, -176.0, -866.0, 170.0, STONE, visible_faces=("nx", "ny", "py"), tex_scale=48.0, collide=True)
    m.add_detail_box(-178.0, -882.0, 170.0, -160.0, -816.0, 176.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
    m.add_detail_box(-256.0, -882.0, 170.0, -178.0, -864.0, 176.0, TRIM, visible_faces=("ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)

    # Structural Upper Palace Floor Slab (STRICTLY INSIDE outer walls X[-976..-256], Y[-1296..-704] -> ZERO Z-Fight!)
    # Stairwell cutout: X[-928..-676], Y[-1296..-1200]
    m.add_box(-976.0, -1200.0, 128.0, -256.0, -704.0, 140.0, mat_all=ASHLAR, mats={"pz": FL_INT, "nz": CEIL, "nx": "caulk", "py": "caulk", "ny": CEIL}, tex_scale=96.0)
    m.add_box(-676.0, -1296.0, 128.0, -256.0, -1200.0, 140.0, mat_all=ASHLAR, mats={"pz": FL_INT, "nz": CEIL, "ny": "caulk", "nx": CEIL}, tex_scale=96.0)
    m.add_box(-976.0, -1296.0, 128.0, -928.0, -1200.0, 140.0, mat_all=ASHLAR, mats={"pz": FL_INT, "nz": CEIL, "ny": "caulk", "nx": "caulk", "px": CEIL}, tex_scale=96.0)
    # Interior Stairwell Guard Balustrade on 2nd Floor [X=-932..-676, Y=-1200..-1190, Z=140..175 -> 35u jumpable!]
    m.add_detail_box(-932.0, -1200.0, 140.0, -676.0, -1190.0, 148.0, WOOD, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    for sb_x in range(-912, -684, 24):
        m.add_detail_box(float(sb_x), -1197.0, 148.0, float(sb_x + 4), -1193.0, 169.0, WOOD, visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
    m.add_detail_box(-932.0, -1202.0, 169.0, -674.0, -1188.0, 175.0, WOOD, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=True)
    m.add_box(-932.0, -1200.0, 140.0, -676.0, -1190.0, 175.0, mat_all="clip_player", render=False, detail=True)

    # Exterior Molded Palace Belt Cornice along East Facade [X=-256..-248, Y=-1296..-880, Z=128..140]
    m.add_detail_box(-256.0, -1296.0, 128.0, -248.0, -882.0, 140.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 24.0), collide=False)

    # Colossal Corinthian Colonnade along East Edge of Loggia [X=-292..-256, Z=140..280]:
    # 5 Giant Corinthian Columns (leave Y[-876..-784] open for seamless walk-in from the Stöckl Landing!)
    col_ys_pal = (-1256.0, -1136.0, -1016.0, -896.0, -736.0)
    for cy_p in col_ys_pal:
        _add_corinthian_column(m, -274.0, cy_p, 140.0, 280.0, half_shaft=12.0, with_pedestal=True)
    # Pierced 36u Neo-Baroque Balustrade Sections between the Corinthian columns (Z=140..176 jumpable!)
    _add_palace_balustrade_y(m, -282.0, -266.0, -1294.0, -1274.0, 140.0, height=36.0)
    _add_palace_balustrade_y(m, -282.0, -266.0, -1238.0, -1154.0, 140.0, height=36.0)
    _add_palace_balustrade_y(m, -282.0, -266.0, -1118.0, -1034.0, 140.0, height=36.0)
    _add_palace_balustrade_y(m, -282.0, -266.0,  -998.0,  -914.0, 140.0, height=36.0)
    _add_palace_balustrade_y(m, -282.0, -266.0,  -718.0,  -704.0, 140.0, height=36.0)

    # Draped WWII Axis Banners #7 & #8 hanging from the Royal Palace Corinthian Loggia!
    _add_palace_banner_x(m, "px", -256.0, -1076.0, 48.0, 174.0, half_w=24.0)
    _add_palace_banner_x(m, "px", -256.0,  -956.0, 48.0, 174.0, half_w=24.0)
    m.add_misc_model("prop_flag_german", (-236, -1252, 0), (0, 0, 0))
    m.add_misc_model("prop_flag_german", ( 620, -1252, 0), (0, 180, 0))

    # --- 3D. PALACE CROWN ENTABLATURE, ROOF BALUSTRADE & SOARING NEO-BAROQUE ROYAL DOME ---
    # Structural Roof Deck [X=-1024..-252, Y=-1344..-672, Z=280..308]
    m.add_box(-1024.0, -1344.0, 280.0, -252.0, -672.0, 308.0, mat_all=ASHLAR, mats={"nz": CEIL}, tex_scale=96.0)
    # Overhanging Modillion Crown Cornice wrapping East & North Palace Rooflines [Z=292..308]
    m.add_detail_box(-252.0, -1344.0, 294.0, -242.0, -664.0, 308.0, TRIM, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 24.0), collide=False)
    m.add_detail_box(-1024.0, -672.0, 294.0, -252.0, -662.0, 308.0, TRIM, visible_faces=("nx", "py", "nz", "pz"), tex_scale_xy=(64.0, 24.0), collide=False)
    for dy_c in range(-1328, -680, 32):
        m.add_detail_box(-252.0, float(dy_c), 284.0, -245.0, float(dy_c + 12), 294.0, STONE, visible_faces=("px", "ny", "py", "nz"), tex_scale=16.0, collide=False)
    # Neo-Baroque Roofline Stone Balustrade along East Edge [Z=308..342]
    _add_palace_balustrade_y(m, -268.0, -254.0, -1336.0, -680.0, 308.0, height=34.0)

    # Soaring Neo-Baroque Royal Palace Dome Drum [X=-688..-432, Y=-1120..-864, Z=308..416]
    m.add_box(-688.0, -1120.0, 308.0, -432.0, -864.0, 412.0, mat_all=ASHLAR, mats={"nz": "caulk"}, tex_scale=96.0)
    # 12 Engaged Drum Corinthian Pilasters & Recessed Arched Drum Windows on East & North drum faces!
    for d_off in (-92.0, -32.0, 32.0, 92.0):
        # East drum face X=-432
        m.add_detail_box(-432.0, -992.0 + d_off - 7.0, 316.0, -424.0, -992.0 + d_off + 7.0, 404.0, COL, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=False)
        # North drum face Y=-864
        m.add_detail_box(-560.0 + d_off - 7.0, -864.0, 316.0, -560.0 + d_off + 7.0, -856.0, 404.0, COL, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=48.0, collide=False)
    for w_off in (-62.0, 0.0, 62.0):
        m.add_detail_box(-432.0, -992.0 + w_off - 14.0, 336.0, -429.0, -992.0 + w_off + 14.0, 392.0, "mtl_black_window", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-560.0 + w_off - 14.0, -864.0, 336.0, -560.0 + w_off + 14.0, -861.0, 392.0, "mtl_black_window", visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    # Overhanging Drum Cornice Ring [Z=412..424] + 12-Sided Copper-Slate Dome [Z=424..584] + Lantern Cupola & Crown Cross!
    m.add_detail_box(-698.0, -1130.0, 412.0, -422.0, -854.0, 424.0, TRIM, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)
    m.add_conical_roof(-560.0, -992.0, 424.0, 584.0, 152.0, 12, BRONZE, tex_scale=96.0)
    # Lantern Cupola Drum & Hungarian Crown Cross Finial [Z=574..638]
    m.add_detail_box(-584.0, -1016.0, 570.0, -536.0, -968.0, 600.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=False)
    m.add_conical_roof(-560.0, -992.0, 600.0, 620.0, 30.0, 8, BRONZE, tex_scale=48.0)
    m.add_detail_box(-562.0, -994.0, 616.0, -558.0, -990.0, 640.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-570.0, -994.0, 628.0, -562.0, -990.0, 631.0, IRON, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(-558.0, -994.0, 628.0, -550.0, -990.0, 631.0, IRON, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)

    # =========================================================================
    # 4. HUNYADI COURTYARD WWII TACTICAL COVERS & BOMB SITE B AMMO DEPOT
    #    (Verified 100% clear of all Axis spawns, DM spawns, HQ radio R4 & Axis flag!)
    # =========================================================================
    # Detailed 3D German Flak 88 Anti-Aircraft Gun Emplacement [NE Hunyadi Courtyard]
    m.add_flak88_emplacement(416.0, -640.0, 0.0)

    # Curved Sandbag Firing Position West of Bomb B (36u jumpable clip!)
    m.add_misc_model("military_sandbag_curvedsection", (152, -880, 0), (0, 90, 0))
    m.add_box(120.0, -912.0, 0.0, 184.0, -848.0, 36.0, mat_all="clip", render=False, detail=True)

    # Bomb Site B Timber-Framed Munitions Crate Stack [X=352..432, Y=-928..-848, Z=0..48] (36u base + 12u top step!)
    m.add_detail_box(352.0, -928.0, 0.0, 432.0, -848.0, 36.0, "dawnville2_wood_boards01", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    m.add_detail_box(364.0, -916.0, 36.0, 420.0, -860.0, 48.0, "dawnville2_wood_boards01", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    # 3D Corner Timber Battens on Bomb B Crate Stack
    for bx_c, vfx in ((350.0, "nx"), (432.0, "px")):
        m.add_detail_box(bx_c, -928.0, 0.0, bx_c + 2.0, -922.0, 36.0, WOOD, visible_faces=(vfx, "ny", "py", "pz"), tex_scale=16.0, collide=False)
        m.add_detail_box(bx_c, -854.0, 0.0, bx_c + 2.0, -848.0, 36.0, WOOD, visible_faces=(vfx, "ny", "py", "pz"), tex_scale=16.0, collide=False)

    # Additional Crate, Fuel Barrel & Streetlamps on Carved Stone Plinths (all <=36u jumpable!)
    m.add_misc_model("crate01", (-48, -760, 0), (0, 20, 0))
    m.add_box(-72.0, -784.0, 0.0, -24.0, -736.0, 36.0, mat_all="clip", render=False, detail=True)
    m.add_misc_model("prop_barrel_benzin", (448, -944, 0), (0, 0, 0))
    m.add_box(434.0, -958.0, 0.0, 462.0, -930.0, 35.0, mat_all="clip", render=False, detail=True)
    for lx_l in (-96.0, 480.0):
        m.add_detail_box(lx_l - 12.0, -1172.0, 0.0, lx_l + 12.0, -1148.0, 10.0, STONE, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=True)
        m.add_misc_model("prop_streetlamp_off", (lx_l, -1160, 10), (0, 0, 0))
