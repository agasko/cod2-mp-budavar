#!/usr/bin/python3
"""
Master World, Interior, Vista, Gametype & IWD Package Builder for CoD2 1.3:
Map Name: mp_budavar ("Budai Var & Halaszbastya, 1943-45")
"""

import os
import zipfile
from d3dbsp_compiler import CoD2MapBuilder
from sector1_tarnok_detail import build_sector_1_tarnok_hub
from sector2_halaszbastya_detail import build_sector_2_halaszbastya
from sector3_matyas_detail import build_sector_3_matyas_church
from sector4_rampart_habsburg_detail import build_sector_4_rampart_habsburg
from sector5_palota_hunyadi_detail import build_sector_5_palota_hunyadi
from sector6_kazamata_detail import build_sector_6_kazamata

PROJECT_DIR = "/home/antigravity/cod2_budavar"
STAGING_DIR = os.path.join(PROJECT_DIR, "iwd_staging")
MAP_SRC_DIR = os.path.join(PROJECT_DIR, "map_source")
WEB_DIR     = os.path.join(PROJECT_DIR, "web_preview")
OUT_IWD     = os.path.join(PROJECT_DIR, "zzz_mp_budavar.iwd")


def build_mp_budavar() -> CoD2MapBuilder:
    m = CoD2MapBuilder("mp_budavar")

    # =========================================================================
    # 0. SEALED SUNNY SKYBOX SHELL & 360° REAL BUDAPEST PANORAMA VISTA RING
    # =========================================================================
    # Outer sealed skybox [-2752..+2752, -2752..+2752, -480..+1280]
    SX, SY, SZ0, SZ1 = 2752.0, 2752.0, -480.0, 1280.0
    WALL = 32.0
    m.add_box(-SX - WALL, -SY - WALL, SZ0 - WALL, SX + WALL, SY + WALL, SZ0, mat_all="caulk", mats={"pz": "mtl_caen_fullgrass_01"}, tex_scale=256.0, unlit=True)
    m.add_box(-SX - WALL, -SY - WALL, SZ1, SX + WALL, SY + WALL, SZ1 + WALL, mat_all="caulk", mats={"nz": "sky_toujane"}, unlit=True)
    m.add_box(-SX - WALL, -SY - WALL, SZ0, -SX, SY + WALL, SZ1, mat_all="caulk", mats={"px": "sky_toujane"}, unlit=True)
    m.add_box(SX, -SY - WALL, SZ0, SX + WALL, SY + WALL, SZ1, mat_all="caulk", mats={"nx": "sky_toujane"}, unlit=True)
    m.add_box(-SX, -SY - WALL, SZ0, SX, -SY, SZ1, mat_all="caulk", mats={"py": "sky_toujane"}, unlit=True)
    m.add_box(-SX, SY, SZ0, SX, SY + WALL, SZ1, mat_all="caulk", mats={"ny": "sky_toujane"}, unlit=True)

    # Sparkling Blue Danube River below East & South-East Castle Hill (Z = -360)
    m.add_box(1024.0, -2720.0, -478.0, 2720.0, 2720.0, -360.0, mat_all="caulk", mats={"pz": "water_duhoc"}, tex_scale=256.0, collide=False, unlit=True)
    # Castle Hill rocky eastern cliffside dropping from playable ramparts down to Danube bank
    m.add_box(960.0, -1408.0, -478.0, 1040.0, 1408.0, 0.0, mat_all="duhoc_stone_wall", tex_scale=192.0)
    # 3D Distant Chain Bridge (Széchenyi Lánchíd) Buda Stone Pylon silhouette in the Danube
    m.add_box(1640.0, -280.0, -360.0, 1760.0, -120.0, -40.0, mat_all="budavar_palota_ashlar", tex_scale=128.0, collide=False, unlit=True)
    m.add_box(1660.0, -240.0, -180.0, 1740.0, -160.0, 20.0, mat_all="budavar_soskut_stone", tex_scale=128.0, collide=False, unlit=True)
    # Bridge deck span heading East toward Pest
    m.add_box(1040.0, -236.0, -210.0, 2680.0, -164.0, -190.0, mat_all="v_stonewall01", tex_scale=128.0, collide=False, unlit=True)

    # 360-degree High-Resolution Sunny 1943 Budapest Panorama Horizon Murals (unlit=True for natural sunlit clarity!)
    # East: Parliament, Chain Bridge, Paddle Steamer & St. Stephen's Basilica across the Danube (2 seamless side-by-side panels)
    m.add_decal_panel("nx", 2710.0, -2680.0,    0.0, -350.0, 780.0, "budavar_vista_east",  (0.0, 0.0, 1.0, 1.0), unlit=True)
    m.add_decal_panel("nx", 2710.0,     0.0, 2680.0, -350.0, 780.0, "budavar_vista_east",  (0.0, 0.0, 1.0, 1.0), unlit=True)
    # North: Margaret Bridge & Margaret Island (Margit-sziget)
    m.add_decal_panel("ny", 2710.0, -2680.0, 2680.0, -350.0, 780.0, "budavar_vista_north", (0.0, 0.0, 1.0, 1.0), unlit=True)
    # South: Gellért Hill Dolomite Cliffs & 1943 Habsburg Citadella
    m.add_decal_panel("py", -2710.0, -2680.0, 2680.0, -350.0, 780.0, "budavar_vista_south", (0.0, 0.0, 1.0, 1.0), unlit=True)
    # West: Krisztinaváros terracotta roofs, Vérmező & János-hegy Erzsébet-kilátó
    m.add_decal_panel("px", -2710.0, -2680.0, 2680.0, -350.0, 780.0, "budavar_vista_west",  (0.0, 0.0, 1.0, 1.0), unlit=True)

    # =========================================================================
    # 1. BASE CASTLE HILL PLATEAU & INVISIBLE SAFETY PLAYER CLIPS
    # =========================================================================
    # Notice: Underground Kazamata occupies X in [-832..-416], Y in [-608..+544], Z in [-128..0].
    # We split the main Z=0 plateau slab around the Kazamata stairwell openings so players can walk down into Z=-128!
    # Stairwell 1 (North - Matthias Church steps): X[-736..-512], Y[+352..+544]
    # Stairwell 2 (Mid - Burgher House cellar):    X[-416..-224], Y[-128..+0]
    # Stairwell 3 (South - Hunyadi Vízhordó):      X[-736..-512], Y[-608..-416]

    # Bedrock below everything (Z = -192 .. -128)
    m.add_box(-1056.0, -1408.0, -192.0, 960.0, 1408.0, -128.0, mat_all="duhoc_stone_wall", mats={"pz": "mtl_caen_floor_int_stone_01", "px": "caulk"})

    # East main ground slab (X = -224 .. +960, Y = -1344 .. +1344, Z = -16 .. 0)
    m.add_box(-224.0, -1344.0, -16.0, 960.0, 1344.0, 0.0, mat_all="duhoc_stone_wall", mats={"pz": "budavar_buda_cobble"}, tex_scale=128.0)
    # West-South ground slab (X = -1024 .. -224, Y = -1344 .. -608, Z = -16 .. 0)
    m.add_box(-1024.0, -1344.0, -16.0, -224.0, -608.0, 0.0, mat_all="duhoc_stone_wall", mats={"pz": "budavar_buda_cobble"}, tex_scale=128.0)
    # West-North ground slab (X = -1024 .. -224, Y = +544 .. +1344, Z = -16 .. 0)
    m.add_box(-1024.0, 544.0, -16.0, -224.0, 1344.0, 0.0, mat_all="duhoc_stone_wall", mats={"pz": "budavar_buda_cobble"}, tex_scale=128.0)
    # West outer strip (X = -1024 .. -736, Y = -608 .. +544, Z = -16 .. 0)
    m.add_box(-1024.0, -608.0, -16.0, -736.0, 544.0, 0.0, mat_all="duhoc_stone_wall", mats={"pz": "budavar_buda_cobble"}, tex_scale=128.0)
    # Center-West roof over Kazamata main tunnel between North & South stairwells (X = -736 .. -416, Y = -416 .. +352, Z = -16 .. 0)
    m.add_box(-736.0, -416.0, -16.0, -416.0, 352.0, 0.0, mat_all="mtl_caen_wall_brickred_01", mats={"pz": "budavar_buda_cobble", "nz": "egypt_brick_red_arch2"}, tex_scale=128.0)
    # Strip between Kazamata and Burgher cellar stairwell:
    m.add_box(-416.0, -608.0, -16.0, -224.0, -128.0, 0.0, mat_all="duhoc_stone_wall", mats={"pz": "budavar_buda_cobble"}, tex_scale=128.0)
    m.add_box(-416.0, 0.0, -16.0, -224.0, 544.0, 0.0, mat_all="duhoc_stone_wall", mats={"pz": "budavar_buda_cobble"}, tex_scale=128.0)
    # Sealing side plateau strips around North & South Kazamata stairwell openings (leaving exact X[-704..-544] openings!)
    for sy0, sy1 in ((352.0, 544.0), (-608.0, -416.0)):
        m.add_box(-736.0, sy0, -16.0, -704.0, sy1, 0.0, mat_all="duhoc_stone_wall", mats={"pz": "budavar_buda_cobble", "nx": "caulk"}, tex_scale=128.0)
        m.add_box(-544.0, sy0, -16.0, -416.0, sy1, 0.0, mat_all="duhoc_stone_wall", mats={"pz": "budavar_buda_cobble", "px": "caulk"}, tex_scale=128.0)

    # Invisible Player-Clip perimeter above outer ramparts so nobody falls off Castle Hill, while bullets/sight pass freely!
    m.add_box(960.0, -1376.0, 0.0, 992.0, 1376.0, 640.0, mat_all="clip_player", render=False)
    m.add_box(-1056.0, -1376.0, 0.0, -1024.0, 1376.0, 640.0, mat_all="clip_player", render=False)
    m.add_box(-1056.0, 1344.0, 0.0, 992.0, 1376.0, 640.0, mat_all="clip_player", render=False)
    m.add_box(-1056.0, -1376.0, 0.0, 992.0, -1344.0, 640.0, mat_all="clip_player", render=False)

    # =========================================================================
    # ALL 6 HIGH-DETAIL ("LEGO-LEVEL") MICRO-ARCHITECTURE SECTORS:
    # =========================================================================
    build_sector_6_kazamata(m)          # Sector 6: Underground Budavári Kazamata & 3 Stairwells
    build_sector_2_halaszbastya(m)      # Sector 2: Halászbástya, Schulek Stairs, Cloister & Main Tower
    build_sector_3_matyas_church(m)     # Sector 3: Mátyás-templom, Mária-kapu, Nave, Oratory & Bell Tower
    build_sector_1_tarnok_hub(m)        # Sector 1: Tárnok utca Hub, 2-Story Baroque House & Townhouses
    build_sector_4_rampart_habsburg(m)  # Sector 4: Danube Panorama Rampart, Turul Terrace & Habsburg Gate
    build_sector_5_palota_hunyadi(m)    # Sector 5: Hunyadi Courtyard, Mátyás kútja, Lion Gate & Royal Palace

    # =========================================================================
    # 7. ALL 5 GAMETYPE ENTITIES (DM, TDM, SD, CTF, HQ) + INTERMISSION CAMERA
    # =========================================================================
    # Note: Every spawn origin is placed in verified clear floor space (+4u Z margin above floor)!
    # Global Intermission Camera (panoramic view from Bastion overlooking Szent István Statue, Tárnok St & Palace Dome!)
    m.add_entity(classname="mp_global_intermission", origin="520 1020 236", angles="14 -112 0")

    # --- SD (Search & Destroy): 10 Allied Attackers (North) + 10 Axis Defenders (South) + Bombzone A & B + Bombtrigger ---
    sd_attackers = [
        (  32, 1184, 68, -90), ( 160, 1184, 68, -90), ( 320, 1184, 68, -90), ( 464, 1184, 68, -90),
        ( -96, 1184, 68, -90), ( 680, 1136, 68, -90), (  32, 1072, 68, -90), ( 448, 1056, 68, -90),
        (-640, 1088, 68, -90), (-432,  864, 68,   0),
    ]
    for sx, sy, sz, yaw in sd_attackers:
        m.add_entity(classname="mp_sd_spawn_attacker", origin=f"{sx} {sy} {sz}", angles=f"0 {yaw} 0")

    sd_defenders = [
        (  32, -1184, 4,  90), ( 192, -1184, 4,  90), ( 352, -1184, 4,  90), ( 512, -1184, 4,  90),
        (-128, -1184, 4,  90), (  32, -1056, 4,  90), ( 288, -1056, 4,  90), (-512, -1120, 6,  90),
        (-768,  -992, 6,   0), (-512,  -832, 6,  90),
    ]
    for sx, sy, sz, yaw in sd_defenders:
        m.add_entity(classname="mp_sd_spawn_defender", origin=f"{sx} {sy} {sz}", angles=f"0 {yaw} 0")

    # Bombzone A (Szent István Statue Pedestal East Side: X[+288..+400], Y[+832..+944], Z[+64..+136])
    m.add_trigger_box(
        (288.0, 832.0, 64.0), (400.0, 944.0, 136.0),
        classname="trigger_use_touch",
        targetname="bombzone",
        script_gameobjectname="bombzone",
        script_bombmode_original="1",
        script_label="A",
    )
    # Bombzone B (Hunyadi Courtyard Matthias Fountain Supply Depot: X[+320..+464], Y[-960..-816], Z[0..+80])
    m.add_trigger_box(
        (320.0, -960.0, 0.0), (464.0, -816.0, 80.0),
        classname="trigger_use_touch",
        targetname="bombzone",
        script_gameobjectname="bombzone",
        script_bombmode_original="1",
        script_label="B",
    )
    # Required SD Defuse Bombtrigger
    m.add_trigger_box(
        (-32.0, -32.0, -440.0), (32.0, 32.0, -392.0),
        classname="trigger_use_touch",
        targetname="bombtrigger",
        script_gameobjectname="bombzone",
    )

    # --- CTF (Capture the Flag): 10 Allied + 10 Axis Spawns + allied_flag + axis_flag ---
    for sx, sy, sz, yaw in sd_attackers:
        m.add_entity(classname="mp_ctf_spawn_allied", origin=f"{sx} {sy} {sz}", angles=f"0 {yaw} 0")
    for sx, sy, sz, yaw in sd_defenders:
        m.add_entity(classname="mp_ctf_spawn_axis", origin=f"{sx} {sy} {sz}", angles=f"0 {yaw} 0")

    # Allied Flag at Fisherman's Bastion North Arcade (240, 1152, 64)
    m.add_trigger_box(
        (208.0, 1120.0, 64.0), (272.0, 1184.0, 136.0),
        classname="trigger_multiple",
        targetname="allied_flag",
        script_gameobjectname="ctf",
        origin="240 1152 64",
        angles="0 270 0",
    )
    # Axis Flag in front of Lion Gate (Oroszlános-kapu, 192, -1184, 0)
    m.add_trigger_box(
        (160.0, -1216.0, 0.0), (224.0, -1152.0, 72.0),
        classname="trigger_multiple",
        targetname="axis_flag",
        script_gameobjectname="ctf",
        origin="192 -1184 0",
        angles="0 90 0",
    )

    # --- TDM & HQ Spawns (20 balanced spawns across North, Mid, Interiors & South) ---
    tdm_spawns = sd_attackers + sd_defenders
    for sx, sy, sz, yaw in tdm_spawns:
        m.add_entity(classname="mp_tdm_spawn", origin=f"{sx} {sy} {sz}", angles=f"0 {yaw} 0")

    # --- DM Spawns (16 Free-for-All spawns across all 4 enterable buildings, courtyards, street, rampart & casemate!) ---
    dm_spawns = [
        (  64, 1120,  68, -60),   # Fisherman's Bastion Courtyard
        ( 704, 1120,  68, 180),   # Inside Bastion Main Tower Ground Hall
        ( 736, 1152, 212, -120),  # Bastion Main Tower Upper Lookout
        (-640,  928,  68,   0),   # Inside Matthias Church Nave
        (-424,  864, 180,   0),   # Matthias Church Royal Oratory Gallery
        ( 816,  128,  44, -90),   # East Danube Rampart / Turul Terrace
        ( 384,  288,   4, -120),  # Foot of Schulek Staircase
        (  32,  -48,   6,  90),   # Inside Tárnok Utca Baroque House Ground Floor
        (  96,  -48, 132, -90),   # Tárnok Utca Baroque House 2nd Floor
        (-352,   64,   4,   0),   # West Tárnok Alley
        (-624, -192, -124, 90),   # Underground Budavári Kazamata
        (-624,  224, -124,-90),   # Underground Kazamata North
        (   0, -640,   4, -90),   # Inside Habsburg Gate
        ( 256, -1040,  4, 135),   # Hunyadi Courtyard / Matthias Fountain
        (-544, -992,   6,   0),   # Inside St. Stephen's Hall (Buda Castle)
        (-384, -992, 144,   0),   # Palace Corinthian Colonnade Loggia
    ]
    for sx, sy, sz, yaw in dm_spawns:
        m.add_entity(classname="mp_dm_spawn", origin=f"{sx} {sy} {sz}", angles=f"0 {yaw} 0")

    # Note: HQ radios (5 balanced sites across Bastion, Rampart, Tárnok House, Kazamata & Hunyadi Courtyard)
    # are spawned exclusively via level.radio[0..4] in maps/mp/mp_budavar.gsc when g_gametype == "hq",
    # matching stock CoD2 1.3 maps (mp_burgundy, mp_carentan, mp_rhine) and avoiding non-HQ ghost models!
    return m


def write_cod2_scripts_and_pack_iwd(stats: dict):
    """Writes vanilla 1.3 + PAM-compatible GSC scripts, sun, arena, csv and packs zzz_mp_budavar.iwd."""
    os.makedirs(os.path.join(STAGING_DIR, "maps", "mp"), exist_ok=True)
    os.makedirs(os.path.join(STAGING_DIR, "mp"), exist_ok=True)
    os.makedirs(os.path.join(STAGING_DIR, "sun"), exist_ok=True)

    # 1. maps/mp/mp_budavar.gsc (100% pure vanilla CoD2 1.3 + PAM/zPAM compatible!)
    main_gsc = """main()
{
\tmaps\\mp\\mp_budavar_fx::main();
\tmaps\\mp\\_load::main();

\tgame["allies"] = "american";
\tgame["axis"] = "german";
\tgame["attackers"] = "allies";
\tgame["defenders"] = "axis";
\tgame["american_soldiertype"] = "normandy";
\tgame["german_soldiertype"] = "normandy";

\tambientPlay("ambient_france");

\t// Sunny clear Budapest summer day with very light distant Danube haze
\tsetExpFog(0.000045, 0.78, 0.86, 0.96, 0);
\tsetcvar("r_glowbloomintensity0", "0.35");
\tsetcvar("r_glowbloomintensity1", "0.35");
\tsetcvar("r_glowskybleedintensity0", "0.25");

\t// Stock CoD2 1.3 HQ radio array (matches mp_burgundy.gsc / mp_carentan.gsc / mp_rhine.gsc!)
\tif (getcvar("g_gametype") == "hq")
\t{
\t\tlevel.radio = [];
\t\tlevel.radio[0] = spawn("script_model", (240, 720, 64));
\t\tlevel.radio[0].angles = (0, 0, 0);
\t\tlevel.radio[0].targetname = "hqradio";

\t\tlevel.radio[1] = spawn("script_model", (816, 32, 40));
\t\tlevel.radio[1].angles = (0, 180, 0);
\t\tlevel.radio[1].targetname = "hqradio";

\t\tlevel.radio[2] = spawn("script_model", (32, -80, 2));
\t\tlevel.radio[2].angles = (0, 90, 0);
\t\tlevel.radio[2].targetname = "hqradio";

\t\tlevel.radio[3] = spawn("script_model", (-624, 0, -128));
\t\tlevel.radio[3].angles = (0, 0, 0);
\t\tlevel.radio[3].targetname = "hqradio";

\t\tlevel.radio[4] = spawn("script_model", (224, -960, 0));
\t\tlevel.radio[4].angles = (0, 180, 0);
\t\tlevel.radio[4].targetname = "hqradio";
\t}
}
"""
    with open(os.path.join(STAGING_DIR, "maps", "mp", "mp_budavar.gsc"), "w", encoding="utf-8") as f:
        f.write(main_gsc)

    # 2. maps/mp/mp_budavar_fx.gsc (explicit 4th orientation point fxPos2 matches Infinity Ward mp_burgundy_fx.gsc!)
    fx_gsc = """main()
{
\tprecacheFX();
\tspawnWorldFX();
}

precacheFX()
{
\tlevel._effect["kubel_fire"] = loadfx("fx/fire/tank_fire_engine.efx");
\tlevel._effect["casemate_mist"] = loadfx("fx/misc/fogbank_small_duhoc.efx");
}

spawnWorldFX()
{
\tmaps\\mp\\_fx::loopfx("kubel_fire", (456, 64, 28), 0.8, (456, 64, 38));
\tmaps\\mp\\_fx::loopfx("casemate_mist", (-624, 0, -116), 2.5, (-624, 0, -106));
}
"""
    with open(os.path.join(STAGING_DIR, "maps", "mp", "mp_budavar_fx.gsc"), "w", encoding="utf-8") as f:
        f.write(fx_gsc)

    # 3. mp/mp_budavar.arena (CoD2 1.3 Server & Create Server Menu Descriptor)
    arena_txt = """{
\tmap\t\t\t"mp_budavar"
\tlongname\t"Budai Var & Halaszbastya"
\tgametype\t"dm tdm sd ctf hq"
}
"""
    with open(os.path.join(STAGING_DIR, "mp", "mp_budavar.arena"), "w", encoding="utf-8") as f:
        f.write(arena_txt)

    # 4. sun/mp_budavar.sun (Bright Sunny Budapest Summer Sky & Sun Glare)
    sun_txt = """r_sunsprite_shader "sun"
r_sunsprite_size "38"
r_sunflare_shader "sun_flare"
r_sunflare_min_size "0"
r_sunflare_min_angle "45"
r_sunflare_max_size "280"
r_sunflare_max_angle "3"
r_sunflare_max_alpha "0.85"
r_sunflare_fadein "0.5"
r_sunflare_fadeout "0.5"
r_sunblind_min_angle "30"
r_sunblind_max_angle "5"
r_sunblind_max_darken "0.35"
r_sunblind_fadein "0.5"
r_sunblind_fadeout "1"
r_sunglare_min_angle "30"
r_sunglare_max_angle "5"
r_sunglare_max_lighten "0.35"
r_sunglare_fadein "0.5"
r_sunglare_fadeout "1"
r_sun_fx_position "-53 118 0"
"""
    with open(os.path.join(STAGING_DIR, "sun", "mp_budavar.sun"), "w", encoding="utf-8") as f:
        f.write(sun_txt)

    # 5. maps/mp/mp_budavar.csv (Loadscreen Briefing Definition)
    csv_txt = "levelBriefing,loadscreen_mp_budavar\n"
    with open(os.path.join(STAGING_DIR, "maps", "mp", "mp_budavar.csv"), "w", encoding="utf-8") as f:
        f.write(csv_txt)

    # 6. Package everything cleanly into zzz_mp_budavar.iwd (standard ZIP deflate, forward-slash relative paths)
    file_count = 0
    with zipfile.ZipFile(OUT_IWD, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for root, _, files in sorted(os.walk(STAGING_DIR)):
            for fn in sorted(files):
                abs_p = os.path.join(root, fn)
                rel_p = os.path.relpath(abs_p, STAGING_DIR).replace("\\", "/")
                zf.write(abs_p, rel_p)
                file_count += 1

    iwd_size = os.path.getsize(OUT_IWD)
    print(f"[IWD PACKED] {OUT_IWD} ({file_count} files, {iwd_size / (1024*1024):.2f} MB)")
    print("[BSP STATS]", stats)


def main():
    print("Building mp_budavar world, 4 playable interiors, Kazamata, 1943 posters, banners & Budapest panorama...")
    builder = build_mp_budavar()
    out_map = os.path.join(MAP_SRC_DIR, "mp_budavar.map")
    out_bsp = os.path.join(STAGING_DIR, "maps", "mp", "mp_budavar.d3dbsp")
    out_web = os.path.join(WEB_DIR, "mp_budavar_scene.json")

    builder.export_iwmap(out_map)
    stats = builder.compile_d3dbsp(out_bsp, out_web)
    write_cod2_scripts_and_pack_iwd(stats)


if __name__ == "__main__":
    main()
