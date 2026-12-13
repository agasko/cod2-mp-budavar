#!/usr/bin/python3
"""
Call of Duty 2 v1.3 Native IBSP v4 (.d3dbsp) + Radiant iwmap 4 (.map) Compiler
with Raytraced Sunny Budapest Lightmap & Spatial KD-Tree BSP Generator.

Verified directly against:
- CoD2rev_Server: com_bsp_load_obj.cpp & cm_load_obj.cpp (Server / Collision)
- CoD DirectX Renderer: r_bsp_load_obj.cpp (bspVersion == 4 Client Graphics)
- riicchhaarrd/bsp.c & d3dbsp: exact struct sizes and lump layouts
"""

import os
import math
import json
import struct
from dataclasses import dataclass, field
from typing import Optional
import numpy as np

IBSP_MAGIC = b"IBSP"
IBSP_VERSION_COD2 = 4
LUMP_COUNT = 39
LIGHTMAP_NONE = 31

# Lump indices (CoD2 IBSP v4)
LUMP_MATERIALS           = 0
LUMP_LIGHTBYTES          = 1
LUMP_LIGHTGRIDENTRIES    = 2
LUMP_LIGHTGRIDCOLORS     = 3
LUMP_PLANES              = 4
LUMP_BRUSHSIDES          = 5
LUMP_BRUSHES             = 6
LUMP_TRIANGLES           = 7
LUMP_DRAWVERTS           = 8
LUMP_DRAWINDICES         = 9
LUMP_CULLGROUPS          = 10
LUMP_CULLGROUPINDICES    = 11
LUMP_PORTALVERTS         = 17
LUMP_AABBTREES           = 22
LUMP_CELLS               = 23
LUMP_PORTALS             = 24
LUMP_NODES               = 25
LUMP_LEAFS               = 26
LUMP_LEAFBRUSHES         = 27
LUMP_LEAFSURFACES        = 28
LUMP_COLLISIONVERTS      = 29
LUMP_COLLISIONEDGES      = 30
LUMP_COLLISIONTRIS       = 31
LUMP_COLLISIONBORDERS    = 32
LUMP_COLLISIONPARTITIONS = 33
LUMP_COLLISIONAABBS      = 34
LUMP_MODELS              = 35
LUMP_VISIBILITY          = 36
LUMP_ENTITIES            = 37
LUMP_PATHCONNECTIONS     = 38

# Material surface & content flags (CoD2 1.3 infoParms — verified against cod2-materials.md §11)
MATERIAL_FLAGS_DB = {
    # Tool & Sky materials (ONLY non-budavar_* brush materials permitted!)
    "caulk":              (0x00000080, 0x00000001),  # noDraw, solid
    "nodraw":             (0x00000080, 0x00000001),
    "clip":               (0x00000080, 0x00012080),  # playerClip | bulletClip | missileClip
    "clip_player":        (0x00000080, 0x00010000),  # playerClip
    "clip_missile":       (0x00000080, 0x00012080),
    "ladder":             (0x00000088, 0x00000001),  # ladder | noDraw, solid
    "trigger":            (0x00000080, 0x40000000),  # trigger contents
    "sky_toujane":        (0x00000004, 0x00000800),  # sky

    # Original 15 custom Budapest world materials (surfaceFlags match binary materials/ files 1:1)
    "budavar_vista_east":        (0x00000000, 0x00000001),
    "budavar_vista_north":       (0x00000000, 0x00000001),
    "budavar_vista_south":       (0x00000000, 0x00000001),
    "budavar_vista_west":        (0x00000000, 0x00000001),
    "budavar_soskut_stone":      (17 << 20,   0x00000001),  # rock
    "budavar_zsolnay_tiles":     ( 2 << 20,   0x00000001),  # brick/tile
    "budavar_matyas_fresco":     (16 << 20,   0x00000001),  # plaster
    "budavar_st_stephen_panel":  (21 << 20,   0x00000001),  # wood
    "budavar_palota_ashlar":     (17 << 20,   0x00000001),  # rock
    "budavar_buda_cobble":       (22 << 20,   0x00000001),  # asphalt/cobble road
    "budavar_poster_legoltalom": (15 << 20,   0x00000001),  # paper
    "budavar_poster_tungsram":   (15 << 20,   0x00000001),  # paper
    "budavar_poster_stuhmer":    (15 << 20,   0x00000001),  # paper
    "budavar_sign_utcatabla":    (13 << 20,   0x00000001),  # enamel metal
    "budavar_banner_axis":       ( 4 << 20,   0x00000001),  # cloth

    # 25 relief-baked Budapest architectural & landscape materials (v1.3 — zero stock brush dependencies)
    "budavar_trim_limestone":    (17 << 20,   0x00000001),  # rock
    "budavar_dark_oak":          (21 << 20,   0x00000001),  # wood
    "budavar_wrought_iron":      (13 << 20,   0x00000001),  # metal
    "budavar_column_fluted":     (17 << 20,   0x00000001),  # rock
    "budavar_stair_tread":       (17 << 20,   0x00000001),  # rock
    "budavar_stair_riser":       (17 << 20,   0x00000001),  # rock
    "budavar_wood_step":         (21 << 20,   0x00000001),  # wood
    "budavar_gothic_ashlar":     (17 << 20,   0x00000001),  # rock
    "budavar_cliff_rock":        (17 << 20,   0x00000001),  # rock
    "budavar_copper_slate":      (13 << 20,   0x00000001),  # metal
    "budavar_terracotta_roof":   ( 2 << 20,   0x00000001),  # brick
    "budavar_baroque_ochre":     (16 << 20,   0x00000001),  # plaster
    "budavar_baroque_cream":     (16 << 20,   0x00000001),  # plaster
    "budavar_castle_brick":      ( 2 << 20,   0x00000001),  # brick
    "budavar_window_dark":       ( 9 << 20,   0x00000001),  # glass
    "budavar_stained_glass":     ( 9 << 20,   0x00000001),  # glass
    "budavar_paving_flagstone":  (17 << 20,   0x00000001),  # rock
    "budavar_marble_checker":    (17 << 20,   0x00000001),  # rock
    "budavar_royal_carpet":      ( 3 << 20,   0x00000001),  # carpet
    "budavar_damask_wall":       (16 << 20,   0x00000001),  # plaster
    "budavar_zsolnay_hearth":    ( 2 << 20,   0x00000001),  # brick
    "budavar_coffered_ceiling":  (16 << 20,   0x00000001),  # plaster
    "budavar_park_grass":        (10 << 20,   0x00000001),  # grass
    "budavar_danube_water":      (20 << 20,   0x00000001),  # water
    "budavar_city_facade":       ( 2 << 20,   0x00000001),  # brick

    # 8 bespoke v1.9 Budapest heritage, foliage, signage & café materials
    "budavar_zsolnay_eosin":     (17 << 20,   0x00000001),  # rock / glazed ceramic tile
    "budavar_foliage_ivy":       (10 << 20,   0x00000001),  # grass / foliage
    "budavar_foliage_bark":      ( 1 << 20,   0x00000001),  # bark
    "budavar_geranium_box":      (10 << 20,   0x00000001),  # grass / floral foliage
    "budavar_shelter_sign":      (17 << 20,   0x00000001),  # rock / limestone plaque
    "budavar_ruszwurm_sign":     (13 << 20,   0x00000001),  # metal / enamel sign
    "budavar_litfas_poster":     (15 << 20,   0x00000001),  # paper / poster collage
    "budavar_awning_stripe":     ( 4 << 20,   0x00000001),  # cloth / café awning

    # 4 bespoke v2.0 volumetric godray, tower clock & 1943 Budapest heritage enamel signage materials
    "budavar_godray_beam":       (0x00000000, 0x00000004),  # non-colliding translucent sunlit godray shaft
    "budavar_tower_clock":       (13 << 20,   0x00000001),  # metal / gilded Matthias Church tower clock
    "budavar_arany_sas_sign":    (13 << 20,   0x00000001),  # metal / 1943 Arany Sas Patika enamel sign
    "budavar_posta_sign":        (13 << 20,   0x00000001),  # metal / 1943 M. Kir. Posta & Tárnok u. 7 enamel sign
}

ALLOWED_NON_CUSTOM_MATS = {
    "caulk", "nodraw", "clip", "clip_player", "clip_missile", "trigger", "ladder", "sky_toujane",
}

STOCK_TO_BUDAVAR_MAT = {
    "mtl_caen_trim_ext_church_01":     "budavar_trim_limestone",
    "mtl_caen_trim_church_int_01":     "budavar_trim_limestone",
    "dawnville2_windowframe01":        "budavar_trim_limestone",
    "dawnville2_windowframe02":        "budavar_trim_limestone",
    "mtl_caen_church_altartablefront": "budavar_trim_limestone",
    "duhoc_wood_beam1":                "budavar_dark_oak",
    "dawnville2_wood_boards01":        "budavar_dark_oak",
    "mtl_caen_ceiling_wood_01":        "budavar_dark_oak",
    "mtl_caen_int_woodpanel":          "budavar_st_stephen_panel",
    "duhoc_metal_bunkertrim":          "budavar_wrought_iron",
    "mtl_caen_column_stone_01":        "budavar_column_fluted",
    "mtl_caen_column_stone_02":        "budavar_column_fluted",
    "mtl_caen_stair_run_ext_01":       "budavar_stair_tread",
    "mtl_caen_stair_run_int_01":       "budavar_stair_tread",
    "mtl_caen_stair_run_church_01":    "budavar_stair_tread",
    "mtl_caen_stair_rise_ext_01":      "budavar_stair_riser",
    "mtl_caen_stair_rise_int_01":      "budavar_stair_riser",
    "mtl_caen_stair_rise_church_01":   "budavar_stair_riser",
    "v_wood_step_top01":               "budavar_wood_step",
    "v_wood_step_rise01":              "budavar_wood_step",
    "mtl_caen_wall_ext_church_01":     "budavar_gothic_ashlar",
    "v_stonewall01":                   "budavar_gothic_ashlar",
    "duhoc_stone_wall":                "budavar_cliff_rock",
    "mtl_caen_roof_slatebluegray_01":  "budavar_copper_slate",
    "mtl_caen_roof_clay_red_01":       "budavar_terracotta_roof",
    "dawnville2_clay_rooftiles01":     "budavar_terracotta_roof",
    "dawnville2_plaster_wall03":       "budavar_baroque_ochre",
    "mtl_caen_wall_ext_plaster_02":    "budavar_baroque_ochre",
    "mtl_caen_wall_ext_plaster_01":    "budavar_baroque_cream",
    "egypt_brick_red_arch1":           "budavar_castle_brick",
    "egypt_brick_red_arch2":           "budavar_castle_brick",
    "mtl_caen_wall_brickred_01":       "budavar_castle_brick",
    "dawnville2_wartorn_brick03":      "budavar_castle_brick",
    "mtl_black_window":                "budavar_window_dark",
    "mtl_caen_window_ext_stainglass_01": "budavar_stained_glass",
    "mtl_caen_window_ext_stainglass_02": "budavar_stained_glass",
    "mtl_caen_floor_ext_01":           "budavar_paving_flagstone",
    "mtl_caen_floor_int_stone_01":     "budavar_paving_flagstone",
    "mtl_caen_floor_hexagontiles_01":  "budavar_paving_flagstone",
    "mtl_caen_floor_int_church_01":    "budavar_marble_checker",
    "mtl_caen_floor_int_carpet_01":    "budavar_royal_carpet",
    "mtl_caen_int_wallpaper_01":       "budavar_damask_wall",
    "v_fireplace01":                   "budavar_zsolnay_hearth",
    "mtl_caen_ceiling_01":             "budavar_coffered_ceiling",
    "mtl_caen_ceiling_02":             "budavar_coffered_ceiling",
    "mtl_caen_fullgrass_01":           "budavar_park_grass",
    "water_duhoc":                     "budavar_danube_water",
}


def resolve_material(name: str) -> str:
    """Translates any external .gdf stock brush material into its guaranteed self-contained budavar_* asset."""
    out = STOCK_TO_BUDAVAR_MAT.get(name, name)
    if out not in ALLOWED_NON_CUSTOM_MATS and not out.startswith("budavar_"):
        raise ValueError(f"Unverified external brush material '{out}' (originally '{name}') is blocked in v1.3!")
    return out


def infer_material_flags(name: str) -> tuple[int, int]:
    name = resolve_material(name)
    if name in MATERIAL_FLAGS_DB:
        return MATERIAL_FLAGS_DB[name]
    mat_disk = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "iwd_staging", "materials", name)
    if os.path.isfile(mat_disk):
        try:
            with open(mat_disk, "rb") as mf:
                hdr = mf.read(68)
            if len(hdr) >= 44:
                sf, cf = struct.unpack_from("<II", hdr, 36)
                return (int(sf), int(cf))
        except OSError:
            pass
    nl = name.lower()
    if "vista" in nl:
        return (0x00000000, 0x00000001)
    if "water" in nl or "danube" in nl:
        return (20 << 20, 0x00000001)  # water
    if "wood" in nl or "oak" in nl or "panel" in nl:
        return (21 << 20, 0x00000001)  # wood
    if "brick" in nl or "rooftile" in nl or "clay" in nl or "hearth" in nl or "terracotta" in nl or "facade" in nl:
        return (2 << 20, 0x00000001)   # brick
    if "plaster" in nl or "wallpaper" in nl or "damask" in nl or "ceiling" in nl or "baroque" in nl or "stucco" in nl:
        return (16 << 20, 0x00000001)  # plaster
    if "carpet" in nl or "velvet" in nl:
        return (3 << 20, 0x00000001)   # carpet
    if "cloth" in nl or "banner" in nl:
        return (4 << 20, 0x00000001)   # cloth
    if "glass" in nl or "stainglass" in nl or "window" in nl:
        return (9 << 20, 0x00000001)   # glass (opaque)
    if "iron" in nl or "metal" in nl or "copper" in nl or "steel" in nl or "chain" in nl:
        return (13 << 20, 0x00000001)  # metal
    if "cobble" in nl or "asphalt" in nl or "sidewalk" in nl:
        return (22 << 20, 0x00000001)  # asphalt
    if "bark" in nl:
        return (1 << 20, 0x00000001)   # bark
    if "grass" in nl or "forest" in nl or "hill" in nl or "foliage" in nl or "ivy" in nl or "geranium" in nl:
        return (10 << 20, 0x00000001)  # grass
    if "awning" in nl:
        return (4 << 20, 0x00000001)   # cloth
    return (17 << 20, 0x00000001)


@dataclass
class QuadFace:
    """Arbitrary convex 4-vertex face with outward normal, world/explicit UVs, and lighting flags."""
    verts: list[tuple[float, float, float]]  # 4 vertices in CCW order when viewed from +normal
    normal: tuple[float, float, float]
    material: str
    uvs: Optional[list[tuple[float, float]]] = None
    tex_scale: float = 128.0
    unlit: bool = False
    casts_shadow: bool = True
    color_rgba: tuple[int, int, int, int] = (255, 255, 255, 255)
    sector_id: int = 0


@dataclass
class TriFace:
    """Arbitrary 3-vertex triangle (for conical spires, pitched roofs, pediments)."""
    verts: list[tuple[float, float, float]]  # 3 vertices in CCW order when viewed from +normal
    normal: tuple[float, float, float]
    material: str
    uvs: Optional[list[tuple[float, float]]] = None
    tex_scale: float = 128.0
    unlit: bool = False
    casts_shadow: bool = True
    color_rgba: tuple[int, int, int, int] = (255, 255, 255, 255)
    sector_id: int = 0


@dataclass
class SmoothMesh:
    """Indexed smooth-shaded 3D triangle mesh with contiguous KxK lightmap sub-patch & aerial haze."""
    positions: np.ndarray          # (V, 3) float32
    normals: np.ndarray            # (V, 3) float32
    uvs: np.ndarray                # (V, 2) float32
    lm_uvs_norm: np.ndarray        # (V, 2) float32 in [0, 1]^2
    colors: np.ndarray             # (V, 4) uint8
    tris: np.ndarray               # (T, 3) int32
    material: str
    lm_patch_tiles: int = 8
    unlit: bool = False
    alpha_blend: bool = False
    haze_rgb: tuple[int, int, int] = (196, 216, 238)
    vertex_ao: Optional[np.ndarray] = None
    vertex_haze: Optional[np.ndarray] = None
    sector_id: int = 0


CONTENTS_DETAIL_FLAG = 134217728  # 0x08000000 in CoD2 Radiant iwmap 4


@dataclass
class ConvexBrush:
    """Axis-aligned or bevel-clipped solid brush for LUMP_BRUSHES & iwmap 4 export."""
    mins: tuple[float, float, float]
    maxs: tuple[float, float, float]
    materials: dict[str, str]  # keys: nx, px, ny, py, nz, pz
    bevel_planes: list[tuple[tuple[float, float, float], float, str]] = field(default_factory=list)
    is_detail: bool = False
    non_colliding: bool = False
    tex_scale: tuple[float, float] = (128.0, 128.0)
    tex_offset: tuple[float, float] = (0.0, 0.0)
    tex_rot: float = 0.0
    sector_id: int = 0


class CoD2MapBuilder:
    def __init__(self, map_name: str = "mp_budavar"):
        self.map_name = map_name
        self.current_sector: int = 0
        self.world_brushes: list[ConvexBrush] = []
        self.submodels: list[tuple[dict[str, str], list[ConvexBrush]]] = []  # (entity_kv, brushes)
        self.faces: list[QuadFace | TriFace] = []
        self.smooth_meshes: list[SmoothMesh] = []
        self.entities: list[dict[str, str]] = []
        # Point lights (indoor warm lanterns, church chandeliers, casemate torches, St Stephen Hall)
        self.point_lights: list[tuple[tuple[float, float, float], tuple[float, float, float], float]] = []

        # Sunny Budapest late-morning sun (shining from ESE across the Danube: azimuth 118 deg, elev 53 deg)
        az = math.radians(118.0)
        el = math.radians(53.0)
        # Vector pointing TOWARD the sun
        self.sun_to_sky = np.array([
            math.cos(el) * math.cos(az),
            math.cos(el) * math.sin(az),
            math.sin(el),
        ], dtype=np.float32)
        self.sun_to_sky /= np.linalg.norm(self.sun_to_sky)

    def set_sector(self, sector_id: int):
        """Sets the active spatial sector tag for per-sector structural/detail brush accounting."""
        self.current_sector = sector_id

    def add_point_light(self, origin: tuple[float, float, float], color_rgb=(1.0, 0.84, 0.58), radius=340.0):
        self.point_lights.append((origin, color_rgb, radius))

    def add_entity(self, **kwargs):
        ent = {k: str(v) for k, v in kwargs.items()}
        self.entities.append(ent)

    def add_misc_model(self, model: str, origin: tuple[float, float, float], angles=(0, 0, 0), scale: float = 1.0):
        kv = {
            "classname": "misc_model",
            "model": f"xmodel/{model}",
            "origin": f"{origin[0]:.1f} {origin[1]:.1f} {origin[2]:.1f}",
            "angles": f"{angles[0]:.1f} {angles[1]:.1f} {angles[2]:.1f}",
        }
        if abs(scale - 1.0) > 1e-3:
            kv["modelscale"] = f"{scale:.2f}"
        self.entities.append(kv)

    def add_trigger_box(self, mins: tuple[float, float, float], maxs: tuple[float, float, float], **kv):
        brush = ConvexBrush(
            mins=mins,
            maxs=maxs,
            materials={k: "trigger" for k in ("nx", "px", "ny", "py", "nz", "pz")},
            is_detail=False,
            sector_id=self.current_sector,
        )
        cx = 0.5 * (mins[0] + maxs[0])
        cy = 0.5 * (mins[1] + maxs[1])
        cz = 0.5 * (mins[2] + maxs[2])
        ent_kv = {k: str(v) for k, v in kv.items()}
        if "origin" not in ent_kv:
            ent_kv["origin"] = f"{cx:.1f} {cy:.1f} {cz:.1f}"
        self.submodels.append((ent_kv, [brush]))

    def add_box(
        self,
        x0: float, y0: float, z0: float,
        x1: float, y1: float, z1: float,
        mat_all: str = "budavar_soskut_stone",
        mats: Optional[dict[str, str]] = None,
        tex_scale: float = 128.0,
        collide: bool = True,
        render: bool = True,
        unlit: bool = False,
        casts_shadow: bool = True,
        face_uvs: Optional[dict[str, list[tuple[float, float]]]] = None,
        detail: bool = False,
        visible_faces: Optional[tuple[str, ...] | set[str]] = None,
        tex_scale_xy: Optional[tuple[float, float]] = None,
        tex_offset: tuple[float, float] = (0.0, 0.0),
        tex_rot: float = 0.0,
        emit_map_brush: bool = False,
    ):
        assert x0 < x1 and y0 < y1 and z0 < z1, f"Degenerate box: {(x0,y0,z0)}..{(x1,y1,z1)}"
        all_keys = ("nx", "px", "ny", "py", "nz", "pz")
        mat_all_r = resolve_material(mat_all)
        if visible_faces is not None:
            vis_set = set(visible_faces)
            m = {k: (mat_all_r if k in vis_set else "caulk") for k in all_keys}
        else:
            m = {k: mat_all_r for k in all_keys}
        if mats:
            m.update({k: resolve_material(v) for k, v in mats.items()})

        ts_xy = tex_scale_xy if tex_scale_xy is not None else (tex_scale, tex_scale)

        if collide or emit_map_brush:
            self.world_brushes.append(ConvexBrush(
                mins=(x0, y0, z0),
                maxs=(x1, y1, z1),
                materials=m,
                is_detail=detail,
                non_colliding=(not collide),
                tex_scale=ts_xy,
                tex_offset=tex_offset,
                tex_rot=tex_rot,
                sector_id=self.current_sector,
            ))

        if not render:
            return

        # Emit visible faces (skip caulk / nodraw / clip / trigger / ladder)
        skip_render = {"caulk", "nodraw", "clip", "clip_player", "clip_missile", "trigger", "ladder"}

        # Exact CCW vertex order when viewed from outside along +normal:
        face_defs = [
            ("nx", (-1.0, 0.0, 0.0), [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)]),
            ("px", ( 1.0, 0.0, 0.0), [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]),
            ("ny", ( 0.0,-1.0, 0.0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]),
            ("py", ( 0.0, 1.0, 0.0), [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)]),
            ("nz", ( 0.0, 0.0,-1.0), [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)]),
            ("pz", ( 0.0, 0.0, 1.0), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]),
        ]

        rot_rad = math.radians(tex_rot) if abs(tex_rot) > 1e-4 else 0.0
        cos_r = math.cos(rot_rad)
        sin_r = math.sin(rot_rad)

        for key, nrm, vlist in face_defs:
            fmat = m[key]
            if fmat in skip_render:
                continue
            is_sky = fmat.startswith("sky_")
            uv_override = face_uvs.get(key) if face_uvs else None
            if uv_override is None and (tex_scale_xy is not None or tex_offset != (0.0, 0.0) or abs(tex_rot) > 1e-4):
                _, t_vec, b_vec = self._tangent_basis(nrm)
                uv_override = []
                for vx, vy, vz in vlist:
                    vp = np.array([vx, vy, vz], dtype=np.float32)
                    ru = float(np.dot(vp, t_vec))
                    rv = -float(np.dot(vp, b_vec))
                    if abs(tex_rot) > 1e-4:
                        ru, rv = (ru * cos_r - rv * sin_r), (ru * sin_r + rv * cos_r)
                    u_f = (ru + tex_offset[0]) / ts_xy[0]
                    v_f = (rv + tex_offset[1]) / ts_xy[1]
                    uv_override.append((u_f, v_f))

            self.faces.append(QuadFace(
                verts=vlist,
                normal=nrm,
                material=fmat,
                uvs=uv_override,
                tex_scale=tex_scale,
                unlit=(unlit or is_sky),
                casts_shadow=(casts_shadow and not is_sky and collide),
                sector_id=self.current_sector,
            ))

    def add_detail_box(
        self,
        x0: float, y0: float, z0: float,
        x1: float, y1: float, z1: float,
        mat: str,
        visible_faces: tuple[str, ...] | set[str] = ("nx", "px", "ny", "py", "nz", "pz"),
        mats: Optional[dict[str, str]] = None,
        tex_scale: float = 64.0,
        tex_scale_xy: Optional[tuple[float, float]] = None,
        tex_offset: tuple[float, float] = (0.0, 0.0),
        tex_rot: float = 0.0,
        collide: bool = True,
        casts_shadow: bool = True,
        unlit: bool = False,
    ):
        """
        Adds a fine-grid architectural 'detail' brush (content flag 134217728 in .map)
        with automatic 'caulk' on all unseen/touching faces NOT in visible_faces (Zero Z-Fighting).
        """
        self.add_box(
            x0, y0, z0, x1, y1, z1,
            mat_all=mat,
            mats=mats,
            tex_scale=tex_scale,
            collide=collide,
            unlit=unlit,
            emit_map_brush=True,
            detail=True,
            visible_faces=visible_faces,
            tex_scale_xy=tex_scale_xy,
            tex_offset=tex_offset,
            tex_rot=tex_rot,
            casts_shadow=casts_shadow,
        )

    def add_sloped_wedge(
        self,
        x0: float, y0: float, z0: float,
        x1: float, y1: float, z1: float,
        slope_dir: str,  # '+x' (high at x1, low at x0), '-x', '+y', '-y'
        mat_slope: str,
        mat_sides: str = "caulk",
        mat_high_back: str = "caulk",
        mat_bottom: str = "caulk",
        tex_scale: float = 64.0,
        detail: bool = True,
        collide: bool = True,
        casts_shadow: bool = True,
        unlit: bool = False,
        render: bool = True,
    ):
        """
        Builds a genuine 5-sided sloped wedge brush (for weathered plinth drips, buttress caps,
        chimney shoulders, roof slopes, player-clip stair ramps & angled hills) in BOTH iwmap 4 (.map)
        AND IBSP v4 (.d3dbsp)!
        """
        assert x0 < x1 and y0 < y1 and z0 < z1
        mat_slope_r     = resolve_material(mat_slope)
        mat_sides_r     = resolve_material(mat_sides)
        mat_high_back_r = resolve_material(mat_high_back)
        mat_bottom_r    = resolve_material(mat_bottom)
        dx, dy, dz = (x1 - x0), (y1 - y0), (z1 - z0)
        if slope_dir == "+x":
            ln = math.hypot(dz, dx)
            snrm = (-dz / ln, 0.0, dx / ln)
            sdist = snrm[0] * x0 + snrm[2] * z0
            quad = [(x0, y1, z0), (x0, y0, z0), (x1, y0, z1), (x1, y1, z1)]
            tri_ny = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1)]
            tri_py = [(x1, y1, z0), (x0, y1, z0), (x1, y1, z1)]
            back_face = ("px", (1.0, 0.0, 0.0), [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)])
            mats = {"nx": "caulk", "px": mat_high_back_r, "ny": mat_sides_r, "py": mat_sides_r, "nz": mat_bottom_r, "pz": "caulk"}
            tris = [(tri_ny, (0.0, -1.0, 0.0)), (tri_py, (0.0, 1.0, 0.0))]
        elif slope_dir == "-x":
            ln = math.hypot(dz, dx)
            snrm = (dz / ln, 0.0, dx / ln)
            sdist = snrm[0] * x1 + snrm[2] * z0
            quad = [(x1, y0, z0), (x1, y1, z0), (x0, y1, z1), (x0, y0, z1)]
            tri_ny = [(x0, y0, z0), (x1, y0, z0), (x0, y0, z1)]
            tri_py = [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1)]
            back_face = ("nx", (-1.0, 0.0, 0.0), [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)])
            mats = {"nx": mat_high_back_r, "px": "caulk", "ny": mat_sides_r, "py": mat_sides_r, "nz": mat_bottom_r, "pz": "caulk"}
            tris = [(tri_ny, (0.0, -1.0, 0.0)), (tri_py, (0.0, 1.0, 0.0))]
        elif slope_dir == "+y":
            ln = math.hypot(dz, dy)
            snrm = (0.0, -dz / ln, dy / ln)
            sdist = snrm[1] * y0 + snrm[2] * z0
            quad = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)]
            tri_nx = [(x0, y1, z0), (x0, y0, z0), (x0, y1, z1)]
            tri_px = [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1)]
            back_face = ("py", (0.0, 1.0, 0.0), [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)])
            mats = {"nx": mat_sides_r, "px": mat_sides_r, "ny": "caulk", "py": mat_high_back_r, "nz": mat_bottom_r, "pz": "caulk"}
            tris = [(tri_nx, (-1.0, 0.0, 0.0)), (tri_px, (1.0, 0.0, 0.0))]
        elif slope_dir == "-y":
            ln = math.hypot(dz, dy)
            snrm = (0.0, dz / ln, dy / ln)
            sdist = snrm[1] * y1 + snrm[2] * z0
            quad = [(x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1)]
            tri_nx = [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1)]
            tri_px = [(x1, y0, z0), (x1, y1, z0), (x1, y0, z1)]
            back_face = ("ny", (0.0, -1.0, 0.0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)])
            mats = {"nx": mat_sides_r, "px": mat_sides_r, "ny": mat_high_back_r, "py": "caulk", "nz": mat_bottom_r, "pz": "caulk"}
            tris = [(tri_nx, (-1.0, 0.0, 0.0)), (tri_px, (1.0, 0.0, 0.0))]
        else:
            raise ValueError(slope_dir)

        if mat_slope_r in {"clip_player", "clip", "clip_missile"}:
            mats = {k: mat_slope_r for k in ("nx", "px", "ny", "py", "nz", "pz")}

        self.world_brushes.append(ConvexBrush(
            mins=(x0, y0, z0),
            maxs=(x1, y1, z1),
            materials=mats,
            bevel_planes=[(snrm, sdist, mat_slope_r)],
            is_detail=detail,
            non_colliding=(not collide),
            tex_scale=(tex_scale, tex_scale),
            sector_id=self.current_sector,
        ))

        if not render:
            return

        skip_render = {"caulk", "nodraw", "clip", "clip_player", "clip_missile", "trigger", "ladder"}
        cs = (casts_shadow and collide)
        if render and mat_slope_r not in skip_render:
            self.faces.append(QuadFace(verts=quad, normal=snrm, material=mat_slope_r, tex_scale=tex_scale, unlit=unlit, casts_shadow=cs, sector_id=self.current_sector))
        if render and mat_sides_r not in skip_render:
            for tv, tn in tris:
                self.faces.append(TriFace(verts=tv, normal=tn, material=mat_sides_r, tex_scale=tex_scale, unlit=unlit, casts_shadow=cs, sector_id=self.current_sector))
        if render and mat_high_back_r not in skip_render:
            self.faces.append(QuadFace(verts=back_face[2], normal=back_face[1], material=mat_high_back_r, tex_scale=tex_scale, unlit=unlit, casts_shadow=cs, sector_id=self.current_sector))
        if render and mat_bottom_r not in skip_render:
            self.faces.append(QuadFace(verts=[(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], normal=(0.0, 0.0, -1.0), material=mat_bottom_r, tex_scale=tex_scale, unlit=unlit, casts_shadow=cs, sector_id=self.current_sector))

    def add_decal_panel(
        self,
        wall_axis: str,  # 'nx', 'px', 'ny', 'py'
        pos_fixed: float,
        u_min: float, u_max: float,
        z_min: float, z_max: float,
        material: str,
        uv_rect: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0),
        unlit: bool = False,
    ):
        """Places a crisp 0-collision visual poster, street plaque, banner, or panorama panel."""
        mat_r = resolve_material(material)
        u0, v0, u1, v1 = uv_rect
        uvs = [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
        if wall_axis == "nx":  # facing West (-X)
            verts = [(pos_fixed, u_max, z_min), (pos_fixed, u_min, z_min), (pos_fixed, u_min, z_max), (pos_fixed, u_max, z_max)]
            nrm = (-1.0, 0.0, 0.0)
        elif wall_axis == "px":  # facing East (+X)
            verts = [(pos_fixed, u_min, z_min), (pos_fixed, u_max, z_min), (pos_fixed, u_max, z_max), (pos_fixed, u_min, z_max)]
            nrm = (1.0, 0.0, 0.0)
        elif wall_axis == "ny":  # facing South (-Y)
            verts = [(u_min, pos_fixed, z_min), (u_max, pos_fixed, z_min), (u_max, pos_fixed, z_max), (u_min, pos_fixed, z_max)]
            nrm = (0.0, -1.0, 0.0)
        elif wall_axis == "py":  # facing North (+Y)
            verts = [(u_max, pos_fixed, z_min), (u_min, pos_fixed, z_min), (u_min, pos_fixed, z_max), (u_max, pos_fixed, z_max)]
            nrm = (0.0, 1.0, 0.0)
        else:
            raise ValueError(wall_axis)

        self.faces.append(QuadFace(
            verts=verts,
            normal=nrm,
            material=mat_r,
            uvs=uvs,
            unlit=unlit,
            casts_shadow=False,
            sector_id=self.current_sector,
        ))

    def add_conical_roof(
        self,
        cx: float, cy: float, z_base: float, z_tip: float,
        radius: float, sides: int, material: str, tex_scale: float = 128.0,
        collide: bool = True, casts_shadow: bool = True, unlit: bool = False,
    ):
        """Creates an N-sided conical stone/copper spire."""
        mat_r = resolve_material(material)
        tip = np.array([cx, cy, z_tip], dtype=np.float64)
        for i in range(sides):
            a0 = 2.0 * math.pi * i / sides
            a1 = 2.0 * math.pi * (i + 1) / sides
            p0 = np.array([cx + radius * math.cos(a0), cy + radius * math.sin(a0), z_base], dtype=np.float64)
            p1 = np.array([cx + radius * math.cos(a1), cy + radius * math.sin(a1), z_base], dtype=np.float64)
            cr = np.cross(p1 - p0, tip - p0)
            nrm = cr / (np.linalg.norm(cr) + 1e-9)
            self.faces.append(TriFace(
                verts=[tuple(p0), tuple(p1), tuple(tip)],
                normal=tuple(nrm),
                material=mat_r,
                uvs=[(0.0, 1.0), (1.0, 1.0), (0.5, 0.0)],
                tex_scale=tex_scale,
                unlit=unlit,
                casts_shadow=(casts_shadow and collide),
                sector_id=self.current_sector,
            ))
        if collide:
            r_in = radius * 0.65
            self.add_box(cx - r_in, cy - r_in, z_base, cx + r_in, cy + r_in, z_tip - 16.0, mat_all="clip", render=False, detail=True)

    def add_gable_roof(
        self,
        x0: float, y0: float, x1: float, y1: float, z_eave: float, z_ridge: float,
        ridge_axis: str, mat_roof: str, mat_gable: str, tex_scale: float = 128.0,
        detail: bool = False, collide: bool = True, casts_shadow: bool = True, unlit: bool = False,
    ):
        """Creates a real 2-wedge pitched gable roof in BOTH .map (iwmap 4) AND .d3dbsp!"""
        if ridge_axis == "y":
            xm = round(0.5 * (x0 + x1))
            self.add_sloped_wedge(x0, y0, z_eave, xm, y1, z_ridge, "+x", mat_roof, mat_sides=mat_gable, mat_high_back="caulk", mat_bottom="caulk", tex_scale=tex_scale, detail=detail, collide=collide, casts_shadow=casts_shadow, unlit=unlit)
            self.add_sloped_wedge(xm, y0, z_eave, x1, y1, z_ridge, "-x", mat_roof, mat_sides=mat_gable, mat_high_back="caulk", mat_bottom="caulk", tex_scale=tex_scale, detail=detail, collide=collide, casts_shadow=casts_shadow, unlit=unlit)
        else:
            ym = round(0.5 * (y0 + y1))
            self.add_sloped_wedge(x0, y0, z_eave, x1, ym, z_ridge, "+y", mat_roof, mat_sides=mat_gable, mat_high_back="caulk", mat_bottom="caulk", tex_scale=tex_scale, detail=detail, collide=collide, casts_shadow=casts_shadow, unlit=unlit)
            self.add_sloped_wedge(x0, ym, z_eave, x1, y1, z_ridge, "-y", mat_roof, mat_sides=mat_gable, mat_high_back="caulk", mat_bottom="caulk", tex_scale=tex_scale, detail=detail, collide=collide, casts_shadow=casts_shadow, unlit=unlit)

    # -------------------------------------------------------------------------
    # ZERO-Z-FIGHT 3D DETAIL-BRUSH ARCHITECTURAL PROP BUILDERS (REPLACE SP XMODELS)
    # -------------------------------------------------------------------------
    def add_church_pew(self, cx: float, cy: float, z0: float):
        """3D carved dark-oak Gothic church pew (replaces SP-only caen_churchpew_01)."""
        W = "budavar_dark_oak"
        # Two carved end standards [X: cx-56..cx-51 & cx+51..cx+56, Y: cy-14..cy+14, Z: z0..z0+36]
        self.add_detail_box(cx - 56.0, cy - 14.0, z0, cx - 51.0, cy + 14.0, z0 + 36.0, W, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
        self.add_detail_box(cx + 51.0, cy - 14.0, z0, cx + 56.0, cy + 14.0, z0 + 36.0, W, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
        # Carved seat plank between end standards [Z=z0+15..z0+18]
        self.add_detail_box(cx - 51.0, cy - 12.0, z0 + 15.0, cx + 51.0, cy + 10.0, z0 + 18.0, W, visible_faces=("ny", "nz", "pz"), tex_scale=48.0)
        # Slatted backrest strictly behind seat [Y=cy+10..cy+14, Z=z0+15..z0+35]
        self.add_detail_box(cx - 51.0, cy + 10.0, z0 + 15.0, cx + 51.0, cy + 14.0, z0 + 35.0, W, visible_faces=("ny", "py", "nz", "pz"), tex_scale=48.0)

    def add_wooden_table(self, cx: float, cy: float, z0: float, half_w: float = 34.0, half_d: float = 20.0):
        """3D carved walnut & oak table (replaces SP-only furniture_duhoc_table)."""
        TOP = "budavar_st_stephen_panel"
        LEG = "budavar_dark_oak"
        self.add_detail_box(cx - half_w, cy - half_d, z0 + 28.0, cx + half_w, cy + half_d, z0 + 32.0, TOP, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)
        for lx in (cx - half_w + 4.0, cx + half_w - 8.0):
            for ly in (cy - half_d + 4.0, cy + half_d - 8.0):
                self.add_detail_box(lx, ly, z0, lx + 4.0, ly + 4.0, z0 + 28.0, LEG, visible_faces=("nx", "px", "ny", "py"), tex_scale=24.0)

    def add_wooden_chair(self, cx: float, cy: float, z0: float):
        """3D carved oak café/guardroom chair (replaces SP-only furniture_duhoc_chair)."""
        W = "budavar_dark_oak"
        self.add_detail_box(cx - 10.0, cy - 10.0, z0 + 16.0, cx + 10.0, cy + 10.0, z0 + 19.0, W, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=24.0)
        for lx in (cx - 9.0, cx + 6.0):
            for ly in (cy - 9.0, cy + 6.0):
                self.add_detail_box(lx, ly, z0, lx + 3.0, ly + 3.0, z0 + 16.0, W, visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0)
        # Backrest uprights above seat
        self.add_detail_box(cx - 9.0, cy + 7.0, z0 + 19.0, cx + 9.0, cy + 10.0, z0 + 36.0, W, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=24.0)

    def add_chandelier_prop(self, cx: float, cy: float, z_top: float, drop: float = 28.0):
        """3D ornate wrought-iron chandelier with 4 glowing lantern bulbs (replaces light_lampornate_on)."""
        IRON = "budavar_wrought_iron"
        GLOW = "budavar_stained_glass"
        # Vertical chain stem strictly below ceiling plane z_top
        self.add_detail_box(cx - 1.5, cy - 1.5, z_top - drop, cx + 1.5, cy + 1.5, z_top, IRON, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=16.0, collide=False, casts_shadow=False)
        # Horizontal iron crossbar ring [Z = z_top - drop - 3 .. z_top - drop]
        self.add_detail_box(cx - 18.0, cy - 2.0, z_top - drop - 3.0, cx + 18.0, cy + 2.0, z_top - drop, IRON, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False, casts_shadow=False)
        self.add_detail_box(cx - 2.0, cy - 18.0, z_top - drop - 3.0, cx + 2.0, cy - 2.0, z_top - drop, IRON, visible_faces=("nx", "px", "ny", "nz", "pz"), tex_scale=16.0, collide=False, casts_shadow=False)
        self.add_detail_box(cx - 2.0, cy + 2.0, z_top - drop - 3.0, cx + 2.0, cy + 18.0, z_top - drop, IRON, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=16.0, collide=False, casts_shadow=False)
        for gx, gy in ((cx - 15.0, cy), (cx + 15.0, cy), (cx, cy - 15.0), (cx, cy + 15.0)):
            self.add_detail_box(gx - 2.5, gy - 2.5, z_top - drop, gx + 2.5, gy + 2.5, z_top - drop + 6.0, GLOW, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False, casts_shadow=False, unlit=True)

    def add_wall_lantern_prop(self, wall_x: float, cy: float, zc: float, side: str = "+x"):
        """3D wrought-iron wall lantern offset cleanly clear of wall plane (replaces prop_lamp01_on)."""
        IRON = "budavar_wrought_iron"
        GLOW = "budavar_stained_glass"
        if side == "+x":
            self.add_detail_box(wall_x, cy - 1.5, zc + 4.0, wall_x + 12.0, cy + 1.5, zc + 7.0, IRON, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False, casts_shadow=False)
            self.add_detail_box(wall_x + 6.0, cy - 4.0, zc - 6.0, wall_x + 14.0, cy + 4.0, zc + 4.0, GLOW, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=16.0, collide=False, casts_shadow=False, unlit=True)
            self.add_detail_box(wall_x + 5.0, cy - 5.0, zc + 4.0, wall_x + 15.0, cy + 5.0, zc + 8.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False, casts_shadow=False)
        elif side == "-x":
            self.add_detail_box(wall_x - 12.0, cy - 1.5, zc + 4.0, wall_x, cy + 1.5, zc + 7.0, IRON, visible_faces=("nx", "ny", "py", "nz", "pz"), tex_scale=16.0, collide=False, casts_shadow=False)
            self.add_detail_box(wall_x - 14.0, cy - 4.0, zc - 6.0, wall_x - 6.0, cy + 4.0, zc + 4.0, GLOW, visible_faces=("nx", "px", "ny", "py", "nz"), tex_scale=16.0, collide=False, casts_shadow=False, unlit=True)
            self.add_detail_box(wall_x - 15.0, cy - 5.0, zc + 4.0, wall_x - 5.0, cy + 5.0, zc + 8.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=16.0, collide=False, casts_shadow=False)

    def add_wrought_iron_gate(self, x0: float, x1: float, y_mid: float, z0: float, height: float = 112.0):
        """Half-open ornate Habsburg Gate wrought-iron wing clearly inset from doorway jambs (replaces caen_fence_gate_1)."""
        IRON = "budavar_wrought_iron"
        self.add_detail_box(x0, y_mid - 2.5, z0, x0 + 4.0, y_mid + 2.5, z0 + height + 8.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
        self.add_detail_box(x0 + 4.0, y_mid - 2.0, z0 + 6.0, x1, y_mid + 2.0, z0 + 12.0, IRON, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0)
        self.add_detail_box(x0 + 4.0, y_mid - 2.0, z0 + height - 8.0, x1, y_mid + 2.0, z0 + height, IRON, visible_faces=("px", "ny", "py", "nz", "pz"), tex_scale=32.0)
        for px in range(int(x0 + 14), int(x1), 10):
            self.add_detail_box(float(px), y_mid - 1.5, z0 + 12.0, float(px + 3), y_mid + 1.5, z0 + height - 8.0, IRON, visible_faces=("nx", "px", "ny", "py"), tex_scale=16.0, collide=False)

    def add_flak88_emplacement(self, cx: float, cy: float, z0: float):
        """Detailed 3D German 8.8cm Flak 36 AA gun emplacement (replaces SP-only german_artillery_flak88_static)."""
        IRON = "budavar_wrought_iron"
        # Cruciform outrigger base (center block + 4 disjoint arms, nz caulked on z0!)
        self.add_detail_box(cx - 12.0, cy - 12.0, z0, cx + 12.0, cy + 12.0, z0 + 10.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
        self.add_detail_box(cx - 56.0, cy - 6.0, z0, cx - 12.0, cy + 6.0, z0 + 8.0, IRON, visible_faces=("nx", "ny", "py", "pz"), tex_scale=32.0)
        self.add_detail_box(cx + 12.0, cy - 6.0, z0, cx + 56.0, cy + 6.0, z0 + 8.0, IRON, visible_faces=("px", "ny", "py", "pz"), tex_scale=32.0)
        self.add_detail_box(cx - 6.0, cy - 56.0, z0, cx + 6.0, cy - 12.0, z0 + 8.0, IRON, visible_faces=("nx", "px", "ny", "pz"), tex_scale=32.0)
        self.add_detail_box(cx - 6.0, cy + 12.0, z0, cx + 6.0, cy + 56.0, z0 + 8.0, IRON, visible_faces=("nx", "px", "py", "pz"), tex_scale=32.0)
        # Turntable pedestal [Z=10..34] + gun cradle [Z=34..52]
        self.add_detail_box(cx - 10.0, cy - 10.0, z0 + 10.0, cx + 10.0, cy + 10.0, z0 + 34.0, IRON, visible_faces=("nx", "px", "ny", "py"), tex_scale=32.0)
        self.add_detail_box(cx - 16.0, cy - 12.0, z0 + 34.0, cx + 16.0, cy + 12.0, z0 + 52.0, IRON, visible_faces=("nx", "px", "ny", "py", "pz"), tex_scale=32.0)
        # Armoured gun shield pointing North [Y=cy+12..cy+18, X=cx-28..cx+28, Z=22..68]
        self.add_detail_box(cx - 28.0, cy + 12.0, z0 + 22.0, cx + 28.0, cy + 18.0, z0 + 68.0, IRON, visible_faces=("nx", "px", "ny", "py", "nz", "pz"), tex_scale=48.0)
        # Long 88mm gun barrel & recoil recuperator protruding North [+Y]
        self.add_detail_box(cx - 3.0, cy + 18.0, z0 + 44.0, cx + 3.0, cy + 96.0, z0 + 50.0, IRON, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=32.0)
        self.add_detail_box(cx - 2.0, cy + 96.0, z0 + 45.0, cx + 2.0, cy + 148.0, z0 + 49.0, IRON, visible_faces=("nx", "px", "py", "nz", "pz"), tex_scale=24.0)
        self.add_box(cx - 48.0, cy - 48.0, z0, cx + 48.0, cy + 48.0, z0 + 64.0, mat_all="clip", render=False, detail=True)

    def add_stairs(
        self,
        x0: float, y0: float, x1: float, y1: float,
        z_bottom: float, z_top: float,
        direction: str,  # '+y', '-y', '+x', '-x'
        mat_top: str = "budavar_stair_tread",
        mat_riser: str = "budavar_stair_riser",
        mat_side: str = "budavar_soskut_stone",
        step_height: float = 8.0,
        detail: bool = True,
        nosing: float = 2.0,
        tread_thick: float = 2.0,
        caulk_sides: tuple[str, ...] = (),
        solid_under: bool = True,
        player_clip_ramp: bool = True,
    ):
        """
        Builds realistic micro-detailed CoD2 stairs:
        - Each step has a recessed riser block + overhanging tread slab with front nosing,
          and caulk on unseen rear/bottom/abutting faces (0 Z-Fighting).
        - solid_under=True fills solidly beneath every step i >= 1 down to z_bottom with
          visible_faces strictly limited to non-caulked exterior left/right cheek faces.
        - player_clip_ramp=True adds an invisible CONTENTS_PLAYERCLIP sloped wedge flush
          across all nosing tips + a flush top-step clip_player cap so 32x32x72 players
          glide effortlessly while bullets hit the real 3D treads/risers.
        """
        mat_top_r   = resolve_material(mat_top)
        mat_riser_r = resolve_material(mat_riser)
        mat_side_r  = resolve_material(mat_side)
        dz = z_top - z_bottom
        n_steps = max(2, int(round(dz / step_height)))
        sh = dz / n_steps
        c_set = set(caulk_sides)
        has_nosing = (sh > tread_thick + 1.0 and nosing > 0.0)
        eff_nosing = nosing if has_nosing else 0.0

        for i in range(n_steps):
            zt = round(z_bottom + (i + 1) * sh, 2)
            zb_step = round(z_bottom + i * sh, 2)
            zt_riser = round(zt - tread_thick, 2) if has_nosing else zt

            if direction == "+y":
                sy0 = round(y0 + (y1 - y0) * (i / n_steps), 2)
                sy1 = round(y0 + (y1 - y0) * ((i + 1) / n_steps), 2)
                if solid_under and i >= 1 and zb_step > z_bottom:
                    vis_u = {"nx", "px"} - c_set
                    self.add_box(x0, sy0, z_bottom, x1, sy1, zb_step, mat_all=mat_side_r, visible_faces=vis_u, tex_scale=64.0, detail=detail, emit_map_brush=True)
                vis_r = {"ny", "nx", "px"} - c_set
                self.add_box(x0, sy0, zb_step, x1, sy1, zt_riser, mat_all=mat_side_r, visible_faces=vis_r, mats={"ny": mat_riser_r if "ny" in vis_r else "caulk"}, tex_scale=64.0, detail=detail, emit_map_brush=True)
                if zt_riser < zt:
                    vis_t = {"pz", "ny", "nz", "nx", "px"} - c_set
                    self.add_box(x0, sy0 - eff_nosing, zt_riser, x1, sy1, zt, mat_all=mat_top_r, visible_faces=vis_t, mats={"nx": mat_side_r if "nx" in vis_t else "caulk", "px": mat_side_r if "px" in vis_t else "caulk"}, tex_scale=64.0, detail=detail, emit_map_brush=True)
            elif direction == "-y":
                sy1 = round(y1 - (y1 - y0) * (i / n_steps), 2)
                sy0 = round(y1 - (y1 - y0) * ((i + 1) / n_steps), 2)
                if solid_under and i >= 1 and zb_step > z_bottom:
                    vis_u = {"nx", "px"} - c_set
                    self.add_box(x0, sy0, z_bottom, x1, sy1, zb_step, mat_all=mat_side_r, visible_faces=vis_u, tex_scale=64.0, detail=detail, emit_map_brush=True)
                vis_r = {"py", "nx", "px"} - c_set
                self.add_box(x0, sy0, zb_step, x1, sy1, zt_riser, mat_all=mat_side_r, visible_faces=vis_r, mats={"py": mat_riser_r if "py" in vis_r else "caulk"}, tex_scale=64.0, detail=detail, emit_map_brush=True)
                if zt_riser < zt:
                    vis_t = {"pz", "py", "nz", "nx", "px"} - c_set
                    self.add_box(x0, sy0, zt_riser, x1, sy1 + eff_nosing, zt, mat_all=mat_top_r, visible_faces=vis_t, mats={"nx": mat_side_r if "nx" in vis_t else "caulk", "px": mat_side_r if "px" in vis_t else "caulk"}, tex_scale=64.0, detail=detail, emit_map_brush=True)
            elif direction == "+x":
                sx0 = round(x0 + (x1 - x0) * (i / n_steps), 2)
                sx1 = round(x0 + (x1 - x0) * ((i + 1) / n_steps), 2)
                if solid_under and i >= 1 and zb_step > z_bottom:
                    vis_u = {"ny", "py"} - c_set
                    self.add_box(sx0, y0, z_bottom, sx1, y1, zb_step, mat_all=mat_side_r, visible_faces=vis_u, tex_scale=64.0, detail=detail, emit_map_brush=True)
                vis_r = {"nx", "ny", "py"} - c_set
                self.add_box(sx0, y0, zb_step, sx1, y1, zt_riser, mat_all=mat_side_r, visible_faces=vis_r, mats={"nx": mat_riser_r if "nx" in vis_r else "caulk"}, tex_scale=64.0, detail=detail, emit_map_brush=True)
                if zt_riser < zt:
                    vis_t = {"pz", "nx", "nz", "ny", "py"} - c_set
                    self.add_box(sx0 - eff_nosing, y0, zt_riser, sx1, y1, zt, mat_all=mat_top_r, visible_faces=vis_t, mats={"ny": mat_side_r if "ny" in vis_t else "caulk", "py": mat_side_r if "py" in vis_t else "caulk"}, tex_scale=64.0, detail=detail, emit_map_brush=True)
            elif direction == "-x":
                sx1 = round(x1 - (x1 - x0) * (i / n_steps), 2)
                sx0 = round(x1 - (x1 - x0) * ((i + 1) / n_steps), 2)
                if solid_under and i >= 1 and zb_step > z_bottom:
                    vis_u = {"ny", "py"} - c_set
                    self.add_box(sx0, y0, z_bottom, sx1, y1, zb_step, mat_all=mat_side_r, visible_faces=vis_u, tex_scale=64.0, detail=detail, emit_map_brush=True)
                vis_r = {"px", "ny", "py"} - c_set
                self.add_box(sx0, y0, zb_step, sx1, y1, zt_riser, mat_all=mat_side_r, visible_faces=vis_r, mats={"px": mat_riser_r if "px" in vis_r else "caulk"}, tex_scale=64.0, detail=detail, emit_map_brush=True)
                if zt_riser < zt:
                    vis_t = {"pz", "px", "nz", "ny", "py"} - c_set
                    self.add_box(sx0, y0, zt_riser, sx1 + eff_nosing, y1, zt, mat_all=mat_top_r, visible_faces=vis_t, mats={"ny": mat_side_r if "ny" in vis_t else "caulk", "py": mat_side_r if "py" in vis_t else "caulk"}, tex_scale=64.0, detail=detail, emit_map_brush=True)
            else:
                raise ValueError(direction)

        if player_clip_ramp and n_steps >= 2:
            z_tip_0 = round(z_bottom + sh, 2)
            z_tip_top = round(z_top, 2)
            if direction == "+y":
                y_tip_0 = round(y0 - eff_nosing, 2)
                sy0_top = round(y0 + (y1 - y0) * ((n_steps - 1) / n_steps), 2)
                y_tip_top = round(sy0_top - eff_nosing, 2)
                if y_tip_0 < y_tip_top and z_tip_0 < z_tip_top:
                    self.add_sloped_wedge(x0, y_tip_0, z_tip_0, x1, y_tip_top, z_tip_top, "+y", "clip_player", render=False, detail=True, collide=True, casts_shadow=False)
                if y_tip_top < y1:
                    self.add_box(x0, y_tip_top, z_bottom, x1, y1, z_tip_top, mat_all="clip_player", render=False, detail=True, collide=True, casts_shadow=False)
            elif direction == "-y":
                y_tip_0 = round(y1 + eff_nosing, 2)
                sy1_top = round(y1 - (y1 - y0) * ((n_steps - 1) / n_steps), 2)
                y_tip_top = round(sy1_top + eff_nosing, 2)
                if y_tip_top < y_tip_0 and z_tip_0 < z_tip_top:
                    self.add_sloped_wedge(x0, y_tip_top, z_tip_0, x1, y_tip_0, z_tip_top, "-y", "clip_player", render=False, detail=True, collide=True, casts_shadow=False)
                if y0 < y_tip_top:
                    self.add_box(x0, y0, z_bottom, x1, y_tip_top, z_tip_top, mat_all="clip_player", render=False, detail=True, collide=True, casts_shadow=False)
            elif direction == "+x":
                x_tip_0 = round(x0 - eff_nosing, 2)
                sx0_top = round(x0 + (x1 - x0) * ((n_steps - 1) / n_steps), 2)
                x_tip_top = round(sx0_top - eff_nosing, 2)
                if x_tip_0 < x_tip_top and z_tip_0 < z_tip_top:
                    self.add_sloped_wedge(x_tip_0, y0, z_tip_0, x_tip_top, y1, z_tip_top, "+x", "clip_player", render=False, detail=True, collide=True, casts_shadow=False)
                if x_tip_top < x1:
                    self.add_box(x_tip_top, y0, z_bottom, x1, y1, z_tip_top, mat_all="clip_player", render=False, detail=True, collide=True, casts_shadow=False)
            elif direction == "-x":
                x_tip_0 = round(x1 + eff_nosing, 2)
                sx1_top = round(x1 - (x1 - x0) * ((n_steps - 1) / n_steps), 2)
                x_tip_top = round(sx1_top + eff_nosing, 2)
                if x_tip_top < x_tip_0 and z_tip_0 < z_tip_top:
                    self.add_sloped_wedge(x_tip_top, y0, z_tip_0, x_tip_0, y1, z_tip_top, "-x", "clip_player", render=False, detail=True, collide=True, casts_shadow=False)
                if x0 < x_tip_top:
                    self.add_box(x0, y0, z_bottom, x_tip_top, y1, z_tip_top, mat_all="clip_player", render=False, detail=True, collide=True, casts_shadow=False)

    # -------------------------------------------------------------------------
    # v1.4 SMOOTHMESH 3D VISTA & ARCHITECTURAL GEOMETRY ENGINE (5 PUBLIC APIS)
    # -------------------------------------------------------------------------
    def add_terrain_heightfield(
        self,
        x_grid,
        y_grid,
        z_grid,
        material: str,
        uv_scale: float = 256.0,
        lm_patch_tiles: int = 12,
        haze_rgb: tuple[int, int, int] = (196, 216, 238),
        haze_start_r: float = 1700.0,
        haze_end_r: float = 4400.0,
        max_haze: float = 0.45,
        ao_strength: float = 0.22,
        max_radius: float = 4400.0,
    ) -> None:
        """
        Builds a smooth indexed 3D terrain heightfield SmoothMesh from 2D (Nx, Ny) grids with:
        - Radial clipping/clamping to max_radius (drops exterior triangles, clamps straddling vertices)
        - Smooth area-weighted vertex normals
        - Multi-scale Laplacian valley ambient occlusion (ao_strength)
        - Radial aerial-perspective distance haze ((r - haze_start_r)/(haze_end_r - haze_start_r) up to max_haze)
        """
        mat_r = resolve_material(material)
        zg = np.asarray(z_grid, dtype=np.float32)
        xg = np.asarray(x_grid, dtype=np.float32)
        yg = np.asarray(y_grid, dtype=np.float32)
        if xg.ndim == 1 and yg.ndim == 1 and zg.ndim == 2:
            if zg.shape == (xg.shape[0], yg.shape[0]):
                xg, yg = np.meshgrid(xg, yg, indexing="ij")
            elif zg.shape == (yg.shape[0], xg.shape[0]):
                xg, yg = np.meshgrid(xg, yg, indexing="xy")
        assert xg.shape == yg.shape == zg.shape and xg.ndim == 2, f"Expected matching 2D grids, got {xg.shape}, {yg.shape}, {zg.shape}"
        nx, ny = xg.shape
        if nx < 2 or ny < 2:
            return

        # Multi-scale Laplacian valley AO on the unclipped heightfield
        zp1 = np.pad(zg, 1, mode="edge")
        mean3 = (
            zp1[:-2, :-2] + zp1[:-2, 1:-1] + zp1[:-2, 2:]
            + zp1[1:-1, :-2] + zp1[1:-1, 2:]
            + zp1[2:, :-2] + zp1[2:, 1:-1] + zp1[2:, 2:]
        ) / 8.0
        zp2 = np.pad(zg, 2, mode="edge")
        mean5 = (
            zp2[:-4, 2:-2] + zp2[4:, 2:-2] + zp2[2:-2, :-4] + zp2[2:-2, 4:]
            + zp2[:-4, :-4] + zp2[:-4, 4:] + zp2[4:, :-4] + zp2[4:, 4:]
        ) / 8.0
        dx_step = float(np.mean(np.hypot(np.diff(xg, axis=0), np.diff(yg, axis=0)))) if nx > 1 else 64.0
        dy_step = float(np.mean(np.hypot(np.diff(xg, axis=1), np.diff(yg, axis=1)))) if ny > 1 else 64.0
        h_step = max(8.0, 0.5 * (dx_step + dy_step))
        concavity = np.clip(0.55 * (mean3 - zg) / h_step + 0.45 * (mean5 - zg) / (2.0 * h_step), 0.0, 2.0)
        ao_grid = (1.0 - float(ao_strength) * np.tanh(concavity * 1.6)).astype(np.float32)

        pos = np.stack([xg.ravel(), yg.ravel(), zg.ravel()], axis=1).astype(np.float32)
        radii_orig = np.hypot(pos[:, 0], pos[:, 1])

        ii, jj = np.meshgrid(np.arange(nx - 1, dtype=np.int32), np.arange(ny - 1, dtype=np.int32), indexing="ij")
        v00 = (ii * ny + jj).ravel()
        v10 = ((ii + 1) * ny + jj).ravel()
        v11 = ((ii + 1) * ny + (jj + 1)).ravel()
        v01 = (ii * ny + (jj + 1)).ravel()

        tris_a = np.stack([v00, v10, v11], axis=1)
        tris_b = np.stack([v00, v11, v01], axis=1)
        tris = np.concatenate([tris_a, tris_b], axis=0)

        # Drop triangles completely outside max_radius; radially clamp straddling vertices to max_radius
        if max_radius is not None and max_radius > 0.0:
            mr = float(max_radius)
            tri_r_min = np.minimum.reduce([radii_orig[tris[:, 0]], radii_orig[tris[:, 1]], radii_orig[tris[:, 2]]])
            tris = tris[tri_r_min < mr - 0.5]
            if tris.shape[0] == 0:
                return
            outside_v = radii_orig > mr
            if np.any(outside_v):
                scale = (mr / np.maximum(radii_orig[outside_v], 1e-6)).astype(np.float32)
                pos[outside_v, 0] *= scale
                pos[outside_v, 1] *= scale

        # Ensure every heightfield triangle winds CCW wrt +Z upward normal and skip degenerate slivers
        p0 = pos[tris[:, 0]]
        p1 = pos[tris[:, 1]]
        p2 = pos[tris[:, 2]]
        cr = np.cross(p1 - p0, p2 - p0)
        flip = cr[:, 2] < 0.0
        if np.any(flip):
            tris[flip, 1], tris[flip, 2] = tris[flip, 2].copy(), tris[flip, 1].copy()
            cr[flip] = -cr[flip]
        valid_mask = (np.sum(cr * cr, axis=1) > 1.0e-3) & (cr[:, 2] > 1.0e-4)
        tris = tris[valid_mask]
        cr = cr[valid_mask]
        if tris.shape[0] == 0:
            return

        # Compact to referenced vertices only
        used_v = np.unique(tris.ravel())
        remap = np.full(pos.shape[0], -1, dtype=np.int32)
        remap[used_v] = np.arange(used_v.shape[0], dtype=np.int32)
        pos = pos[used_v]
        ao_flat = ao_grid.ravel()[used_v]
        tris = remap[tris]

        # Smooth area-weighted vertex normals (cr magnitude == 2 * triangle area)
        v_nrm = np.zeros_like(pos, dtype=np.float64)
        cr64 = cr.astype(np.float64)
        np.add.at(v_nrm, tris[:, 0], cr64)
        np.add.at(v_nrm, tris[:, 1], cr64)
        np.add.at(v_nrm, tris[:, 2], cr64)
        nlen = np.linalg.norm(v_nrm, axis=1, keepdims=True)
        bad_n = (nlen[:, 0] < 1e-6)
        v_nrm = np.where(nlen > 1e-6, v_nrm / np.maximum(nlen, 1e-9), 0.0)
        v_nrm[bad_n] = np.array([0.0, 0.0, 1.0], dtype=np.float64)
        v_nrm = v_nrm.astype(np.float32)

        # Radial distance aerial-perspective haze
        rad_cur = np.hypot(pos[:, 0], pos[:, 1])
        denom = max(1e-3, float(haze_end_r) - float(haze_start_r))
        haze_t = np.clip((rad_cur - float(haze_start_r)) / denom, 0.0, 1.0)
        v_haze = (haze_t * float(max_haze)).astype(np.float32)

        # World-scaled texture UVs + normalized [0, 1]^2 lightmap UVs
        inv_uv = 1.0 / max(1.0, float(uv_scale))
        uvs = np.stack([pos[:, 0] * inv_uv, -pos[:, 1] * inv_uv], axis=1).astype(np.float32)
        xmin, xmax = float(np.min(pos[:, 0])), float(np.max(pos[:, 0]))
        ymin, ymax = float(np.min(pos[:, 1])), float(np.max(pos[:, 1]))
        lu = (pos[:, 0] - xmin) / max(1.0, xmax - xmin)
        lv = (pos[:, 1] - ymin) / max(1.0, ymax - ymin)
        lm_uvs = np.clip(np.stack([lu, lv], axis=1), 0.0, 1.0).astype(np.float32)
        colors = np.full((pos.shape[0], 4), 255, dtype=np.uint8)

        self.smooth_meshes.append(SmoothMesh(
            positions=pos,
            normals=v_nrm,
            uvs=uvs,
            lm_uvs_norm=lm_uvs,
            colors=colors,
            tris=tris.astype(np.int32),
            material=mat_r,
            lm_patch_tiles=max(2, int(lm_patch_tiles)),
            unlit=False,
            alpha_blend=False,
            haze_rgb=haze_rgb,
            vertex_ao=ao_flat,
            vertex_haze=v_haze,
            sector_id=self.current_sector,
        ))

    def add_revolved_mesh(
        self,
        cx: float,
        cy: float,
        profile_rz: list[tuple[float, float]],
        material: str,
        segments: int = 24,
        phi_start_deg: float = 0.0,
        phi_end_deg: float = 360.0,
        uv_scale: float = 128.0,
        lm_patch_tiles: int = 6,
        cap_bottom: bool = False,
        cap_top: bool = False,
        haze_mix: float = 0.0,
        haze_rgb: tuple[int, int, int] = (196, 216, 238),
    ) -> None:
        """
        Revolves an (r, z) profile smoothly from phi_start_deg to phi_end_deg around (cx, cy)
        with smooth circumferential normals, crisp architectural crease splitting (>65 deg),
        optional top/bottom caps, and clean single-triangle apex fans whenever r == 0.
        """
        mat_r = resolve_material(material)
        if len(profile_rz) < 2 or segments < 3:
            return

        prof = [(max(0.0, float(r)), float(z)) for r, z in profile_rz]
        # Filter consecutive duplicate profile vertices
        dedup_prof = [prof[0]]
        for r_v, z_v in prof[1:]:
            if math.hypot(r_v - dedup_prof[-1][0], z_v - dedup_prof[-1][1]) > 1e-3:
                dedup_prof.append((r_v, z_v))
        if len(dedup_prof) < 2:
            return

        # Normalize profile direction so outward meridian normal is (+dz, -dr)
        signed_vol = sum((dedup_prof[j][0] + dedup_prof[j + 1][0]) * (dedup_prof[j + 1][1] - dedup_prof[j][1]) for j in range(len(dedup_prof) - 1))
        if signed_vol < -1e-4 or (abs(signed_vol) <= 1e-4 and dedup_prof[-1][1] < dedup_prof[0][1]):
            dedup_prof.reverse()

        p_lo = min(float(phi_start_deg), float(phi_end_deg))
        p_hi = max(float(phi_start_deg), float(phi_end_deg))
        if abs(p_hi - p_lo) < 1e-2:
            return
        n_seg = max(3, int(segments))
        phis = np.linspace(math.radians(p_lo), math.radians(p_hi), n_seg + 1, dtype=np.float64)
        cos_p = np.cos(phis)
        sin_p = np.sin(phis)

        # Precompute segment meridian outward normals (mr, mz) and cumulative profile arc-length
        n_p = len(dedup_prof)
        seg_mr = []
        seg_mz = []
        arc_s = [0.0]
        for j in range(n_p - 1):
            dr = dedup_prof[j + 1][0] - dedup_prof[j][0]
            dz = dedup_prof[j + 1][1] - dedup_prof[j][1]
            ln = math.hypot(dr, dz)
            arc_s.append(arc_s[-1] + ln)
            seg_mr.append(dz / max(ln, 1e-9))
            seg_mz.append(-dr / max(ln, 1e-9))

        total_arc = max(1.0, arc_s[-1])
        r_ref = max(16.0, float(np.mean([p[0] for p in dedup_prof])))
        inv_uv = 1.0 / max(1.0, float(uv_scale))

        v_lo_body = 0.14 if (cap_bottom and dedup_prof[0][0] > 1e-2) else 0.0
        v_hi_body = 0.86 if (cap_top and dedup_prof[-1][0] > 1e-2) else 1.0

        pos_list: list[tuple[float, float, float]] = []
        nrm_list: list[tuple[float, float, float]] = []
        uv_list: list[tuple[float, float]] = []
        lmuv_list: list[tuple[float, float]] = []
        tri_list: list[tuple[int, int, int]] = []

        # Build profile rings, splitting rings only at sharp >= 65 deg architectural creases
        # Each segment j gets a bottom ring row_bot[j] and top ring row_top[j] of length (n_seg + 1)
        prev_top_ring: Optional[list[int]] = None
        for j in range(n_p - 1):
            r0, z0 = dedup_prof[j]
            r1, z1 = dedup_prof[j + 1]

            # Smooth vs sharp meridian normal at j and j+1
            if j > 0 and (seg_mr[j - 1] * seg_mr[j] + seg_mz[j - 1] * seg_mz[j]) > 0.42:
                mr0 = 0.5 * (seg_mr[j - 1] + seg_mr[j])
                mz0 = 0.5 * (seg_mz[j - 1] + seg_mz[j])
                ln0 = math.hypot(mr0, mz0)
                mr0, mz0 = mr0 / max(ln0, 1e-9), mz0 / max(ln0, 1e-9)
                share_prev = True
            else:
                mr0, mz0 = seg_mr[j], seg_mz[j]
                share_prev = False

            if j + 1 < n_p - 1 and (seg_mr[j] * seg_mr[j + 1] + seg_mz[j] * seg_mz[j + 1]) > 0.42:
                mr1 = 0.5 * (seg_mr[j] + seg_mr[j + 1])
                mz1 = 0.5 * (seg_mz[j] + seg_mz[j + 1])
                ln1 = math.hypot(mr1, mz1)
                mr1, mz1 = mr1 / max(ln1, 1e-9), mz1 / max(ln1, 1e-9)
            else:
                mr1, mz1 = seg_mr[j], seg_mz[j]

            lv0 = v_lo_body + (v_hi_body - v_lo_body) * (arc_s[j] / total_arc)
            lv1 = v_lo_body + (v_hi_body - v_lo_body) * (arc_s[j + 1] / total_arc)

            if share_prev and prev_top_ring is not None:
                ring0 = prev_top_ring
            else:
                ring0 = []
                for k in range(n_seg + 1):
                    px = cx + r0 * float(cos_p[k])
                    py = cy + r0 * float(sin_p[k])
                    if r0 <= 1e-3:
                        nx_v, ny_v, nz_v = 0.0, 0.0, (1.0 if mz0 >= 0.0 else -1.0)
                    else:
                        nx_v, ny_v, nz_v = mr0 * float(cos_p[k]), mr0 * float(sin_p[k]), mz0
                    u_t = float(r_ref * (phis[k] - phis[0]) * inv_uv)
                    v_t = float(-arc_s[j] * inv_uv)
                    ring0.append(len(pos_list))
                    pos_list.append((px, py, z0))
                    nrm_list.append((nx_v, ny_v, nz_v))
                    uv_list.append((u_t, v_t))
                    lmuv_list.append((k / n_seg, lv0))

            ring1 = []
            for k in range(n_seg + 1):
                px = cx + r1 * float(cos_p[k])
                py = cy + r1 * float(sin_p[k])
                if r1 <= 1e-3:
                    nx_v, ny_v, nz_v = 0.0, 0.0, (1.0 if mz1 >= 0.0 else -1.0)
                else:
                    nx_v, ny_v, nz_v = mr1 * float(cos_p[k]), mr1 * float(sin_p[k]), mz1
                u_t = float(r_ref * (phis[k] - phis[0]) * inv_uv)
                v_t = float(-arc_s[j + 1] * inv_uv)
                ring1.append(len(pos_list))
                pos_list.append((px, py, z1))
                nrm_list.append((nx_v, ny_v, nz_v))
                uv_list.append((u_t, v_t))
                lmuv_list.append((k / n_seg, lv1))

            prev_top_ring = ring1

            if r0 <= 1e-3 and r1 <= 1e-3:
                continue
            elif r0 <= 1e-3:
                # Bottom apex fan: 1 non-degenerate triangle per angular step
                for k in range(n_seg):
                    tri_list.append((ring0[k], ring1[k + 1], ring1[k]))
            elif r1 <= 1e-3:
                # Top apex fan: 1 non-degenerate triangle per angular step
                for k in range(n_seg):
                    tri_list.append((ring0[k], ring0[k + 1], ring1[k]))
            else:
                for k in range(n_seg):
                    tri_list.append((ring0[k], ring0[k + 1], ring1[k + 1]))
                    tri_list.append((ring0[k], ring1[k + 1], ring1[k]))

        # Optional bottom disk cap (-Z normal)
        if cap_bottom and dedup_prof[0][0] > 1e-2:
            rb, zb = dedup_prof[0]
            c_idx = len(pos_list)
            pos_list.append((cx, cy, zb))
            nrm_list.append((0.0, 0.0, -1.0))
            uv_list.append((0.0, 0.0))
            lmuv_list.append((0.5, 0.0))
            cap_ring = []
            for k in range(n_seg + 1):
                px = cx + rb * float(cos_p[k])
                py = cy + rb * float(sin_p[k])
                cap_ring.append(len(pos_list))
                pos_list.append((px, py, zb))
                nrm_list.append((0.0, 0.0, -1.0))
                uv_list.append(((px - cx) * inv_uv, -(py - cy) * inv_uv))
                lmuv_list.append((k / n_seg, 0.09))
            for k in range(n_seg):
                tri_list.append((c_idx, cap_ring[k + 1], cap_ring[k]))

        # Optional top disk cap (+Z normal)
        if cap_top and dedup_prof[-1][0] > 1e-2:
            rt, zt = dedup_prof[-1]
            c_idx = len(pos_list)
            pos_list.append((cx, cy, zt))
            nrm_list.append((0.0, 0.0, 1.0))
            uv_list.append((0.0, 0.0))
            lmuv_list.append((0.5, 1.0))
            cap_ring = []
            for k in range(n_seg + 1):
                px = cx + rt * float(cos_p[k])
                py = cy + rt * float(sin_p[k])
                cap_ring.append(len(pos_list))
                pos_list.append((px, py, zt))
                nrm_list.append((0.0, 0.0, 1.0))
                uv_list.append(((px - cx) * inv_uv, -(py - cy) * inv_uv))
                lmuv_list.append((k / n_seg, 0.91))
            for k in range(n_seg):
                tri_list.append((c_idx, cap_ring[k], cap_ring[k + 1]))

        if not tri_list:
            return

        v_cnt = len(pos_list)
        hz = float(np.clip(haze_mix, 0.0, 1.0))
        self.smooth_meshes.append(SmoothMesh(
            positions=np.asarray(pos_list, dtype=np.float32),
            normals=np.asarray(nrm_list, dtype=np.float32),
            uvs=np.asarray(uv_list, dtype=np.float32),
            lm_uvs_norm=np.clip(np.asarray(lmuv_list, dtype=np.float32), 0.0, 1.0),
            colors=np.full((v_cnt, 4), 255, dtype=np.uint8),
            tris=np.asarray(tri_list, dtype=np.int32),
            material=mat_r,
            lm_patch_tiles=max(2, int(lm_patch_tiles)),
            unlit=False,
            alpha_blend=False,
            haze_rgb=haze_rgb,
            vertex_ao=np.ones(v_cnt, dtype=np.float32),
            vertex_haze=np.full(v_cnt, hz, dtype=np.float32),
            sector_id=self.current_sector,
        ))

    def add_rotated_building(
        self,
        cx: float,
        cy: float,
        z0: float,
        length: float,
        depth: float,
        h_wall: float,
        h_roof: float,
        yaw_deg: float,
        mat_wall: str,
        mat_roof: str,
        mat_trim: str = "budavar_trim_limestone",
        roof_type: str = "hipped",
        courtyard: bool = False,
        haze_mix: float = 0.0,
        haze_rgb: tuple[int, int, int] = (196, 216, 238),
    ) -> None:
        """
        Builds a non-colliding arbitrary-yaw 3D historic Budapest block using crisp per-face SmoothMesh groups:
        - Outer facade walls + overhanging limestone cornice + 'hipped', 'mansard', or 'gable' 3D roof
        - When courtyard=True and length >= 150, depth >= 130: builds an authentic hollow 4-wing
          Pest/Buda 'udvaros berhaz' courtyard ring with inner courtyard walls, cornice & inner roof slopes!
        """
        mat_wall_r = resolve_material(mat_wall)
        mat_roof_r = resolve_material(mat_roof)
        mat_trim_r = resolve_material(mat_trim)
        if length <= 4.0 or depth <= 4.0 or h_wall <= 4.0:
            return

        yaw_rad = math.radians(float(yaw_deg))
        cs, sn = math.cos(yaw_rad), math.sin(yaw_rad)
        origin = np.array([float(cx), float(cy), float(z0)], dtype=np.float64)
        ux = np.array([cs, sn, 0.0], dtype=np.float64)
        uy = np.array([-sn, cs, 0.0], dtype=np.float64)
        uz = np.array([0.0, 0.0, 1.0], dtype=np.float64)

        def lp(lx: float, ly: float, lz: float) -> np.ndarray:
            return origin + lx * ux + ly * uy + lz * uz

        # Collect crisp polygons (3 or 4 vertices in CCW order seen from outside) per material
        faces_by_mat: dict[str, list[tuple[list[np.ndarray], float]]] = {}

        def add_poly(mat_name: str, pts_local: list[tuple[float, float, float]], uv_sc: float = 128.0):
            wpts = [lp(px, py, pz) for px, py, pz in pts_local]
            if len(wpts) >= 3:
                cr = np.cross(wpts[1] - wpts[0], wpts[2] - wpts[0])
                if float(np.dot(cr, cr)) <= 1e-3:
                    return
                faces_by_mat.setdefault(mat_name, []).append((wpts, uv_sc))

        hx = 0.5 * float(length)
        hy = 0.5 * float(depth)
        cornice_h = min(10.0, max(4.0, 0.07 * float(h_wall)))
        zw0 = 0.0
        zw1 = max(2.0, float(h_wall) - cornice_h)
        zc1 = float(h_wall)
        hr = max(4.0, float(h_roof))
        ov = min(6.0, max(2.5, 0.025 * min(float(length), float(depth))))
        rtype = roof_type.lower().strip()

        def emit_outer_box_walls(ax: float, ay: float, za: float, zb: float, mat_n: str, uv_s: float):
            # 4 outward-facing vertical quads (CCW seen from outside)
            add_poly(mat_n, [(-ax, -ay, za), ( ax, -ay, za), ( ax, -ay, zb), (-ax, -ay, zb)], uv_s)  # -Y
            add_poly(mat_n, [( ax,  ay, za), (-ax,  ay, za), (-ax,  ay, zb), ( ax,  ay, zb)], uv_s)  # +Y
            add_poly(mat_n, [(-ax,  ay, za), (-ax, -ay, za), (-ax, -ay, zb), (-ax,  ay, zb)], uv_s)  # -X
            add_poly(mat_n, [( ax, -ay, za), ( ax,  ay, za), ( ax,  ay, zb), ( ax, -ay, zb)], uv_s)  # +X

        def emit_inner_courtyard_walls(ix: float, iy: float, za: float, zb: float, mat_n: str, uv_s: float):
            # 4 inward-facing vertical quads surrounding courtyard [-ix..+ix, -iy..+iy]
            add_poly(mat_n, [( ix, -iy, za), (-ix, -iy, za), (-ix, -iy, zb), ( ix, -iy, zb)], uv_s)  # south wing inner (+Y normal)
            add_poly(mat_n, [(-ix,  iy, za), ( ix,  iy, za), ( ix,  iy, zb), (-ix,  iy, zb)], uv_s)  # north wing inner (-Y normal)
            add_poly(mat_n, [(-ix, -iy, za), (-ix,  iy, za), (-ix,  iy, zb), (-ix, -iy, zb)], uv_s)  # west wing inner (+X normal)
            add_poly(mat_n, [( ix,  iy, za), ( ix, -iy, za), ( ix, -iy, zb), ( ix,  iy, zb)], uv_s)  # east wing inner (-X normal)

        def emit_soffit_ring(in_x: float, in_y: float, out_x: float, out_y: float, z_lvl: float, mat_n: str):
            # Downward-facing (-Z normal) overhang soffit between inner & outer rectangles
            add_poly(mat_n, [(-out_x, -out_y, z_lvl), (-in_x, -in_y, z_lvl), ( in_x, -in_y, z_lvl), ( out_x, -out_y, z_lvl)], 64.0)
            add_poly(mat_n, [( out_x,  out_y, z_lvl), ( in_x,  in_y, z_lvl), (-in_x,  in_y, z_lvl), (-out_x,  out_y, z_lvl)], 64.0)
            add_poly(mat_n, [(-out_x,  out_y, z_lvl), (-in_x,  in_y, z_lvl), (-in_x, -in_y, z_lvl), (-out_x, -out_y, z_lvl)], 64.0)
            add_poly(mat_n, [( out_x, -out_y, z_lvl), ( in_x, -in_y, z_lvl), ( in_x,  in_y, z_lvl), ( out_x,  out_y, z_lvl)], 64.0)

        is_courtyard = bool(courtyard and length >= 150.0 and depth >= 130.0)
        rx_out = hx + ov
        ry_out = hy + ov

        if is_courtyard:
            wing_w = min(0.30 * min(float(length), float(depth)), 72.0)
            wing_w = max(32.0, wing_w)
            ix = max(24.0, hx - wing_w)
            iy = max(20.0, hy - wing_w)
            ov_in = min(ov, 0.22 * min(ix, iy))
            rx_in = ix - ov_in
            ry_in = iy - ov_in

            emit_outer_box_walls(hx, hy, zw0, zw1, mat_wall_r, 128.0)
            emit_inner_courtyard_walls(ix, iy, zw0, zw1, mat_wall_r, 128.0)

            emit_outer_box_walls(rx_out, ry_out, zw1, zc1, mat_trim_r, 64.0)
            emit_soffit_ring(hx, hy, rx_out, ry_out, zw1, mat_trim_r)
            emit_inner_courtyard_walls(rx_in, ry_in, zw1, zc1, mat_trim_r, 64.0)
            emit_soffit_ring(rx_in, ry_in, ix, iy, zw1, mat_trim_r)

            # Mitered 4-wing ridge centerline rectangle
            rx_mid = 0.5 * (rx_out + rx_in)
            ry_mid = 0.5 * (ry_out + ry_in)
            zr_top = zc1 + hr

            if rtype == "mansard":
                zk = zc1 + 0.68 * hr
                kx_o = rx_out - 0.38 * (rx_out - rx_mid)
                ky_o = ry_out - 0.38 * (ry_out - ry_mid)
                kx_i = rx_in + 0.38 * (rx_mid - rx_in)
                ky_i = ry_in + 0.38 * (ry_mid - ry_in)
                # Outer lower steep mansard + upper crown
                add_poly(mat_roof_r, [(-rx_out, -ry_out, zc1), ( rx_out, -ry_out, zc1), ( kx_o, -ky_o, zk), (-kx_o, -ky_o, zk)], 128.0)
                add_poly(mat_roof_r, [( rx_out,  ry_out, zc1), (-rx_out,  ry_out, zc1), (-kx_o,  ky_o, zk), ( kx_o,  ky_o, zk)], 128.0)
                add_poly(mat_roof_r, [(-rx_out,  ry_out, zc1), (-rx_out, -ry_out, zc1), (-kx_o, -ky_o, zk), (-kx_o,  ky_o, zk)], 128.0)
                add_poly(mat_roof_r, [( rx_out, -ry_out, zc1), ( rx_out,  ry_out, zc1), ( kx_o,  ky_o, zk), ( kx_o, -ky_o, zk)], 128.0)
                add_poly(mat_roof_r, [(-kx_o, -ky_o, zk), ( kx_o, -ky_o, zk), ( rx_mid, -ry_mid, zr_top), (-rx_mid, -ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [( kx_o,  ky_o, zk), (-kx_o,  ky_o, zk), (-rx_mid,  ry_mid, zr_top), ( rx_mid,  ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [(-kx_o,  ky_o, zk), (-kx_o, -ky_o, zk), (-rx_mid, -ry_mid, zr_top), (-rx_mid,  ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [( kx_o, -ky_o, zk), ( kx_o,  ky_o, zk), ( rx_mid,  ry_mid, zr_top), ( rx_mid, -ry_mid, zr_top)], 128.0)
                # Inner courtyard lower steep mansard + upper crown
                add_poly(mat_roof_r, [( rx_in, -ry_in, zc1), (-rx_in, -ry_in, zc1), (-kx_i, -ky_i, zk), ( kx_i, -ky_i, zk)], 128.0)
                add_poly(mat_roof_r, [(-rx_in,  ry_in, zc1), ( rx_in,  ry_in, zc1), ( kx_i,  ky_i, zk), (-kx_i,  ky_i, zk)], 128.0)
                add_poly(mat_roof_r, [(-rx_in, -ry_in, zc1), (-rx_in,  ry_in, zc1), (-kx_i,  ky_i, zk), (-kx_i, -ky_i, zk)], 128.0)
                add_poly(mat_roof_r, [( rx_in,  ry_in, zc1), ( rx_in, -ry_in, zc1), ( kx_i, -ky_i, zk), ( kx_i,  ky_i, zk)], 128.0)
                add_poly(mat_roof_r, [( kx_i, -ky_i, zk), (-kx_i, -ky_i, zk), (-rx_mid, -ry_mid, zr_top), ( rx_mid, -ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [(-kx_i,  ky_i, zk), ( kx_i,  ky_i, zk), ( rx_mid,  ry_mid, zr_top), (-rx_mid,  ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [(-kx_i, -ky_i, zk), (-kx_i,  ky_i, zk), (-rx_mid,  ry_mid, zr_top), (-rx_mid, -ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [( kx_i,  ky_i, zk), ( kx_i, -ky_i, zk), ( rx_mid, -ry_mid, zr_top), ( rx_mid,  ry_mid, zr_top)], 128.0)
            else:
                # 4 outer slopes + 4 inner courtyard slopes meeting along the mitered ridge ring
                add_poly(mat_roof_r, [(-rx_out, -ry_out, zc1), ( rx_out, -ry_out, zc1), ( rx_mid, -ry_mid, zr_top), (-rx_mid, -ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [( rx_out,  ry_out, zc1), (-rx_out,  ry_out, zc1), (-rx_mid,  ry_mid, zr_top), ( rx_mid,  ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [(-rx_out,  ry_out, zc1), (-rx_out, -ry_out, zc1), (-rx_mid, -ry_mid, zr_top), (-rx_mid,  ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [( rx_out, -ry_out, zc1), ( rx_out,  ry_out, zc1), ( rx_mid,  ry_mid, zr_top), ( rx_mid, -ry_mid, zr_top)], 128.0)

                add_poly(mat_roof_r, [( rx_in, -ry_in, zc1), (-rx_in, -ry_in, zc1), (-rx_mid, -ry_mid, zr_top), ( rx_mid, -ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [(-rx_in,  ry_in, zc1), ( rx_in,  ry_in, zc1), ( rx_mid,  ry_mid, zr_top), (-rx_mid,  ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [(-rx_in, -ry_in, zc1), (-rx_in,  ry_in, zc1), (-rx_mid,  ry_mid, zr_top), (-rx_mid, -ry_mid, zr_top)], 128.0)
                add_poly(mat_roof_r, [( rx_in,  ry_in, zc1), ( rx_in, -ry_in, zc1), ( rx_mid, -ry_mid, zr_top), ( rx_mid,  ry_mid, zr_top)], 128.0)
        else:
            emit_outer_box_walls(hx, hy, zw0, zw1, mat_wall_r, 128.0)
            emit_outer_box_walls(rx_out, ry_out, zw1, zc1, mat_trim_r, 64.0)
            emit_soffit_ring(hx, hy, rx_out, ry_out, zw1, mat_trim_r)
            zr_top = zc1 + hr

            def emit_hipped_crown(bx: float, by: float, z_base: float, z_peak: float):
                if bx >= by:
                    rh = max(0.0, bx - 0.85 * by)
                    if rh > 1.0:
                        add_poly(mat_roof_r, [(-bx, -by, z_base), ( bx, -by, z_base), ( rh, 0.0, z_peak), (-rh, 0.0, z_peak)], 128.0)
                        add_poly(mat_roof_r, [( bx,  by, z_base), (-bx,  by, z_base), (-rh, 0.0, z_peak), ( rh, 0.0, z_peak)], 128.0)
                        add_poly(mat_roof_r, [(-bx,  by, z_base), (-bx, -by, z_base), (-rh, 0.0, z_peak)], 128.0)
                        add_poly(mat_roof_r, [( bx, -by, z_base), ( bx,  by, z_base), ( rh, 0.0, z_peak)], 128.0)
                    else:
                        add_poly(mat_roof_r, [(-bx, -by, z_base), ( bx, -by, z_base), (0.0, 0.0, z_peak)], 128.0)
                        add_poly(mat_roof_r, [( bx,  by, z_base), (-bx,  by, z_base), (0.0, 0.0, z_peak)], 128.0)
                        add_poly(mat_roof_r, [(-bx,  by, z_base), (-bx, -by, z_base), (0.0, 0.0, z_peak)], 128.0)
                        add_poly(mat_roof_r, [( bx, -by, z_base), ( bx,  by, z_base), (0.0, 0.0, z_peak)], 128.0)
                else:
                    rh = max(0.0, by - 0.85 * bx)
                    if rh > 1.0:
                        add_poly(mat_roof_r, [(-bx,  by, z_base), (-bx, -by, z_base), (0.0, -rh, z_peak), (0.0,  rh, z_peak)], 128.0)
                        add_poly(mat_roof_r, [( bx, -by, z_base), ( bx,  by, z_base), (0.0,  rh, z_peak), (0.0, -rh, z_peak)], 128.0)
                        add_poly(mat_roof_r, [(-bx, -by, z_base), ( bx, -by, z_base), (0.0, -rh, z_peak)], 128.0)
                        add_poly(mat_roof_r, [( bx,  by, z_base), (-bx,  by, z_base), (0.0,  rh, z_peak)], 128.0)
                    else:
                        add_poly(mat_roof_r, [(-bx, -by, z_base), ( bx, -by, z_base), (0.0, 0.0, z_peak)], 128.0)
                        add_poly(mat_roof_r, [( bx,  by, z_base), (-bx,  by, z_base), (0.0, 0.0, z_peak)], 128.0)
                        add_poly(mat_roof_r, [(-bx,  by, z_base), (-bx, -by, z_base), (0.0, 0.0, z_peak)], 128.0)
                        add_poly(mat_roof_r, [( bx, -by, z_base), ( bx,  by, z_base), (0.0, 0.0, z_peak)], 128.0)

            if rtype == "mansard":
                zk = zc1 + 0.68 * hr
                in_x = min(0.25 * rx_out, 0.65 * hr)
                in_y = min(0.25 * ry_out, 0.65 * hr)
                kx = max(4.0, rx_out - in_x)
                ky = max(4.0, ry_out - in_y)
                add_poly(mat_roof_r, [(-rx_out, -ry_out, zc1), ( rx_out, -ry_out, zc1), ( kx, -ky, zk), (-kx, -ky, zk)], 128.0)
                add_poly(mat_roof_r, [( rx_out,  ry_out, zc1), (-rx_out,  ry_out, zc1), (-kx,  ky, zk), ( kx,  ky, zk)], 128.0)
                add_poly(mat_roof_r, [(-rx_out,  ry_out, zc1), (-rx_out, -ry_out, zc1), (-kx, -ky, zk), (-kx,  ky, zk)], 128.0)
                add_poly(mat_roof_r, [( rx_out, -ry_out, zc1), ( rx_out,  ry_out, zc1), ( kx,  ky, zk), ( kx, -ky, zk)], 128.0)
                emit_hipped_crown(kx, ky, zk, zr_top)
            elif rtype == "gable":
                if rx_out >= ry_out:
                    add_poly(mat_roof_r, [(-rx_out, -ry_out, zc1), ( rx_out, -ry_out, zc1), ( rx_out, 0.0, zr_top), (-rx_out, 0.0, zr_top)], 128.0)
                    add_poly(mat_roof_r, [( rx_out,  ry_out, zc1), (-rx_out,  ry_out, zc1), (-rx_out, 0.0, zr_top), ( rx_out, 0.0, zr_top)], 128.0)
                    add_poly(mat_wall_r, [(-rx_out,  ry_out, zc1), (-rx_out, -ry_out, zc1), (-rx_out, 0.0, zr_top)], 128.0)
                    add_poly(mat_wall_r, [( rx_out, -ry_out, zc1), ( rx_out,  ry_out, zc1), ( rx_out, 0.0, zr_top)], 128.0)
                else:
                    add_poly(mat_roof_r, [(-rx_out,  ry_out, zc1), (-rx_out, -ry_out, zc1), (0.0, -ry_out, zr_top), (0.0,  ry_out, zr_top)], 128.0)
                    add_poly(mat_roof_r, [( rx_out, -ry_out, zc1), ( rx_out,  ry_out, zc1), (0.0,  ry_out, zr_top), (0.0, -ry_out, zr_top)], 128.0)
                    add_poly(mat_wall_r, [(-rx_out, -ry_out, zc1), ( rx_out, -ry_out, zc1), (0.0, -ry_out, zr_top)], 128.0)
                    add_poly(mat_wall_r, [( rx_out,  ry_out, zc1), (-rx_out,  ry_out, zc1), (0.0,  ry_out, zr_top)], 128.0)
            else:
                emit_hipped_crown(rx_out, ry_out, zc1, zr_top)

        hz = float(np.clip(haze_mix, 0.0, 1.0))
        for mname, plist in faces_by_mat.items():
            n_faces = len(plist)
            if n_faces == 0:
                continue
            grid_g = max(1, int(math.ceil(math.sqrt(n_faces))))
            patch_k = 4 if mname == mat_trim_r else (6 if n_faces <= 9 else 8)
            pos_l: list[np.ndarray] = []
            nrm_l: list[np.ndarray] = []
            uv_l: list[tuple[float, float]] = []
            lmuv_l: list[tuple[float, float]] = []
            tri_l: list[tuple[int, int, int]] = []

            for f_i, (wpts, uv_sc) in enumerate(plist):
                cr = np.cross(wpts[1] - wpts[0], wpts[2] - wpts[0])
                n_len = float(np.linalg.norm(cr))
                if n_len <= 1e-5:
                    continue
                fn = cr / n_len
                # Face-aligned tangent frame so facade bricks & roof tiles align horizontally with rotated eaves
                e_horiz = wpts[1] - wpts[0]
                eh_len = float(np.linalg.norm(e_horiz))
                t_f = (e_horiz / eh_len) if eh_len > 1e-5 else self._tangent_basis(tuple(fn))[1].astype(np.float64)
                b_f = np.cross(fn, t_f)
                bf_len = float(np.linalg.norm(b_f))
                b_f = (b_f / bf_len) if bf_len > 1e-5 else np.array([0.0, 0.0, 1.0], dtype=np.float64)

                cg = f_i % grid_g
                rg = f_i // grid_g
                cu0 = (cg + 0.16) / grid_g
                cu1 = (cg + 0.84) / grid_g
                cv0 = (rg + 0.16) / grid_g
                cv1 = (rg + 0.84) / grid_g
                cell_luvs = (
                    [(cu0, cv0), (cu1, cv0), (cu1, cv1), (cu0, cv1)]
                    if len(wpts) == 4
                    else [(cu0, cv0), (cu1, cv0), (0.5 * (cu0 + cu1), cv1)]
                )

                base = len(pos_l)
                p_ref = wpts[0]
                for vi_p, wp in enumerate(wpts):
                    dp = wp - p_ref
                    pos_l.append(wp)
                    nrm_l.append(fn)
                    uv_l.append((float(np.dot(dp, t_f) / uv_sc), float(-np.dot(dp, b_f) / uv_sc)))
                    lmuv_l.append(cell_luvs[vi_p])

                if len(wpts) == 4:
                    tri_l.append((base, base + 1, base + 2))
                    tri_l.append((base, base + 2, base + 3))
                else:
                    tri_l.append((base, base + 1, base + 2))

            if not tri_l:
                continue
            vc = len(pos_l)
            self.smooth_meshes.append(SmoothMesh(
                positions=np.asarray(pos_l, dtype=np.float32),
                normals=np.asarray(nrm_l, dtype=np.float32),
                uvs=np.asarray(uv_l, dtype=np.float32),
                lm_uvs_norm=np.clip(np.asarray(lmuv_l, dtype=np.float32), 0.0, 1.0),
                colors=np.full((vc, 4), 255, dtype=np.uint8),
                tris=np.asarray(tri_l, dtype=np.int32),
                material=mname,
                lm_patch_tiles=patch_k,
                unlit=False,
                alpha_blend=False,
                haze_rgb=haze_rgb,
                vertex_ao=np.ones(vc, dtype=np.float32),
                vertex_haze=np.full(vc, hz, dtype=np.float32),
                sector_id=self.current_sector,
            ))

    def add_ribbon_extrusion(
        self,
        centerline_xyz: list[tuple[float, float, float]],
        width: float,
        height: float,
        material: str,
        uv_scale: float = 128.0,
        lm_patch_tiles: int = 4,
        haze_mix: float = 0.0,
        haze_rgb: tuple[int, int, int] = (196, 216, 238),
    ) -> None:
        """
        Extrudes a smooth continuous 3D rectangular tube (width x height) along centerline_xyz
        with end caps — ideal for parabolic suspension chains, curved arch trusses & stone embankments.
        """
        mat_r = resolve_material(material)
        if len(centerline_xyz) < 2 or width <= 1e-3 or height <= 1e-3:
            return

        pts_dedup = [np.array(centerline_xyz[0], dtype=np.float64)]
        for pt in centerline_xyz[1:]:
            p_arr = np.array(pt, dtype=np.float64)
            if float(np.linalg.norm(p_arr - pts_dedup[-1])) > 1e-2:
                pts_dedup.append(p_arr)
        if len(pts_dedup) < 2:
            return

        pts = np.stack(pts_dedup, axis=0)
        n_pts = pts.shape[0]
        tangents = np.zeros_like(pts)
        arc = np.zeros(n_pts, dtype=np.float64)
        for i in range(n_pts):
            if i > 0:
                arc[i] = arc[i - 1] + float(np.linalg.norm(pts[i] - pts[i - 1]))
            if i == 0:
                d = pts[1] - pts[0]
            elif i == n_pts - 1:
                d = pts[-1] - pts[-2]
            else:
                d0 = pts[i] - pts[i - 1]
                d1 = pts[i + 1] - pts[i]
                d = d0 / max(float(np.linalg.norm(d0)), 1e-9) + d1 / max(float(np.linalg.norm(d1)), 1e-9)
            ln = float(np.linalg.norm(d))
            tangents[i] = d / max(ln, 1e-9)

        world_up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
        rights = np.zeros_like(pts)
        ups = np.zeros_like(pts)
        for i in range(n_pts):
            rc = np.cross(tangents[i], world_up)
            rc_len = float(np.linalg.norm(rc))
            if rc_len > 1e-3:
                r_vec = rc / rc_len
            else:
                prev_r = rights[i - 1] if i > 0 else np.array([1.0, 0.0, 0.0], dtype=np.float64)
                rc = prev_r - np.dot(prev_r, tangents[i]) * tangents[i]
                r_vec = rc / max(float(np.linalg.norm(rc)), 1e-9)
            if i > 0 and float(np.dot(r_vec, rights[i - 1])) < 0.0:
                r_vec = -r_vec
            u_vec = np.cross(r_vec, tangents[i])
            u_vec /= max(float(np.linalg.norm(u_vec)), 1e-9)
            rights[i] = r_vec
            ups[i] = u_vec

        hw = 0.5 * float(width)
        hh = 0.5 * float(height)
        c_bl = pts - hw * rights - hh * ups
        c_br = pts + hw * rights - hh * ups
        c_tr = pts + hw * rights + hh * ups
        c_tl = pts - hw * rights + hh * ups

        tot_len = max(1.0, float(arc[-1]))
        inv_uv = 1.0 / max(1.0, float(uv_scale))

        pos_l: list[np.ndarray] = []
        nrm_l: list[np.ndarray] = []
        uv_l: list[tuple[float, float]] = []
        lmuv_l: list[tuple[float, float]] = []
        tri_l: list[tuple[int, int, int]] = []

        # 4 continuous longitudinal tube faces (Top +U, Bottom -U, Right +R, Left -R)
        strips = [
            (c_tl, c_tr,  ups,    float(width),  0.00, 0.18),  # Top (+U)
            (c_br, c_bl, -ups,    float(width),  0.22, 0.40),  # Bottom (-U)
            (c_tr, c_br,  rights, float(height), 0.44, 0.62),  # Right (+R)
            (c_bl, c_tl, -rights, float(height), 0.66, 0.84),  # Left (-R)
        ]
        for e_a, e_b, n_arr, cross_span, lv_a, lv_b in strips:
            base = len(pos_l)
            for i in range(n_pts):
                u_tex = float(arc[i] * inv_uv)
                lu = float(arc[i] / tot_len)
                pos_l.append(e_a[i])
                nrm_l.append(n_arr[i])
                uv_l.append((u_tex, 0.0))
                lmuv_l.append((lu, lv_a))

                pos_l.append(e_b[i])
                nrm_l.append(n_arr[i])
                uv_l.append((u_tex, float(cross_span * inv_uv)))
                lmuv_l.append((lu, lv_b))
            for i in range(n_pts - 1):
                i0 = base + 2 * i
                i1 = base + 2 * i + 1
                i2 = base + 2 * (i + 1) + 1
                i3 = base + 2 * (i + 1)
                tri_l.append((i0, i1, i2))
                tri_l.append((i0, i2, i3))

        # Start cap (-T[0]) & End cap (+T[-1])
        caps = [
            ([c_bl[0], c_br[0], c_tr[0], c_tl[0]], -tangents[0], 0.02, 0.44),
            ([c_br[-1], c_bl[-1], c_tl[-1], c_tr[-1]], tangents[-1], 0.56, 0.98),
        ]
        for cpts, cnrm, lu0, lu1 in caps:
            base = len(pos_l)
            cap_uvs = [(0.0, 0.0), (float(width * inv_uv), 0.0), (float(width * inv_uv), float(-height * inv_uv)), (0.0, float(-height * inv_uv))]
            cap_luvs = [(lu0, 0.88), (lu1, 0.88), (lu1, 1.00), (lu0, 1.00)]
            for k in range(4):
                pos_l.append(cpts[k])
                nrm_l.append(cnrm)
                uv_l.append(cap_uvs[k])
                lmuv_l.append(cap_luvs[k])
            tri_l.append((base, base + 1, base + 2))
            tri_l.append((base, base + 2, base + 3))

        vc = len(pos_l)
        hz = float(np.clip(haze_mix, 0.0, 1.0))
        self.smooth_meshes.append(SmoothMesh(
            positions=np.asarray(pos_l, dtype=np.float32),
            normals=np.asarray(nrm_l, dtype=np.float32),
            uvs=np.asarray(uv_l, dtype=np.float32),
            lm_uvs_norm=np.clip(np.asarray(lmuv_l, dtype=np.float32), 0.0, 1.0),
            colors=np.full((vc, 4), 255, dtype=np.uint8),
            tris=np.asarray(tri_l, dtype=np.int32),
            material=mat_r,
            lm_patch_tiles=max(2, int(lm_patch_tiles)),
            unlit=False,
            alpha_blend=False,
            haze_rgb=haze_rgb,
            vertex_ao=np.ones(vc, dtype=np.float32),
            vertex_haze=np.full(vc, hz, dtype=np.float32),
            sector_id=self.current_sector,
        ))

    def add_cylindrical_horizon_ring(
        self,
        radius: float = 4450.0,
        z_bottom: float = -440.0,
        z_top: float = 760.0,
        segments: int = 64,
        vista_materials: tuple[str, str, str, str] = (
            "budavar_vista_east",
            "budavar_vista_south",
            "budavar_vista_west",
            "budavar_vista_north",
        ),
    ) -> None:
        """
        Builds a 64-segment smooth inward-facing cylindrical horizon backdrop starting at +45 deg
        going clockwise: East (+45..-45) -> South (-45..-135) -> West (-135..-225) -> North (-225..-315),
        with segments // 4 panels per cardinal vista, UVs [k/per_q .. (k+1)/per_q] x [0.0 .. 1.0]
        (v=0 at z_top, v=1 at z_bottom), unlit=True, alpha_blend=True, lm_patch_tiles=4.
        """
        assert len(vista_materials) == 4 and radius > 10.0 and z_top > z_bottom
        per_q = max(1, int(segments) // 4)
        rad_f = float(radius)
        zb = float(z_bottom)
        zt = float(z_top)

        for q in range(4):
            mat_r = resolve_material(vista_materials[q])
            phi_q0 = 45.0 - 90.0 * q
            phi_q1 = 45.0 - 90.0 * (q + 1)

            pos_l: list[tuple[float, float, float]] = []
            nrm_l: list[tuple[float, float, float]] = []
            uv_l: list[tuple[float, float]] = []
            tri_l: list[tuple[int, int, int]] = []

            for k in range(per_q + 1):
                frac = k / per_q
                phi = math.radians(phi_q0 + (phi_q1 - phi_q0) * frac)
                cp = math.cos(phi)
                sp = math.sin(phi)
                px = rad_f * cp
                py = rad_f * sp
                # Smooth inward-facing radial normal pointing toward map center (0, 0)
                nx_v = -cp
                ny_v = -sp

                # Bottom vertex (v = 1.0) & Top vertex (v = 0.0)
                pos_l.append((px, py, zb))
                nrm_l.append((nx_v, ny_v, 0.0))
                uv_l.append((frac, 1.0))

                pos_l.append((px, py, zt))
                nrm_l.append((nx_v, ny_v, 0.0))
                uv_l.append((frac, 0.0))

            for k in range(per_q):
                bl = 2 * k
                tl = 2 * k + 1
                br = 2 * (k + 1)
                tr = 2 * (k + 1) + 1
                # CCW seen from map center along inward normal (-cos phi, -sin phi, 0)
                tri_l.append((bl, br, tr))
                tri_l.append((bl, tr, tl))

            vc = len(pos_l)
            uv_arr = np.asarray(uv_l, dtype=np.float32)
            self.smooth_meshes.append(SmoothMesh(
                positions=np.asarray(pos_l, dtype=np.float32),
                normals=np.asarray(nrm_l, dtype=np.float32),
                uvs=uv_arr,
                lm_uvs_norm=np.clip(uv_arr.copy(), 0.0, 1.0),
                colors=np.full((vc, 4), 255, dtype=np.uint8),
                tris=np.asarray(tri_l, dtype=np.int32),
                material=mat_r,
                lm_patch_tiles=4,
                unlit=True,
                alpha_blend=True,
                sector_id=self.current_sector,
            ))

    @staticmethod
    def _tangent_basis(normal: tuple[float, float, float]):
        n = np.array(normal, dtype=np.float32)
        n /= (np.linalg.norm(n) + 1e-9)
        up = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        if abs(n[2]) > 0.92:
            t = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        else:
            t = np.cross(up, n)
            t /= (np.linalg.norm(t) + 1e-9)
        b = np.cross(n, t)
        b /= (np.linalg.norm(b) + 1e-9)
        return n, t, b

    @staticmethod
    def _face_tangent_binormal(
        verts: list[tuple[float, float, float]],
        uvs: list[tuple[float, float]],
        n_vec: np.ndarray,
        fallback_t: np.ndarray,
        fallback_b: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        """
        Computes exact per-face tangent (dP/du) and binormal (dP/dv) matching CoD2 IBSP v4 §9.4:
        both unit-length and orthogonal to vertex normal (fixes inverted Y normal-map lighting in DX9).
        """
        p0 = np.array(verts[0], dtype=np.float64)
        p1 = np.array(verts[1], dtype=np.float64)
        p2 = np.array(verts[2], dtype=np.float64)
        u0, v0 = uvs[0]
        u1, v1 = uvs[1]
        u2, v2 = uvs[2]
        dp1 = p1 - p0
        dp2 = p2 - p0
        du1, dv1 = u1 - u0, v1 - v0
        du2, dv2 = u2 - u0, v2 - v0
        det = du1 * dv2 - du2 * dv1
        n64 = n_vec.astype(np.float64)
        if abs(det) > 1e-8:
            t_raw = (dp1 * dv2 - dp2 * dv1) / det
            b_raw = (dp2 * du1 - dp1 * du2) / det
            t_raw = t_raw - np.dot(t_raw, n64) * n64
            b_raw = b_raw - np.dot(b_raw, n64) * n64
            tn = np.linalg.norm(t_raw)
            bn = np.linalg.norm(b_raw)
            if tn > 1e-6 and bn > 1e-6:
                return (t_raw / tn).astype(np.float32), (b_raw / bn).astype(np.float32)
        # Fallback for planar projection: u = +dot(p, t)/s -> dP/du = +t, v = -dot(p, b)/s -> dP/dv = -b
        return fallback_t.astype(np.float32), (-fallback_b).astype(np.float32)

    def _compute_sun_and_lightmap(self):
        """
        Packs ALL lightmapped world faces (EVERY non-sky/non-water surface!) into 4 MB DiskGfxLightmap pages
        (3x 512x512 A8R8G8B8 4-basis radiosity + 1x 1024x1024 L8 sun visibility) with raytraced Budapest sun
        & indoor warm point lights, and generates the CoD2 IBSP v4 LightGrid for players, weapons & misc_models.
        """
        occluder_mins = []
        occluder_maxs = []
        for b in self.world_brushes:
            if b.non_colliding:
                continue
            mats_set = set(b.materials.values())
            if mats_set.issubset({"caulk", "clip", "clip_player", "clip_missile", "trigger", "ladder", "sky_toujane"}):
                continue
            if any(m.startswith("sky_") or m.startswith("budavar_vista_") for m in mats_set):
                continue
            # Filter out tiny <4u micro-moldings from macro sun-ray occluder list for instant baking
            dx = b.maxs[0] - b.mins[0]
            dy = b.maxs[1] - b.mins[1]
            dz = b.maxs[2] - b.mins[2]
            if b.is_detail and min(dx, dy) < 4.0 and dz < 16.0:
                continue
            occluder_mins.append(b.mins)
            occluder_maxs.append(b.maxs)

        occ_min = np.array(occluder_mins, dtype=np.float32) if occluder_mins else np.zeros((0, 3), dtype=np.float32)
        occ_max = np.array(occluder_maxs, dtype=np.float32) if occluder_maxs else np.zeros((0, 3), dtype=np.float32)

        # Lightmap grid: 128 x 128 = 16,384 tiles per 4MB DiskGfxLightmap page
        GRID = 128
        TILES_PER_PAGE = GRID * GRID
        RAD_RES = 512
        SHD_RES = 1024

        face_lids = []
        face_lmap_uvs = []
        lit_slot = 0
        tile_jobs = []
        bright_tile_jobs = []

        for f_idx, f in enumerate(self.faces):
            # ONLY sky_* shaders use LIGHTMAP_NONE (31); all phong_replace surfaces
            # (including vistas, sunlit Danube water, stained glass, and Sector 0 bridges) use valid 0..N-1 tiles!
            is_non_lmap_shader = f.material.startswith("sky_")
            if is_non_lmap_shader:
                face_lids.append(LIGHTMAP_NONE)
                face_lmap_uvs.append([(0.5, 0.5)] * len(f.verts))
                continue

            lid = lit_slot // TILES_PER_PAGE
            slot = lit_slot % TILES_PER_PAGE
            lit_slot += 1
            gx = slot % GRID
            gy = slot // GRID

            su0 = (gx * 8 + 1.0) / SHD_RES
            sv0 = (gy * 8 + 1.0) / SHD_RES
            su1 = (gx * 8 + 7.0) / SHD_RES
            sv1 = (gy * 8 + 7.0) / SHD_RES

            face_lids.append(lid)
            if len(f.verts) == 4:
                face_lmap_uvs.append([(su0, sv0), (su1, sv0), (su1, sv1), (su0, sv1)])
            else:
                face_lmap_uvs.append([(su0, sv0), (su1, sv0), (0.5 * (su0 + su1), sv1)])

            if f.unlit:
                bright_tile_jobs.append((f, lid, gx, gy))
            else:
                tile_jobs.append((f, lid, gx, gy))

        # v1.4: Shelf-pack one contiguous KxK tile patch per SmoothMesh, starting on the next free tile row
        smooth_alloc: list[tuple[int, int, int, int]] = []  # (page, gx0, gy0, K)
        cur_page = lit_slot // TILES_PER_PAGE
        cur_y = (lit_slot % TILES_PER_PAGE + GRID - 1) // GRID
        cur_x = 0
        shelf_h = 0
        for sm in self.smooth_meshes:
            K = int(max(1, min(32, sm.lm_patch_tiles)))
            if cur_x + K > GRID:
                cur_x = 0
                cur_y += shelf_h
                shelf_h = 0
            if cur_y + K > GRID:
                cur_page += 1
                cur_x, cur_y, shelf_h = 0, 0, 0
            smooth_alloc.append((cur_page, cur_x, cur_y, K))
            cur_x += K
            shelf_h = max(shelf_h, K)

        n_pages = max(1, (lit_slot + TILES_PER_PAGE - 1) // TILES_PER_PAGE)
        if smooth_alloc:
            n_pages = max(n_pages, max(a[0] for a in smooth_alloc) + 1)
        assert n_pages <= 31, f"Exceeded CoD2 max 31 lightmap pages: {n_pages}"

        rad_r_pages = []
        rad_g_pages = []
        rad_b_pages = []
        shd_pages = []
        for _ in range(n_pages):
            rr_p = np.full((RAD_RES, RAD_RES, 4), 118, dtype=np.uint8)
            rg_p = np.full((RAD_RES, RAD_RES, 4), 122, dtype=np.uint8)
            rb_p = np.full((RAD_RES, RAD_RES, 4), 132, dtype=np.uint8)
            rad_r_pages.append(rr_p)
            rad_g_pages.append(rg_p)
            rad_b_pages.append(rb_p)
            shd_pages.append(np.full((SHD_RES, SHD_RES), 235, dtype=np.uint8))

        # Bake full sunny unshadowed illumination onto f.unlit phong_replace tiles (vistas, stained glass, bridge)
        for f, lid, gx, gy in bright_tile_jobs:
            shd_pages[lid][gy * 8:(gy + 1) * 8, gx * 8:(gx + 1) * 8] = 255
            rad_r_pages[lid][gy * 4:(gy + 1) * 4, gx * 4:(gx + 1) * 4, :] = 235
            rad_g_pages[lid][gy * 4:(gy + 1) * 4, gx * 4:(gx + 1) * 4, :] = 235
            rad_b_pages[lid][gy * 4:(gy + 1) * 4, gx * 4:(gx + 1) * 4, :] = 235

        sun_dir = self.sun_to_sky
        inv_sun = np.where(np.abs(sun_dir) > 1e-6, 1.0 / sun_dir, 1e9).astype(np.float32)

        def trace_sun_batch(pts: np.ndarray) -> np.ndarray:
            if occ_min.shape[0] == 0 or pts.shape[0] == 0:
                return np.ones(pts.shape[0], dtype=np.float32)
            vis = np.ones(pts.shape[0], dtype=np.float32)
            for s in range(0, pts.shape[0], 512):
                p = pts[s:s + 512]
                t1 = (occ_min[None, :, :] - p[:, None, :]) * inv_sun[None, None, :]
                t2 = (occ_max[None, :, :] - p[:, None, :]) * inv_sun[None, None, :]
                tmin = np.maximum.reduce(np.minimum(t1, t2), axis=2)
                tmax = np.minimum.reduce(np.maximum(t1, t2), axis=2)
                hit = (tmax >= np.maximum(tmin, 2.5)) & (tmin < 3200.0)
                blocked = np.any(hit, axis=1)
                vis[s:s + 512] = np.where(blocked, 0.0, 1.0)
            return vis

        pl_pos = np.array([p[0] for p in self.point_lights], dtype=np.float32) if self.point_lights else np.zeros((0, 3), dtype=np.float32)
        pl_col = np.array([p[1] for p in self.point_lights], dtype=np.float32) if self.point_lights else np.zeros((0, 3), dtype=np.float32)
        pl_rad = np.array([p[2] for p in self.point_lights], dtype=np.float32) if self.point_lights else np.zeros((0,), dtype=np.float32)

        def eval_stained_glass_projection(pts: np.ndarray, nrms: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            """
            Evaluates jewel-toned Matthias Church stained-glass sun-projection light patches
            (cobalt blue, ruby red, amber gold, emerald) across the nave floor & lower piers
            (X=-752..-520, Y=672..1260, Z=63..148), aligned with the 4 East stained-glass windows
            (X=-520, Y=748, 860, 972, 1084) and the monumental North altar window (Y=1260).
            """
            n = pts.shape[0]
            rgb_boost = np.zeros((n, 3), dtype=np.float32)
            sun_boost = np.zeros((n,), dtype=np.float32)
            if n == 0:
                return rgb_boost, sun_boost
            in_ch = (
                (pts[:, 0] >= -756.0) & (pts[:, 0] <= -516.0)
                & (pts[:, 1] >= 668.0) & (pts[:, 1] <= 1264.0)
                & (pts[:, 2] >= 62.0) & (pts[:, 2] <= 150.0)
            )
            if not np.any(in_ch):
                return rgb_boost, sun_boost

            p = pts[in_ch]
            nm = nrms[in_ch]
            # Upward floor & sanctuary steps catch full shafts; vertical lower piers catch side-raking jewel light
            w_dir = np.where(nm[:, 2] > 0.5, 1.0, np.where(nm[:, 2] < -0.4, 0.0, 0.42 + 0.38 * np.clip(nm[:, 0] - 0.35 * nm[:, 1], 0.0, 1.0)))
            w_z = np.clip(1.0 - np.maximum(0.0, p[:, 2] - 82.0) / 72.0, 0.25, 1.0)

            acc_rgb = np.zeros((p.shape[0], 3), dtype=np.float32)
            acc_w = np.zeros((p.shape[0],), dtype=np.float32)

            # 4 East stained-glass lancet sun shafts streaming West across the nave floor & lower piers
            east_windows = (
                ( 748.0, ( 36.0,  96.0, 218.0)),  # Cobalt Blue
                ( 860.0, (214.0,  42.0,  52.0)),  # Ruby Red
                ( 972.0, (228.0, 168.0,  38.0)),  # Amber Gold
                (1084.0, ( 42.0, 178.0,  96.0)),  # Emerald Green
            )
            w_x_east = np.exp(-0.5 * ((p[:, 0] - (-628.0)) / 78.0) ** 2)
            for wy, jcol in east_windows:
                y_slanted = p[:, 1] + 0.10 * (p[:, 0] + 628.0)
                w_y = np.exp(-0.5 * ((y_slanted - wy) / 38.0) ** 2)
                w = 0.44 * w_x_east * w_y * w_z * w_dir
                acc_rgb += w[:, None] * np.array(jcol, dtype=np.float32)[None, :]
                acc_w = np.maximum(acc_w, w)

            # North Sanctuary altar stained-glass window projection (Y=1260, X=-636)
            w_nx = np.exp(-0.5 * ((p[:, 0] - (-636.0)) / 78.0) ** 2)
            w_ny = np.exp(-0.5 * ((p[:, 1] - 1218.0) / 44.0) ** 2)
            w_nz = np.clip(1.0 - np.maximum(0.0, p[:, 2] - 96.0) / 58.0, 0.30, 1.0)
            w_north = 0.42 * w_nx * w_ny * w_nz * w_dir
            flank_t = np.clip(np.abs(p[:, 0] + 636.0) / 72.0, 0.0, 1.0)[:, None]
            gold_c = np.array([222.0, 166.0, 52.0], dtype=np.float32)[None, :]
            cobt_c = np.array([ 56.0, 112.0, 214.0], dtype=np.float32)[None, :]
            north_col = gold_c * (1.0 - 0.58 * flank_t) + cobt_c * (0.58 * flank_t)
            acc_rgb += w_north[:, None] * north_col
            acc_w = np.maximum(acc_w, w_north)

            rgb_boost[in_ch] = acc_rgb
            sun_boost[in_ch] = np.clip(acc_w * 125.0, 0.0, 62.0)
            return rgb_boost, sun_boost

        # Precompute wall occluders (height >= 20u) inside playable bounds for subtle floor/wall-base contact AO
        if occ_min.shape[0] > 0:
            wall_occ_mask = (
                ((occ_max[:, 2] - occ_min[:, 2]) >= 20.0)
                & (occ_max[:, 0] >= -1060.0) & (occ_min[:, 0] <= 1000.0)
                & (occ_max[:, 1] >= -1380.0) & (occ_min[:, 1] <= 1380.0)
            )
            w_occ_min = occ_min[wall_occ_mask]
            w_occ_max = occ_max[wall_occ_mask]
        else:
            w_occ_min = np.zeros((0, 3), dtype=np.float32)
            w_occ_max = np.zeros((0, 3), dtype=np.float32)
        FLOOR_PLANES_Z = np.array([-128.0, 0.0, 2.0, 40.0, 64.0, 72.0, 80.0, 128.0, 140.0, 176.0, 208.0], dtype=np.float32)

        def eval_contact_ao(pts: np.ndarray, nrms: np.ndarray) -> np.ndarray:
            """
            Computes subtle 10-14% floor/wall-base contact AO darkening within 10u of floor/wall seams
            across indoor rooms & exterior plazas for grounded architectural depth without hurting visibility.
            """
            n = pts.shape[0]
            ao = np.ones((n,), dtype=np.float32)
            if n == 0:
                return ao
            in_play = (
                (pts[:, 0] >= -1032.0) & (pts[:, 0] <= 968.0)
                & (pts[:, 1] >= -1352.0) & (pts[:, 1] <= 1352.0)
                & (pts[:, 2] >= -132.0) & (pts[:, 2] <= 296.0)
            )
            if not np.any(in_play):
                return ao

            # 1. Vertical walls within 0..10u above any playable floor slab
            is_wall = in_play & (np.abs(nrms[:, 2]) < 0.35)
            if np.any(is_wall):
                pz = pts[is_wall, 2]
                dz_mat = pz[:, None] - FLOOR_PLANES_Z[None, :]
                valid_dz = (dz_mat >= -0.5) & (dz_mat <= 10.0)
                min_dz = np.where(valid_dz, np.maximum(0.0, dz_mat), 99.0).min(axis=1)
                near_fl = min_dz < 10.0
                if np.any(near_fl):
                    t_w = np.clip(1.0 - min_dz / 10.0, 0.0, 1.0)
                    wall_ao = np.where(near_fl, 1.0 - 0.13 * (t_w ** 1.15), 1.0)
                    ao[is_wall] = np.minimum(ao[is_wall], wall_ao)

            # 2. Horizontal floors within 0..10u of any adjacent vertical wall base
            is_floor = in_play & (nrms[:, 2] > 0.85)
            if np.any(is_floor) and w_occ_min.shape[0] > 0:
                f_idx = np.nonzero(is_floor)[0]
                fp = pts[f_idx]
                fl_ao = np.ones((fp.shape[0],), dtype=np.float32)
                for s in range(0, fp.shape[0], 512):
                    pb = fp[s:s + 512]
                    # Check wall brushes whose Z-span rises from near this floor upward (>= 18u tall above floor)
                    z_hit = (w_occ_min[None, :, 2] <= pb[:, None, 2] + 2.5) & (w_occ_max[None, :, 2] >= pb[:, None, 2] + 18.0)
                    dx = np.maximum(0.0, np.maximum(w_occ_min[None, :, 0] - pb[:, None, 0], pb[:, None, 0] - w_occ_max[None, :, 0]))
                    dy = np.maximum(0.0, np.maximum(w_occ_min[None, :, 1] - pb[:, None, 1], pb[:, None, 1] - w_occ_max[None, :, 1]))
                    dxy = np.hypot(dx, dy)
                    dxy = np.where(z_hit, dxy, 999.0)
                    min_d = dxy.min(axis=1)
                    near_w = min_d < 10.0
                    if np.any(near_w):
                        t_f = np.clip(1.0 - min_d / 10.0, 0.0, 1.0)
                        fl_ao[s:s + 512] = np.where(near_w, 1.0 - 0.12 * (t_f ** 1.15), 1.0)
                ao[f_idx] = np.minimum(ao[f_idx], fl_ao)
            return ao

        # 2x2 sample grid per tile for raytraced sun + point lights (upsampled to 4x4 radiosity & 8x8 shadowmap),
        # plus exact 4x4 radiosity evaluation for floor/wall contact AO & Matthias Church stained-glass shafts!
        S = 2
        grid_uv = np.linspace(0.22, 0.78, S, dtype=np.float32)
        uu, vv = np.meshgrid(grid_uv, grid_uv)
        uu_f = uu.ravel()
        vv_f = vv.ravel()

        S4 = 4
        grid_uv4 = np.array([0.07, 0.36, 0.64, 0.93], dtype=np.float32)
        uu4, vv4 = np.meshgrid(grid_uv4, grid_uv4)
        uu4_f = uu4.ravel()
        vv4_f = vv4.ravel()

        all_pts = []
        all_nrms = []
        all_pts4 = []
        all_nrms4 = []
        for f, lid, gx, gy in tile_jobs:
            v0 = np.array(f.verts[0], dtype=np.float32)
            v1 = np.array(f.verts[1], dtype=np.float32)
            v2 = np.array(f.verts[2], dtype=np.float32)
            v3 = np.array(f.verts[3] if len(f.verts) == 4 else f.verts[2], dtype=np.float32)
            nrm = np.array(f.normal, dtype=np.float32)
            pts = (
                (1 - uu_f)[:, None] * (1 - vv_f)[:, None] * v0[None, :]
                + uu_f[:, None] * (1 - vv_f)[:, None] * v1[None, :]
                + uu_f[:, None] * vv_f[:, None] * v2[None, :]
                + (1 - uu_f)[:, None] * vv_f[:, None] * v3[None, :]
                + 1.5 * nrm[None, :]
            )
            pts4 = (
                (1 - uu4_f)[:, None] * (1 - vv4_f)[:, None] * v0[None, :]
                + uu4_f[:, None] * (1 - vv4_f)[:, None] * v1[None, :]
                + uu4_f[:, None] * vv4_f[:, None] * v2[None, :]
                + (1 - uu4_f)[:, None] * vv4_f[:, None] * v3[None, :]
                + 1.5 * nrm[None, :]
            )
            all_pts.append(pts)
            all_nrms.append(np.repeat(nrm[None, :], S * S, axis=0))
            all_pts4.append(pts4)
            all_nrms4.append(np.repeat(nrm[None, :], S4 * S4, axis=0))

        if all_pts:
            pts_arr = np.concatenate(all_pts, axis=0)
            nrm_arr = np.concatenate(all_nrms, axis=0)
            ndotl = np.clip(np.sum(nrm_arr * sun_dir[None, :], axis=1), 0.0, 1.0)
            sun_vis = trace_sun_batch(pts_arr)
            sun_factor = sun_vis * (0.25 + 0.75 * ndotl)
            sun_factor = np.where(ndotl <= 0.01, 0.0, sun_factor)

            pl_rgb_acc = np.zeros((pts_arr.shape[0], 3), dtype=np.float32)
            if pl_pos.shape[0] > 0:
                for li in range(pl_pos.shape[0]):
                    dvec = pl_pos[li][None, :] - pts_arr
                    dist = np.linalg.norm(dvec, axis=1) + 1e-4
                    mask = dist < pl_rad[li]
                    if np.any(mask):
                        atten = np.square(1.0 - dist[mask] / pl_rad[li])
                        ldot = np.clip(np.sum((dvec[mask] / dist[mask, None]) * nrm_arr[mask], axis=1), 0.15, 1.0)
                        pl_rgb_acc[mask] += (atten * ldot)[:, None] * pl_col[li][None, :] * 145.0

            sky_hemi = 0.5 + 0.5 * nrm_arr[:, 2]
            amb_r = 92.0 + 52.0 * sky_hemi + pl_rgb_acc[:, 0]
            amb_g = 96.0 + 54.0 * sky_hemi + pl_rgb_acc[:, 1]
            amb_b = 102.0 + 62.0 * sky_hemi + pl_rgb_acc[:, 2]

            # Evaluate 4x4 contact AO + Matthias Church stained-glass sun-projection light patches
            pts4_arr = np.concatenate(all_pts4, axis=0)
            nrm4_arr = np.concatenate(all_nrms4, axis=0)
            ao4_arr = eval_contact_ao(pts4_arr, nrm4_arr)
            sg_rgb4, sg_sun4 = eval_stained_glass_projection(pts4_arr, nrm4_arr)

            for j_idx, (f, lid, gx, gy) in enumerate(tile_jobs):
                sl = slice(j_idx * S * S, (j_idx + 1) * S * S)
                sl4 = slice(j_idx * S4 * S4, (j_idx + 1) * S4 * S4)
                ao_tile = ao4_arr[sl4].reshape(S4, S4)
                sg_r = sg_rgb4[sl4, 0].reshape(S4, S4)
                sg_g = sg_rgb4[sl4, 1].reshape(S4, S4)
                sg_b = sg_rgb4[sl4, 2].reshape(S4, S4)
                sg_s = sg_sun4[sl4].reshape(S4, S4)

                sf_grid = (42.0 + 213.0 * sun_factor[sl]).reshape(S, S)
                sh_4 = np.kron(sf_grid, np.ones((2, 2), dtype=np.float32)) * ao_tile + sg_s
                sh_tile = np.kron(sh_4, np.ones((2, 2), dtype=np.float32))
                shd_pages[lid][gy * 8:(gy + 1) * 8, gx * 8:(gx + 1) * 8] = np.clip(sh_tile, 0, 255).astype(np.uint8)

                rr = np.kron(amb_r[sl].reshape(S, S), np.ones((2, 2), dtype=np.float32)) * ao_tile + sg_r
                gg = np.kron(amb_g[sl].reshape(S, S), np.ones((2, 2), dtype=np.float32)) * ao_tile + sg_g
                bb = np.kron(amb_b[sl].reshape(S, S), np.ones((2, 2), dtype=np.float32)) * ao_tile + sg_b

                # Fill ALL 4 directional basis channels uniformly (prevents washed-out A=255 channel in DX9!)
                rad_r_pages[lid][gy * 4:(gy + 1) * 4, gx * 4:(gx + 1) * 4, :] = np.clip(rr[:, :, None], 0, 255).astype(np.uint8)
                rad_g_pages[lid][gy * 4:(gy + 1) * 4, gx * 4:(gx + 1) * 4, :] = np.clip(gg[:, :, None], 0, 255).astype(np.uint8)
                rad_b_pages[lid][gy * 4:(gy + 1) * 4, gx * 4:(gx + 1) * 4, :] = np.clip(bb[:, :, None], 0, 255).astype(np.uint8)

        # v1.4: Bake SmoothMesh KxK patches (vertex lighting splatted through barycentric samples + hole dilation)
        smooth_lids: list[int] = []
        smooth_lmuvs: list[np.ndarray] = []
        bary_l = []
        NSUB = 6
        for i_b in range(NSUB + 1):
            for j_b in range(NSUB + 1 - i_b):
                bary_l.append((i_b / NSUB, j_b / NSUB, 1.0 - (i_b + j_b) / NSUB))
        bary = np.asarray(bary_l, dtype=np.float32)  # (S, 3)

        def splat(P: int, uv_px: np.ndarray, vals: np.ndarray, tris: np.ndarray) -> np.ndarray:
            """uv_px: (V,2) pixel coords in [0, P-1]; vals: (V, C). Returns (P, P, C) float32."""
            C = vals.shape[1]
            acc = np.zeros((P, P, C), dtype=np.float64)
            cnt = np.zeros((P, P), dtype=np.float64)
            t_uv = uv_px[tris]            # (T, 3, 2)
            t_val = vals[tris]            # (T, 3, C)
            s_uv = np.einsum("sk,tkd->tsd", bary, t_uv).reshape(-1, 2)
            s_val = np.einsum("sk,tkc->tsc", bary, t_val).reshape(-1, C)
            ix = np.clip(np.round(s_uv[:, 0]).astype(np.int64), 0, P - 1)
            iy = np.clip(np.round(s_uv[:, 1]).astype(np.int64), 0, P - 1)
            np.add.at(acc, (iy, ix), s_val)
            np.add.at(cnt, (iy, ix), 1.0)
            filled = cnt > 0
            out = np.zeros((P, P, C), dtype=np.float64)
            out[filled] = acc[filled] / cnt[filled][:, None]
            if not filled.any():
                out[:] = vals.mean(axis=0)[None, None, :]
                return out.astype(np.float32)
            for _ in range(2 * P):
                if filled.all():
                    break
                s_acc = np.zeros_like(out)
                s_cnt = np.zeros((P, P), dtype=np.float64)
                for dy_s, dx_s in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    sh_f = np.roll(filled, (dy_s, dx_s), axis=(0, 1))
                    sh_o = np.roll(out, (dy_s, dx_s), axis=(0, 1))
                    s_acc += sh_o * sh_f[:, :, None]
                    s_cnt += sh_f
                grow = (~filled) & (s_cnt > 0)
                out[grow] = s_acc[grow] / s_cnt[grow][:, None]
                filled = filled | grow
            return out.astype(np.float32)

        for sm, (pg, gx0, gy0, K) in zip(self.smooth_meshes, smooth_alloc):
            Ps = K * 8
            Pr = K * 4
            luv = np.clip(np.asarray(sm.lm_uvs_norm, dtype=np.float32), 0.0, 1.0)
            # Global normalized lightmap UV (same tile layout on 512 radiosity & 1024 shadow pages)
            lm_u = (gx0 * 8 + 1.0 + luv[:, 0] * (Ps - 2.0)) / SHD_RES
            lm_v = (gy0 * 8 + 1.0 + luv[:, 1] * (Ps - 2.0)) / SHD_RES
            smooth_lids.append(pg)
            smooth_lmuvs.append(np.stack([lm_u, lm_v], axis=1).astype(np.float32))

            if sm.unlit:
                shd_pages[pg][gy0 * 8:gy0 * 8 + Ps, gx0 * 8:gx0 * 8 + Ps] = 255
                for rp in (rad_r_pages, rad_g_pages, rad_b_pages):
                    rp[pg][gy0 * 4:gy0 * 4 + Pr, gx0 * 4:gx0 * 4 + Pr, :] = 235
                continue

            pos_v = np.asarray(sm.positions, dtype=np.float32)
            nrm_v = np.asarray(sm.normals, dtype=np.float32)
            ndl = np.clip(nrm_v @ sun_dir.astype(np.float32), 0.0, 1.0)
            sun_f = np.where(ndl <= 0.01, 0.0, 0.25 + 0.75 * ndl)
            ao_v = np.clip(np.asarray(sm.vertex_ao, dtype=np.float32), 0.35, 1.0) if sm.vertex_ao is not None else np.ones_like(ndl)
            hz_v = np.clip(np.asarray(sm.vertex_haze, dtype=np.float32), 0.0, 0.85) if sm.vertex_haze is not None else np.zeros_like(ndl)
            shade_s = (42.0 + 213.0 * sun_f) * (0.55 + 0.45 * ao_v)
            # Aerial perspective: distant surfaces lose light/shadow contrast
            shade_s = shade_s * (1.0 - hz_v) + 205.0 * hz_v
            hemi = 0.5 + 0.5 * nrm_v[:, 2]
            amb = np.stack([92.0 + 52.0 * hemi, 96.0 + 54.0 * hemi, 102.0 + 62.0 * hemi], axis=1) * ao_v[:, None]
            hz_rgb = np.array([150.0, 160.0, 176.0], dtype=np.float32)[None, :]
            amb = amb * (1.0 - hz_v[:, None]) + hz_rgb * hz_v[:, None]

            # Apply Matthias Church stained-glass sun-projection light patches to sculpted piers & altar SmoothMeshes too!
            sm_sg_rgb, sm_sg_sun = eval_stained_glass_projection(pos_v, nrm_v)
            amb = amb + sm_sg_rgb
            shade_s = shade_s + sm_sg_sun

            tris_sm = np.asarray(sm.tris, dtype=np.int64)
            sh_img = splat(Ps, luv * (Ps - 2.0) + 1.0 - 0.5, shade_s[:, None].astype(np.float32), tris_sm)[:, :, 0]
            rd_img = splat(Pr, luv * (Pr - 1.0), amb.astype(np.float32), tris_sm)
            shd_pages[pg][gy0 * 8:gy0 * 8 + Ps, gx0 * 8:gx0 * 8 + Ps] = np.clip(np.round(sh_img), 0, 255).astype(np.uint8)
            for ci, rp in enumerate((rad_r_pages, rad_g_pages, rad_b_pages)):
                rp[pg][gy0 * 4:gy0 * 4 + Pr, gx0 * 4:gx0 * 4 + Pr, :] = np.clip(np.round(rd_img[:, :, ci]), 0, 255).astype(np.uint8)[:, :, None]

        self._smooth_lm = (smooth_lids, smooth_lmuvs)

        page_blobs = []
        for p in range(n_pages):
            pb = rad_r_pages[p].tobytes() + rad_g_pages[p].tobytes() + rad_b_pages[p].tobytes() + shd_pages[p].tobytes()
            assert len(pb) == 4 * 1024 * 1024, f"Lightmap page must be 4MB, got {len(pb)}"
            page_blobs.append(pb)
        lmap_bytes = b"".join(page_blobs)

        # Build CoD2 IBSP v4 LightGrid (Lump 2 entries + Lump 3 24-byte colors) for players, weapons & static models!
        lump_lg_entries, lump_lg_colors = self._build_lightgrid(trace_sun_batch, pl_pos, pl_col, pl_rad, eval_stained_glass_projection)
        return lmap_bytes, face_lids, face_lmap_uvs, shd_pages, lump_lg_entries, lump_lg_colors

    def _build_lightgrid(
        self,
        trace_sun_batch,
        pl_pos: np.ndarray,
        pl_col: np.ndarray,
        pl_rad: np.ndarray,
        eval_stained_glass_projection=None,
    ) -> tuple[bytes, bytes]:
        """
        Generates an exact CoD2 IBSP v4 LightGrid (Lump 2: 8-byte entries sorted ascending by (key, low & 0xFE);
        Lump 3: 24-byte u8 rgb[3][8] directional probes) over the entire playable Castle Hill & Kazamata volume
        at native 32u XY x 64u Z grid spacing with 128-256 rich quantized directional colors reflecting real
        sunlight, indoor point-light warmth, church golden ambient + stained glass, Baroque/Palace interiors,
        cool damp Kazamata catacombs, and distinct lower/upper hemisphere bounce!
        """
        # Exact 32u XY x 64u Z cell corners covering playable map + Kazamata
        xs_above = np.arange(-1024, 961, 32, dtype=np.int32)
        ys_above = np.arange(-1344, 1345, 32, dtype=np.int32)
        zs_above = np.arange(0, 513, 64, dtype=np.int32)
        xa, ya, za = np.meshgrid(xs_above, ys_above, zs_above, indexing="ij")
        pts_above = np.stack([xa.ravel(), ya.ravel(), za.ravel()], axis=1)

        xs_kaz = np.arange(-896, -191, 32, dtype=np.int32)
        ys_kaz = np.arange(-640, 577, 32, dtype=np.int32)
        zs_kaz = np.array([-128, -64], dtype=np.int32)
        xk, yk, zk = np.meshgrid(xs_kaz, ys_kaz, zs_kaz, indexing="ij")
        pts_kaz = np.stack([xk.ravel(), yk.ravel(), zk.ravel()], axis=1)

        pts_i = np.concatenate([pts_above, pts_kaz], axis=0)
        pts_f = pts_i.astype(np.float32)
        n_pts = pts_i.shape[0]

        # Trace sun visibility from slightly raised probe height (+24u so floor-level probes aren't occluded by slab)
        probe_pts = pts_f.copy()
        probe_pts[:, 2] += 24.0
        sun_vis = (trace_sun_batch(probe_pts) > 0.5) & (pts_i[:, 2] >= 0)

        # Accumulate continuous indoor/outdoor point-light warmth + vertical & XY directionality
        pl_bot = np.zeros((n_pts, 3), dtype=np.float32)
        pl_top = np.zeros((n_pts, 3), dtype=np.float32)
        pl_xy  = np.zeros((n_pts, 2), dtype=np.float32)
        if pl_pos.shape[0] > 0:
            for li in range(pl_pos.shape[0]):
                dvec = pl_pos[li][None, :] - probe_pts
                dist = np.linalg.norm(dvec, axis=1) + 1e-4
                m = dist < pl_rad[li]
                if np.any(m):
                    atten = np.power(1.0 - dist[m] / pl_rad[li], 1.65)
                    dz_n = np.clip(dvec[m, 2] / dist[m], -1.0, 1.0)
                    w_top = 0.56 + 0.44 * dz_n
                    w_bot = 0.54 - 0.32 * dz_n
                    pl_top[m] += (atten * w_top)[:, None] * pl_col[li][None, :] * 116.0
                    pl_bot[m] += (atten * w_bot)[:, None] * pl_col[li][None, :] * 86.0
                    pl_xy[m]  += (atten[:, None] * (dvec[m, :2] / dist[m, None]))

        px, py, pz = pts_f[:, 0], pts_f[:, 1], pts_f[:, 2]

        # Architectural zone masks for tailored upper/lower hemisphere bounce
        is_kaz    = pz < 0.0
        is_church = (~is_kaz) & (~sun_vis) & (px >= -960.0) & (px <= -352.0) & (py >= 584.0) & (py <= 1280.0) & (pz >= 56.0) & (pz <= 310.0)
        is_palace = (~is_kaz) & (~sun_vis) & (px >= -992.0) & (px <= -288.0) & (py >= -1320.0) & (py <= -660.0) & (pz <= 272.0)
        is_house  = (~is_kaz) & (~sun_vis) & (px >= -200.0) & (px <= 232.0) & (py >= -236.0) & (py <= 204.0) & (pz <= 264.0)

        # Base lower hemisphere (ground bounce, corners 0..3) & upper hemisphere (sky/ceiling, corners 4..7)
        # Default: shaded outdoor arcades, alleys & cloisters (cool cerulean sky bounce)
        elev_t = np.clip(pz / 320.0, 0.0, 1.0)
        base_bot = np.stack([
            94.0 + 10.0 * elev_t,
            102.0 + 10.0 * elev_t,
            114.0 + 12.0 * elev_t,
        ], axis=1).astype(np.float32)
        base_top = np.stack([
            132.0 + 16.0 * elev_t,
            146.0 + 16.0 * elev_t,
            168.0 + 18.0 * elev_t,
        ], axis=1).astype(np.float32)

        # Sunny outdoor plazas & Bastion terraces (warm limestone ground bounce + crisp Budapest azure-gold sky)
        sun_bot = np.stack([146.0 + 10.0 * elev_t, 138.0 + 10.0 * elev_t, 124.0 + 12.0 * elev_t], axis=1)
        sun_top = np.stack([194.0 + 14.0 * elev_t, 192.0 + 14.0 * elev_t, 200.0 + 12.0 * elev_t], axis=1)
        base_bot = np.where(sun_vis[:, None], sun_bot, base_bot)
        base_top = np.where(sun_vis[:, None], sun_top, base_top)

        # Warm golden Matthias Church interior ambient
        base_bot = np.where(is_church[:, None], np.array([112.0,  98.0,  78.0], dtype=np.float32), base_bot)
        base_top = np.where(is_church[:, None], np.array([148.0, 128.0,  96.0], dtype=np.float32), base_top)

        # Warm gilded Szent István Hall / Buda Castle Palace interior
        base_bot = np.where(is_palace[:, None], np.array([110.0,  96.0,  80.0], dtype=np.float32), base_bot)
        base_top = np.where(is_palace[:, None], np.array([144.0, 126.0, 102.0], dtype=np.float32), base_top)

        # Cozy Tárnok Baroque Burgher House interior
        base_bot = np.where(is_house[:, None],  np.array([108.0,  98.0,  84.0], dtype=np.float32), base_bot)
        base_top = np.where(is_house[:, None],  np.array([140.0, 128.0, 110.0], dtype=np.float32), base_top)

        # Cool damp underground Budavári Kazamata cave (contrasting warmly around lantern alcoves!)
        base_bot = np.where(is_kaz[:, None],    np.array([ 58.0,  66.0,  74.0], dtype=np.float32), base_bot)
        base_top = np.where(is_kaz[:, None],    np.array([ 70.0,  78.0,  88.0], dtype=np.float32), base_top)

        # Subtle stained-glass color lift on players/weapons standing in Matthias Church light shafts
        if eval_stained_glass_projection is not None:
            up_n = np.zeros((n_pts, 3), dtype=np.float32)
            up_n[:, 2] = 1.0
            sg_lg_rgb, _ = eval_stained_glass_projection(probe_pts, up_n)
            pl_bot += 0.24 * sg_lg_rgb
            pl_top += 0.16 * sg_lg_rgb

        bot_rgb = np.clip(base_bot + pl_bot, 40.0, 238.0)
        top_rgb = np.clip(base_top + pl_top, 46.0, 246.0)

        # Horizontal directional key-light vector in [-1, 1]^2 (ESE sun outdoors, point-light direction indoors)
        sun_xy = self.sun_to_sky[:2].astype(np.float32)
        sun_xy_len = float(np.linalg.norm(sun_xy)) + 1e-6
        sun_xy_u = sun_xy / sun_xy_len
        pl_xy_len = np.linalg.norm(pl_xy, axis=1, keepdims=True)
        pl_xy_u = np.where(pl_xy_len > 0.05, pl_xy / np.maximum(pl_xy_len, 1.0), 0.0)
        dir_xy = np.where(sun_vis[:, None], sun_xy_u[None, :] * 0.85, pl_xy_u * 0.75)

        # Quantize probes into ~192 rich unique palette colors (strictly 128..256, << 65535)
        feat = np.concatenate([bot_rgb, top_rgb, dir_xy * 26.0], axis=1).astype(np.float32)  # (N, 8)
        K_TARGET = 192
        rng = np.random.default_rng(1943)

        # Stratified initial centroids across every architectural lighting zone so all zones get rich detail
        zone_masks = [
            sun_vis,
            (~sun_vis) & (~is_kaz) & (~is_church) & (~is_palace) & (~is_house),
            is_church,
            is_palace,
            is_house,
            is_kaz,
        ]
        seed_indices = []
        zone_quotas = [48, 40, 32, 24, 20, 28]  # sum = 192
        for zm, q in zip(zone_masks, zone_quotas):
            z_ids = np.nonzero(zm)[0]
            if z_ids.size == 0:
                continue
            if z_ids.size <= q:
                seed_indices.extend(z_ids.tolist())
            else:
                # Pick evenly along brightness+color order plus deterministic random jitter for full dynamic range
                lums = feat[z_ids, :6].mean(axis=1)
                ord_z = z_ids[np.argsort(lums)]
                picks = np.linspace(0, ord_z.size - 1, q, dtype=np.int64)
                seed_indices.extend(ord_z[picks].tolist())
        while len(seed_indices) < K_TARGET:
            seed_indices.append(int(rng.integers(0, n_pts)))
        centers = feat[np.array(seed_indices[:K_TARGET], dtype=np.int64)].copy()

        # Fast batched Lloyd k-means (10 iterations on ~50k x 8 points)
        labels = np.zeros(n_pts, dtype=np.int32)
        c_norm2 = np.sum(centers * centers, axis=1)
        for _ in range(10):
            c_norm2 = np.sum(centers * centers, axis=1)
            for s in range(0, n_pts, 4096):
                fb = feat[s:s + 4096]
                d2 = np.sum(fb * fb, axis=1, keepdims=True) + c_norm2[None, :] - 2.0 * (fb @ centers.T)
                labels[s:s + 4096] = np.argmin(d2, axis=1)
            counts = np.bincount(labels, minlength=K_TARGET).astype(np.float32)
            sums = np.zeros_like(centers, dtype=np.float64)
            np.add.at(sums, labels, feat)
            non_empty = counts > 0
            centers[non_empty] = (sums[non_empty] / counts[non_empty, None]).astype(np.float32)

        # Compact to non-empty unique centroids
        used_c, inv_labels = np.unique(labels, return_inverse=True)
        centers_u = centers[used_c]
        color_idx = inv_labels.astype(np.uint16)

        # Convert each quantized centroid to a 24-byte CoD2 DiskLightGridColor: u8 rgb[3][8] channel-major
        # Corners 0..3 = lower hemisphere (-Z ground bounce), 4..7 = upper hemisphere (+Z sky/ceiling light)
        corner_xy = np.array([
            [-1.0, -1.0],
            [ 1.0, -1.0],
            [-1.0,  1.0],
            [ 1.0,  1.0],
        ], dtype=np.float32)  # (4, 2)

        palette_blobs = []
        for ci in range(centers_u.shape[0]):
            c_bot = centers_u[ci, 0:3]
            c_top = centers_u[ci, 3:6]
            c_dir = centers_u[ci, 6:8] / 26.0
            proj = corner_xy @ c_dir  # (4,) in approx [-1.2, +1.2]
            # Warm directional shift on key side, subtle cool fill on shadow side
            warm_tint = np.array([13.0, 10.5, 6.5], dtype=np.float32)
            bot4 = np.clip(np.round(c_bot[None, :] + proj[:, None] * warm_tint[None, :] * 0.75), 38, 246).astype(np.uint8)
            top4 = np.clip(np.round(c_top[None, :] + proj[:, None] * warm_tint[None, :] * 1.05), 42, 248).astype(np.uint8)
            rgb8 = np.concatenate([bot4, top4], axis=0)  # (8, 3)
            # Channel-major R[0..7], G[0..7], B[0..7] = 24 bytes
            palette_blobs.append(rgb8[:, 0].tobytes() + rgb8[:, 1].tobytes() + rgb8[:, 2].tobytes())

        lump_lg_colors = b"".join(palette_blobs)
        n_lg_colors = len(palette_blobs)
        assert 1 <= n_lg_colors < 65535, f"Invalid LightGrid color count: {n_lg_colors}"

        # Pack exact CoD2 IBSP v4 LightGrid coordinates (cod2-d3dbsp-format.md §9.2 & r_bsp_load_obj.cpp):
        gx = ((pts_i[:, 0] + 131072) >> 5).astype(np.uint32)
        gy = ((pts_i[:, 1] + 131072) >> 5).astype(np.uint32)
        gz = ((pts_i[:, 2] + 131072) >> 6).astype(np.uint32)

        keys = ((gx >> 2) << 21) | ((gy >> 2) << 10) | (gz >> 2)
        low_no_sun = (((gx & 3) << 6) | ((gy & 3) << 4) | ((gz & 3) << 2)).astype(np.uint8)
        lows = (low_no_sun | sun_vis.astype(np.uint8)).astype(np.uint8)

        # Sort strictly ascending by (key, low & 0xFE) as required by binary search in RB_GetLightingAtPoint!
        order = np.lexsort((low_no_sun, keys))
        keys_s = keys[order]
        lows_s = lows[order]
        cols_s = color_idx[order]

        dt = np.dtype([("key", "<u4"), ("low", "u1"), ("occ", "u1"), ("color", "<u2")])
        arr = np.empty(len(order), dtype=dt)
        arr["key"] = keys_s
        arr["low"] = lows_s
        arr["occ"] = 0
        arr["color"] = cols_s
        return arr.tobytes(), lump_lg_colors

    def export_iwmap(self, out_map_path: str):
        """
        Writes authentic Call of Duty 2 Radiant iwmap 4 source (.map):
        - Structural brushes emit contentFlags = 0
        - Detail brushes emit contentFlags = 134217728 (CONTENTS_DETAIL)
        - Emits explicit UV scale/offset/rotation and sloped bevel planes!
        """
        os.makedirs(os.path.dirname(out_map_path), exist_ok=True)
        lines = ["iwmap 4", "// entity 0", "{"]
        ws_kv = {
            "classname": "worldspawn",
            "ambient": "0.28",
            "_color": "0.96 0.95 0.90",
            "sunlight": "1.55",
            "sundiffusecolor": "0.96 0.94 0.88",
            "diffusefraction": "0.32",
            "suncolor": "1.00 0.95 0.84",
            "sundirection": "-53 118 0",
        }
        for k, v in ws_kv.items():
            lines.append(f'"{k}" "{v}"')

        def fmt_num(v: float) -> str:
            return f"{int(round(v))}" if abs(v - round(v)) < 1e-3 else f"{v:.2f}"

        def emit_brush(b: ConvexBrush, idx: int):
            x0, y0, z0 = b.mins
            x1, y1, z1 = b.maxs
            m = b.materials
            cflags = CONTENTS_DETAIL_FLAG if b.is_detail else 0
            sx, sy = fmt_num(b.tex_scale[0]), fmt_num(b.tex_scale[1])
            ox, oy = fmt_num(b.tex_offset[0]), fmt_num(b.tex_offset[1])
            rot = fmt_num(b.tex_rot)
            tag = "detail" if b.is_detail else "structural"
            lines.append(f"// brush {idx} ({tag}, sector {b.sector_id})")
            lines.append("{")
            lines.append(f" ( {x0:.1f} {y0:.1f} {z0:.1f} ) ( {x0:.1f} {y1:.1f} {z0:.1f} ) ( {x0:.1f} {y0:.1f} {z1:.1f} ) {m['nx']} {sx} {sy} {ox} {oy} {rot} {cflags} lightmap_gray 16384 16384 0 0 0 0")
            lines.append(f" ( {x1:.1f} {y1:.1f} {z0:.1f} ) ( {x1:.1f} {y0:.1f} {z0:.1f} ) ( {x1:.1f} {y1:.1f} {z1:.1f} ) {m['px']} {sx} {sy} {ox} {oy} {rot} {cflags} lightmap_gray 16384 16384 0 0 0 0")
            lines.append(f" ( {x1:.1f} {y0:.1f} {z0:.1f} ) ( {x0:.1f} {y0:.1f} {z0:.1f} ) ( {x1:.1f} {y0:.1f} {z1:.1f} ) {m['ny']} {sx} {sy} {ox} {oy} {rot} {cflags} lightmap_gray 16384 16384 0 0 0 0")
            lines.append(f" ( {x0:.1f} {y1:.1f} {z0:.1f} ) ( {x1:.1f} {y1:.1f} {z0:.1f} ) ( {x0:.1f} {y1:.1f} {z1:.1f} ) {m['py']} {sx} {sy} {ox} {oy} {rot} {cflags} lightmap_gray 16384 16384 0 0 0 0")
            lines.append(f" ( {x0:.1f} {y0:.1f} {z0:.1f} ) ( {x1:.1f} {y0:.1f} {z0:.1f} ) ( {x0:.1f} {y1:.1f} {z0:.1f} ) {m['nz']} {sx} {sy} {ox} {oy} {rot} {cflags} lightmap_gray 16384 16384 0 0 0 0")
            lines.append(f" ( {x0:.1f} {y1:.1f} {z1:.1f} ) ( {x1:.1f} {y1:.1f} {z1:.1f} ) ( {x0:.1f} {y0:.1f} {z1:.1f} ) {m['pz']} {sx} {sy} {ox} {oy} {rot} {cflags} lightmap_gray 16384 16384 0 0 0 0")
            for (pnx, pny, pnz), pdist, bmat in b.bevel_planes:
                n_v, t_v, b_v = self._tangent_basis((pnx, pny, pnz))
                p0 = n_v * pdist
                # Order (p0, p0 + 64*b_v, p0 + 64*t_v) gives inward cross product (dot(cross, n_v) < 0)
                pa = p0 + 64.0 * b_v
                pb = p0 + 64.0 * t_v
                lines.append(
                    f" ( {p0[0]:.2f} {p0[1]:.2f} {p0[2]:.2f} ) ( {pa[0]:.2f} {pa[1]:.2f} {pa[2]:.2f} ) ( {pb[0]:.2f} {pb[1]:.2f} {pb[2]:.2f} ) "
                    f"{bmat} {sx} {sy} {ox} {oy} {rot} {cflags} lightmap_gray 16384 16384 0 0 0 0"
                )
            lines.append("}")

        for bi, b in enumerate(self.world_brushes):
            emit_brush(b, bi)
        lines.append("}")

        ent_num = 1
        for skv, sbrushes in self.submodels:
            lines.append(f"// entity {ent_num}")
            lines.append("{")
            for k, v in skv.items():
                if k != "origin":
                    lines.append(f'"{k}" "{v}"')
            for sbi, sb in enumerate(sbrushes):
                emit_brush(sb, sbi)
            if "origin" in skv:
                ox_, oy_, oz_ = (float(v) for v in skv["origin"].split())
                emit_brush(ConvexBrush(
                    mins=(ox_ - 8.0, oy_ - 8.0, oz_ - 8.0), maxs=(ox_ + 8.0, oy_ + 8.0, oz_ + 8.0),
                    materials={k: "origin" for k in ("nx", "px", "ny", "py", "nz", "pz")},
                ), len(sbrushes))
            lines.append("}")
            ent_num += 1

        for ekv in self.entities:
            lines.append(f"// entity {ent_num}")
            lines.append("{")
            for k, v in ekv.items():
                lines.append(f'"{k}" "{v}"')
            lines.append("}")
            ent_num += 1

        with open(out_map_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def compile_d3dbsp(self, out_bsp_path: str, out_web_json_path: Optional[str] = None):
        """Compiles the entire world, raytraced lightmap, KD-tree BSP, submodels, and entities into IBSP v4."""
        os.makedirs(os.path.dirname(out_bsp_path), exist_ok=True)

        # 1. Collect unique materials in deterministic order
        mat_to_idx: dict[str, int] = {}

        def get_mat_id(mname: str) -> int:
            if mname not in mat_to_idx:
                mat_to_idx[mname] = len(mat_to_idx)
            return mat_to_idx[mname]

        get_mat_id("caulk")
        for b in self.world_brushes:
            for mname in b.materials.values():
                get_mat_id(mname)
            for _, _, mname in b.bevel_planes:
                get_mat_id(mname)
        for _, sbrushes in self.submodels:
            for sb in sbrushes:
                for mname in sb.materials.values():
                    get_mat_id(mname)
        for f in self.faces:
            get_mat_id(f.material)
        for sm in self.smooth_meshes:
            get_mat_id(sm.material)

        # Build LUMP_MATERIALS (72 bytes each)
        mat_blobs = []
        for mname, idx in sorted(mat_to_idx.items(), key=lambda x: x[1]):
            sflags, cflags = infer_material_flags(mname)
            nb = mname.encode("ascii")[:63]
            nb = nb + b"\x00" * (64 - len(nb))
            mat_blobs.append(struct.pack("<64sII", nb, sflags, cflags))
        lump_materials = b"".join(mat_blobs)

        # 2. Compute Raytraced Sunny Lightmap (N x 4 MB pages), per-face lmap UVs & CoD2 IBSP v4 LightGrid
        lump_lightbytes, face_lids, face_lmap_uvs, shd_pages, lump_lg_entries, lump_lg_colors = self._compute_sun_and_lightmap()

        # 3. Group faces into TriangleSoups (by material_id + lightmap_id, capped below signed int16 indexCount 32767)
        grouped_faces: dict[tuple[int, int], list[tuple[int, QuadFace | TriFace]]] = {}
        for f_idx, f in enumerate(self.faces):
            mid = get_mat_id(f.material)
            lid = face_lids[f_idx]
            grouped_faces.setdefault((mid, lid), []).append((f_idx, f))

        draw_verts_bin = []
        draw_indices_bin = []
        tri_soups_bin = []
        surf_bounds: list[tuple[np.ndarray, np.ndarray]] = []
        web_meshes = []

        total_verts = 0
        total_indices = 0

        for (mid, lid), flist in sorted(grouped_faces.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            # Retail CoD2 R_LoadSurfaces casts (short)indexCount -> MUST stay <= 32767 (we cap at 28000 indices / 10000 verts)!
            chunk_start = 0
            while chunk_start < len(flist):
                soup_first_vert = total_verts
                soup_first_idx = total_indices
                soup_vert_cnt = 0
                soup_idx_cnt = 0
                s_min = np.array([1e9, 1e9, 1e9], dtype=np.float32)
                s_max = np.array([-1e9, -1e9, -1e9], dtype=np.float32)

                mname = [k for k, v in mat_to_idx.items() if v == mid][0]
                w_pos, w_nrm, w_uv, w_col, w_idx = [], [], [], [], []
                has_unlit = False

                while chunk_start < len(flist) and soup_vert_cnt + 4 <= 10000 and soup_idx_cnt + 6 <= 28000:
                    f_idx, f = flist[chunk_start]
                    chunk_start += 1
                    if f.unlit:
                        has_unlit = True

                    n_vec, t_vec, b_vec = self._tangent_basis(f.normal)
                    luvs = face_lmap_uvs[f_idx]
                    local_base = soup_vert_cnt

                    # Precompute exact per-vertex UVs for this face so we can derive exact (dP/du, dP/dv) tangent & binormal!
                    face_uvs_resolved: list[tuple[float, float]] = []
                    for vi, vxyz in enumerate(f.verts):
                        vp = np.array(vxyz, dtype=np.float32)
                        if f.uvs is not None:
                            u_tex, v_tex = f.uvs[vi]
                        else:
                            u_tex = float(np.dot(vp, t_vec)) / f.tex_scale
                            v_tex = -float(np.dot(vp, b_vec)) / f.tex_scale
                        face_uvs_resolved.append((float(u_tex), float(v_tex)))

                    tan_v, bin_v = self._face_tangent_binormal(f.verts, face_uvs_resolved, n_vec, t_vec, b_vec)

                    for vi, vxyz in enumerate(f.verts):
                        vp = np.array(vxyz, dtype=np.float32)
                        s_min = np.minimum(s_min, vp)
                        s_max = np.maximum(s_max, vp)

                        u_tex, v_tex = face_uvs_resolved[vi]
                        lu, lv = luvs[vi]
                        r_c, g_c, b_c, a_c = f.color_rgba
                        # DiskGfxVertex: xyz(3f), normal(3f), color(RGBA 4B), uv(2f), lmap(2f), tangent(dP/du 3f), binormal(dP/dv 3f) = 68B
                        draw_verts_bin.append(struct.pack(
                            "<3f3f4B2f2f3f3f",
                            vp[0], vp[1], vp[2],
                            n_vec[0], n_vec[1], n_vec[2],
                            r_c, g_c, b_c, a_c,
                            u_tex, v_tex,
                            lu, lv,
                            tan_v[0], tan_v[1], tan_v[2],
                            bin_v[0], bin_v[1], bin_v[2],
                        ))
                        soup_vert_cnt += 1
                        total_verts += 1

                        # Sample baked sun brightness for 3D web preview vertex shading
                        if lid == LIGHTMAP_NONE or f.unlit:
                            shade = 1.0
                        else:
                            sx_i = min(1023, max(0, int(lu * 1024)))
                            sy_i = min(1023, max(0, int(lv * 1024)))
                            shade = 0.42 + 0.58 * (shd_pages[lid][sy_i, sx_i] / 255.0)
                        w_pos.extend([round(float(vp[0]), 1), round(float(vp[1]), 1), round(float(vp[2]), 1)])
                        w_nrm.extend([round(float(n_vec[0]), 3), round(float(n_vec[1]), 3), round(float(n_vec[2]), 3)])
                        w_uv.extend([round(float(u_tex), 4), round(float(v_tex), 4)])
                        w_col.extend([round(shade, 3), round(shade * 0.98, 3), round(shade * 0.94, 3)])

                    # CRITICAL CoD2 1.3 WINDING ORDER (verified on mp_toujane / cod2-d3dbsp-format.md §9.4 / cod-asset-importer):
                    # - CoD2 LUMP_DRAWINDICES MUST wind CLOCKWISE (CW) seen from +normal: dot(cross(p1-p0, p2-p0), normal) < 0!
                    # - WebGL (default gl.frontFace(gl.CCW)) MUST wind COUNTER-CLOCKWISE (CCW): dot(cross(p1-p0, p2-p0), normal) > 0!
                    p0 = np.array(f.verts[0], dtype=np.float64)
                    p1 = np.array(f.verts[1], dtype=np.float64)
                    p2 = np.array(f.verts[2], dtype=np.float64)
                    winding = float(np.dot(np.cross(p1 - p0, p2 - p0), n_vec))
                    if len(f.verts) == 4:
                        cod2_tris = [(0, 2, 1), (0, 3, 2)] if winding >= 0 else [(0, 1, 2), (0, 2, 3)]
                        web_tris  = [(0, 1, 2), (0, 2, 3)] if winding >= 0 else [(0, 2, 1), (0, 3, 2)]
                    else:
                        cod2_tris = [(0, 2, 1)] if winding >= 0 else [(0, 1, 2)]
                        web_tris  = [(0, 1, 2)] if winding >= 0 else [(0, 2, 1)]

                    for i0, i1, i2 in cod2_tris:
                        draw_indices_bin.append(struct.pack("<3H", local_base + i0, local_base + i1, local_base + i2))
                        soup_idx_cnt += 3
                        total_indices += 3
                    for i0, i1, i2 in web_tris:
                        w_idx.extend([local_base + i0, local_base + i1, local_base + i2])

                tri_soups_bin.append(struct.pack(
                    "<HHIHHI",
                    mid,
                    lid,
                    soup_first_vert,
                    soup_vert_cnt,
                    soup_idx_cnt,
                    soup_first_idx,
                ))
                surf_bounds.append((s_min, s_max))
                web_meshes.append({
                    "material": mname,
                    "unlit": (lid == LIGHTMAP_NONE or has_unlit or mname.startswith("budavar_vista_") or mname in ("budavar_stained_glass", "budavar_danube_water")),
                    "pos": w_pos,
                    "nrm": w_nrm,
                    "uv": w_uv,
                    "col": w_col,
                    "idx": w_idx,
                })

        # 3b. v1.4 SmoothMesh TriangleSoups (organic terrain, revolved domes, rotated blocks, ribbons, horizon ring)
        smooth_lids, smooth_lmuvs = getattr(self, "_smooth_lm", ([], []))
        for sm_i, sm in enumerate(self.smooth_meshes):
            mid = get_mat_id(sm.material)
            lid = smooth_lids[sm_i]
            pos_a = np.asarray(sm.positions, dtype=np.float64)
            nrm_a = np.asarray(sm.normals, dtype=np.float64)
            uv_a = np.asarray(sm.uvs, dtype=np.float64)
            lmuv_a = smooth_lmuvs[sm_i].astype(np.float64)
            col_a = np.asarray(sm.colors, dtype=np.uint8)
            tri_a = np.asarray(sm.tris, dtype=np.int64)
            if tri_a.shape[0] == 0:
                continue

            # Per-vertex dP/du & dP/dv tangent frame (accumulated per triangle)
            p0 = pos_a[tri_a[:, 0]]; p1 = pos_a[tri_a[:, 1]]; p2 = pos_a[tri_a[:, 2]]
            t0 = uv_a[tri_a[:, 0]]; t1 = uv_a[tri_a[:, 1]]; t2 = uv_a[tri_a[:, 2]]
            e1 = p1 - p0; e2 = p2 - p0
            d1 = t1 - t0; d2 = t2 - t0
            det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
            inv = np.where(np.abs(det) > 1e-12, 1.0 / np.where(np.abs(det) > 1e-12, det, 1.0), 0.0)[:, None]
            tan_t = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) * inv
            bin_t = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) * inv
            tan_v = np.zeros_like(pos_a); bin_v = np.zeros_like(pos_a)
            for k in range(3):
                np.add.at(tan_v, tri_a[:, k], tan_t)
                np.add.at(bin_v, tri_a[:, k], bin_t)
            nln = np.linalg.norm(nrm_a, axis=1, keepdims=True)
            nrm_a = np.where(nln > 1e-9, nrm_a / np.maximum(nln, 1e-9), np.array([0.0, 0.0, 1.0]))
            # Gram-Schmidt: remove the normal component, then renormalize
            tan_v = tan_v - np.sum(tan_v * nrm_a, axis=1, keepdims=True) * nrm_a
            bin_v = bin_v - np.sum(bin_v * nrm_a, axis=1, keepdims=True) * nrm_a
            for vec in (tan_v, bin_v):
                ln = np.linalg.norm(vec, axis=1, keepdims=True)
                vec[:] = np.where(ln > 1e-6, vec / np.maximum(ln, 1e-9), 0.0)
            bad_t = (np.linalg.norm(tan_v, axis=1) < 0.5) | (np.linalg.norm(bin_v, axis=1) < 0.5)
            if np.any(bad_t):
                for vi in np.nonzero(bad_t)[0]:
                    _, tb, bb = self._tangent_basis(tuple(nrm_a[vi]))
                    tan_v[vi] = tb; bin_v[vi] = -bb

            # Orientation: CoD2 BSP indices must be CW seen from the vertex normal side; WebGL CCW
            cr = np.cross(e1, e2)
            n_avg = nrm_a[tri_a[:, 0]] + nrm_a[tri_a[:, 1]] + nrm_a[tri_a[:, 2]]
            ccw = np.sum(cr * n_avg, axis=1) >= 0.0
            web_tris = np.where(ccw[:, None], tri_a, tri_a[:, [0, 2, 1]])
            cod_tris = web_tris[:, [0, 2, 1]]

            # Preview vertex shading (sun ndotl + haze) for the WebGL scene
            if sm.unlit:
                shade_v = np.ones(pos_a.shape[0], dtype=np.float64)
            else:
                ndl = np.clip(nrm_a @ self.sun_to_sky.astype(np.float64), 0.0, 1.0)
                ao_p = np.clip(np.asarray(sm.vertex_ao, dtype=np.float64), 0.35, 1.0) if sm.vertex_ao is not None else 1.0
                hz_p = np.clip(np.asarray(sm.vertex_haze, dtype=np.float64), 0.0, 0.85) if sm.vertex_haze is not None else 0.0
                shade_v = (0.50 + 0.50 * ndl) * (0.70 + 0.30 * ao_p)
                shade_v = shade_v * (1.0 - hz_p) + 0.92 * hz_p
                shade_v = np.broadcast_to(shade_v, (pos_a.shape[0],)).astype(np.float64)

            MAX_TRIS = 9000
            for c0 in range(0, cod_tris.shape[0], MAX_TRIS):
                c_cod = cod_tris[c0:c0 + MAX_TRIS]
                c_web = web_tris[c0:c0 + MAX_TRIS]
                used, inv_idx = np.unique(c_cod.ravel(), return_inverse=True)
                if used.shape[0] > 10000:
                    raise RuntimeError(f"SmoothMesh chunk too large ({used.shape[0]} verts) for {sm.material}")
                remap = {int(g): i for i, g in enumerate(used)}
                loc_cod = inv_idx.reshape(-1, 3)
                loc_web = np.vectorize(remap.get)(c_web) if c_web.size else c_web

                soup_first_vert = total_verts
                soup_first_idx = total_indices
                for g in used:
                    g = int(g)
                    vp = pos_a[g]; vn = nrm_a[g]
                    draw_verts_bin.append(struct.pack(
                        "<3f3f4B2f2f3f3f",
                        vp[0], vp[1], vp[2],
                        vn[0], vn[1], vn[2],
                        int(col_a[g, 0]), int(col_a[g, 1]), int(col_a[g, 2]), int(col_a[g, 3]),
                        uv_a[g, 0], uv_a[g, 1],
                        lmuv_a[g, 0], lmuv_a[g, 1],
                        tan_v[g, 0], tan_v[g, 1], tan_v[g, 2],
                        bin_v[g, 0], bin_v[g, 1], bin_v[g, 2],
                    ))
                n_v = int(used.shape[0])
                total_verts += n_v
                draw_indices_bin.append(loc_cod.astype("<u2").tobytes())
                n_i = int(loc_cod.size)
                total_indices += n_i
                tri_soups_bin.append(struct.pack("<HHIHHI", mid, lid, soup_first_vert, n_v, n_i, soup_first_idx))
                sub_pos = pos_a[used]
                surf_bounds.append((sub_pos.min(axis=0).astype(np.float32), sub_pos.max(axis=0).astype(np.float32)))
                sh = shade_v[used]
                web_meshes.append({
                    "material": sm.material,
                    "unlit": bool(sm.unlit),
                    "alpha_blend": bool(sm.alpha_blend),
                    "pos": [round(float(x), 1) for x in sub_pos.ravel()],
                    "nrm": [round(float(x), 3) for x in nrm_a[used].ravel()],
                    "uv": [round(float(x), 4) for x in uv_a[used].ravel()],
                    "col": [round(float(x), 3) for x in np.stack([sh, sh * 0.98, sh * 0.94], axis=1).ravel()],
                    "idx": [int(x) for x in np.asarray(loc_web).ravel()],
                })

        num_surfaces = len(tri_soups_bin)
        lump_triangles = b"".join(tri_soups_bin)
        lump_drawverts = b"".join(draw_verts_bin)
        lump_drawindices = b"".join(draw_indices_bin)

        # 4. Build Planes, Brushes, BrushSides (world brushes first, then submodels)
        planes_list: list[tuple[float, float, float, float]] = []
        plane_map: dict[tuple[int, int, int, int], int] = {}

        def add_plane(nx: float, ny: float, nz: float, dist: float) -> int:
            key = (int(round(nx * 10000)), int(round(ny * 10000)), int(round(nz * 10000)), int(round(dist * 100)))
            if key not in plane_map:
                plane_map[key] = len(planes_list)
                planes_list.append((nx, ny, nz, dist))
            return plane_map[key]

        brushes_bin = []
        brushsides_bin = []

        all_world_mins = np.array([1e9, 1e9, 1e9], dtype=np.float32)
        all_world_maxs = np.array([-1e9, -1e9, -1e9], dtype=np.float32)

        def append_brush_record(b: ConvexBrush):
            nonlocal all_world_mins, all_world_maxs
            all_world_mins = np.minimum(all_world_mins, np.array(b.mins, dtype=np.float32))
            all_world_maxs = np.maximum(all_world_maxs, np.array(b.maxs, dtype=np.float32))

            # Pick primary material with non-zero contents
            primary_mat = b.materials["pz"]
            if infer_material_flags(primary_mat)[1] == 0:
                primary_mat = "caulk"
            num_sides = 6 + len(b.bevel_planes)
            brushes_bin.append(struct.pack("<HH", num_sides, get_mat_id(primary_mat)))

            # First 6 axial bounds: mins[0], maxs[0], mins[1], maxs[1], mins[2], maxs[2]
            axial_seq = [
                (b.mins[0], b.materials["nx"]),
                (b.maxs[0], b.materials["px"]),
                (b.mins[1], b.materials["ny"]),
                (b.maxs[1], b.materials["py"]),
                (b.mins[2], b.materials["nz"]),
                (b.maxs[2], b.materials["pz"]),
            ]
            for bound_val, mname in axial_seq:
                brushsides_bin.append(struct.pack("<fi", float(bound_val), get_mat_id(mname)))

            for (pnx, pny, pnz), pdist, mname in b.bevel_planes:
                pidx = add_plane(pnx, pny, pnz, pdist)
                brushsides_bin.append(struct.pack("<ii", pidx, get_mat_id(mname)))

        colliding_brushes = [wb for wb in self.world_brushes if not wb.non_colliding]
        num_world_brushes = len(colliding_brushes)
        for wb in colliding_brushes:
            append_brush_record(wb)

        submodel_brush_ranges = []
        cur_brush_idx = num_world_brushes
        for skv, sbrushes in self.submodels:
            first_b = cur_brush_idx
            # KB III.7 (OpenIW2 brush-model positions): inline model geometry is LOCAL to the entity origin.
            o = [float(v) for v in skv.get("origin", "0 0 0").split()]
            local_brushes = []
            for sb in sbrushes:
                lb = ConvexBrush(
                    mins=tuple(sb.mins[k] - o[k] for k in range(3)),
                    maxs=tuple(sb.maxs[k] - o[k] for k in range(3)),
                    materials=dict(sb.materials),
                    bevel_planes=[(n, d - (n[0] * o[0] + n[1] * o[1] + n[2] * o[2]), mname)
                                  for n, d, mname in sb.bevel_planes],
                    is_detail=sb.is_detail,
                    non_colliding=sb.non_colliding,
                    sector_id=sb.sector_id,
                )
                local_brushes.append(lb)
            sv_mins, sv_maxs = all_world_mins.copy(), all_world_maxs.copy()
            for lb in local_brushes:
                append_brush_record(lb)
                cur_brush_idx += 1
            all_world_mins, all_world_maxs = sv_mins, sv_maxs  # local trigger boxes must not affect world bounds
            smn = tuple(min(lb.mins[k] for lb in local_brushes) for k in range(3))
            smx = tuple(max(lb.maxs[k] for lb in local_brushes) for k in range(3))
            submodel_brush_ranges.append((first_b, len(sbrushes), smn, smx))

        # 5. Spatial BSP Tree (LUMP_NODES, LUMP_LEAFS, LUMP_LEAFBRUSHES, LUMP_LEAFSURFACES)
        # Outer 6 skybox planes separate inside world (cellNum=0, cluster=0) from outside void (cellNum=-1, cluster=-1)
        wx0, wy0, wz0 = float(all_world_mins[0]), float(all_world_mins[1]), float(all_world_mins[2])
        wx1, wy1, wz1 = float(all_world_maxs[0]), float(all_world_maxs[1]), float(all_world_maxs[2])

        nodes_list: list[tuple[int, int, int, tuple[int, int, int], tuple[int, int, int]]] = []
        leafs_list: list[tuple[int, int, int, int, int, int, int, int, int]] = []
        leafbrushes_list: list[int] = []
        leafsurfaces_list: list[int] = []

        # Stock CoD2 convention: Leaf 0 = all-zero unreachable sentinel, Leaf 1 = solid void leaf (cellNum=-1, cluster=-1)
        leafs_list.append((0, 0, 0, 0, 0, 0, 0, 0, 0))
        leafs_list.append((-1, -1, 0, 0, 0, 0, -1, 0, 0))
        OUTSIDE_LEAF_REF = -2  # -(1 + 1)

        # Precompute world brush AABBs (only colliding brushes with non-zero solid/clip contents!)
        wb_mins = np.array([b.mins for b in colliding_brushes], dtype=np.float32)
        wb_maxs = np.array([b.maxs for b in colliding_brushes], dtype=np.float32)

        # Build balanced 2D/3D spatial KD-tree inside [wx0..wx1, wy0..wy1, wz0..wz1]
        def build_kd_r(bmin: np.ndarray, bmax: np.ndarray, brush_ids: list[int], surf_ids: list[int], depth: int) -> int:
            span = bmax - bmin
            # Split up to depth 6 (64 interior leaves)
            if depth >= 6 or (len(brush_ids) <= 10 and depth >= 2):
                first_lb = len(leafbrushes_list)
                for bid in brush_ids:
                    leafbrushes_list.append(bid)
                first_ls = len(leafsurfaces_list)
                for sid in surf_ids:
                    leafsurfaces_list.append(sid)

                leaf_idx = len(leafs_list)
                leafs_list.append((0, 0, 0, 0, first_lb, len(brush_ids), 0, 0, 0))
                return -(leaf_idx + 1)

            if depth == 4 and span[2] > 256.0:
                axis = 2
                split_val = 96.0 if (bmin[2] < 96.0 < bmax[2]) else float(0.5 * (bmin[2] + bmax[2]))
            else:
                axis = 0 if span[0] >= span[1] else 1
                split_val = float(0.5 * (bmin[axis] + bmax[axis]))

            nrm = [0.0, 0.0, 0.0]
            nrm[axis] = 1.0
            pidx = add_plane(nrm[0], nrm[1], nrm[2], split_val)

            node_idx = len(nodes_list)
            nodes_list.append((pidx, 0, 0, (int(bmin[0]), int(bmin[1]), int(bmin[2])), (int(bmax[0]), int(bmax[1]), int(bmax[2]))))

            f_min = bmin.copy(); f_min[axis] = split_val
            k_max = bmax.copy(); k_max[axis] = split_val

            eps = 0.25
            f_brushes = [bid for bid in brush_ids if wb_maxs[bid, axis] >= split_val - eps]
            k_brushes = [bid for bid in brush_ids if wb_mins[bid, axis] <= split_val + eps]

            f_surfs = [sid for sid in surf_ids if surf_bounds[sid][1][axis] >= split_val - eps]
            k_surfs = [sid for sid in surf_ids if surf_bounds[sid][0][axis] <= split_val + eps]

            front_ref = build_kd_r(f_min, bmax, f_brushes, f_surfs, depth + 1)
            back_ref  = build_kd_r(bmin, k_max, k_brushes, k_surfs, depth + 1)

            nodes_list[node_idx] = (pidx, front_ref, back_ref, (int(bmin[0]), int(bmin[1]), int(bmin[2])), (int(bmax[0]), int(bmax[1]), int(bmax[2])))
            return node_idx

        ib_mins = (int(wx0), int(wy0), int(wz0))
        ib_maxs = (int(wx1), int(wy1), int(wz1))

        p_xmin = add_plane(1.0, 0.0, 0.0, wx0)
        p_xmax = add_plane(1.0, 0.0, 0.0, wx1)
        p_ymin = add_plane(0.0, 1.0, 0.0, wy0)
        p_ymax = add_plane(0.0, 1.0, 0.0, wy1)
        p_zmin = add_plane(0.0, 0.0, 1.0, wz0)
        p_zmax = add_plane(0.0, 0.0, 1.0, wz1)

        for _ in range(6):
            nodes_list.append((0, 0, 0, ib_mins, ib_maxs))

        all_wb_ids = [
            i for i, b in enumerate(colliding_brushes)
            if (infer_material_flags(b.materials["pz"])[1] & ~(0x20000000 | 0x00000004)) != 0
        ]
        all_surf_ids = list(range(num_surfaces))
        interior_root = build_kd_r(all_world_mins.copy(), all_world_maxs.copy(), all_wb_ids, all_surf_ids, 0)

        nodes_list[0] = (p_xmin, 1, OUTSIDE_LEAF_REF, ib_mins, ib_maxs)
        nodes_list[1] = (p_xmax, OUTSIDE_LEAF_REF, 2, ib_mins, ib_maxs)
        nodes_list[2] = (p_ymin, 3, OUTSIDE_LEAF_REF, ib_mins, ib_maxs)
        nodes_list[3] = (p_ymax, OUTSIDE_LEAF_REF, 4, ib_mins, ib_maxs)
        nodes_list[4] = (p_zmin, 5, OUTSIDE_LEAF_REF, ib_mins, ib_maxs)
        nodes_list[5] = (p_zmax, OUTSIDE_LEAF_REF, interior_root, ib_mins, ib_maxs)

        lump_planes = b"".join(struct.pack("<4f", nx, ny, nz, d) for nx, ny, nz, d in planes_list)
        lump_brushes = b"".join(brushes_bin)
        lump_brushsides = b"".join(brushsides_bin)
        lump_nodes = b"".join(
            struct.pack("<iii3i3i", p, c0, c1, mn[0], mn[1], mn[2], mx[0], mx[1], mx[2])
            for p, c0, c1, mn, mx in nodes_list
        )
        lump_leafs = b"".join(struct.pack("<9i", *lf) for lf in leafs_list)
        lump_leafbrushes = b"".join(struct.pack("<I", lb) for lb in leafbrushes_list)
        lump_leafsurfaces = b"".join(struct.pack("<i", ls) for ls in leafsurfaces_list)

        # 6. Client Renderer Culling & Cell Lumps (matching mp_toujane & mp_burgundy: 0 cullGroups, surfaces via aabbTree!)
        lump_cullgroups = b""
        lump_cullgroupindices = b""
        # Single root DiskGfxAabbTree covering all world surfaces (childCount = 0)
        lump_aabbtrees = struct.pack("<iii", 0, num_surfaces, 0)
        # Single DiskGfxCell_Version14 (52 bytes) covering world bounds
        lump_cells = struct.pack(
            "<3f3fiiiiiii",
            wx0, wy0, wz0,
            wx1, wy1, wz1,
            0,                   # aabbTreeIndex
            0, 0,                # firstPortal, portalCount
            0, 0,                # firstCullGroup, cullGroupCount (0 matching mp_toujane/mp_burgundy)
            0, 0,                # firstOccluder, occluderCount
        )
        assert len(lump_cells) == 52

        # 7. Sentinel Collision Mesh Lumps (1 bedrock triangle below map, unreferenced since leaf collAabbCount=0)
        lump_coll_verts = (
            struct.pack("<i3f", 0, -64.0, -64.0, -500.0)
            + struct.pack("<i3f", 0,  64.0, -64.0, -500.0)
            + struct.pack("<i3f", 0,   0.0,  64.0, -500.0)
        )
        lump_coll_edges = b"".join(
            struct.pack("<i3f9ff", 0, 0.0, 0.0, -500.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 64.0)
            for _ in range(3)
        )
        lump_coll_tris = struct.pack(
            "<4f4f4f3I3I",
            0.0, 0.0, 1.0, -500.0,
            1.0, 0.0, 0.0, 0.0,
            0.0, 1.0, 0.0, 0.0,
            0, 1, 2,
            0, 1, 2,
        )
        lump_coll_borders = struct.pack("<3f4f", 1.0, 0.0, 0.0, -500.0, 0.0, 0.0, 64.0)
        lump_coll_parts = struct.pack("<HBBIi", 0, 1, 0, 0, 0)
        lump_coll_aabbs = struct.pack("<3f3fHHi", 0.0, 0.0, -500.0, 64.0, 64.0, 4.0, 0, 0, 0)

        # 8. LUMP_MODELS (World *0 + Trigger Submodels *1..*N)
        models_bin = [
            struct.pack(
                "<3f3fIIIIII",
                wx0, wy0, wz0,
                wx1, wy1, wz1,
                0, num_surfaces,  # firstTriangle/Surface
                0, 0,             # terrain AABB
                0, num_world_brushes,
            )
        ]
        for first_b, cnt_b, smn, smx in submodel_brush_ranges:
            models_bin.append(struct.pack(
                "<3f3fIIIIII",
                smn[0], smn[1], smn[2],
                smx[0], smx[1], smx[2],
                0, 0,
                0, 0,
                first_b, cnt_b,
            ))
        lump_models = b"".join(models_bin)

        # 9. LUMP_VISIBILITY (1 cluster -> numClusters=1, row_bytes=8 matching ceil(1/64)*8 on all 15 shipped maps)
        lump_vis = struct.pack("<iiQ", 1, 8, 0xFFFFFFFFFFFFFFFF)

        # 10. LUMP_ENTITIES (Null-terminated text lump)
        ent_blocks = []
        ws_lines = [
            "{",
            '"classname" "worldspawn"',
            '"ambient" "0.28"',
            '"_color" "0.96 0.95 0.90"',
            '"sunlight" "1.55"',
            '"sundiffusecolor" "0.96 0.94 0.88"',
            '"diffusefraction" "0.32"',
            '"suncolor" "1.00 0.95 0.84"',
            '"sundirection" "-53 118 0"',
            "}",
        ]
        ent_blocks.append("\n".join(ws_lines))

        for sm_i, (skv, _) in enumerate(self.submodels, start=1):
            bl = ["{"]
            if "classname" in skv:
                bl.append(f'"classname" "{skv["classname"]}"')
            for k, v in skv.items():
                if k != "classname":
                    bl.append(f'"{k}" "{v}"')
            bl.append(f'"model" "*{sm_i}"')
            bl.append("}")
            ent_blocks.append("\n".join(bl))

        for ekv in self.entities:
            bl = ["{"]
            if "classname" in ekv:
                bl.append(f'"classname" "{ekv["classname"]}"')
            for k, v in ekv.items():
                if k != "classname":
                    bl.append(f'"{k}" "{v}"')
            bl.append("}")
            ent_blocks.append("\n".join(bl))

        lump_entities = ("\n".join(ent_blocks) + "\n\x00").encode("ascii")

        # Assemble all 39 lumps in canonical order
        lumps_map = {
            LUMP_MATERIALS:           lump_materials,
            LUMP_LIGHTBYTES:          lump_lightbytes,
            LUMP_LIGHTGRIDENTRIES:    lump_lg_entries,
            LUMP_LIGHTGRIDCOLORS:     lump_lg_colors,
            LUMP_PLANES:              lump_planes,
            LUMP_BRUSHSIDES:          lump_brushsides,
            LUMP_BRUSHES:             lump_brushes,
            LUMP_TRIANGLES:           lump_triangles,
            LUMP_DRAWVERTS:           lump_drawverts,
            LUMP_DRAWINDICES:         lump_drawindices,
            LUMP_CULLGROUPS:          lump_cullgroups,
            LUMP_CULLGROUPINDICES:    lump_cullgroupindices,
            LUMP_PORTALVERTS:         b"",
            LUMP_AABBTREES:           lump_aabbtrees,
            LUMP_CELLS:               lump_cells,
            LUMP_PORTALS:             b"",
            LUMP_NODES:               lump_nodes,
            LUMP_LEAFS:               lump_leafs,
            LUMP_LEAFBRUSHES:         lump_leafbrushes,
            LUMP_LEAFSURFACES:        lump_leafsurfaces,
            LUMP_COLLISIONVERTS:      lump_coll_verts,
            LUMP_COLLISIONEDGES:      lump_coll_edges,
            LUMP_COLLISIONTRIS:       lump_coll_tris,
            LUMP_COLLISIONBORDERS:    lump_coll_borders,
            LUMP_COLLISIONPARTITIONS: lump_coll_parts,
            LUMP_COLLISIONAABBS:      lump_coll_aabbs,
            LUMP_MODELS:              lump_models,
            LUMP_VISIBILITY:          lump_vis,
            LUMP_ENTITIES:            lump_entities,
        }

        header_size = 8 + LUMP_COUNT * 8  # 320 bytes
        cur_ofs = header_size
        lump_dir = []
        payload_chunks = []

        for l_idx in range(LUMP_COUNT):
            data = lumps_map.get(l_idx, b"")
            # CoD2 1.3 lump_t: { uint32 filelen; uint32 fileofs; }
            # CRITICAL: Retail CoD2 1.3 R_GetLumpElemCount() enforces (lump->fileofs >= 4)
            # EVEN WHEN filelen == 0 ("LoadMap: funny lump offset")! Always emit cur_ofs >= 320.
            lump_dir.append(struct.pack("<II", len(data), cur_ofs))
            if data:
                payload_chunks.append(data)
                cur_ofs += len(data)
                pad = (4 - (cur_ofs % 4)) % 4
                if pad:
                    payload_chunks.append(b"\x00" * pad)
                    cur_ofs += pad

        bsp_blob = struct.pack("<4sI", IBSP_MAGIC, IBSP_VERSION_COD2) + b"".join(lump_dir) + b"".join(payload_chunks)
        with open(out_bsp_path, "wb") as f:
            f.write(bsp_blob)

        total_structural = sum(1 for b in self.world_brushes if not b.is_detail)
        total_detail = sum(1 for b in self.world_brushes if b.is_detail)
        sector_stats: dict[int, dict[str, int]] = {}
        for b in self.world_brushes:
            st = sector_stats.setdefault(b.sector_id, {"structural": 0, "detail": 0, "total": 0})
            st["total"] += 1
            if b.is_detail:
                st["detail"] += 1
            else:
                st["structural"] += 1

        if out_web_json_path:
            os.makedirs(os.path.dirname(out_web_json_path), exist_ok=True)
            with open(out_web_json_path, "w", encoding="utf-8") as wf:
                json.dump({
                    "map": self.map_name,
                    "stats": {
                        "materials": len(mat_to_idx),
                        "map_brushes": len(self.world_brushes),
                        "structural_brushes": total_structural,
                        "detail_brushes": total_detail,
                        "brushes": len(brushes_bin),
                        "surfaces": num_surfaces,
                        "vertices": total_verts,
                        "triangles": total_indices // 3,
                        "entities": len(self.entities) + len(self.submodels) + 1,
                        "bsp_bytes": len(bsp_blob),
                    },
                    "meshes": web_meshes,
                    "entities": self.entities,
                }, wf)

        return {
            "bsp_bytes": len(bsp_blob),
            "materials": len(mat_to_idx),
            "map_brushes": len(self.world_brushes),
            "structural_brushes": total_structural,
            "detail_brushes": total_detail,
            "sector_stats": sector_stats,
            "world_brushes": num_world_brushes,
            "submodels": len(self.submodels),
            "surfaces": num_surfaces,
            "vertices": total_verts,
            "triangles": total_indices // 3,
            "nodes": len(nodes_list),
            "leafs": len(leafs_list),
            "entities": len(self.entities) + len(self.submodels) + 1,
        }
