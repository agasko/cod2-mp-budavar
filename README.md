# `mp_budavar` (Call of Duty 2 v1.3) — Teljes Projekt & Specifikációs Átadási Csomag

Ez az archívum tartalmazza a **`mp_budavar` („Budai Vár & Halászbástya, 1943–45”)** Call of Duty 2 (Patch 1.3) többjátékos pálya **teljes forráskódját, specifikációit, internetes/archív mintaképeit, 41 egyedi relief-baked `DXT5 IWi v5` textúráját és bináris `phong_replace` materialját, gyári CoD2 1.3 referencia-adatbázisait, visszafejtett C++ engine validátorát, szerkeszthető `iwmap 4` `.map` forrását, közvetlenül játszható `.iwd` csomagját és az interaktív 3D WebGL előnézetét**.


> **v1.4 (2026-12-11):** 14/14 lépcső `solid_under` + `clip_player` rámpával (nem lehet alá bújni / kilépni), új anti-escape clip-ek (Halászbástya, Rampart, Mátyás-ablakok, Kazamata), `phong_blend` alfás körpanoráma égbe olvadó DXT5 átmenettel és légköri párával, Szektor 0 újraírva 530 sütött-lightmapes 3D SmoothMesh-sel (domborzat, kupolák, háztömbök), `R=4450` 64-szegmenses horizontgyűrű.
> Friss metrikák: IWD 5.73 MB / 88 fájl, 590 surface, 112 481 vertex, 72 868 tri (100% CW), 45 material, 3 lightmap lap, 5 373 brush, 0 Z-fight, Stairs 14/14, ORACLE PASS, QA 100% PASS.

---

## 1. Felhasználói Specifikáció & Megvalósított Követelmények

- **Célplatform:** Call of Duty 2 **Patch 1.3** (`IBSP v4`, `.iwd` csomag, `Call of Duty 2/main/zzz_mp_budavar.iwd`).
- **Téma & Helyszín:** Budai Vár és Halászbástya egyetlen összefüggő, játszható többjátékos térképen (`mp_budavar`).
- **Időjárás & 4-Rétegű 360°-os 3D Budapesti Környezet:** Ragyogó nyári napos idő (`sky_toujane`, `sun/mp_budavar.sun`, 2×4 MB többoldalas raytraced napfény-lightmap, `setExpFog(0.000050, 0.75, 0.84, 0.95, 0)`). A `±4608` kiterjedésű pályahatárokon túl teljes **3D-s 4 rétegű dioráma** keretezi a várat (sima `R=4250` 16-szögű horizontgyűrűbe olvadva):
  - **Kelet:** Duna-meder, kőrakpartok, gőzhajó, 3D **Széchenyi Lánchíd** (4 pilon + catenary acélkábelek & függesztők), **Várkert Bazár**, **Budavári Sikló**, 3D **Országház** (neogótikus szárnyak & `Z=+336` kupola), **Szent István-bazilika**, Pesti Dunakorzó.
  - **Észak:** Víziváros (**Szent Anna-templom** ikertornyokkal), **Margit híd**, **Margit-sziget** & **Víztorony**.
  - **Dél:** Nagy-Rondella, Tabán, **Erzsébet-híd (1943)**, 3D **Gellért-hegy** dolomitsziklái és az **1943-as Habsburg Citadella** (az 1947-es Szabadság-szobor nélkül).
  - **Nyugat:** Krisztinaváros, Vérmező, 3 átlapolódó 3D **Budai-hegység** gerinc a **János-hegyi Erzsébet-kilátóval**.
- **Korabeli 1943-as Részletek:**
  - Erkélyekről és a Palota korinthoszi loggiájáról lelógó CoD2-stílusú tengelyhatalmi zászlók (`budavar_banner_axis`, 8 db).
  - 1943-as magyar nyelvű korabeli plakátok falakon, bekeretezve (`budavar_poster_legoltalom`, `budavar_poster_tungsram`, `budavar_poster_stuhmer`) és I. kerületi zománcozott utcatáblák (`budavar_sign_utcatabla`: Szentháromság tér, Tárnok utca, Szent György tér).
- **4 Bejárható Ikonikus Épületbelső + 1 Föld Alatti Kazamata:**
  1. **Halászbástya Északi Főtorony** (`Z=+64` földszint + `Z=+208` emeleti kilátó + csigalépcső + felső árkád-sétány)
  2. **Mátyás-templom** (`Z=+64` főhajó + `Z=+176` Királyi Oratórium mesterlövész karzat, 14 fokos belső lépcső, Mária-kapu és déli sekrestye)
  3. **Tárnok utcai 2 szintes Barokk Polgárház** (`Z=0` üzlettér + `Z=+124` emeleti lakás + északi/déli kovácsoltvas erkély + pincelejárat a Kazamatába)
  4. **Budavári Palota Szárny** (`Z=0` Szent István-terem Zsolnay kandallóval + `Z=+140` Korinthoszi Oszlopos Loggia, belső + külső Stöckl-lépcsővel)
  5. **Budavári Kazamata** (`Z=-128` föld alatti téglaboltozat 3×16 fokos lépcsőfeljáróval)
- **Támogatott Játékmódok (5/5):** `DM` (16 spawn), `TDM` (20 spawn), `SD` (20 spawn + Bomba A & B + `bombtrigger`), `CTF` (20 spawn + `allied_flag` & `axis_flag`), `HQ` (5 rádióhelyszín `level.radio[0..4]` a `mp_budavar.gsc`-ben).

---

## 2. CoD2 Radiant „Lego-Szintű” Mérnöki Szabályok (Mind a 6 Szektorban Teljesítve)

- **Structural vs. Detail:** Fő záró falak/födémek = `structural` (`contentFlags = 0`), minden mikro-architektúra (párkányok, lábazatok, ablakkeretek, zsalugáterek, járdaszegélyek, lépcsők, pillérek, vízköpők, erkélyrácsok, szobrok, törmelék) = `detail` (`contentFlags = 134217728`).
- **Zero Z-Fighting & Caulk:** Minden érintkező, nem látható hátlap `caulk`; **0 koplanáris átfedés** mind a 7 szektorban (0–6).
- **CoD2 Játékos-Metrikák:** Játékos befoglaló `32×32×72u`; guggoló fedezék `~42–44u`; max lépcsőfok `16u` (mindenhol `8u` emelkedés / `11–16u` belépő + `2u` orr); ajtók min. `56×88u` (ténylegesen `96–128u × 96–104u`).

| Szektor | Modul | Structural (`0`) | Detail (`134217728`) | Összes Brush | Z-Fight |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **0** | `budavar_world_builder.py` + `sector0_budapest_3d_surroundings.py` (Skybox, 4-rétegű 3D Budapest, Duna & 3 híd, `R=4250` horizont) | 22 | 599 | **621** | **0** |
| **1** | `sector1_tarnok_detail.py` (Tárnok u. Hub, Polgárház, Nyugati házsor, 3D asztalok) | 111 | 1 517 | **1 628** | **0** |
| **2** | `sector2_halaszbastya_detail.py` (Halászbástya, Schulek-lépcső, Árkádok, Főtorony, Szt. István) | 40 | 1 270 | **1 310** | **0** |
| **3** | `sector3_matyas_detail.py` (Mátyás-templom, Mária-kapu, 12 támpillér, 3D padsorok & csillárok, Oratórium, Torony) | 28 | 552 | **580** | **0** |
| **4** | `sector4_rampart_habsburg_detail.py` (Dunai Bástyasétány, Turul-terasz, Habsburg-kapu & 3D kovácsoltvas kapu) | 8 | 376 | **384** | **0** |
| **5** | `sector5_palota_hunyadi_detail.py` (Hunyadi-udvar, Mátyás kútja, Oroszlános-kapu, 3D Flak 88, Palota & Kupola) | 20 | 739 | **759** | **0** |
| **6** | `sector6_kazamata_detail.py` (Budavári Kazamata boltozat, tölgyfa dúcolás, 3D fali lámpák, 3×16 fokos lépcső) | 9 | 258 | **267** | **0** |
| **ÖSSZ.** | **`mp_budavar.map` (`51 000` sor)** | **238** | **5 311 (`95,7%`)** | **5 549** | **0** |

---

## 3. Archívum Könyvtárstruktúrája

- `build_ready/zzz_mp_budavar.iwd` — Közvetlenül a `Call of Duty 2/main/` mappába másolható kész pályacsomag (`5.32 MB`, `88` fájl).
- `map_source/mp_budavar.map` — CoD2 Radiant `iwmap 4` forrásfájl (`51 000` sor).
- `docs_and_previews/`
  - `mp_budavar_terv.md` — Eredeti tervezési dokumentum, térképi koordináták, művészeti/textúra kutatás.
  - `mp_budavar_kesz.md` — Befejezési összefoglaló, 7-szektoros statisztika, QA audit.
  - `LESSONS_LEARNED_COD2_13.md` — Minden CoD2 1.3 fordítási, textúra- és látképrendszeri tanulság (`1–10.` szabály).
  - `budavar_blueprint.html` — Interaktív 2D taktikai alaprajz.
  - `budavar_3d_preview.html` — Önálló 3D WebGL pályabejáró (`1 021 KB`, `40` beágyazott WebP textúrával, valós backface-cullinggal, `10` kameranézet, `WASD`/`Q`/`E`/`1–0`/`R` irányítás, `88 896` vertex / `43 984` háromszög, `±4050` külső 3D-s körpanoráma-repülés).
- `tools/`
  - `budavar_world_builder.py` — Fő pályafordító (összeállítja mind a 7 szektort, legenerálja a `.map`, `.d3dbsp`, `.gsc`, `_fx.gsc`, `.arena`, `.sun`, `.csv`, `mp_budavar_scene.json` és `zzz_mp_budavar.iwd` fájlokat).
  - `sector0_budapest_3d_surroundings.py` — A `±4608` 4-rétegű 3D-s külső budapesti környezet (Várhegy, Víziváros, Duna + 3 híd, Országház, Bazilika, Gellért-hegy/Citadella, Budai-hegyek, `R=4250` hengeres horizont) építője.
  - `d3dbsp_compiler.py` — Natív CoD2 1.3 `IBSP v4` fordító (100% CW `LUMP_DRAWINDICES`, 4-csatornás DX9/DX7 többoldalas raytraced napfény lightmap, `49 989` pontos `LightGrid`, `resolve_material()` szigorú külső-shader tiltás, 3D prop-építők, pontos `dP/du`/`dP/dv` tangent/binormal, KD-fa ütközés, `iwmap 4` export).
  - `sector1_tarnok_detail.py` … `sector6_kazamata_detail.py` — A játéktér 6 szektorának moduláris Lego-geometria kódja (Zero SP-only `misc_model`).
  - `iwi_material_builder.py` — **41** egyedi, Sobel + napfény relief-baked `DXT5 IWi v5` (teljes mip-lánc) + bináris `phong_replace` material fordító (`96px` ciklikusan összemosott + égbe oldott horizontpanorámákkal, `samplerState=0x30` clamppel, kétoldalas `cull_none` zászlóval, gyári CoD2 1.3 `infoParms` `SURF_*` hangzásbitekkel).
  - `pack_web_scene_b64.py` — Szinkronizálja a `web_preview/mp_budavar_scene.json` geometriát és a `40` db WebP textúrát a `budavar_3d_preview.html` fájlba.
  - `cod2_qa_audit.py` — Teljes körű automatizált QA/UX/UI/textúra (`Image_LoadDxtc` + Pillow `bcn` + zero external brush shader gate)/CW-winding/LightGrid/Z-fight/Core-MP XModel/spawn/runtime auditor.
  - `verify_cod2_engine.cpp` — Visszafejtett CoD2 1.3 `CM_LoadMapFromBsp` + `R_LoadWorldInternal` C++ bináris validátor forráskódja.
- `iwd_staging/` — A `.iwd` csomag kibontott fájljai (`maps/mp/*`, `mp/mp_budavar.arena`, `sun/mp_budavar.sun`, **41 db** `materials/*`, **41 db** `images/*.iwi`).
- `web_preview/` — `mp_budavar_scene.json` és a WebGL előnézet `40` db egyedi JPG textúra-forrása.
- `reference_data/` — Gyári CoD2 1.3 asset listák (`cod2_lists/materials.json`, `xmodel_list.json`, `fx_files.json`, `sun_presets.json`), visszafejtett CoD2 motorforrások (`r_bsp_load_obj.cpp`, `cm_load_obj.cpp`, `com_bsp_load_obj.cpp`, `lump.h`, `iwi_spec.cpp`), gyári GSC minták (`gsc_samples/`), gyári bináris material/IWi minták (`mat_samples/`), `budavar_asset_palette.json`, valamint a begyűjtött archív/valós budavári referenciafotók (`images/ref_01..06`).
- `art_and_textures_src/` — Minden elkészült concept art, töltőképernyő, textúra-mintalap, seamless építészeti forrástextúra, 1943-as magyar plakát, utcatábla, zászló és 360°-os budapesti panorámakép (JPG).

---

## 4. v1.1 → v1.3 Motor-, Textúra- és Környezetjavítások (CoD2 1.3 In-Game Tesztek Alapján)

1. **Zero Számozott (`$default` / IW `case`) Textúra (`v1.3`):** Minden olyan külső shader-név, amelyhez nem mellékelünk `.gdf`/bináris `.iwi`-t, számkockás placeholderként jelenik meg a kliensben. A **mind a 47** korábbi gyári brush-anyag ki lett cserélve **41 saját fejlesztésű, Sobel + napfény relief-baked `DXT5 IWi v5` + bináris `phong_replace` materiállal** (`iwi_material_builder.py` + `resolve_material()`). Brushokon kizárólag a 41 egyedi `budavar_*`/`loadscreen`, valamint a `sky_toujane` és láthatatlan tool-shaderek (`caulk`, `clip*`, `nodraw`) szerepelnek (`0` külső textúra).
2. **Zero SP-only `misc_model` (`v1.3`):** Mind a **10** egyjátékos/hiányzó `misc_model` típus lecserélve kizárólag Core-MP (`VERIFIED_CORE_MP_XMODELS`) modellre (**26 db**) vagy egyedi Zero-Z-Fight 3D `detail`-brush szerkezetre (csillárok, templomi padok, asztalok/székek, kovácsoltvas kapu, Flak 88 üteg, fali lámpások).
3. **4-Rétegű 360°-os 3D Budapesti Környezet (`v1.3`):** A lapos alap és 4 szögletes lap helyett `±4608` unitig kiterjedő 3D dioráma (`sector0_budapest_3d_surroundings.py`): Várhegy-sziklafalak, Várkert Bazár, Sikló, Nagy-Rondella, Víziváros, Duna kőrakpartokkal, Széchenyi Lánchíd (4 pilon + catenary acélkábelek), Margit híd & sziget, 1943-as Erzsébet-híd, 3D Országház, Bazilika, Dunakorzó, 3D Gellért-hegy & 1943-as Citadella, 3 rétegű Budai-hegység & János-hegyi kilátó, `96px`-es ciklikusan összemosott + égbe oldott `R=4250` 16-szögű horizontgyűrű és `setExpFog(0.000050, 0.75, 0.84, 0.95, 0)`.
4. **Átlátszó padlók és falak javítva (`100% CW` + `LoadMap` méretkorlát):** Az összes **43 984** háromszög óramutató járásával megegyező (`CW`), a `LUMP_LEAFBRUSHES` valós kétágú KD-fa partícionálást kap (`CMod_PartionLeafBrushes_r`), és minden felület `LIGHTMAP_NONE (31)` csak `sky_*` shaderekre korlátozódik (`budavar_danube_water` is kap lightmap-et).
5. **Teljes `LightGrid` (`49 989` pont, 4 paletta), pontos `dP/du`/`dP/dv` és gyári BSP-szerkezet:** `indexCount <= 28 000 < 32 767`, `Leaf 0` nullázott sentinel + `Leaf 1` void, üres `LUMP_CULLGROUPS`, `samplerState=0x30` clampelt plakátok/utcatáblák/horizont, kétoldalas `cull_none` zászló és `infoParms` `SURF_*` hangzásbitek.

---

## 5. Folytatás Másik Chatben — Gyors Újrafordítás & Validáció

```bash
# 1. C++ CoD2 1.3 Engine Oracle lefordítása
g++ -O2 tools/verify_cod2_engine.cpp -o tools/verify_cod2_engine

# 2. Egyedi IWi v5 + bináris materialok + horizontpanorámák legenerálása
/usr/bin/python3 tools/iwi_material_builder.py

# 3. Teljes pálya (.map + .d3dbsp + .gsc + .iwd + scene.json) újrafordítása
/usr/bin/python3 tools/budavar_world_builder.py

# 4. 3D WebGL előnézet szinkronizálása (40 WebP textúrával)
/usr/bin/python3 tools/pack_web_scene_b64.py

# 5. Teljes körű QA, Image_LoadDxtc/bcn textúra, Core-MP XModel, CW, LightGrid & Z-fight audit
/usr/bin/python3 tools/cod2_qa_audit.py
```

**Jelenlegi validált állapot (v1.3):**
- `[ORACLE PASS]` CoD2 1.3 `CM_LoadMapFromBsp` + `R_LoadWorldInternal`
- `IWD: 5.32 MB (88 files)` | `Materials: 45/1224 (41 custom IWi v5, 0 external brush mats)` | `Lightmap pages: 2/31 (8 192 KB)` | `LightGrid: 49 989 pts (4 colors)` | `Planes: 78/65536` | `Collision Brushes: 1490/16384 (Submodels: 5)` | `Surfaces: 68` | `Vertices: 88 896/524288` | `Triangles: 43 984 (100% CW, 0 degenerate)` | `Static XModels: 26/65535 (100% Core-MP)` | `Server GEntities: 83/1024`
- `Z-Fights: 0` | `CCW Triangles: 0` | `Texture/IWi v5 Errors: 0` | `76 Spawns + 5 HQ Radios + 2 Flags + 13 Doorways: 0 Issues` | `WebGL Backface-Culled 10/10 Camera Presets Clear (1 021 KB, 40 textures)`
