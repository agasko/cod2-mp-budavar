#!/usr/bin/python3
"""
Call of Duty 2 (Patch 1.3) Vanilla & PAM/zPAM-Safe Interactive Easter Egg System,
7/7 Budavar Explorer Tracker, Toggleable 1943 Officer Radio + Tactical Map HUD,
Shootable Matthias Church Belfry Bells & Corvinus Raven Triggers, and Static GSC Auditor
for mp_budavar v2.1.

Exports:
  - add_v21_easter_egg_triggers(m)        -> dict[str, dict]
  - generate_budavar_easter_eggs_gsc()    -> str
  - audit_easter_eggs_gsc(gsc_text, ...)  -> dict

Strict CoD2 1.3 + PAM/zPAM Guarantees:
  * Pure 7-bit ASCII (0 bytes >= 128) in generated GSC.
  * ZERO CoD4-only functions (uses getcvar, distance, spawnstruct, newClientHudElem).
  * ZERO hudElem setText(...) calls -> 0 CS_LOCALIZEDSTRINGS configstring leaks!
  * precacheShader count == 2 ("budavar_use_hint", "budavar_tactical_map") < 5 PAM limit.
  * main() is 100% wait-free & waittill-free; every infinite loop waits unconditionally.
  * All variables/fields guarded with isDefined(...); HUD elems destroyed on disconnect.
  * SD Bombzone A/B exclusion guard so [F] NEVER interferes with planting/defusing.
  * Per-spot Z-floor isolation so multi-story interiors and retaining walls never cross-trigger.
  * Exact real geometry coordinates verified from sector1..5, church_matyas_interior.py,
    interiors_v19_sculpted.py, church_tower_godrays_v20.py, and budavar_historic_v20.py.
"""

from __future__ import annotations

import csv
import os
import re
from typing import Any

# =============================================================================
# VERIFIED REAL GEOMETRY COORDINATES & TRIGGER BOUNDS
# =============================================================================

# Shootable BSP trigger_damage boxes (origin-local submodels, 0 solid collision):
# 1. Matthias Church South Bell Tower Open East/South Belfry (3 hanging bronze bells):
#    Source: church_tower_godrays_v20.py lines 1594-1636
#    Bells at cx=-796.2, cy in (622.5, 658.0, 693.5), z_mouth=478..484, h=22..28 + yokes/wheels
BELL_TRIGGER_MINS = (-825.0, 595.0, 452.0)
BELL_TRIGGER_MAXS = (-775.0, 720.0, 546.0)

# 2. King Matthias's Crowned Corvinus Raven holding Golden Ring on South Roof Gable:
#    Source: church_tower_godrays_v20.py lines 1668-1780
#    Base (-656, 558, 496), orb Z=524.8, perch Z=530.4, body/beak/ring/crown up to Z~566
RAVEN_TRIGGER_MINS = (-676.0, 530.0, 494.0)
RAVEN_TRIGGER_MAXS = (-636.0, 582.0, 572.0)

# Matthias Church South Bell Tower audio emitter (shared by 7/7 carillon & shootable bells/raven)
TOWER_SOUND_ORIGIN = (-456.0, 664.0, 520.0)

# 1943 Officer Radio & Map Desk sound emitter (Baroque House 2F East wall pier)
# Source: interiors_v19_sculpted.py lines 1629-1640 (radio box X[232..251], Y[-131..-114], Z[161..174])
RADIO_SOUND_ORIGIN = (240.0, -122.0, 168.0)

# All 12 Interactive [F] Spots (7 Core Explorer idx 0..6 + 5 Bonus idx -1)
# Every coordinate verified against real sector/interior/landmark builder modules:
EASTER_EGG_SPOTS: list[dict[str, Any]] = [
    # --- 7 CORE BUDAVAR EXPLORER SPOTS (explorer_idx = 0..6) ---
    {
        "idx": 0,
        "explorer_idx": 0,
        "title": "Szent Istvan-lovasszobor",
        # sector2_halaszbastya_detail.py:948-1008 MCX=220, MCY=888, Step1 Z=64..72, Step2 Z=72..80
        # Centered at (220, 888, 100) radius 110 -> clear of Bombzone A center (344, 888, 100)
        "pos": (220, 888, 100),
        "pos2": None,
        "sound_pos": (220, 888, 160),
        "radius": 110,
        "z_min": 52,
        "z_max": 160,
        "sound": "ee_st_stephen_chime",
        "cooldown": 6,
        "special_mode": "",
        "lore": "Strobl Alajos 1906-os bronz lovasszobra - a Halaszbastya orzoje.",
    },
    {
        "idx": 1,
        "explorer_idx": 1,
        "title": "Turul-emlekmu",
        # sector4_rampart_habsburg_detail.py:218-230 TCX=886, TCY=-398, terrace Z=40, Turul Z=162..218
        "pos": (864, -398, 68),
        "pos2": None,
        "sound_pos": (886, -398, 175),
        "radius": 120,
        "z_min": 24,
        "z_max": 104,
        "sound": "ee_turul_eagle",
        "cooldown": 6,
        "special_mode": "",
        "lore": "Donath Gyula 1905-os bronz Turul-madara Attila kardjaval a Duna felett.",
    },
    {
        "idx": 2,
        "explorer_idx": 2,
        "title": "Matyas kutja",
        # sector5_palota_hunyadi_detail.py:215-238 basin X[544..640], Y[-1000..-760], Z[0..28]
        # Centered in front of basin at (545, -880, 32) radius 110 -> clear of Bombzone B (392, -888)
        "pos": (545, -880, 32),
        "pos2": None,
        "sound_pos": (596, -880, 84),
        "radius": 110,
        "z_min": -16,
        "z_max": 72,
        "sound": "ee_hunting_horn",
        "cooldown": 6,
        "special_mode": "",
        "lore": "Matyas kiraly vadaszkutja (1904) - a budai Trevi-kut a Hunyadi-udvaron.",
    },
    {
        "idx": 3,
        "explorer_idx": 3,
        "title": "Oroszlanos-kapu",
        # sector5_palota_hunyadi_detail.py:278-279 twin Fadrusz lions at (86, -1228) & (298, -1228)
        "pos": (86, -1228, 40),
        "pos2": (298, -1228, 40),
        "sound_pos": (192, -1228, 64),
        "radius": 125,
        "z_min": -16,
        "z_max": 92,
        "sound": "ee_lion_roar",
        "cooldown": 6,
        "special_mode": "",
        "lore": "Fadrusz Janos orszemo oroszlanjai a Kiralyi Palota diszkapujaban.",
    },
    {
        "idx": 4,
        "explorer_idx": 4,
        "title": "Szentharomsag-oszlop",
        # budavar_historic_v20.py:116 TRINITY_CENTER = (-80, 880, 64), stepped plinth Z=64..96
        "pos": (-80, 880, 96),
        "pos2": None,
        "sound_pos": (-80, 880, 148),
        "radius": 120,
        "z_min": 52,
        "z_max": 136,
        "sound": "ee_trinity_chord",
        "cooldown": 6,
        "special_mode": "",
        "lore": "1713-as barokk pestisemlekmu a Szentharomsag ter sziveben.",
    },
    {
        "idx": 5,
        "explorer_idx": 5,
        "title": "Matyas-templom Kiralyi Orgonakarzat",
        # church_matyas_interior.py:1978-1992 South Oratory 2F console X[-656..-616], Y[611.5..613.9], Z[190..205]
        "pos": (-636, 614, 198),
        "pos2": None,
        "sound_pos": (-636, 618, 224),
        "radius": 110,
        "z_min": 160,
        "z_max": 240,
        "sound": "ee_organ_toccata",
        "cooldown": 12,
        "special_mode": "",
        "lore": "A koronazasi templom otmanualos nagyorgonaja felzendul a hajora!",
    },
    {
        "idx": 6,
        "explorer_idx": 6,
        "title": "1943-as Budapesti Telefonfulke",
        # budavar_historic_v20.py:117 PHONE_CENTER = (-340, -340, 0)
        "pos": (-340, -340, 36),
        "pos2": None,
        "sound_pos": (-340, -340, 56),
        "radius": 95,
        "z_min": -16,
        "z_max": 64,
        "sound": "ee_phone_morse",
        "cooldown": 8,
        "special_mode": "",
        "lore": "M. Kir. Posta vonal (1943): Morze-uzenet erkezett a Budai Varbol!",
    },
    # --- 5 BONUS INTERACTIVE 1943 SPOTS (explorer_idx = -1) ---
    {
        "idx": 7,
        "explorer_idx": -1,
        "title": "Arpad-kori Vezerszobor",
        # sector2_halaszbastya_detail.py:525-526 twin Chieftains at (238, 362, 0) & (594, 362, 0)
        "pos": (238, 362, 36),
        "pos2": (594, 362, 36),
        "sound_pos": (238, 362, 84),
        "radius": 105,
        "z_min": -16,
        "z_max": 56,
        "sound": "ee_arpad_blades",
        "cooldown": 5,
        "special_mode": "",
        "lore": "A honfoglalo magyar vezerek orzik a Schulek-lepcso kapujat.",
    },
    {
        "idx": 8,
        "explorer_idx": -1,
        "title": "Ruszwurm Cukraszda",
        # interiors_v19_sculpted.py:1489-1546 Biedermeier counter X[-126..-84], Y[-224..-132] & East counter (152,-152)
        "pos": (-104, -178, 34),
        "pos2": (152, -152, 34),
        "sound_pos": (-104, -178, 44),
        "radius": 95,
        "z_min": -8,
        "z_max": 64,
        "sound": "ee_ruszwurm_cup",
        "cooldown": 6,
        "special_mode": "",
        "lore": "1827-es Ruszwurm kremes elfogyasztva! (+moral)",
    },
    {
        "idx": 9,
        "explorer_idx": -1,
        "title": "1943-as Tiszti Radio & Terkepasztal",
        # interiors_v19_sculpted.py:1629-1654 Baroque House 2F desk X[220..254], Y[-134..-58], Z[128..174]
        "pos": (224, -96, 156),
        "pos2": None,
        "sound_pos": (240, -122, 168),
        "radius": 95,
        "z_min": 112,
        "z_max": 196,
        "sound": "ee_radio_waltz",
        "cooldown": 2,
        "special_mode": "radio_map",
        "lore": "1943-as budapesti radio & varnegyedi taktikai terkep megnyitva!",
    },
    {
        "idx": 10,
        "explorer_idx": -1,
        "title": "Szent Istvan-terem",
        # interiors_v19_sculpted.py:1304-1383 Zsolnay fireplace X[-976..-898], Y[-1086..-914], bust (-908,-1000,85.8)
        "pos": (-892, -1000, 48),
        "pos2": None,
        "sound_pos": (-908, -1000, 86),
        "radius": 115,
        "z_min": -16,
        "z_max": 84,
        "sound": "ee_st_stephen_chime",
        "cooldown": 6,
        "special_mode": "",
        "lore": "Az 1900-as Parizsi Vilagkiallitas Nagydijas Zsolnay-terme!",
    },
    {
        "idx": 11,
        "explorer_idx": -1,
        "title": "Oroszlanfejes Budai Falikut",
        # budavar_historic_v20.py:119 FOUNTAIN_CENTER = (695.0, 537.2, 0.0) on Halaszbastya South retaining wall
        "pos": (695, 520, 32),
        "pos2": None,
        "sound_pos": (695, 534, 38),
        "radius": 95,
        "z_min": -16,
        "z_max": 44,
        "sound": "ee_fountain_splash",
        "cooldown": 5,
        "special_mode": "",
        "lore": "Friss budai forrasviz a Halaszbastya falikutjabol!",
    },
]

# Exact 13 sound aliases referenced by mp_budavar_easter_eggs.gsc (12 ee_* + budavar_church_bell)
EXPECTED_EASTER_EGG_ALIASES = frozenset({
    "ee_st_stephen_chime",
    "ee_turul_eagle",
    "ee_hunting_horn",
    "ee_lion_roar",
    "ee_trinity_chord",
    "ee_organ_toccata",
    "ee_phone_morse",
    "ee_arpad_blades",
    "ee_ruszwurm_cup",
    "ee_radio_waltz",
    "ee_fountain_splash",
    "ee_budavar_carillon",
    "budavar_church_bell",
})

EXPECTED_HUD_SHADERS = frozenset({
    "budavar_use_hint",
    "budavar_tactical_map",
})


# =============================================================================
# 1. BSP SHOOTABLE TRIGGER HELPER
# =============================================================================

def add_v21_easter_egg_triggers(m) -> dict[str, dict[str, Any]]:
    """
    Adds 2 origin-local `trigger_damage` brush submodels via `m.add_trigger_box(...)`:
      1. `budavar_bell_trigger`: tightly encloses the 3 hanging bronze belfry bells
         inside the open East/South belfry of Matthias Church South Bell Tower
         (X[-825..-775], Y[595..720], Z[452..546]).
      2. `budavar_raven_trigger`: tightly encloses King Matthias's crowned Corvinus
         raven holding the golden ring atop the South Zsolnay roof gable
         (X[-676..-636], Y[530..582], Z[494..572]).

    Both use `trigger` material (0 solid collision, contentFlags=0x40000000),
    origin-local submodel bounds, matching `.map` origin brushes, and `classname`
    as their first entity key. Strictly clear of all spawns, stairs, doorways & jumps.
    """
    prev_sector = getattr(m, "current_sector", 0)
    m.current_sector = 3  # Sector 3: Matthias Church

    m.add_trigger_box(
        BELL_TRIGGER_MINS,
        BELL_TRIGGER_MAXS,
        classname="trigger_damage",
        targetname="budavar_bell_trigger",
    )
    m.add_trigger_box(
        RAVEN_TRIGGER_MINS,
        RAVEN_TRIGGER_MAXS,
        classname="trigger_damage",
        targetname="budavar_raven_trigger",
    )

    m.current_sector = prev_sector
    return {
        "budavar_bell_trigger": {
            "classname": "trigger_damage",
            "mins": BELL_TRIGGER_MINS,
            "maxs": BELL_TRIGGER_MAXS,
            "origin": tuple(0.5 * (a + b) for a, b in zip(BELL_TRIGGER_MINS, BELL_TRIGGER_MAXS)),
        },
        "budavar_raven_trigger": {
            "classname": "trigger_damage",
            "mins": RAVEN_TRIGGER_MINS,
            "maxs": RAVEN_TRIGGER_MAXS,
            "origin": tuple(0.5 * (a + b) for a, b in zip(RAVEN_TRIGGER_MINS, RAVEN_TRIGGER_MAXS)),
        },
    }


# =============================================================================
# 2. PURE 7-BIT ASCII CoD2 1.3 GSC GENERATOR
# =============================================================================

def _vec_str(v: tuple[float, float, float]) -> str:
    return f"({int(round(v[0]))}, {int(round(v[1]))}, {int(round(v[2]))})"


def _emit_spot_registrations() -> str:
    lines: list[str] = []
    for sp in EASTER_EGG_SPOTS:
        pos_s = _vec_str(sp["pos"])
        snd_pos_s = _vec_str(sp["sound_pos"])
        has_p2 = "true" if sp["pos2"] is not None else "false"
        pos2_s = _vec_str(sp["pos2"]) if sp["pos2"] is not None else "(0, 0, 0)"
        title = sp["title"]
        lore = sp["lore"]
        sound = sp["sound"]
        mode = sp["special_mode"]
        # Enforce pure 7-bit ASCII at generation time
        for field_val in (title, lore, sound, mode):
            assert field_val.isascii(), f"Non-ASCII string in spot {sp['idx']}: {field_val!r}"
        lines.append(
            f'\tbudavar_add_spot({pos_s}, {has_p2}, {pos2_s}, {snd_pos_s}, '
            f'{sp["radius"]}, {sp["z_min"]}, {sp["z_max"]}, "{sound}", '
            f'"{title}", "{lore}", {sp["cooldown"]}, {sp["explorer_idx"]}, "{mode}");'
        )
    return "\n".join(lines)


def generate_budavar_easter_eggs_gsc() -> str:
    """
    Returns pure 7-bit ASCII, `developer 1 + logfile 2` clean, vanilla CoD2 1.3 &
    PAM/zPAM-safe GSC source for `maps/mp/mp_budavar_easter_eggs.gsc`.
    """
    spot_calls = _emit_spot_registrations()
    tower_s = _vec_str(TOWER_SOUND_ORIGIN)
    radio_s = _vec_str(RADIO_SOUND_ORIGIN)

    gsc = f"""// =============================================================================
// maps/mp/mp_budavar_easter_eggs.gsc
// Call of Duty 2 (Patch 1.3) Vanilla & PAM/zPAM-Safe Interactive Easter Egg UX
//   - 12 Interactive [F] Spots (7 Core Budavar Explorer + 5 Bonus 1943 Spots)
//   - 7/7 Budavar Felfedezo Tracker + Matthias Church Carillon Finale
//   - Toggleable 1943 Officer Radio + Vintage budavar_tactical_map HUD Overlay
//   - Shootable Matthias Church Belfry Bells & Crowned Corvinus Raven Triggers
//   - 0 setText() calls (0 CS_LOCALIZEDSTRINGS leak), 2 precached shaders (< 5)
//   - Pure 7-bit ASCII, 100% wait-free main(), developer 1 + logfile 2 clean!
// =============================================================================

main()
{{
\tprecacheShader("budavar_use_hint");
\tprecacheShader("budavar_tactical_map");

\tlevel.budavar_spots = [];
\tlevel.budavar_radio_on = false;
\tlevel.budavar_radio_snd = spawn("script_origin", {radio_s});
\tlevel.budavar_tower_snd = spawn("script_origin", {tower_s});

\t// Register 7 Core Budavar Explorer landmarks (0..6) + 5 Bonus 1943 spots (-1)
{spot_calls}

\tthread budavar_watch_connections();
\tthread budavar_shootable_targets();
}}

budavar_add_spot(pos, has_pos2, pos2, sound_pos, radius, z_min, z_max, sound_alias, title, lore, cooldown, explorer_idx, special_mode)
{{
\tspot = spawnstruct();
\tspot.pos = pos;
\tspot.has_pos2 = has_pos2;
\tspot.pos2 = pos2;
\tspot.sound_pos = sound_pos;
\tspot.radius = radius;
\tspot.z_min = z_min;
\tspot.z_max = z_max;
\tspot.sound = sound_alias;
\tspot.title = title;
\tspot.lore = lore;
\tspot.cooldown_ms = cooldown * 1000;
\tspot.explorer_idx = explorer_idx;
\tspot.special_mode = special_mode;
\tspot.next_time = 0;

\tif (special_mode == "radio_map")
\t{{
\t\tspot.snd_ent = level.budavar_radio_snd;
\t}}
\telse
\t{{
\t\tspot.snd_ent = spawn("script_origin", sound_pos);
\t}}

\tidx = level.budavar_spots.size;
\tlevel.budavar_spots[idx] = spot;
}}

budavar_watch_connections()
{{
\tfor (;;)
\t{{
\t\tlevel waittill("connected", player);
\t\tif (isDefined(player))
\t\t{{
\t\t\tplayer thread budavar_player_ux_loop();
\t\t}}
\t}}
}}

budavar_player_disconnect_cleanup()
{{
\tself waittill("disconnect");
\tif (isDefined(self))
\t{{
\t\tif (isDefined(self.budavar_hint_hud))
\t\t{{
\t\t\tself.budavar_hint_hud destroy();
\t\t}}
\t\tif (isDefined(self.budavar_map_hud))
\t\t{{
\t\t\tself.budavar_map_hud destroy();
\t\t}}
\t}}
}}

budavar_in_sd_bombzone(player)
{{
\tif (!isDefined(player) || !isDefined(player.origin))
\t{{
\t\treturn false;
\t}}

\tgt = getcvar("g_gametype");
\tif (!isDefined(gt) || gt != "sd")
\t{{
\t\treturn false;
\t}}

\tp = player.origin;
\t// Bombzone A (East of Szent Istvan pedestal): X[288..400], Y[832..944], Z[64..136]
\tif (p[0] >= 280 && p[0] <= 408 && p[1] >= 824 && p[1] <= 952 && p[2] >= 56 && p[2] <= 144)
\t{{
\t\treturn true;
\t}}
\t// Bombzone B (West of Matyas kutja): X[320..464], Y[-960..-816], Z[0..80]
\tif (p[0] >= 312 && p[0] <= 472 && p[1] >= -968 && p[1] <= -808 && p[2] >= -8 && p[2] <= 88)
\t{{
\t\treturn true;
\t}}
\treturn false;
}}

budavar_find_nearest_spot(player)
{{
\tif (!isDefined(level.budavar_spots) || !isDefined(player) || !isDefined(player.origin))
\t{{
\t\treturn -1;
\t}}

\tpos = player.origin;
\tpz = pos[2];
\tbest_idx = -1;
\tbest_dist = 999999;

\tfor (i = 0; i < level.budavar_spots.size; i++)
\t{{
\t\tspot = level.budavar_spots[i];
\t\tif (!isDefined(spot))
\t\t{{
\t\t\tcontinue;
\t\t}}
\t\tif (pz < spot.z_min || pz > spot.z_max)
\t\t{{
\t\t\tcontinue;
\t\t}}

\t\td = distance(pos, spot.pos);
\t\tif (isDefined(spot.has_pos2) && spot.has_pos2)
\t\t{{
\t\t\td2 = distance(pos, spot.pos2);
\t\t\tif (d2 < d)
\t\t\t{{
\t\t\t\td = d2;
\t\t\t}}
\t\t}}

\t\tif (d <= spot.radius && d < best_dist)
\t\t{{
\t\t\tbest_dist = d;
\t\t\tbest_idx = i;
\t\t}}
\t}}
\treturn best_idx;
}}

budavar_open_tactical_map()
{{
\tif (isDefined(self.budavar_map_hud))
\t{{
\t\tself.budavar_map_hud destroy();
\t}}

\tmap_hud = newClientHudElem(self);
\tmap_hud.alignX = "center";
\tmap_hud.alignY = "middle";
\tmap_hud.x = 320;
\tmap_hud.y = 240;
\tmap_hud.archived = false;
\tmap_hud.foreground = true;
\tmap_hud.sort = 5;
\tmap_hud.alpha = 0.92;
\tmap_hud setShader("budavar_tactical_map", 260, 260);

\tself.budavar_map_hud = map_hud;
\tself.budavar_map_open = true;
\tself.budavar_map_until = getTime() + 6500;
}}

budavar_close_tactical_map()
{{
\tif (isDefined(self.budavar_map_hud))
\t{{
\t\tself.budavar_map_hud destroy();
\t}}
\tself.budavar_map_open = false;
\tself.budavar_map_until = 0;
}}

budavar_trigger_spot(spot_idx)
{{
\tif (!isDefined(level.budavar_spots) || spot_idx < 0 || spot_idx >= level.budavar_spots.size)
\t{{
\t\treturn;
\t}}

\tspot = level.budavar_spots[spot_idx];
\tif (!isDefined(spot))
\t{{
\t\treturn;
\t}}

\tnow = getTime();

\t// Special mode: 1943 Officer Radio & Tactical Map Desk (Baroque House 2F)
\tif (isDefined(spot.special_mode) && spot.special_mode == "radio_map")
\t{{
\t\tif (now >= spot.next_time)
\t\t{{
\t\t\tspot.next_time = now + spot.cooldown_ms;
\t\t\tif (!isDefined(level.budavar_radio_on) || !level.budavar_radio_on)
\t\t\t{{
\t\t\t\tlevel.budavar_radio_on = true;
\t\t\t\tif (isDefined(level.budavar_radio_snd))
\t\t\t\t{{
\t\t\t\t\tlevel.budavar_radio_snd playLoopSound("ee_radio_waltz");
\t\t\t\t}}
\t\t\t\tself iprintlnbold("^31943-as Tiszti Radio: ^2BEKAPCSOLVA ^7(Budapesti keringo)");
\t\t\t}}
\t\t\telse
\t\t\t{{
\t\t\t\tlevel.budavar_radio_on = false;
\t\t\t\tif (isDefined(level.budavar_radio_snd))
\t\t\t\t{{
\t\t\t\t\tlevel.budavar_radio_snd stopLoopSound();
\t\t\t\t}}
\t\t\t\tself iprintlnbold("^31943-as Tiszti Radio: ^1KIKAPCSOLVA");
\t\t\t}}
\t\t}}
\t\tself budavar_open_tactical_map();
\t\tself iprintln("^3[" + spot.title + "] ^7" + spot.lore + " (Bezaras: [F] vagy loves)");
\t\treturn;
\t}}

\t// Standard interactive monument / 1943 prop spot
\tif (now >= spot.next_time)
\t{{
\t\tspot.next_time = now + spot.cooldown_ms;
\t\tif (isDefined(spot.snd_ent))
\t\t{{
\t\t\tif (isDefined(spot.has_pos2) && spot.has_pos2 && isDefined(self.origin))
\t\t\t{{
\t\t\t\tif (distance(self.origin, spot.pos2) < distance(self.origin, spot.pos))
\t\t\t\t{{
\t\t\t\t\tspot.snd_ent.origin = spot.pos2;
\t\t\t\t}}
\t\t\t\telse
\t\t\t\t{{
\t\t\t\t\tspot.snd_ent.origin = spot.pos;
\t\t\t\t}}
\t\t\t}}
\t\t\tspot.snd_ent playSound(spot.sound);
\t\t}}
\t}}

\tself iprintlnbold("^3" + spot.title + ": ^7" + spot.lore);

\t// 7/7 Budavar Explorer Tracker (core landmarks explorer_idx 0..6)
\tif (isDefined(spot.explorer_idx) && spot.explorer_idx >= 0 && spot.explorer_idx < 7)
\t{{
\t\teidx = spot.explorer_idx;
\t\tif (isDefined(self.budavar_found) && (!isDefined(self.budavar_found[eidx]) || !self.budavar_found[eidx]))
\t\t{{
\t\t\tself.budavar_found[eidx] = true;
\t\t\tself.budavar_found_count = self.budavar_found_count + 1;
\t\t\tself iprintln("^3[Budavar Felfedezo: " + self.budavar_found_count + "/7] ^7" + spot.title);

\t\t\tif (self.budavar_found_count == 7)
\t\t\t{{
\t\t\t\tif (isDefined(level.budavar_tower_snd))
\t\t\t\t{{
\t\t\t\t\tlevel.budavar_tower_snd playSound("ee_budavar_carillon");
\t\t\t\t}}
\t\t\t\tpname = "Felfedezo";
\t\t\t\tif (isDefined(self.name))
\t\t\t\t{{
\t\t\t\t\tpname = self.name;
\t\t\t\t}}
\t\t\t\tiprintlnbold("^3" + pname + " ^7felfedezte az 1943-as Budai Var minden titkat! (7/7)");
\t\t\t}}
\t\t}}
\t}}
}}

budavar_player_ux_loop()
{{
\tself endon("disconnect");

\t// Initialize per-player 7/7 Budavar Explorer progress
\tself.budavar_found = [];
\tfor (i = 0; i < 7; i++)
\t{{
\t\tself.budavar_found[i] = false;
\t}}
\tself.budavar_found_count = 0;
\tself.budavar_map_open = false;
\tself.budavar_map_until = 0;
\tself.budavar_last_use_ms = 0;

\t// Create 1 reusable per-player [F] prompt HUD shader (0 setText calls!)
\thint = newClientHudElem(self);
\thint.alignX = "center";
\thint.alignY = "middle";
\thint.x = 320;
\thint.y = 396;
\thint.archived = false;
\thint.foreground = true;
\thint.sort = 2;
\thint.alpha = 0;
\thint setShader("budavar_use_hint", 192, 48);
\tself.budavar_hint_hud = hint;

\tself thread budavar_player_disconnect_cleanup();

\twas_using = false;
\thint_visible = false;

\tfor (;;)
\t{{
\t\twait 0.05;

\t\tis_playing = (isDefined(self.sessionstate) && self.sessionstate == "playing" && isAlive(self));
\t\tif (!is_playing)
\t\t{{
\t\t\tif (hint_visible && isDefined(self.budavar_hint_hud))
\t\t\t{{
\t\t\t\tself.budavar_hint_hud.alpha = 0;
\t\t\t\thint_visible = false;
\t\t\t}}
\t\t\tif (isDefined(self.budavar_map_open) && self.budavar_map_open)
\t\t\t{{
\t\t\t\tself budavar_close_tactical_map();
\t\t\t}}
\t\t\twas_using = false;
\t\t\tcontinue;
\t\t}}

\t\tnow = getTime();
\t\tuse_now = self useButtonPressed();
\t\tuse_edge = (use_now && !was_using);
\t\twas_using = use_now;

\t\t// Handle open vintage tactical map overlay (6.5s timeout, or immediate close on [F] or fire)
\t\tif (isDefined(self.budavar_map_open) && self.budavar_map_open)
\t\t{{
\t\t\tif (hint_visible && isDefined(self.budavar_hint_hud))
\t\t\t{{
\t\t\t\tself.budavar_hint_hud.alpha = 0;
\t\t\t\thint_visible = false;
\t\t\t}}
\t\t\tif (now >= self.budavar_map_until || use_edge || self attackButtonPressed())
\t\t\t{{
\t\t\t\tself budavar_close_tactical_map();
\t\t\t}}
\t\t\tcontinue;
\t\t}}

\t\t// Never conflict with SD bomb planting / defusing inside Bombzone A or B
\t\tif (budavar_in_sd_bombzone(self))
\t\t{{
\t\t\tif (hint_visible && isDefined(self.budavar_hint_hud))
\t\t\t{{
\t\t\t\tself.budavar_hint_hud.alpha = 0;
\t\t\t\thint_visible = false;
\t\t\t}}
\t\t\tcontinue;
\t\t}}

\t\tspot_idx = budavar_find_nearest_spot(self);
\t\tif (spot_idx >= 0)
\t\t{{
\t\t\tif (!hint_visible && isDefined(self.budavar_hint_hud))
\t\t\t{{
\t\t\t\tself.budavar_hint_hud.alpha = 0.88;
\t\t\t\thint_visible = true;
\t\t\t}}
\t\t\tif (use_edge && (now - self.budavar_last_use_ms) >= 900)
\t\t\t{{
\t\t\t\tself.budavar_last_use_ms = now;
\t\t\t\tself budavar_trigger_spot(spot_idx);
\t\t\t}}
\t\t}}
\t\telse
\t\t{{
\t\t\tif (hint_visible && isDefined(self.budavar_hint_hud))
\t\t\t{{
\t\t\t\tself.budavar_hint_hud.alpha = 0;
\t\t\t\thint_visible = false;
\t\t\t}}
\t\t}}
\t}}
}}

budavar_shootable_targets()
{{
\tbell_trigs = getEntArray("budavar_bell_trigger", "targetname");
\tif (isDefined(bell_trigs))
\t{{
\t\tfor (i = 0; i < bell_trigs.size; i++)
\t\t{{
\t\t\tif (isDefined(bell_trigs[i]))
\t\t\t{{
\t\t\t\tbell_trigs[i] thread budavar_watch_bell_target();
\t\t\t}}
\t\t}}
\t}}

\traven_trigs = getEntArray("budavar_raven_trigger", "targetname");
\tif (isDefined(raven_trigs))
\t{{
\t\tfor (i = 0; i < raven_trigs.size; i++)
\t\t{{
\t\t\tif (isDefined(raven_trigs[i]))
\t\t\t{{
\t\t\t\traven_trigs[i] thread budavar_watch_raven_target();
\t\t\t}}
\t\t}}
\t}}
}}

budavar_watch_bell_target()
{{
\tnext_ring = 0;
\tfor (;;)
\t{{
\t\tself waittill("damage", dmg, attacker);
\t\tnow = getTime();
\t\tif (now < next_ring)
\t\t{{
\t\t\tcontinue;
\t\t}}
\t\tnext_ring = now + 4000;

\t\tif (isDefined(level.budavar_tower_snd))
\t\t{{
\t\t\tlevel.budavar_tower_snd playSound("budavar_church_bell");
\t\t}}
\t\tif (isDefined(attacker) && isPlayer(attacker) && isDefined(attacker.name))
\t\t{{
\t\t\tiprintln("^3" + attacker.name + " ^7megkonditotta a Matyas-templom harangjat!");
\t\t}}
\t}}
}}

budavar_watch_raven_target()
{{
\tnext_ring = 0;
\tfor (;;)
\t{{
\t\tself waittill("damage", dmg, attacker);
\t\tnow = getTime();
\t\tif (now < next_ring)
\t\t{{
\t\t\tcontinue;
\t\t}}
\t\tnext_ring = now + 4000;

\t\tif (isDefined(level.budavar_tower_snd))
\t\t{{
\t\t\tlevel.budavar_tower_snd playSound("budavar_church_bell");
\t\t}}
\t\tif (isDefined(attacker) && isPlayer(attacker) && isDefined(attacker.name))
\t\t{{
\t\t\tiprintln("^3" + attacker.name + " ^7eltalalta Matyas kiraly koronas hollojat! A harang megkondul!");
\t\t}}
\t}}
}}
"""
    return gsc


# =============================================================================
# 3. BUILT-IN STATIC CoD2 1.3 GSC AUDITOR
# =============================================================================

def _strip_gsc_comments(text: str) -> str:
    text = re.sub(r"/\*[\s\S]*?\*/", "", text)
    text = re.sub(r"//[^\n]*", "", text)
    return text


def _extract_brace_block(code: str, open_brace_idx: int) -> tuple[str, int]:
    """Returns (block_contents_inside_braces, close_brace_idx)."""
    depth = 0
    in_str = False
    i = open_brace_idx
    n = len(code)
    while i < n:
        ch = code[i]
        if ch == '"' and (i == 0 or code[i - 1] != "\\"):
            in_str = not in_str
        elif not in_str:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return code[open_brace_idx + 1 : i], i
        i += 1
    return code[open_brace_idx + 1 :], n - 1


def _parse_gsc_functions(code: str) -> dict[str, str]:
    keywords = {"if", "else", "for", "while", "switch", "return", "wait", "waittill", "thread"}
    funcs: dict[str, str] = {}
    for m in re.finditer(r"(?m)^([A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)\s*\{", code):
        fname = m.group(1)
        if fname in keywords:
            continue
        brace_idx = m.end() - 1
        body, _ = _extract_brace_block(code, brace_idx)
        funcs[fname] = body
    return funcs


def audit_easter_eggs_gsc(
    gsc_text: str,
    soundalias_csv_path: str | None = "/home/antigravity/cod2_budavar/iwd_staging/soundaliases/mp_budavar.csv",
    strict_csv: bool = False,
) -> dict[str, Any]:
    """
    Runs a comprehensive static CoD2 1.3 vanilla & PAM/zPAM audit on
    `maps/mp/mp_budavar_easter_eggs.gsc`:
      1. Pure 7-bit ASCII (0 bytes >= 128)
      2. Balanced `{}`, `()`, `[]`, and even `"` count
      3. `main()` and all synchronous helpers called from `main()` have ZERO `wait`/`waittill`
      4. Every `for (;;)` / `while` loop executes `wait` or `waittill` unconditionally
      5. ZERO `setText(...)` calls (0 CS_LOCALIZEDSTRINGS leaks)
      6. ZERO CoD4-only functions (`getDvar`, `setDvar`, `distanceSquared`, `_compass`, `setHintString`)
      7. `precacheShader` count == 2 (`< 5` PAM limit)
      8. All 13 sound aliases match the canonical v2.1 contract (and CSV 1:1 if v2.1 CSV is present)
    """
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Pure 7-bit ASCII
    non_ascii = [(i, ord(ch)) for i, ch in enumerate(gsc_text) if ord(ch) >= 128]
    if non_ascii:
        errors.append(f"NON-ASCII BYTES FOUND ({len(non_ascii)}): first at {non_ascii[:5]}")

    code = _strip_gsc_comments(gsc_text)

    # 2. Balanced delimiters & quotes
    for op, cl in (("{", "}"), ("(", ")"), ("[", "]")):
        if code.count(op) != code.count(cl):
            errors.append(f"UNBALANCED {op}{cl}: {code.count(op)} vs {code.count(cl)}")
    if code.count('"') % 2 != 0:
        errors.append(f"UNBALANCED QUOTES: count={code.count(chr(34))}")

    funcs = _parse_gsc_functions(code)
    if "main" not in funcs:
        errors.append("MISSING main() function!")

    # 3. main() strictly wait-free & waittill-free (including synchronous calls from main())
    if "main" in funcs:
        main_body = funcs["main"]
        if re.search(r"\b(?:wait|waittill|waittillmatch)\b", main_body):
            errors.append("main() CONTAINS wait/waittill (FORBIDDEN in CoD2 1.3 G_InitGame)!")
        # Also verify synchronous local helper calls made by main() (not preceded by `thread`)
        for cm in re.finditer(r"(?<!thread\s)\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", main_body):
            callee = cm.group(1)
            if callee in funcs and callee != "main":
                if re.search(r"\b(?:wait|waittill|waittillmatch)\b", funcs[callee]):
                    errors.append(f"SYNCHRONOUS HELPER {callee}() called from main() contains wait/waittill!")

    # 4. Every infinite loop (for (;;) or while (...)) must have wait or waittill on every path
    inf_loops_checked = 0
    for fname, fbody in funcs.items():
        for lm in re.finditer(r"\b(?:for\s*\(\s*;\s*;\s*\)|while\s*\([^)]*\))\s*\{", fbody):
            inf_loops_checked += 1
            lbody, _ = _extract_brace_block(fbody, lm.end() - 1)
            # Check that a wait or waittill appears BEFORE any `continue`/`if` at top level of loop
            first_stmt_m = re.search(r"\S", lbody)
            if not re.search(r"\b(?:wait\s+[0-9.]|waittill\s*\()", lbody):
                errors.append(f"INFINITE LOOP in {fname}() missing wait/waittill!")
            else:
                # Verify first statement is wait/waittill so NO branch can bypass it
                prefix = lbody[first_stmt_m.start() :] if first_stmt_m else ""
                if not re.match(r"(?:wait\s+[0-9.]+|(?:\w+\s+)?waittill\s*\()", prefix):
                    errors.append(
                        f"LOOP in {fname}() does not start with unconditional wait/waittill: {prefix[:48]!r}"
                    )

    # 5. ZERO setText calls (0 CS_LOCALIZEDSTRINGS leak!)
    settext_hits = re.findall(r"\bsetText\s*\(", code, flags=re.IGNORECASE)
    if settext_hits:
        errors.append(f"FORBIDDEN setText() CALLS FOUND ({len(settext_hits)}) — leaks CS_LOCALIZEDSTRINGS!")

    # 6. ZERO CoD4-only functions
    cod4_forbidden = (
        "getDvar", "getDvarInt", "getDvarFloat", "setDvar",
        "distanceSquared", "_compass", "setHintString", "setCursorHint",
        "makeLocalizedString", "precacheString",
    )
    for fn in cod4_forbidden:
        if re.search(rf"\b{re.escape(fn)}\b", code, flags=re.IGNORECASE):
            errors.append(f"COD4-ONLY / FORBIDDEN FUNCTION '{fn}' found in CoD2 1.3 GSC!")

    # 7. precacheShader count == 2 (< 5 PAM limit)
    shaders = re.findall(r'\bprecacheShader\s*\(\s*"([^"]+)"\s*\)', code, flags=re.IGNORECASE)
    if len(shaders) != 2 or set(shaders) != EXPECTED_HUD_SHADERS:
        errors.append(
            f"PRECACHE SHADER MISMATCH: found {shaders}, expected exactly {sorted(EXPECTED_HUD_SHADERS)}"
        )

    # 8. Sound aliases used across spot registrations + playSound + playLoopSound
    used_aliases: set[str] = set()
    for am in re.finditer(r'\b(?:playSound|playLoopSound)\s*\(\s*"([^"]+)"\s*\)', code, flags=re.IGNORECASE):
        used_aliases.add(am.group(1))
    for sp in EASTER_EGG_SPOTS:
        if f'"{sp["sound"]}"' in code:
            used_aliases.add(sp["sound"])

    missing_expected = EXPECTED_EASTER_EGG_ALIASES - used_aliases
    extra_unexpected = used_aliases - EXPECTED_EASTER_EGG_ALIASES
    if missing_expected:
        errors.append(f"MISSING EXPECTED SOUND ALIASES IN GSC: {sorted(missing_expected)}")
    if extra_unexpected:
        errors.append(f"UNEXPECTED SOUND ALIASES IN GSC: {sorted(extra_unexpected)}")

    csv_aliases: set[str] = set()
    csv_missing: list[str] = []
    if soundalias_csv_path and os.path.isfile(soundalias_csv_path):
        with open(soundalias_csv_path, "r", encoding="ascii", errors="strict") as cf:
            reader = csv.DictReader(cf)
            for row in reader:
                nm = (row.get("name") or "").strip()
                if nm:
                    csv_aliases.add(nm)
        csv_missing = sorted(used_aliases - csv_aliases)
        if csv_missing:
            msg = f"SOUND ALIASES NOT YET IN {soundalias_csv_path}: {csv_missing}"
            if strict_csv:
                errors.append(msg)
            else:
                warnings.append(msg)

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "ascii_bytes": len(gsc_text),
        "non_ascii_count": len(non_ascii),
        "functions": sorted(funcs.keys()),
        "infinite_loops_checked": inf_loops_checked,
        "settext_count": len(settext_hits),
        "precached_shaders": shaders,
        "used_aliases": sorted(used_aliases),
        "csv_aliases_found": len(csv_aliases),
        "csv_missing_aliases": csv_missing,
        "spot_count": len(EASTER_EGG_SPOTS),
        "core_explorer_count": sum(1 for s in EASTER_EGG_SPOTS if s["explorer_idx"] >= 0),
        "bonus_spot_count": sum(1 for s in EASTER_EGG_SPOTS if s["explorer_idx"] < 0),
    }


if __name__ == "__main__":
    gsc_src = generate_budavar_easter_eggs_gsc()
    report = audit_easter_eggs_gsc(gsc_src, strict_csv=False)
    print("=== mp_budavar_easter_eggs.gsc Static CoD2 1.3 Audit ===")
    print(f"  Status:            {'PASS' if report['ok'] else 'FAIL'}")
    print(f"  ASCII Size:        {report['ascii_bytes']} bytes (non-ASCII: {report['non_ascii_count']})")
    print(f"  Functions ({len(report['functions'])}):   {', '.join(report['functions'])}")
    print(f"  Infinite Loops:    {report['infinite_loops_checked']} checked (all start with unconditional wait/waittill)")
    print(f"  setText() Calls:   {report['settext_count']} (0 CS_LOCALIZEDSTRINGS leak)")
    print(f"  precacheShader:    {len(report['precached_shaders'])} -> {report['precached_shaders']}")
    print(f"  Spots:             {report['spot_count']} total ({report['core_explorer_count']} core + {report['bonus_spot_count']} bonus)")
    print(f"  Sound Aliases:     {len(report['used_aliases'])} -> {report['used_aliases']}")
    print(f"  CSV Aliases Found: {report['csv_aliases_found']}")
    if report["warnings"]:
        for w in report["warnings"]:
            print(f"  [WARN] {w}")
    if report["errors"]:
        for e in report["errors"]:
            print(f"  [FAIL] {e}")
        raise SystemExit(1)
