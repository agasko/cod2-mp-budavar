#!/usr/bin/python3
"""
Sector 1 High-Detail ("Lego-Level") Micro-Architecture Module for mp_budavar (CoD2 1.3)
Spatial Scope: X in [-1024..+576], Y in [-440..+384], Z in [0..+368]
  - Central Tárnok utca Cobblestone Street, Raised 6u Flagstone Sidewalks & Individual 7u Cut Curbstones
  - Enterable 2-Story Baroque Burgher House ("Ruszwurm / Arany Sas Patika"):
      * Structural 32u sealing hull (content flag 0)
      * Recessed 12-16u doorways & windows, stone sills on corbels, jambs, lintels, keystones & 3D louvered wood shutters
      * 24u stone plinth + 4u sloped drip molding, 3-tier mid-floor belt cornice, eave dentil frieze & exposed oak rafter tails
      * Alternating corner stone quoins, 2 Baroque brick chimneys with terracotta pots, rainwater downspouts with iron clamps
      * Cantilevered North & South walkable balconies on 3-tier stone corbels + individual 2u wrought-iron balusters + banner poles
      * Full interior micro-detailing: oak ceiling beams, wood wainscoting, paneled pharmacy/café counter, 16-step nosing stairs + balusters, 2nd-floor fireplace
  - Western Baroque Townhouse Row (3 distinct stepped-height Buda houses W1, W2, W3 with full 3D facade relief)
  - Battle-scarred broken stone barricade wall, timber wall-shoring buttresses, framed 1943 Hungarian posters & enamel street sign
All decorative micro-brushes carry CoD2 detail flag 134217728 and 'caulk' on unseen touching faces (Zero Z-Fighting).
"""

from d3dbsp_compiler import CoD2MapBuilder


def _add_louvered_shutter_x(
    m: CoD2MapBuilder,
    face_dir: str,  # 'px' (mounted on East-facing wall) or 'nx' (mounted on West-facing wall)
    x_wall: float,
    y0: float, y1: float,
    z0: float, z1: float,
    mat_wood: str = "duhoc_wood_beam1",
):
    """Builds a 3D wooden shutter (frame stiles/rails + 5 horizontal louver slats) offset 1u off wall."""
    # Place shutter cleanly 1u off the plaster wall (2u frame thickness, 1u protruding louver blades)
    if face_dir == "px":
        xf0, xf1 = x_wall + 1.0, x_wall + 3.0
        xl0, xl1 = x_wall + 3.0, x_wall + 4.0
        v_frame = ("px", "nx", "ny", "py", "nz", "pz")
        v_slat  = ("px", "ny", "py", "nz", "pz")
    else:
        xf0, xf1 = x_wall - 3.0, x_wall - 1.0
        xl0, xl1 = x_wall - 4.0, x_wall - 3.0
        v_frame = ("nx", "px", "ny", "py", "nz", "pz")
        v_slat  = ("nx", "ny", "py", "nz", "pz")

    stile = 3.0
    rail  = 3.0
    # Left & right vertical stiles
    m.add_detail_box(xf0, y0, z0, xf1, y0 + stile, z1, mat_wood, visible_faces=v_frame, tex_scale_xy=(32.0, 64.0), collide=False)
    m.add_detail_box(xf0, y1 - stile, z0, xf1, y1, z1, mat_wood, visible_faces=v_frame, tex_scale_xy=(32.0, 64.0), collide=False)
    # Bottom, middle & top rails (strictly between stiles: y0+stile .. y1-stile)
    ym0, ym1 = y0 + stile, y1 - stile
    if ym1 > ym0:
        m.add_detail_box(xf0, ym0, z0, xf1, ym1, z0 + rail, mat_wood, visible_faces=("px", "nx", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)
        m.add_detail_box(xf0, ym0, z1 - rail, xf1, ym1, z1, mat_wood, visible_faces=("px", "nx", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)
        z_mid = round(0.5 * (z0 + z1))
        m.add_detail_box(xf0, ym0, z_mid - 1.0, xf1, ym1, z_mid + 1.0, mat_wood, visible_faces=("px", "nx", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)
        # Backing panel inside shutter frame
        m.add_detail_box(xf0, ym0, z0 + rail, xf1, ym1, z_mid - 1.0, mat_wood, visible_faces=("px", "nx"), tex_scale=32.0, collide=False)
        m.add_detail_box(xf0, ym0, z_mid + 1.0, xf1, ym1, z1 - rail, mat_wood, visible_faces=("px", "nx"), tex_scale=32.0, collide=False)
        # Individual 1u protruding horizontal louver slats
        for sz in (z0 + 6.0, z0 + 12.0, z0 + 18.0, z_mid + 5.0, z_mid + 11.0, z_mid + 17.0):
            if sz + 2.0 < z1 - rail and abs(sz - z_mid) > 2.5:
                m.add_detail_box(xl0, ym0, sz, xl1, ym1, sz + 2.0, mat_wood, visible_faces=v_slat, tex_scale_xy=(64.0, 16.0), collide=False)


def _add_louvered_shutter_y(
    m: CoD2MapBuilder,
    face_dir: str,  # 'py' (North-facing) or 'ny' (South-facing)
    y_wall: float,
    x0: float, x1: float,
    z0: float, z1: float,
    mat_wood: str = "duhoc_wood_beam1",
):
    if face_dir == "py":
        yf0, yf1 = y_wall + 1.0, y_wall + 3.0
        yl0, yl1 = y_wall + 3.0, y_wall + 4.0
        v_slat = ("py", "nx", "px", "nz", "pz")
    else:
        yf0, yf1 = y_wall - 3.0, y_wall - 1.0
        yl0, yl1 = y_wall - 4.0, y_wall - 3.0
        v_slat = ("ny", "nx", "px", "nz", "pz")

    stile = 3.0
    rail  = 3.0
    m.add_detail_box(x0, yf0, z0, x0 + stile, yf1, z1, mat_wood, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(32.0, 64.0), collide=False)
    m.add_detail_box(x1 - stile, yf0, z0, x1, yf1, z1, mat_wood, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale_xy=(32.0, 64.0), collide=False)
    xm0, xm1 = x0 + stile, x1 - stile
    if xm1 > xm0:
        m.add_detail_box(xm0, yf0, z0, xm1, yf1, z0 + rail, mat_wood, visible_faces=("ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)
        m.add_detail_box(xm0, yf0, z1 - rail, xm1, yf1, z1, mat_wood, visible_faces=("ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)
        z_mid = round(0.5 * (z0 + z1))
        m.add_detail_box(xm0, yf0, z_mid - 1.0, xm1, yf1, z_mid + 1.0, mat_wood, visible_faces=("ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)
        m.add_detail_box(xm0, yf0, z0 + rail, xm1, yf1, z_mid - 1.0, mat_wood, visible_faces=("ny", "py"), tex_scale=32.0, collide=False)
        m.add_detail_box(xm0, yf0, z_mid + 1.0, xm1, yf1, z1 - rail, mat_wood, visible_faces=("ny", "py"), tex_scale=32.0, collide=False)
        for sz in (z0 + 6.0, z0 + 12.0, z0 + 18.0, z_mid + 5.0, z_mid + 11.0):
            if sz + 2.0 < z1 - rail and abs(sz - z_mid) > 2.5:
                m.add_detail_box(xm0, yl0, sz, xm1, yl1, sz + 2.0, mat_wood, visible_faces=v_slat, tex_scale_xy=(64.0, 16.0), collide=False)


def _add_recessed_window_x(
    m: CoD2MapBuilder,
    face_dir: str,       # 'px' (East facade, x_ext > x_int) or 'nx' (West facade, x_ext < x_int)
    x_ext: float,        # Exterior structural wall plane
    y0: float, y1: float,
    z0: float, z1: float,
    open_combat: bool = False,
    with_shutters: bool = True,
    mat_stone: str = "budavar_soskut_stone",
    mat_wood: str = "duhoc_wood_beam1",
    mat_glass: str = "dawnville2_windowframe01",
):
    """
    Constructs a full Baroque recessed window assembly on an X-normal wall:
    - 4u protruding windowsill + 2 carved stone corbel brackets
    - 2u protruding / 12u recessed stone jambs
    - 3u protruding stone lintel + 5u protruding center keystone + upper drip cap
    - 12u-recessed wooden window frame + mullions (+ glass if not open_combat)
    - Optional flanking 3D louvered wooden shutters
    """
    jamb_w = 6.0
    sill_ext = 5.0
    recess = 12.0

    if face_dir == "px":
        xs0, xs1 = x_ext, x_ext + sill_ext
        xr0, xr1 = x_ext - recess, x_ext
        xc0, xc1 = x_ext, x_ext + 4.0
        xj0, xj1 = x_ext, x_ext + 2.0
        xl0, xl1 = x_ext, x_ext + 3.0
        xk0, xk1 = x_ext + 3.0, x_ext + 5.0
        xf0, xf1 = x_ext - recess - 2.0, x_ext - recess
        xg0, xg1 = x_ext - recess - 4.0, x_ext - recess - 2.0
        v_out = "px"
        vis_ext_box = ("px", "ny", "py", "nz", "pz")
    else:
        xs0, xs1 = x_ext - sill_ext, x_ext
        xr0, xr1 = x_ext, x_ext + recess
        xc0, xc1 = x_ext - 4.0, x_ext
        xj0, xj1 = x_ext - 2.0, x_ext
        xl0, xl1 = x_ext - 3.0, x_ext
        xk0, xk1 = x_ext - 5.0, x_ext - 3.0
        xf0, xf1 = x_ext + recess, x_ext + recess + 2.0
        xg0, xg1 = x_ext + recess + 2.0, x_ext + recess + 4.0
        v_out = "nx"
        vis_ext_box = ("nx", "ny", "py", "nz", "pz")

    # 1. Protruding Exterior Stone Sill (strictly outside x_ext, collide=True) + 2u Reveal Sill Liner inside opening + 2 Corbel Brackets
    m.add_detail_box(xs0, y0 - jamb_w - 2.0, z0 - 4.0, xs1, y1 + jamb_w + 2.0, z0, mat_stone, visible_faces=vis_ext_box, tex_scale_xy=(64.0, 32.0), collide=True)
    m.add_detail_box(xr0, y0, z0, xr1, y1, z0 + 2.0, mat_stone, visible_faces=("pz", v_out), tex_scale_xy=(64.0, 32.0), collide=False)
    m.add_detail_box(xc0, y0 - 2.0, z0 - 10.0, xc1, y0 + 4.0, z0 - 4.0, mat_stone, visible_faces=(v_out, "ny", "py", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(xc0, y1 - 4.0, z0 - 10.0, xc1, y1 + 2.0, z0 - 4.0, mat_stone, visible_faces=(v_out, "ny", "py", "nz"), tex_scale=32.0, collide=False)

    # 2. Left & Right Exterior Stone Jambs (strictly outside x_ext -> zero overlap with wall cheeks!)
    m.add_detail_box(xj0, y0 - jamb_w, z0, xj1, y0, z1, mat_stone, visible_faces=(v_out, "ny", "py"), tex_scale_xy=(32.0, 64.0), collide=False)
    m.add_detail_box(xj0, y1, z0, xj1, y1 + jamb_w, z1, mat_stone, visible_faces=(v_out, "ny", "py"), tex_scale_xy=(32.0, 64.0), collide=False)

    # 3. Molded Stone Lintel (z1 .. z1+8), Center Keystone (ym-5..ym+5, proud by +2u), & Hood Cap (z1+8..z1+10)
    ym = round(0.5 * (y0 + y1))
    m.add_detail_box(xl0, y0 - jamb_w - 2.0, z1, xl1, ym - 5.0, z1 + 8.0, mat_stone, visible_faces=(v_out, "ny", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
    m.add_detail_box(xl0, ym + 5.0, z1, xl1, y1 + jamb_w + 2.0, z1 + 8.0, mat_stone, visible_faces=(v_out, "py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
    ks_x0, ks_x1 = (xl0, xk1) if face_dir == "px" else (xk0, xl1)
    m.add_detail_box(ks_x0, ym - 5.0, z1 - 1.0, ks_x1, ym + 5.0, z1 + 10.0, "budavar_palota_ashlar", visible_faces=(v_out, "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(xl0, y0 - jamb_w - 4.0, z1 + 8.0, ks_x1 if face_dir == "px" else xl1, ym - 5.0, z1 + 10.0, mat_stone, visible_faces=(v_out, "ny", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)
    m.add_detail_box(ks_x0 if face_dir != "px" else xl0, ym + 5.0, z1 + 8.0, ks_x1 if face_dir == "px" else xl1, y1 + jamb_w + 4.0, z1 + 10.0, mat_stone, visible_faces=(v_out, "py", "nz", "pz"), tex_scale_xy=(64.0, 16.0), collide=False)

    # 4. Recessed Wooden Casement Frame (12u inside wall, starting above z0+2 reveal sill liner!)
    fw = 2.0
    zf_b = z0 + 2.0
    m.add_detail_box(xf0, y0, zf_b, xf1, y0 + fw, z1, mat_wood, visible_faces=("px", "nx", "py"), tex_scale=32.0, collide=False)
    m.add_detail_box(xf0, y1 - fw, zf_b, xf1, y1, z1, mat_wood, visible_faces=("px", "nx", "ny"), tex_scale=32.0, collide=False)
    m.add_detail_box(xf0, y0 + fw, zf_b, xf1, y1 - fw, zf_b + fw, mat_wood, visible_faces=("px", "nx", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(xf0, y0 + fw, z1 - fw, xf1, y1 - fw, z1, mat_wood, visible_faces=("px", "nx", "nz"), tex_scale=32.0, collide=False)

    if not open_combat:
        zt = round(z0 + 0.65 * (z1 - z0))
        m.add_detail_box(xf0, ym - 1.0, zf_b + fw, xf1, ym + 1.0, zt - 1.0, mat_wood, visible_faces=("px", "nx", "ny", "py"), tex_scale=32.0, collide=False)
        m.add_detail_box(xf0, y0 + fw, zt - 1.0, xf1, y1 - fw, zt + 1.0, mat_wood, visible_faces=("px", "nx", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(xg0, y0, zf_b, xg1, y1, z1, mat_glass, visible_faces=(v_out,), tex_scale=64.0, collide=True)

    # 5. Flanking 3D Louvered Wooden Shutters
    if with_shutters:
        sh_w = 16.0
        _add_louvered_shutter_x(m, face_dir, x_ext, y0 - jamb_w - sh_w - 1.0, y0 - jamb_w - 1.0, z0, z1, mat_wood)
        _add_louvered_shutter_x(m, face_dir, x_ext, y1 + jamb_w + 1.0, y1 + jamb_w + sh_w + 1.0, z0, z1, mat_wood)


def _add_recessed_window_y(
    m: CoD2MapBuilder,
    face_dir: str,       # 'py' (North facade) or 'ny' (South facade)
    y_ext: float,
    x0: float, x1: float,
    z0: float, z1: float,
    open_combat: bool = False,
    with_shutters: bool = True,
    mat_stone: str = "budavar_soskut_stone",
    mat_wood: str = "duhoc_wood_beam1",
    mat_glass: str = "dawnville2_windowframe01",
):
    jamb_w = 6.0
    sill_ext = 5.0
    recess = 12.0

    if face_dir == "py":
        ys0, ys1 = y_ext, y_ext + sill_ext
        yr0, yr1 = y_ext - recess, y_ext
        yc0, yc1 = y_ext, y_ext + 4.0
        yj0, yj1 = y_ext, y_ext + 2.0
        yl0, yl1 = y_ext, y_ext + 3.0
        yk0, yk1 = y_ext + 3.0, y_ext + 5.0
        yf0, yf1 = y_ext - recess - 2.0, y_ext - recess
        yg0, yg1 = y_ext - recess - 4.0, y_ext - recess - 2.0
        v_out = "py"
        vis_ext_box = ("py", "nx", "px", "nz", "pz")
    else:
        ys0, ys1 = y_ext - sill_ext, y_ext
        yr0, yr1 = y_ext, y_ext + recess
        yc0, yc1 = y_ext - 4.0, y_ext
        yj0, yj1 = y_ext - 2.0, y_ext
        yl0, yl1 = y_ext - 3.0, y_ext
        yk0, yk1 = y_ext - 5.0, y_ext - 3.0
        yf0, yf1 = y_ext + recess, y_ext + recess + 2.0
        yg0, yg1 = y_ext + recess + 2.0, y_ext + recess + 4.0
        v_out = "ny"
        vis_ext_box = ("ny", "nx", "px", "nz", "pz")

    m.add_detail_box(x0 - jamb_w - 2.0, ys0, z0 - 4.0, x1 + jamb_w + 2.0, ys1, z0, mat_stone, visible_faces=vis_ext_box, tex_scale_xy=(64.0, 32.0), collide=True)
    m.add_detail_box(x0, yr0, z0, x1, yr1, z0 + 2.0, mat_stone, visible_faces=("pz", v_out), tex_scale_xy=(64.0, 32.0), collide=False)
    m.add_detail_box(x0 - 2.0, yc0, z0 - 10.0, x0 + 4.0, yc1, z0 - 4.0, mat_stone, visible_faces=(v_out, "nx", "px", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box(x1 - 4.0, yc0, z0 - 10.0, x1 + 2.0, yc1, z0 - 4.0, mat_stone, visible_faces=(v_out, "nx", "px", "nz"), tex_scale=32.0, collide=False)

    m.add_detail_box(x0 - jamb_w, yj0, z0, x0, yj1, z1, mat_stone, visible_faces=(v_out, "nx", "px"), tex_scale_xy=(32.0, 64.0), collide=False)
    m.add_detail_box(x1, yj0, z0, x1 + jamb_w, yj1, z1, mat_stone, visible_faces=(v_out, "nx", "px"), tex_scale_xy=(32.0, 64.0), collide=False)

    xm = round(0.5 * (x0 + x1))
    m.add_detail_box(x0 - jamb_w - 2.0, yl0, z1, xm - 5.0, yl1, z1 + 8.0, mat_stone, visible_faces=(v_out, "nx", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
    m.add_detail_box(xm + 5.0, yl0, z1, x1 + jamb_w + 2.0, yl1, z1 + 8.0, mat_stone, visible_faces=(v_out, "px", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
    ks_y0, ks_y1 = (yl0, yk1) if face_dir == "py" else (yk0, yl1)
    m.add_detail_box(xm - 5.0, ks_y0, z1 - 1.0, xm + 5.0, ks_y1, z1 + 10.0, "budavar_palota_ashlar", visible_faces=(v_out, "nx", "px", "nz", "pz"), tex_scale=32.0, collide=False)

    fw = 2.0
    zf_b = z0 + 2.0
    m.add_detail_box(x0, yf0, zf_b, x0 + fw, yf1, z1, mat_wood, visible_faces=("ny", "py", "px"), tex_scale=32.0, collide=False)
    m.add_detail_box(x1 - fw, yf0, zf_b, x1, yf1, z1, mat_wood, visible_faces=("ny", "py", "nx"), tex_scale=32.0, collide=False)
    m.add_detail_box(x0 + fw, yf0, zf_b, x1 - fw, yf1, zf_b + fw, mat_wood, visible_faces=("ny", "py", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(x0 + fw, yf0, z1 - fw, x1 - fw, yf1, z1, mat_wood, visible_faces=("ny", "py", "nz"), tex_scale=32.0, collide=False)

    if not open_combat:
        zt = round(z0 + 0.65 * (z1 - z0))
        m.add_detail_box(xm - 1.0, yf0, zf_b + fw, xm + 1.0, yf1, zt - 1.0, mat_wood, visible_faces=("ny", "py", "nx", "px"), tex_scale=32.0, collide=False)
        m.add_detail_box(x0 + fw, yf0, zt - 1.0, x1 - fw, yf1, zt + 1.0, mat_wood, visible_faces=("ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(x0, yg0, zf_b, x1, yg1, z1, mat_glass, visible_faces=(v_out,), tex_scale=64.0, collide=True)

    if with_shutters:
        sh_w = 14.0
        _add_louvered_shutter_y(m, face_dir, y_ext, x0 - jamb_w - sh_w - 1.0, x0 - jamb_w - 1.0, z0, z1, mat_wood)
        _add_louvered_shutter_y(m, face_dir, y_ext, x1 + jamb_w + 1.0, x1 + jamb_w + sh_w + 1.0, z0, z1, mat_wood)


def _add_corner_quoins(
    m: CoD2MapBuilder,
    cx: float, cy: float,
    sx: int, sy: int,  # -1 or +1 outward corner signs
    z_start: float, z_end: float,
    mat_stone: str = "budavar_palota_ashlar",
):
    """Builds alternating long/short 3D stone corner quoins (4u extrusion, 10u block + 2u mortar gap)."""
    course = 0
    z = z_start
    while z + 10.0 <= z_end + 0.1:
        lx = 24.0 if (course % 2 == 0) else 16.0
        ly = 16.0 if (course % 2 == 0) else 24.0
        # Wing along X (protruding 4u in sy*Y, extending lx inward along -sx*X, PLUS 4u corner overlap)
        xa0, xa1 = (cx - lx, cx + 4.0) if sx > 0 else (cx - 4.0, cx + lx)
        ya0, ya1 = (cy, cy + 4.0) if sy > 0 else (cy - 4.0, cy)
        vis_a = {("px" if sx > 0 else "nx"), ("py" if sy > 0 else "ny"), ("nx" if sx > 0 else "px"), "nz", "pz"}
        m.add_detail_box(xa0, ya0, z, xa1, ya1, z + 10.0, mat_stone, visible_faces=vis_a, tex_scale=48.0, collide=False)

        # Wing along Y (strictly disjoint from Wing A: stopping at cy instead of cy +/- 4)
        xb0, xb1 = (cx, cx + 4.0) if sx > 0 else (cx - 4.0, cx)
        yb0, yb1 = (cy - ly, cy) if sy > 0 else (cy, cy + ly)
        vis_b = {("px" if sx > 0 else "nx"), ("ny" if sy > 0 else "py"), "nz", "pz"}
        m.add_detail_box(xb0, yb0, z, xb1, yb1, z + 10.0, mat_stone, visible_faces=vis_b, tex_scale=48.0, collide=False)

        z += 12.0
        course += 1


def _add_rain_downspout_x(
    m: CoD2MapBuilder,
    face_dir: str,  # 'px' or 'nx'
    x_wall: float,
    yc: float,
    z_ground: float,
    z_eave: float,
    mat_iron: str = "duhoc_metal_bunkertrim",
):
    """Builds a 3D rainwater hopper, 4x4 downspout pipe (2u off wall), iron wall straps & splash shoe."""
    if face_dir == "px":
        xp0, xp1 = x_wall + 2.0, x_wall + 6.0
        xh0, xh1 = x_wall + 1.0, x_wall + 9.0
        xb0, xb1 = x_wall, x_wall + 7.0
        xs0, xs1 = x_wall + 2.0, x_wall + 10.0
        sdir = "-x"
    else:
        xp0, xp1 = x_wall - 6.0, x_wall - 2.0
        xh0, xh1 = x_wall - 9.0, x_wall - 1.0
        xb0, xb1 = x_wall - 7.0, x_wall
        xs0, xs1 = x_wall - 10.0, x_wall - 2.0
        sdir = "+x"

    # Collector hopper under roof eave
    m.add_detail_box(xh0, yc - 5.0, z_eave - 12.0, xh1, yc + 5.0, z_eave, mat_iron, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    # Main vertical 4x4 iron pipe
    m.add_detail_box(xp0, yc - 2.0, z_ground + 8.0, xp1, yc + 2.0, z_eave - 12.0, mat_iron, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=False)
    # Iron wall-clamp straps every 44u
    zc = z_ground + 28.0
    while zc + 2.0 < z_eave - 16.0:
        m.add_detail_box(xb0, yc - 4.0, zc, xb1, yc + 4.0, zc + 2.0, mat_iron, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
        zc += 44.0
    # Angled discharge shoe at sidewalk level + sunken stone splash block
    m.add_sloped_wedge(xs0, yc - 2.5, z_ground + 1.0, xs1, yc + 2.5, z_ground + 8.0, sdir, mat_iron, mat_sides=mat_iron, detail=True, collide=False)


def _add_baroque_chimney(
    m: CoD2MapBuilder,
    cx: float, cy: float,
    z_base: float, z_top: float,
    mat_brick: str = "mtl_caen_wall_brickred_01",
    mat_stone: str = "budavar_soskut_stone",
):
    """Builds a detailed Baroque brick chimney stack with stone necking band, corbel crown & 2 flue pots."""
    # Main brick shaft (28x28)
    m.add_detail_box(cx - 14.0, cy - 14.0, z_base, cx + 14.0, cy + 14.0, z_top - 10.0, mat_brick, visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0)
    # Protruding stone necking band
    m.add_detail_box(cx - 16.0, cy - 16.0, z_top - 16.0, cx + 16.0, cy + 16.0, z_top - 13.0, mat_stone, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    # Corbeled crown cap
    m.add_detail_box(cx - 18.0, cy - 18.0, z_top - 10.0, cx + 18.0, cy + 18.0, z_top - 4.0, mat_stone, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0)
    # Recessed soot cap + twin terracotta chimney pots
    m.add_detail_box(cx - 14.0, cy - 14.0, z_top - 4.0, cx + 14.0, cy + 14.0, z_top, "v_fireplace01", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
    for py_off in (-6.0, 6.0):
        m.add_detail_box(cx - 3.5, cy + py_off - 3.5, z_top, cx + 3.5, cy + py_off + 3.5, z_top + 10.0, "mtl_caen_roof_clay_red_01", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)


def _add_cantilever_balcony_y(
    m: CoD2MapBuilder,
    face_dir: str,  # 'py' (North balcony) or 'ny' (South balcony)
    y_wall: float,
    x0: float, x1: float,
    z_floor: float,  # Top of walkable slab (128.0)
):
    """
    Builds a walkable Baroque balcony supported by 3 stepped stone corbels, bullnose stone edge,
    4x4 corner/center iron posts, top/bottom iron rails, individual 2x2 wrought-iron balusters (44u high),
    and 2 protruding iron banner flagpoles!
    """
    depth = 56.0
    if face_dir == "py":
        ys0, ys1 = y_wall, y_wall + depth
        yb0, yb1 = y_wall, y_wall + depth + 2.0
        yr0, yr1 = ys1 - 4.0, ys1
        v_front = "py"
    else:
        ys0, ys1 = y_wall - depth, y_wall
        yb0, yb1 = y_wall - depth - 2.0, y_wall
        yr0, yr1 = ys0, ys0 + 4.0
        v_front = "ny"

    # 1. Walkable Structural/Detail Stone Slab (z_floor-10 .. z_floor-2) + 2u overhanging Bullnose Top Slab (z_floor-2 .. z_floor)
    m.add_detail_box(x0, ys0, z_floor - 10.0, x1, ys1, z_floor - 2.0, "budavar_soskut_stone", visible_faces=(v_front, "nx", "px", "nz"), tex_scale=64.0)
    m.add_detail_box(x0 - 2.0, yb0, z_floor - 2.0, x1 + 2.0, yb1, z_floor, "budavar_palota_ashlar", visible_faces=(v_front, "nx", "px", "nz", "pz"), tex_scale=64.0)

    # 2. Three 3-Tier Stepped Stone Corbel Brackets underneath slab (z_floor-22 .. z_floor-10, clear of Z=104 lintels!)
    xm = round(0.5 * (x0 + x1))
    for cx in (x0 + 18.0, xm, x1 - 18.0):
        for tier, (reach, zt0, zt1) in enumerate([(20.0, z_floor - 22.0, z_floor - 18.0), (36.0, z_floor - 18.0, z_floor - 14.0), (50.0, z_floor - 14.0, z_floor - 10.0)]):
            cy0, cy1 = (y_wall, y_wall + reach) if face_dir == "py" else (y_wall - reach, y_wall)
            m.add_detail_box(cx - 5.0, cy0, zt0, cx + 5.0, cy1, zt1, "budavar_palota_ashlar", visible_faces=(v_front, "nx", "px", "nz"), tex_scale=32.0, collide=False)

    # 3. 36u-high Wrought-Iron Railing (z_floor .. z_floor + 36): jumpable player clip + individual 2x2 iron bars!
    z_rail_top = z_floor + 36.0
    # Corner & center 4x4 newel posts + finial caps
    for px in (x0 + 2.0, xm, x1 - 2.0):
        m.add_detail_box(px - 2.0, yr0, z_floor, px + 2.0, yr1, z_rail_top + 3.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
    # Wall-side end posts
    wy0, wy1 = (y_wall + 2.0, y_wall + 6.0) if face_dir == "py" else (y_wall - 6.0, y_wall - 2.0)
    for px in (x0 + 2.0, x1 - 2.0):
        m.add_detail_box(px - 2.0, wy0, z_floor, px + 2.0, wy1, z_rail_top + 3.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)

    # Front top & bottom horizontal iron rails (2u high)
    ym_r = 0.5 * (yr0 + yr1)
    m.add_detail_box(x0 + 4.0, ym_r - 1.5, z_floor + 3.0, xm - 2.0, ym_r + 1.5, z_floor + 5.0, "duhoc_metal_bunkertrim", visible_faces=("ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(xm + 2.0, ym_r - 1.5, z_floor + 3.0, x1 - 4.0, ym_r + 1.5, z_floor + 5.0, "duhoc_metal_bunkertrim", visible_faces=("ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(x0 + 4.0, ym_r - 2.0, z_rail_top - 3.0, xm - 2.0, ym_r + 2.0, z_rail_top, "duhoc_metal_bunkertrim", visible_faces=("ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(xm + 2.0, ym_r - 2.0, z_rail_top - 3.0, x1 - 4.0, ym_r + 2.0, z_rail_top, "duhoc_metal_bunkertrim", visible_faces=("ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)

    # Side top & bottom horizontal iron rails
    sy_a, sy_b = (y_wall + 6.0, yr0) if face_dir == "py" else (yr1, y_wall - 6.0)
    for sx in (x0 + 2.0, x1 - 2.0):
        m.add_detail_box(sx - 1.5, sy_a, z_floor + 3.0, sx + 1.5, sy_b, z_floor + 5.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "nz", "pz"), tex_scale=32.0, collide=False)
        m.add_detail_box(sx - 2.0, sy_a, z_rail_top - 3.0, sx + 2.0, sy_b, z_rail_top, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "nz", "pz"), tex_scale=32.0, collide=False)

    # Individual 2x2 vertical iron balusters along front & sides (every 12u!)
    bx = x0 + 12.0
    while bx < x1 - 8.0:
        if abs(bx - xm) > 5.0:
            m.add_detail_box(bx - 1.0, ym_r - 1.0, z_floor + 5.0, bx + 1.0, ym_r + 1.0, z_rail_top - 3.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
        bx += 12.0
    by = sy_a + 8.0
    while by < sy_b - 6.0:
        for sx in (x0 + 2.0, x1 - 2.0):
            m.add_detail_box(sx - 1.0, by - 1.0, z_floor + 5.0, sx + 1.0, by + 1.0, z_rail_top - 3.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
        by += 12.0

    # Clean 36u jumpable player clip around balcony railing perimeter (exact z_rail_top)
    m.add_box(x0, yr0, z_floor, x1, yr1, z_rail_top, mat_all="clip_player", render=False, detail=True)
    m.add_box(x0, sy_a, z_floor, x0 + 4.0, sy_b, z_rail_top, mat_all="clip_player", render=False, detail=True)
    m.add_box(x1 - 4.0, sy_a, z_floor, x1, sy_b, z_rail_top, mat_all="clip_player", render=False, detail=True)

    # 4. Horizontal Iron Banner Crossbars holding the Draped WWII Axis Banners!
    py_bar0, py_bar1 = (yb1, yb1 + 3.0) if face_dir == "py" else (yb0 - 3.0, yb0)
    for b_x0, b_x1 in [(-60.0, 0.0), (64.0, 124.0)]:
        m.add_detail_box(b_x0, py_bar0, z_floor - 3.0, b_x1, py_bar1, z_floor - 1.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)


def build_sector_1_tarnok_hub(m: CoD2MapBuilder):
    """
    Constructs Sector 1 (Central Tárnok utca Hub, Enterable 2-Story Baroque House & Western Townhouses)
    at full Lego-level geometric relief.
    """
    m.set_sector(1)

    # =========================================================================
    # A. STREET-LEVEL SIDEWALKS (Z=0..+6) & INDIVIDUAL CUT CURBSTONES (Z=0..+7)
    # =========================================================================
    # 1. Sidewalk Apron wrapping the Central Baroque Burgher House (X[-264..+328], Y[-328..+264] around X[-224..+288], Y[-288..+224])
    #    Leave clean Z=0 carriageway pass-through at North & South Kapualj entrances (X[-48..+80]) for historic authenticity!
    # East promenade sidewalk strip (X[+288..+328], Y[-328..+264])
    m.add_detail_box(288.0, -328.0, 0.0, 328.0, 264.0, 6.0, "mtl_caen_floor_ext_01", visible_faces=("pz",), tex_scale=96.0)
    # West alley sidewalk strips flanking the cellar doorway (Y[-112..-24])
    m.add_detail_box(-264.0, -328.0, 0.0, -224.0, -120.0, 6.0, "mtl_caen_floor_ext_01", visible_faces=("pz", "py"), tex_scale=96.0)
    m.add_detail_box(-264.0,  -16.0, 0.0, -224.0,  264.0, 6.0, "mtl_caen_floor_ext_01", visible_faces=("pz", "ny"), tex_scale=96.0)
    # South sidewalk wings flanking South Kapualj (X[-48..+80])
    m.add_detail_box(-224.0, -328.0, 0.0, -48.0, -288.0, 6.0, "mtl_caen_floor_ext_01", visible_faces=("pz", "px"), tex_scale=96.0)
    m.add_detail_box(  80.0, -328.0, 0.0, 288.0, -288.0, 6.0, "mtl_caen_floor_ext_01", visible_faces=("pz", "nx"), tex_scale=96.0)
    # North sidewalk wings flanking North Kapualj (X[-48..+80])
    m.add_detail_box(-224.0, 224.0, 0.0, -48.0, 264.0, 6.0, "mtl_caen_floor_ext_01", visible_faces=("pz", "px"), tex_scale=96.0)
    m.add_detail_box(  80.0, 224.0, 0.0, 288.0, 264.0, 6.0, "mtl_caen_floor_ext_01", visible_faces=("pz", "nx"), tex_scale=96.0)

    # Individual 30u x 8u x 7u Cut Limestone Curbstones around Central Sidewalk Apron!
    # East curb line (X[+328..+336], Y[-328..+264])
    cy = -328.0
    while cy + 30.0 <= 264.0:
        m.add_detail_box(328.0, cy, 0.0, 336.0, cy + 30.0, 7.0, "budavar_soskut_stone", visible_faces=("px", "nx", "ny", "py", "pz"), tex_scale_xy=(32.0, 16.0))
        if cy + 32.0 <= 264.0:
            m.add_detail_box(328.0, cy + 30.0, 0.0, 336.0, cy + 32.0, 5.0, "duhoc_stone_wall", visible_faces=("px", "pz"), tex_scale=16.0)
        cy += 32.0
    # West curb line (X[-272..-264], skipping cellar stairs opening Y[-120..-16])
    for y_seg0, y_seg1 in [(-328.0, -120.0), (-16.0, 264.0)]:
        cy = y_seg0
        while cy + 28.0 <= y_seg1:
            m.add_detail_box(-272.0, cy, 0.0, -264.0, min(y_seg1, cy + 30.0), 7.0, "budavar_soskut_stone", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale_xy=(32.0, 16.0))
            cy += 32.0
    # North & South curb lines (Y[+264..+272] and Y[-336..-328], skipping Kapualj X[-48..+80])
    for x_seg0, x_seg1 in [(-272.0, -48.0), (80.0, 336.0)]:
        cx = x_seg0
        while cx + 28.0 <= x_seg1:
            x_end = min(x_seg1, cx + 30.0)
            m.add_detail_box(cx, 264.0, 0.0, x_end, 272.0, 7.0, "budavar_soskut_stone", visible_faces=("py", "ny", "nx", "px", "pz"), tex_scale_xy=(32.0, 16.0))
            m.add_detail_box(cx, -336.0, 0.0, x_end, -328.0, 7.0, "budavar_soskut_stone", visible_faces=("ny", "py", "nx", "px", "pz"), tex_scale_xy=(32.0, 16.0))
            cx += 32.0

    # 2. Western Baroque Townhouse Sidewalk (X[-768..-704], Y[-416..+352], Z=0..+6) + Curbstones (X[-704..-696])
    m.add_detail_box(-768.0, -416.0, 0.0, -704.0, 352.0, 6.0, "mtl_caen_floor_ext_01", visible_faces=("pz", "ny", "py"), tex_scale=96.0)
    cy = -416.0
    while cy + 30.0 <= 352.0:
        # Insert cast-iron street gutter storm drain at Y=-144 and Y=+112!
        if abs(cy - (-160.0)) < 4.0 or abs(cy - 96.0) < 4.0:
            m.add_detail_box(-704.0, cy, 0.0, -696.0, cy + 30.0, 4.0, "duhoc_metal_bunkertrim", visible_faces=("px", "pz"), tex_scale=16.0)
            m.add_detail_box(-696.0, cy + 2.0, 0.0, -684.0, cy + 28.0, 1.0, "duhoc_metal_bunkertrim", visible_faces=("pz", "px", "ny", "py"), tex_scale=16.0, collide=False)
        else:
            m.add_detail_box(-704.0, cy, 0.0, -696.0, cy + 30.0, 7.0, "budavar_soskut_stone", visible_faces=("px", "nx", "ny", "py", "pz"), tex_scale_xy=(32.0, 16.0))
        cy += 32.0

    # 3. East Promenade Curb Strip bordering Tárnok Street (X[+552..+584], Y[-416..+240], Z=0..+6)
    m.add_detail_box(552.0, -416.0, 0.0, 584.0, 240.0, 6.0, "mtl_caen_floor_ext_01", visible_faces=("pz", "px", "ny", "py"), tex_scale=96.0)
    cy = -416.0
    while cy + 30.0 <= 240.0:
        m.add_detail_box(544.0, cy, 0.0, 552.0, cy + 30.0, 7.0, "budavar_soskut_stone", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale_xy=(32.0, 16.0))
        cy += 32.0

    # =========================================================================
    # B. CENTRAL ENTERABLE 2-STORY BAROQUE HOUSE ("RUSZWURM / ARANY SAS PATIKA")
    #    Footprint: X[-224..+288], Y[-288..+224], 32u-thick Structural Hull (flag 0)
    # =========================================================================
    EXT_G = "mtl_caen_wall_ext_plaster_01"
    EXT_U = "mtl_caen_wall_ext_plaster_02"
    INT_G = "mtl_caen_int_woodpanel"
    INT_U = "mtl_caen_int_wallpaper_01"

    # --- B1. STRUCTURAL GROUND FLOOR WALLS (Z = 0..+116, contentFlags = 0) ---
    # West Wall (X[-224..-192], Y[-288..+224]): Cellar/Alley Doorway Y[-112..-24] (Z=0..+92), Alley Window Y[+48..+112] (Z=+42..+94)
    m.add_box(-224.0, -288.0,  0.0, -192.0, -112.0, 116.0, mat_all="caulk", mats={"nx": EXT_G, "px": INT_G, "ny": EXT_G, "py": EXT_G})
    m.add_box(-224.0, -112.0, 92.0, -192.0,  -24.0, 116.0, mat_all="caulk", mats={"nx": EXT_G, "px": INT_G, "nz": EXT_G})
    m.add_box(-224.0,  -24.0,  0.0, -192.0,   48.0, 116.0, mat_all="caulk", mats={"nx": EXT_G, "px": INT_G, "ny": EXT_G, "py": EXT_G})
    m.add_box(-224.0,   48.0,  0.0, -192.0,  112.0,  42.0, mat_all="caulk", mats={"nx": EXT_G, "px": INT_G, "pz": EXT_G})
    m.add_box(-224.0,   48.0, 94.0, -192.0,  112.0, 116.0, mat_all="caulk", mats={"nx": EXT_G, "px": INT_G, "nz": EXT_G})
    m.add_box(-224.0,  112.0,  0.0, -192.0,  224.0, 116.0, mat_all="caulk", mats={"nx": EXT_G, "px": INT_G, "ny": EXT_G, "py": EXT_G})

    # East Wall (X[+256..+288], Y[-288..+224]):
    #   Apothecary Window Y[-208..-144] (Z=+42..+94), Shop Portal Y[-48..+48] (Z=0..+94), Café Window Y[+104..+168] (Z=+42..+94)
    m.add_box(256.0, -288.0,  0.0, 288.0, -208.0, 116.0, mat_all="caulk", mats={"px": EXT_G, "nx": INT_G, "ny": EXT_G, "py": EXT_G})
    m.add_box(256.0, -208.0,  0.0, 288.0, -144.0,  42.0, mat_all="caulk", mats={"px": EXT_G, "nx": INT_G, "pz": EXT_G})
    m.add_box(256.0, -208.0, 94.0, 288.0, -144.0, 116.0, mat_all="caulk", mats={"px": EXT_G, "nx": INT_G, "nz": EXT_G})
    m.add_box(256.0, -144.0,  0.0, 288.0,  -48.0, 116.0, mat_all="caulk", mats={"px": EXT_G, "nx": INT_G, "ny": EXT_G, "py": EXT_G})
    m.add_box(256.0,  -48.0, 94.0, 288.0,   48.0, 116.0, mat_all="caulk", mats={"px": EXT_G, "nx": INT_G, "nz": EXT_G})
    m.add_box(256.0,   48.0,  0.0, 288.0,  104.0, 116.0, mat_all="caulk", mats={"px": EXT_G, "nx": INT_G, "ny": EXT_G, "py": EXT_G})
    m.add_box(256.0,  104.0,  0.0, 288.0,  168.0,  42.0, mat_all="caulk", mats={"px": EXT_G, "nx": INT_G, "pz": EXT_G})
    m.add_box(256.0,  104.0, 94.0, 288.0,  168.0, 116.0, mat_all="caulk", mats={"px": EXT_G, "nx": INT_G, "nz": EXT_G})
    m.add_box(256.0,  168.0,  0.0, 288.0,  224.0, 116.0, mat_all="caulk", mats={"px": EXT_G, "nx": INT_G, "ny": EXT_G, "py": EXT_G})

    # South & North Ground Walls (Y[-288..-256] and Y[+192..+224], X[-192..+256]):
    #   Wide Vaulted Kapualj Archway at X[-48..+80] (Z=0..+94) + Ground Window at X[+136..+200] (Z=+42..+94)
    for y0_w, y1_w, ext_f, int_f in [(-288.0, -256.0, "ny", "py"), (192.0, 224.0, "py", "ny")]:
        m.add_box(-192.0, y0_w,  0.0, -48.0, y1_w, 116.0, mat_all="caulk", mats={ext_f: EXT_G, int_f: INT_G, "px": EXT_G})
        m.add_box( -48.0, y0_w, 94.0,  80.0, y1_w, 116.0, mat_all="caulk", mats={ext_f: EXT_G, int_f: INT_G, "nz": EXT_G})
        m.add_box(  80.0, y0_w,  0.0, 136.0, y1_w, 116.0, mat_all="caulk", mats={ext_f: EXT_G, int_f: INT_G, "nx": EXT_G, "px": EXT_G})
        m.add_box( 136.0, y0_w,  0.0, 200.0, y1_w,  42.0, mat_all="caulk", mats={ext_f: EXT_G, int_f: INT_G, "pz": EXT_G})
        m.add_box( 136.0, y0_w, 94.0, 200.0, y1_w, 116.0, mat_all="caulk", mats={ext_f: EXT_G, int_f: INT_G, "nz": EXT_G})
        m.add_box( 200.0, y0_w,  0.0, 256.0, y1_w, 116.0, mat_all="caulk", mats={ext_f: EXT_G, int_f: INT_G, "nx": EXT_G})

    # --- B2. STRUCTURAL 2ND FLOOR SLAB (Z = +116..+128) & UPPER WALLS (Z = +128..+232) ---
    # Stairwell cutout at X[-144..+48], Y[+128..+192] (v1.4: 48u ground landing west of the first step)
    m.add_box(-224.0, -288.0, 116.0, 288.0, 128.0, 128.0, mat_all="caulk", mats={"pz": "dawnville2_wood_boards01", "nz": "mtl_caen_ceiling_wood_01", "nx": EXT_U, "px": EXT_U, "ny": EXT_U, "py": "mtl_caen_ceiling_wood_01"})
    m.add_box(  48.0,  128.0, 116.0, 288.0, 224.0, 128.0, mat_all="caulk", mats={"pz": "dawnville2_wood_boards01", "nz": "mtl_caen_ceiling_wood_01", "nx": "mtl_caen_ceiling_wood_01", "px": EXT_U, "py": EXT_U})
    m.add_box(-224.0,  192.0, 116.0,  48.0, 224.0, 128.0, mat_all="caulk", mats={"pz": "dawnville2_wood_boards01", "nz": "mtl_caen_ceiling_wood_01", "nx": EXT_U, "py": EXT_U})
    m.add_box(-224.0,  128.0, 116.0, -144.0, 192.0, 128.0, mat_all="caulk", mats={"pz": "dawnville2_wood_boards01", "nz": "mtl_caen_ceiling_wood_01", "nx": EXT_U, "px": "mtl_caen_ceiling_wood_01"})

    # West 2nd-Floor Wall (X[-224..-192], Z[+128..+232]): Glazed Windows at Y[-208..-144] and Y[+32..+96] (Z=+162..+210)
    m.add_box(-224.0, -288.0, 128.0, -192.0, -208.0, 232.0, mat_all="caulk", mats={"nx": EXT_U, "px": INT_U, "ny": EXT_U, "py": EXT_U})
    m.add_box(-224.0, -208.0, 128.0, -192.0, -144.0, 162.0, mat_all="caulk", mats={"nx": EXT_U, "px": INT_U, "pz": EXT_U})
    m.add_box(-224.0, -208.0, 210.0, -192.0, -144.0, 232.0, mat_all="caulk", mats={"nx": EXT_U, "px": INT_U, "nz": EXT_U})
    m.add_box(-224.0, -144.0, 128.0, -192.0,   32.0, 232.0, mat_all="caulk", mats={"nx": EXT_U, "px": INT_U, "ny": EXT_U, "py": EXT_U})
    m.add_box(-224.0,   32.0, 128.0, -192.0,   96.0, 162.0, mat_all="caulk", mats={"nx": EXT_U, "px": INT_U, "pz": EXT_U})
    m.add_box(-224.0,   32.0, 210.0, -192.0,   96.0, 232.0, mat_all="caulk", mats={"nx": EXT_U, "px": INT_U, "nz": EXT_U})
    m.add_box(-224.0,   96.0, 128.0, -192.0,  224.0, 232.0, mat_all="caulk", mats={"nx": EXT_U, "px": INT_U, "ny": EXT_U, "py": EXT_U})

    # East 2nd-Floor Wall (X[+256..+288], Z[+128..+232]):
    #   Center Open Sniper Window Y[-40..+40] (Z=+162..+210) + Flanking Glazed Windows Y[-208..-144] & Y[+104..+168]
    m.add_box(256.0, -288.0, 128.0, 288.0, -208.0, 232.0, mat_all="caulk", mats={"px": EXT_U, "nx": INT_U, "ny": EXT_U, "py": EXT_U})
    m.add_box(256.0, -208.0, 128.0, 288.0, -144.0, 162.0, mat_all="caulk", mats={"px": EXT_U, "nx": INT_U, "pz": EXT_U})
    m.add_box(256.0, -208.0, 210.0, 288.0, -144.0, 232.0, mat_all="caulk", mats={"px": EXT_U, "nx": INT_U, "nz": EXT_U})
    m.add_box(256.0, -144.0, 128.0, 288.0,  -40.0, 232.0, mat_all="caulk", mats={"px": EXT_U, "nx": INT_U, "ny": EXT_U, "py": EXT_U})
    m.add_box(256.0,  -40.0, 128.0, 288.0,   40.0, 162.0, mat_all="caulk", mats={"px": EXT_U, "nx": INT_U, "pz": EXT_U})
    m.add_box(256.0,  -40.0, 210.0, 288.0,   40.0, 232.0, mat_all="caulk", mats={"px": EXT_U, "nx": INT_U, "nz": EXT_U})
    m.add_box(256.0,   40.0, 128.0, 288.0,  104.0, 232.0, mat_all="caulk", mats={"px": EXT_U, "nx": INT_U, "ny": EXT_U, "py": EXT_U})
    m.add_box(256.0,  104.0, 128.0, 288.0,  168.0, 162.0, mat_all="caulk", mats={"px": EXT_U, "nx": INT_U, "pz": EXT_U})
    m.add_box(256.0,  104.0, 210.0, 288.0,  168.0, 232.0, mat_all="caulk", mats={"px": EXT_U, "nx": INT_U, "nz": EXT_U})
    m.add_box(256.0,  168.0, 128.0, 288.0,  224.0, 232.0, mat_all="caulk", mats={"px": EXT_U, "nx": INT_U, "ny": EXT_U, "py": EXT_U})

    # South & North 2nd-Floor Walls (Y[-288..-256] and Y[+192..+224]):
    #   Balcony Doorway X[-8..+72] (80u x 90u, Z=+128..+218) + Open Firing Window X[-144..-80] + Glazed Window X[+144..+208]
    for y0_w, y1_w, ext_f, int_f in [(-288.0, -256.0, "ny", "py"), (192.0, 224.0, "py", "ny")]:
        m.add_box(-192.0, y0_w, 128.0, -144.0, y1_w, 232.0, mat_all="caulk", mats={ext_f: EXT_U, int_f: INT_U, "px": EXT_U})
        m.add_box(-144.0, y0_w, 128.0,  -80.0, y1_w, 162.0, mat_all="caulk", mats={ext_f: EXT_U, int_f: INT_U, "pz": EXT_U})
        m.add_box(-144.0, y0_w, 210.0,  -80.0, y1_w, 232.0, mat_all="caulk", mats={ext_f: EXT_U, int_f: INT_U, "nz": EXT_U})
        m.add_box( -80.0, y0_w, 128.0,   -8.0, y1_w, 232.0, mat_all="caulk", mats={ext_f: EXT_U, int_f: INT_U, "nx": EXT_U, "px": EXT_U})
        m.add_box(  -8.0, y0_w, 218.0,   72.0, y1_w, 232.0, mat_all="caulk", mats={ext_f: EXT_U, int_f: INT_U, "nz": EXT_U})
        m.add_box(  72.0, y0_w, 128.0,  144.0, y1_w, 232.0, mat_all="caulk", mats={ext_f: EXT_U, int_f: INT_U, "nx": EXT_U, "px": EXT_U})
        m.add_box( 144.0, y0_w, 128.0,  208.0, y1_w, 162.0, mat_all="caulk", mats={ext_f: EXT_U, int_f: INT_U, "pz": EXT_U})
        m.add_box( 144.0, y0_w, 210.0,  208.0, y1_w, 232.0, mat_all="caulk", mats={ext_f: EXT_U, int_f: INT_U, "nz": EXT_U})
        m.add_box( 208.0, y0_w, 128.0,  256.0, y1_w, 232.0, mat_all="caulk", mats={ext_f: EXT_U, int_f: INT_U, "nx": EXT_U})

    # Structural Ceiling Slab (Z = +232..+242) + Overhanging Pitched Baroque Clay Roof (Z = +242..+350)
    m.add_box(-224.0, -288.0, 232.0, 288.0, 224.0, 242.0, mat_all="caulk", mats={"nz": "mtl_caen_ceiling_01", "nx": EXT_U, "px": EXT_U, "ny": EXT_U, "py": EXT_U})
    m.add_gable_roof(-240.0, -304.0, 304.0, 240.0, 242.0, 350.0, "y", "mtl_caen_roof_clay_red_01", EXT_U, tex_scale=128.0, detail=False)

    # --- B3. MICRO-ARCHITECTURAL FACADE LAYERING ON CENTRAL BAROQUE HOUSE (detail = 134217728) ---
    # 1. Protruding Base Plinths (4u deep, Z = +6..+30 above Z=6 sidewalk) + 4u Sloped Water-Table Drip Wedge (Z = +30..+34)!
    # East plinth segments (around Shop Portal Y[-48..+48])
    for py0, py1 in [(-288.0, -56.0), (56.0, 224.0)]:
        m.add_detail_box(288.0, py0, 6.0, 292.0, py1, 30.0, "budavar_soskut_stone", visible_faces=("px", "ny", "py"), tex_scale_xy=(64.0, 32.0))
        m.add_sloped_wedge(288.0, py0, 30.0, 292.0, py1, 34.0, "-x", "budavar_soskut_stone", mat_sides="budavar_soskut_stone", detail=True)
    # West plinth segments (around Cellar Door Y[-112..-24])
    for py0, py1 in [(-288.0, -120.0), (-16.0, 224.0)]:
        m.add_detail_box(-228.0, py0, 6.0, -224.0, py1, 30.0, "budavar_soskut_stone", visible_faces=("nx", "ny", "py"), tex_scale_xy=(64.0, 32.0))
        m.add_sloped_wedge(-228.0, py0, 30.0, -224.0, py1, 34.0, "+x", "budavar_soskut_stone", mat_sides="budavar_soskut_stone", detail=True)
    # North & South plinth segments (around Kapualj X[-48..+80])
    for px0, px1 in [(-224.0, -56.0), (88.0, 288.0)]:
        m.add_detail_box(px0, -292.0, 6.0, px1, -288.0, 30.0, "budavar_soskut_stone", visible_faces=("ny", "nx", "px"), tex_scale_xy=(64.0, 32.0))
        m.add_sloped_wedge(px0, -292.0, 30.0, px1, -288.0, 34.0, "+y", "budavar_soskut_stone", mat_sides="budavar_soskut_stone", detail=True)
        m.add_detail_box(px0, 224.0, 6.0, px1, 228.0, 30.0, "budavar_soskut_stone", visible_faces=("py", "nx", "px"), tex_scale_xy=(64.0, 32.0))
        m.add_sloped_wedge(px0, 224.0, 30.0, px1, 228.0, 34.0, "-y", "budavar_soskut_stone", mat_sides="budavar_soskut_stone", detail=True)

    # 2. Alternating Rusticated Corner Quoins on all 4 corners (Ground Z=36..106, Upper Z=130..214)
    for cx, cy, sx, sy in [(-224.0, -288.0, -1, -1), (288.0, -288.0, 1, -1), (-224.0, 224.0, -1, 1), (288.0, 224.0, 1, 1)]:
        _add_corner_quoins(m, cx, cy, sx, sy, 36.0, 106.0, "budavar_palota_ashlar")
        _add_corner_quoins(m, cx, cy, sx, sy, 130.0, 214.0, "budavar_palota_ashlar")

    # 3. 3-Tier Horizontal Floor-Dividing Belt Cornice (Z = +108..+126, protruding 3u -> 7u -> 5u!)
    # East & West continuous belt cornices
    for tier_z0, tier_z1, ext in [(108.0, 112.0, 3.0), (112.0, 120.0, 7.0), (120.0, 126.0, 5.0)]:
        m.add_detail_box(288.0, -288.0 - ext, tier_z0, 288.0 + ext, 224.0 + ext, tier_z1, "budavar_soskut_stone", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)
        m.add_detail_box(-224.0 - ext, -288.0 - ext, tier_z0, -224.0, 224.0 + ext, tier_z1, "budavar_soskut_stone", visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)
        # North & South belt cornices segmented cleanly around Balcony Slabs (X[-84..+148])!
        for bx0, bx1 in [(-224.0, -84.0), (148.0, 288.0)]:
            m.add_detail_box(bx0, -288.0 - ext, tier_z0, bx1, -288.0, tier_z1, "budavar_soskut_stone", visible_faces=("ny", "nx", "px", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)
            m.add_detail_box(bx0, 224.0, tier_z0, bx1, 224.0 + ext, tier_z1, "budavar_soskut_stone", visible_faces=("py", "nx", "px", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)

    # 4. Crown Eave Entablature + Individual Stone Dentils (every 16u!) + Overhanging Oak Rafter Tails (every 24u!)
    m.add_detail_box(288.0, -292.0, 222.0, 293.0, 228.0, 228.0, "budavar_soskut_stone", visible_faces=("px", "ny", "py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
    m.add_detail_box(-229.0, -292.0, 222.0, -224.0, 228.0, 228.0, "budavar_soskut_stone", visible_faces=("nx", "ny", "py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
    m.add_detail_box(-224.0, -293.0, 222.0, 288.0, -288.0, 228.0, "budavar_soskut_stone", visible_faces=("ny", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
    m.add_detail_box(-224.0, 224.0, 222.0, 288.0, 229.0, 228.0, "budavar_soskut_stone", visible_faces=("py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)

    # Individual 5x6x5u stone dentil blocks under eaves (Z = +228..+233)
    dy = -280.0
    while dy <= 216.0:
        m.add_detail_box(288.0, dy, 228.0, 294.0, dy + 6.0, 233.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py", "nz"), tex_scale=16.0, collide=False)
        m.add_detail_box(-230.0, dy, 228.0, -224.0, dy + 6.0, 233.0, "budavar_palota_ashlar", visible_faces=("nx", "ny", "py", "nz"), tex_scale=16.0, collide=False)
        dy += 16.0
    dx = -216.0
    while dx <= 280.0:
        m.add_detail_box(dx, -294.0, 228.0, dx + 6.0, -288.0, 233.0, "budavar_palota_ashlar", visible_faces=("ny", "nx", "px", "nz"), tex_scale=16.0, collide=False)
        m.add_detail_box(dx, 224.0, 228.0, dx + 6.0, 230.0, 233.0, "budavar_palota_ashlar", visible_faces=("py", "nx", "px", "nz"), tex_scale=16.0, collide=False)
        dx += 16.0

    # Overhanging Eave Fascia Cornice (Z = +233..+242) + Exposed Dark Oak Rafter Tails (Z = +236..+242, protruding out to X=-240 / +304)!
    m.add_detail_box(288.0, -304.0, 233.0, 296.0, 240.0, 242.0, "budavar_soskut_stone", visible_faces=("px", "ny", "py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
    m.add_detail_box(-232.0, -304.0, 233.0, -224.0, 240.0, 242.0, "budavar_soskut_stone", visible_faces=("nx", "ny", "py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)
    ry = -292.0
    while ry <= 228.0:
        m.add_detail_box(296.0, ry, 236.0, 304.0, ry + 4.0, 242.0, "duhoc_wood_beam1", visible_faces=("px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-240.0, ry, 236.0, -232.0, ry + 4.0, 242.0, "duhoc_wood_beam1", visible_faces=("nx", "ny", "py", "nz"), tex_scale=32.0, collide=False)
        ry += 24.0
    # Molded Clay Ridge Cap along Roof Peak (X[+28..+36], Y[-306..+242], Z[+348..+354]) + 2 Baroque Brick Chimneys!
    m.add_detail_box(28.0, -306.0, 348.0, 36.0, 242.0, 354.0, "mtl_caen_roof_clay_red_01", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=False)
    _add_baroque_chimney(m, -72.0, -160.0, 296.0, 384.0)
    _add_baroque_chimney(m, 136.0,  112.0, 296.0, 384.0)

    # 5. All Recessed Windows & Portals on Central Baroque House!
    # Ground Windows (Z = 42..94)
    _add_recessed_window_x(m, "px",  288.0, -208.0, -144.0, 42.0, 94.0, open_combat=False, with_shutters=True)
    _add_recessed_window_x(m, "px",  288.0,  104.0,  168.0, 42.0, 94.0, open_combat=True,  with_shutters=False)  # Open Café Window!
    _add_recessed_window_x(m, "nx", -224.0,   48.0,  112.0, 42.0, 94.0, open_combat=False, with_shutters=True)
    _add_recessed_window_y(m, "ny", -288.0,  136.0,  200.0, 42.0, 94.0, open_combat=False, with_shutters=False)
    _add_recessed_window_y(m, "py",  224.0,  136.0,  200.0, 42.0, 94.0, open_combat=False, with_shutters=False)

    # 2nd-Floor Windows (Z = 162..210)
    _add_recessed_window_x(m, "px",  288.0,  -40.0,   40.0, 162.0, 210.0, open_combat=True,  with_shutters=True)   # East Sniper Window!
    _add_recessed_window_x(m, "px",  288.0, -208.0, -144.0, 162.0, 210.0, open_combat=False, with_shutters=True)
    _add_recessed_window_x(m, "px",  288.0,  104.0,  168.0, 162.0, 210.0, open_combat=False, with_shutters=True)
    _add_recessed_window_x(m, "nx", -224.0, -208.0, -144.0, 162.0, 210.0, open_combat=False, with_shutters=True)
    _add_recessed_window_x(m, "nx", -224.0,   32.0,   96.0, 162.0, 210.0, open_combat=False, with_shutters=True)
    _add_recessed_window_y(m, "ny", -288.0, -144.0,  -80.0, 162.0, 210.0, open_combat=True,  with_shutters=False)  # South Rifle Window!
    _add_recessed_window_y(m, "ny", -288.0,  144.0,  208.0, 162.0, 210.0, open_combat=False, with_shutters=True)
    _add_recessed_window_y(m, "py",  224.0, -144.0,  -80.0, 162.0, 210.0, open_combat=True,  with_shutters=False)  # North Rifle Window!
    _add_recessed_window_y(m, "py",  224.0,  144.0,  208.0, 162.0, 210.0, open_combat=False, with_shutters=True)

    # Recessed Stone Doorway Surrounds & Keystones (strictly outward pilasters + inward reveal liners -> Zero Z-fighting!):
    # East Shop Portal (Y[-48..+48], Z=6..94 -> clear 88u x 92u inside 4u stone reveal liners!)
    m.add_detail_box(288.0, -56.0,  6.0, 293.0, -48.0,  94.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(288.0,  48.0,  6.0, 293.0,  56.0,  94.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(272.0, -48.0,  2.0, 288.0, -44.0,  94.0, "budavar_palota_ashlar", visible_faces=("py", "nx"), tex_scale=48.0)
    m.add_detail_box(272.0,  44.0,  2.0, 288.0,  48.0,  94.0, "budavar_palota_ashlar", visible_faces=("ny", "nx"), tex_scale=48.0)
    m.add_detail_box(288.0, -58.0, 94.0, 294.0,  58.0, 104.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=False)
    m.add_detail_box(294.0,  -8.0, 92.0, 297.0,   8.0, 106.0, "budavar_soskut_stone",  visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    # Shop wooden hanging signboard bracket above portal (Z=106..108, cleanly above Z=106 keystone!)
    m.add_detail_box(288.0, -2.0, 106.0, 316.0, 2.0, 108.0, "duhoc_metal_bunkertrim", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_detail_box(298.0, -1.5,  90.0, 316.0, 1.5, 104.0, "duhoc_wood_beam1", visible_faces=("px", "nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)

    # West Cellar/Alley Doorway Surround (Y[-112..-24], Z=0..92 -> clear 80u x 92u)
    m.add_detail_box(-228.0, -120.0,  6.0, -224.0, -112.0,  92.0, "budavar_soskut_stone", visible_faces=("nx", "ny", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(-228.0,  -24.0,  6.0, -224.0,  -16.0,  92.0, "budavar_soskut_stone", visible_faces=("nx", "ny", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(-224.0, -112.0,  0.0, -208.0, -108.0,  92.0, "budavar_soskut_stone", visible_faces=("py", "px"), tex_scale=48.0)
    m.add_detail_box(-224.0,  -28.0,  0.0, -208.0,  -24.0,  92.0, "budavar_soskut_stone", visible_faces=("ny", "px"), tex_scale=48.0)
    m.add_detail_box(-229.0, -122.0, 92.0, -224.0,  -14.0, 100.0, "budavar_soskut_stone", visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=False)

    # North & South Kapualj Rusticated Carriageway Portals (X[-48..+80], Z=0..94 -> clear 120u x 92u) + Balcony Door Frames!
    for y_ext, sgn, v_out in [(-288.0, -1, "ny"), (224.0, 1, "py")]:
        yp_out0, yp_out1 = (y_ext - 5.0, y_ext) if sgn < 0 else (y_ext, y_ext + 5.0)
        yr_in0,  yr_in1  = (y_ext, y_ext + 16.0) if sgn < 0 else (y_ext - 16.0, y_ext)
        v_in = "py" if sgn < 0 else "ny"
        yl0, yl1 = (y_ext - 6.0, y_ext) if sgn < 0 else (y_ext, y_ext + 6.0)
        yk0, yk1 = (y_ext - 9.0, y_ext - 6.0) if sgn < 0 else (y_ext + 6.0, y_ext + 9.0)
        # Outer pilasters sit on top of Z=6 sidewalk wings (-56..-48 and 80..88, Z=6..94)!
        m.add_detail_box(-56.0, yp_out0, 6.0, -48.0, yp_out1, 94.0, "budavar_palota_ashlar", visible_faces=(v_out, "nx", "px"), tex_scale=48.0, collide=False)
        m.add_detail_box( 80.0, yp_out0, 6.0,  88.0, yp_out1, 94.0, "budavar_palota_ashlar", visible_faces=(v_out, "nx", "px"), tex_scale=48.0, collide=False)
        # Inner reveal piers sit strictly inside [-48..+80] above Z=2 threshold!
        m.add_detail_box(-48.0, yr_in0, 2.0, -44.0, yr_in1, 94.0, "budavar_palota_ashlar", visible_faces=("px", v_in), tex_scale=48.0)
        m.add_detail_box( 76.0, yr_in0, 2.0,  80.0, yr_in1, 94.0, "budavar_palota_ashlar", visible_faces=("nx", v_in), tex_scale=48.0)
        m.add_detail_box(-58.0, yl0, 94.0,  90.0, yl1, 104.0, "budavar_palota_ashlar", visible_faces=(v_out, "nx", "px", "nz", "pz"), tex_scale=48.0, collide=False)
        m.add_detail_box(  8.0, yk0, 92.0,  24.0, yk1, 106.0, "budavar_soskut_stone",  visible_faces=(v_out, "nx", "px", "nz", "pz"), tex_scale=32.0, collide=False)
        # 2nd-Floor Balcony Door Stone Architrave (X[-8..+72], Z=128..218)
        m.add_detail_box(-14.0, yl0, 128.0, -8.0, yl1, 218.0, "budavar_soskut_stone", visible_faces=(v_out, "nx", "px"), tex_scale=32.0, collide=False)
        m.add_detail_box( 72.0, yl0, 128.0, 78.0, yl1, 218.0, "budavar_soskut_stone", visible_faces=(v_out, "nx", "px"), tex_scale=32.0, collide=False)
        m.add_detail_box(-16.0, yl0, 218.0, 80.0, yl1, 224.0, "budavar_soskut_stone", visible_faces=(v_out, "nx", "px", "nz", "pz"), tex_scale=32.0, collide=False)

    # 6. Cantilevered Walkable Balconies (North & South) + Draped Axis Banners #1..#4 + Rainwater Downspouts!
    _add_cantilever_balcony_y(m, "py",  224.0, -80.0, 144.0, 128.0)
    _add_cantilever_balcony_y(m, "ny", -288.0, -80.0, 144.0, 128.0)
    m.add_decal_panel("py",  284.0, -56.0,  -4.0, 28.0, 125.0, "budavar_banner_axis")
    m.add_decal_panel("py",  284.0,  68.0, 120.0, 28.0, 125.0, "budavar_banner_axis")
    m.add_decal_panel("ny", -348.0, -56.0,  -4.0, 28.0, 125.0, "budavar_banner_axis")
    m.add_decal_panel("ny", -348.0,  68.0, 120.0, 28.0, 125.0, "budavar_banner_axis")

    _add_rain_downspout_x(m, "px",  288.0, -244.0, 6.0, 233.0)
    _add_rain_downspout_x(m, "nx", -224.0,  160.0, 6.0, 233.0)

    # --- B4. FULL INTERIOR MICRO-DETAILING OF THE 2-STORY BAROQUE HOUSE ---
    # 1. Ground Floor Flagstone Paving (Z=0..+2, caulk bottom -> zero Z-fighting with Z=0!) + Threshold Strips
    m.add_detail_box(-192.0, -256.0, 0.0, 256.0, 192.0, 2.0, "mtl_caen_floor_int_stone_01", visible_faces=("pz",), tex_scale=64.0)
    m.add_detail_box( 256.0,  -48.0, 0.0, 288.0,  48.0, 2.0, "budavar_soskut_stone", visible_faces=("pz", "px"), tex_scale=64.0)
    m.add_detail_box( -48.0, -288.0, 0.0,  80.0,-256.0, 2.0, "budavar_soskut_stone", visible_faces=("pz", "ny"), tex_scale=64.0)
    m.add_detail_box( -48.0,  192.0, 0.0,  80.0, 224.0, 2.0, "budavar_soskut_stone", visible_faces=("pz", "py"), tex_scale=64.0)

    # 2. Ground Floor Exposed Dark Oak Ceiling Beams (9 beams along X, Z = +106..+116, 6u wide x 10u deep!)
    for by in range(-232, 185, 52):
        # Shorten beams cleanly where the 2nd-floor stairwell opens (Y > 112, X < 48)
        bx0 = 56.0 if by >= 112 else -192.0
        m.add_detail_box(bx0, by - 3.0, 106.0, 256.0, by + 3.0, 116.0, "duhoc_wood_beam1", visible_faces=("ny", "py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)

    # 3. Ground Floor InteriorDado Rail Molding (Z = +36..+39, 2u relief)
    m.add_detail_box(-192.0, -256.0, 36.0, -190.0, -112.0, 39.0, "duhoc_wood_beam1", visible_faces=("px", "pz", "nz"), tex_scale=32.0, collide=False)
    m.add_detail_box( 254.0, -144.0, 36.0,  256.0,  -48.0, 39.0, "duhoc_wood_beam1", visible_faces=("nx", "pz", "nz"), tex_scale=32.0, collide=False)

    # 4. Paneled Ruszwurm / Arany Sas Pharmacy Counter (X[128..176], Y[-224..-96], Z=+2..+38 -> exact 36u jumpable cover!)
    #    Core cabinet + 3 recessed front frames + 2u overhanging marble/stone countertop + interior café window step!
    m.add_detail_box(130.0, -222.0,  2.0, 174.0, -98.0, 35.0, "duhoc_wood_beam1", visible_faces=("nx", "px", "ny", "py"), tex_scale=64.0, collide=True)
    for py_p in (-216.0, -176.0, -136.0):
        m.add_detail_box(128.0, py_p, 6.0, 130.0, py_p + 32.0, 31.0, "mtl_caen_int_woodpanel", visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_detail_box(126.0, -226.0, 35.0, 178.0, -94.0, 38.0, "budavar_palota_ashlar", visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=64.0, collide=True)
    # Interior oak window-seat step beneath Open Café Window (Z=2..18 -> step up to vault onto Z=42 window sill!)
    m.add_detail_box(242.0, 108.0, 2.0, 256.0, 164.0, 18.0, "duhoc_wood_beam1", visible_faces=("nx", "ny", "py", "pz"), tex_scale=32.0, collide=True)

    # 5. 16-Step Micro-Detailed Oak Staircase to 2nd Floor (X[-144..+48], Y[+128..+192], Z=+2 -> +128, 8u rise / 12u run, 2u nosings!)
    #    v1.4: 48u flat landing X[-192..-144] in front of the first step (was 4u -> unclimbable 2nd step).
    m.add_stairs(-144.0, 128.0, 48.0, 192.0, 2.0, 128.0, "+x", "v_wood_step_top01", "v_wood_step_rise01", "duhoc_wood_beam1", step_height=8.0, nosing=2.0, tread_thick=2.0, caulk_sides=("py",))
    # Staircase Southern Wooden Newel Post & Balustrade (Y[+124..+128]) - lower half only (no overlap with 2F guardrail)
    m.add_detail_box(  48.0, 124.0, 2.0,   54.0, 128.0, 116.0, "duhoc_wood_beam1", visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0, collide=True)
    m.add_detail_box(  48.0, 124.0, 128.0, 54.0, 128.0, 158.0, "duhoc_wood_beam1", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=True)
    for si in range(1, 11, 2):
        bx = -144.0 + si * 12.0
        bz = 2.0 + (si + 1) * 8.0
        m.add_detail_box(bx, 125.0, bz, bx + 2.0, 127.0, bz + 34.0, "duhoc_wood_beam1", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False)

    # 6. 2nd-Floor Apartment Micro-Detailing: Carpet Runner (Z=128..130), Stairwell Guardrail (Z=128..158, 30u -> 74u standing headroom!), Ceiling Beams & Carved Fireplace!
    m.add_detail_box(-144.0, -216.0, 128.0, 208.0, 96.0, 130.0, "mtl_caen_floor_int_carpet_01", visible_faces=("pz", "nx", "px", "ny", "py"), tex_scale=96.0, collide=False)
    # 2nd-floor stairwell protective oak balustrade along Y[124..128], X[-144..+48] (30u jumpable height with 74u > 72u ceiling clearance)
    m.add_detail_box(-144.0, 124.0, 154.0, 48.0, 128.0, 158.0, "duhoc_wood_beam1", visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
    for gx in range(-132, 48, 16):
        m.add_detail_box(gx, 125.0, 128.0, gx + 2.0, 127.0, 154.0, "duhoc_wood_beam1", visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
    m.add_box(-144.0, 124.0, 128.0, 48.0, 128.0, 158.0, mat_all="clip_player", render=False, detail=True)

    # 2nd-floor exposed oak ceiling beams (Z = +224..+232)
    for by in range(-232, 185, 56):
        m.add_detail_box(-192.0, by - 2.5, 224.0, 256.0, by + 2.5, 232.0, "duhoc_wood_beam1", visible_faces=("ny", "py", "nz"), tex_scale_xy=(64.0, 32.0), collide=False)

    # 2nd-floor Carved Baroque Stone Fireplace on West Wall (X[-192..-168], Y[-104..-32], Z=128..204)
    m.add_detail_box(-192.0, -104.0, 128.0, -172.0, -88.0, 184.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py"), tex_scale=48.0)
    m.add_detail_box(-192.0,  -48.0, 128.0, -172.0, -32.0, 184.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py"), tex_scale=48.0)
    m.add_detail_box(-192.0,  -88.0, 128.0, -184.0, -48.0, 172.0, "v_fireplace01", visible_faces=("px", "pz"), tex_scale=48.0)
    m.add_detail_box(-192.0, -106.0, 172.0, -170.0, -30.0, 184.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py", "nz"), tex_scale=48.0)
    m.add_detail_box(-192.0, -110.0, 184.0, -166.0, -26.0, 190.0, "budavar_soskut_stone",  visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0)

    # Interior Props & Warm Point Lights
    m.add_misc_model("furniture_bookshelves1", (-176,-216,   2), (0,   0, 0))  # v1.4: moved off the stair landing
    m.add_wooden_table(184.0, 136.0, 2.0)
    m.add_misc_model("furniture_armoire",      (-170,-220, 128), (0,   0, 0))
    m.add_misc_model("furniture_desk",         ( 196,-220, 128), (0, 180, 0))
    m.add_point_light((32.0,   0.0,  92.0), (1.0, 0.85, 0.60), 310.0)
    m.add_point_light((32.0, -40.0, 206.0), (1.0, 0.88, 0.66), 290.0)

    # =========================================================================
    # C. WESTERN BAROQUE TOWNHOUSE ROW (3 DISTINCT STEPPED BUDA HOUSES W1, W2, W3)
    #    Footprint: X[-1024..-768], Y[-416..+352]
    # =========================================================================
    def _emit_punctured_facade_x(x0: float, x1: float, ymin: float, ymax: float, zmin: float, zmax: float, holes: list[tuple[float, float, float, float]], mat_w: str, cap_ny: bool = False, cap_py: bool = False):
        ys = sorted({ymin, ymax} | {h[0] for h in holes} | {h[1] for h in holes})
        for i in range(len(ys) - 1):
            ya, yb = ys[i], ys[i + 1]
            ym_s = 0.5 * (ya + yb)
            active = sorted([h for h in holes if h[0] <= ym_s <= h[1]], key=lambda t: t[2])
            zc = zmin
            segs = []
            for _, _, hz0, hz1 in active:
                if hz0 > zc:
                    segs.append((zc, hz0, False, True))
                zc = hz1
            if zc < zmax:
                segs.append((zc, zmax, len(active) > 0, False))
            for za, zb, has_hole_below, has_hole_above in segs:
                mf = {"px": mat_w}
                if has_hole_below:
                    mf["nz"] = mat_w
                if has_hole_above:
                    mf["pz"] = mat_w
                # Reveal cheek on -Y or +Y if adjacent strip has a hole spanning [za..zb]
                zm_s = 0.5 * (za + zb)
                if ya == ymin and cap_ny:
                    mf["ny"] = mat_w
                elif any(h[1] == ya and h[2] < zm_s < h[3] for h in holes):
                    mf["ny"] = mat_w
                if yb == ymax and cap_py:
                    mf["py"] = mat_w
                elif any(h[0] == yb and h[2] < zm_s < h[3] for h in holes):
                    mf["py"] = mat_w
                m.add_box(x0, ya, za, x1, yb, zb, mat_all="caulk", mats=mf)

    # --- House W1 (South: Y[-416..-160], Z=0..+248, Ochre Baroque Plaster, 16u-deep recessed carriage arch & windows!) ---
    m.add_box(-1024.0, -416.0, 0.0, -784.0, -160.0, 248.0, mat_all="caulk", mats={"ny": "dawnville2_plaster_wall03", "px": "dawnville2_plaster_wall03"})
    _emit_punctured_facade_x(
        -784.0, -768.0, -416.0, -160.0, 0.0, 248.0,
        [(-336.0, -240.0, 6.0, 104.0), (-368.0, -312.0, 156.0, 208.0), (-248.0, -192.0, 156.0, 208.0)],
        "dawnville2_plaster_wall03", cap_ny=True, cap_py=False,
    )
    m.add_gable_roof(-1024.0, -420.0, -756.0, -160.0, 248.0, 336.0, "y", "dawnville2_clay_rooftiles01", "dawnville2_plaster_wall03", detail=False)

    # Recessed Oak Carriage Doors + Stone Arch Surround inside House W1 Niche
    m.add_detail_box(-784.0, -332.0,  6.0, -780.0, -289.0, 102.0, "duhoc_wood_beam1", visible_faces=("px", "py"), tex_scale=64.0)
    m.add_detail_box(-784.0, -287.0,  6.0, -780.0, -244.0, 102.0, "duhoc_wood_beam1", visible_faces=("px", "ny"), tex_scale=64.0)
    m.add_detail_box(-768.0, -344.0,  6.0, -764.0, -336.0, 104.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(-768.0, -240.0,  6.0, -764.0, -232.0, 104.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py"), tex_scale=48.0, collide=False)
    m.add_detail_box(-768.0, -346.0,104.0, -763.0, -230.0, 112.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=48.0, collide=False)
    _add_recessed_window_x(m, "px", -768.0, -368.0, -312.0, 156.0, 208.0, open_combat=False, with_shutters=True)
    _add_recessed_window_x(m, "px", -768.0, -248.0, -192.0, 156.0, 208.0, open_combat=False, with_shutters=True)

    # --- House W2 (Center: Y[-160..+96], Z=0..+264, Cream Baroque Merchant House + Balcony & Axis Banner #5) ---
    m.add_box(-1024.0, -160.0, 0.0, -784.0, 96.0, 264.0, mat_all="caulk", mats={"px": EXT_G, "ny": EXT_G, "py": EXT_G})
    _emit_punctured_facade_x(
        -784.0, -768.0, -160.0, 96.0, 0.0, 264.0,
        [(-64.0, 0.0, 6.0, 98.0), (-64.0, 0.0, 132.0, 220.0), (-136.0, -96.0, 162.0, 214.0), (32.0, 72.0, 162.0, 214.0)],
        EXT_G, cap_ny=True, cap_py=True,
    )
    m.add_gable_roof(-1024.0, -160.0, -756.0, 96.0, 264.0, 356.0, "y", "mtl_caen_roof_clay_red_01", EXT_G, detail=False)

    # Recessed Ground Oak Shop Door & Cantilevered Stone Balcony on House W2 (X[-768..-720], Y[-88..+24], Z=122..132)
    m.add_detail_box(-784.0, -62.0, 6.0, -780.0, -2.0, 96.0, "duhoc_wood_beam1", visible_faces=("px",), tex_scale=64.0)
    m.add_detail_box(-784.0, -62.0, 132.0, -780.0, -2.0, 218.0, "dawnville2_windowframe01", visible_faces=("px",), tex_scale=64.0)
    m.add_detail_box(-768.0, -88.0, 122.0, -722.0, 24.0, 130.0, "budavar_soskut_stone", visible_faces=("px", "ny", "py", "nz"), tex_scale=64.0)
    m.add_detail_box(-768.0, -90.0, 130.0, -720.0, 26.0, 132.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=64.0)
    for by_c in (-72.0, 8.0):
        m.add_detail_box(-768.0, by_c - 4.0, 102.0, -746.0, by_c + 4.0, 112.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
        m.add_detail_box(-768.0, by_c - 4.0, 112.0, -730.0, by_c + 4.0, 122.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py", "nz"), tex_scale=32.0, collide=False)
    for py_b in range(-84, 23, 12):
        m.add_detail_box(-724.0, py_b - 1.0, 132.0, -722.0, py_b + 1.0, 165.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)
    m.add_detail_box(-725.0, -88.0, 165.0, -721.0, 24.0, 168.0, "duhoc_metal_bunkertrim", visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=True)
    m.add_box(-725.0, -88.0, 132.0, -721.0, 24.0, 168.0, mat_all="clip_player", render=False, detail=True)
    m.add_detail_box(-720.0, -60.0, 127.0, -717.0, -4.0, 129.0, "duhoc_metal_bunkertrim", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_decal_panel("px", -718.0, -56.0, -8.0, 32.0, 128.0, "budavar_banner_axis")
    _add_recessed_window_x(m, "px", -768.0, -136.0, -96.0, 162.0, 214.0, open_combat=False, with_shutters=False)
    _add_recessed_window_x(m, "px", -768.0,   32.0,  72.0, 162.0, 214.0, open_combat=False, with_shutters=False)

    # --- House W3 (North: Y[+96..+352], Z=0..+240, Warm Weathered Rose/Sand Baroque House, 16u recessed windows!) ---
    m.add_box(-1024.0, 96.0, 0.0, -784.0, 352.0, 240.0, mat_all="caulk", mats={"px": EXT_U, "py": EXT_U})
    _emit_punctured_facade_x(
        -784.0, -768.0, 96.0, 352.0, 0.0, 240.0,
        [(136.0, 192.0, 152.0, 204.0), (256.0, 312.0, 152.0, 204.0), (256.0, 312.0, 42.0, 94.0)],
        EXT_U, cap_ny=False, cap_py=True,
    )
    m.add_gable_roof(-1024.0,  96.0, -756.0, 356.0, 240.0, 326.0, "y", "dawnville2_clay_rooftiles01", EXT_U, detail=False)
    _add_recessed_window_x(m, "px", -768.0, 136.0, 192.0, 152.0, 204.0, open_combat=False, with_shutters=True)
    _add_recessed_window_x(m, "px", -768.0, 256.0, 312.0, 152.0, 204.0, open_combat=False, with_shutters=True)
    _add_recessed_window_x(m, "px", -768.0, 256.0, 312.0,  42.0,  94.0, open_combat=False, with_shutters=True)

    # Western Townhouse Continuous Plinths, Party-Wall Stone Pilasters (4u relief), Belt Cornices (5u relief), Chimneys & Downspouts!
    for wy0, wy1 in [(-416.0, -346.0), (-230.0, -64.0), (0.0, 352.0)]:
        m.add_detail_box(-768.0, wy0, 6.0, -764.0, wy1, 30.0, "budavar_soskut_stone", visible_faces=("px", "ny", "py"), tex_scale_xy=(64.0, 32.0))
        m.add_sloped_wedge(-768.0, wy0, 30.0, -764.0, wy1, 34.0, "-x", "budavar_soskut_stone", mat_sides="budavar_soskut_stone", detail=True)
    # Party-wall vertical stone pilasters dividing Houses W1 | W2 | W3 (4u extrusion to -764, split cleanly below/above Z=120..128 belt cornice!)
    for py_pil, z_pil in [(-412.0, 240.0), (-160.0, 240.0), (96.0, 232.0), (344.0, 232.0)]:
        m.add_detail_box(-768.0, py_pil - 6.0,  34.0, -764.0, py_pil + 6.0, 120.0, "budavar_palota_ashlar", visible_faces=("px", "ny", "py"), tex_scale_xy=(32.0, 64.0), collide=False)
        m.add_detail_box(-768.0, py_pil - 6.0, 128.0, -764.0, py_pil + 6.0, z_pil, "budavar_palota_ashlar", visible_faces=("px", "ny", "py"), tex_scale_xy=(32.0, 64.0), collide=False)
    # Horizontal belt cornices across W1, W2, W3 (5u extrusion to -763, segmented around W2 balcony & downspouts!)
    for wy0, wy1 in [(-418.0, -156.0), (-140.0, -92.0), (28.0, 100.0), (116.0, 352.0)]:
        m.add_detail_box(-768.0, wy0, 120.0, -763.0, wy1, 128.0, "budavar_soskut_stone", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale_xy=(64.0, 32.0), collide=False)
    _add_baroque_chimney(m, -832.0, -280.0, 288.0, 368.0)
    _add_baroque_chimney(m, -832.0,  220.0, 280.0, 360.0)
    _add_rain_downspout_x(m, "px", -768.0, -148.0, 6.0, 244.0)
    _add_rain_downspout_x(m, "px", -768.0,  108.0, 6.0, 236.0)

    # =========================================================================
    # D. FRAMED 1943 HUNGARIAN POSTERS, ENAMEL STREET PLAQUE & BROKEN MASONRY COVER
    # =========================================================================
    # 1. Framed 1943 Posters on 1u Wooden Bulletin Boards (detail 134217728, caulk rear -> zero Z-fighting!)
    #    - Tungsram 1943 on East Burgher Wall (Y[-128..-68], Z[38..102])
    m.add_detail_box(288.0, -130.0, 36.0, 289.5, -66.0, 104.0, "duhoc_wood_beam1", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_decal_panel("px", 290.0, -128.0, -68.0, 38.0, 102.0, "budavar_poster_tungsram")
    #    - Stühmer / Operaház 1943 on West Burgher Wall (Y[128..188], Z[38..102])
    m.add_detail_box(-225.5, 126.0, 36.0, -224.0, 190.0, 104.0, "duhoc_wood_beam1", visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_decal_panel("nx", -226.0, 128.0, 188.0, 38.0, 102.0, "budavar_poster_stuhmer")
    #    - Stühmer 1943 on Western Townhouse W3 (Y[132..200], Z[38..106])
    m.add_detail_box(-768.0, 130.0, 36.0, -766.5, 202.0, 108.0, "duhoc_wood_beam1", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_decal_panel("px", -766.0, 132.0, 200.0, 38.0, 106.0, "budavar_poster_stuhmer")
    #    - Légoltalmi Hirdetmény 1943 on Western Townhouse W1 (Y[-224..-168], Z[38..104])
    m.add_detail_box(-768.0, -226.0, 36.0, -766.5, -166.0, 106.0, "duhoc_wood_beam1", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0, collide=False)
    m.add_decal_panel("px", -766.0, -224.0, -168.0, 38.0, 104.0, "budavar_poster_legoltalom")
    #    - Cast-Iron Backed "I. TÁRNOK UTCA" Street Plaque on North-East Corner (Y[174..216], Z[94..112])
    m.add_detail_box(288.0, 173.0, 93.0, 289.5, 217.0, 113.0, "duhoc_metal_bunkertrim", visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False)
    m.add_decal_panel("px", 290.0, 174.0, 216.0, 94.0, 112.0, "budavar_sign_utcatabla", (0.02, 0.36, 0.98, 0.64))

    # 2. Battle-Scarred Broken Stone Courtyard Wall Barricade on East Tárnok Street (X[+372..+388], Y[-224..-104], Z=0..+44 crouch cover!)
    #    Constructed out of staggered individual masonry blocks with shattered stepped ends (Zero flat box)!
    m.add_detail_box(370.0, -228.0,  0.0, 390.0, -100.0, 12.0, "duhoc_stone_wall", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=64.0)
    for blk_x0, blk_y0, blk_y1, bz0, bz1, mat_b in [
        (372.0, -224.0, -184.0, 12.0, 28.0, "budavar_soskut_stone"),
        (372.0, -182.0, -140.0, 12.0, 28.0, "duhoc_stone_wall"),
        (372.0, -138.0, -104.0, 12.0, 28.0, "budavar_soskut_stone"),
        (372.0, -212.0, -168.0, 28.0, 36.0, "budavar_palota_ashlar"),
        (372.0, -166.0, -124.0, 28.0, 35.0, "budavar_soskut_stone"),
        (372.0, -122.0, -108.0, 28.0, 32.0, "duhoc_stone_wall"),
    ]:
        m.add_detail_box(blk_x0, blk_y0, bz0, blk_x0 + 16.0, blk_y1, bz1, mat_b, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=48.0, collide=True)
    # Fallen masonry rubble blocks beside broken wall
    m.add_detail_box(392.0, -196.0, 0.0, 408.0, -176.0, 10.0, "budavar_soskut_stone", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=True)
    m.add_detail_box(354.0, -148.0, 0.0, 368.0, -132.0,  8.0, "duhoc_stone_wall",    visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0, collide=True)

    # 3. Heavy Timber Wall-Shoring Buttresses bracing Western Townhouse W1 (X[-764..-728], Y=-384 and Y=-184)
    for sy_b in (-384.0, -184.0):
        # Stone sole plate on sidewalk (Z=6..12) + vertical wall post (Z=12..116) + stepped timber raker brace!
        m.add_detail_box(-756.0, sy_b - 6.0,  6.0, -724.0, sy_b + 6.0,  12.0, "budavar_soskut_stone", visible_faces=("px", "nx", "ny", "py", "pz"), tex_scale=32.0, collide=True)
        m.add_detail_box(-764.0, sy_b - 4.0, 12.0, -756.0, sy_b + 4.0, 116.0, "duhoc_wood_beam1", visible_faces=("px", "ny", "py", "pz"), tex_scale=32.0, collide=True)
        m.add_sloped_wedge(-756.0, sy_b - 4.0, 12.0, -728.0, sy_b + 4.0, 96.0, "-x", "duhoc_wood_beam1", mat_sides="duhoc_wood_beam1", detail=True, collide=True)

    # 4. Street Vehicles, Crates & Ornate Buda Streetlamps on Stone Pedestal Bases
    m.add_misc_model("static_vehicle_german_kubelwagen", (456, 64, 0), (0, 255, 0))
    # 2-tier stepped vehicle clip (front hood & rear trunk Z=0..34 + center cabin Z=34..58) so players can jump onto Kübelwagen!
    m.add_box(408.0, -8.0, 0.0, 504.0, 136.0, 34.0, mat_all="clip", render=False, detail=True)
    m.add_box(414.0, 36.0, 34.0, 498.0, 92.0, 58.0, mat_all="clip", render=False, detail=True)
    m.add_misc_model("crate01", (-360, 160, 0), (0, 30, 0))
    m.add_box(-384.0, 136.0, 0.0, -336.0, 184.0, 36.0, mat_all="clip", render=False, detail=True)
    m.add_misc_model("crate02", (516, -240, 0), (0, 5, 0))
    m.add_box(492.0, -264.0, 0.0, 540.0, -216.0, 36.0, mat_all="clip", render=False, detail=True)

    for ly_lamp in (240.0, -240.0):
        # Octagonal/stepped stone lamp plinth on curb edge
        m.add_detail_box(314.0, ly_lamp - 10.0, 6.0, 334.0, ly_lamp + 10.0, 16.0, "budavar_palota_ashlar", visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
        m.add_misc_model("prop_streetlamp_off", (324, ly_lamp, 16), (0, 0, 0))
