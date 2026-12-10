# `mp_budavar` (Call of Duty 2 v1.3) — Teljes Projekt & Specifikációs Átadási Csomag

Ez az archívum tartalmazza a **`mp_budavar` („Budai Vár & Halászbástya, 1943–45”)** Call of Duty 2 (Patch 1.3) többjátékos pálya **teljes forráskódját, specifikációit, internetes/archív mintaképeit, 16 egyedi `DXT5 IWi v5` textúráját és bináris materialját, gyári CoD2 1.3 referencia-adatbázisait, visszafejtett C++ engine validátorát, szerkeszthető `iwmap 4` `.map` forrását, közvetlenül játszható `.iwd` csomagját és az interaktív 3D WebGL előnézetét**.

---

## 1. Felhasználói Specifikáció & Megvalósított Követelmények

- **Célplatform:** Call of Duty 2 **Patch 1.3** (`IBSP v4`, `.iwd` csomag, `Call of Duty 2/main/zzz_mp_budavar.iwd`).
- **Téma & Helyszín:** Budai Vár és Halászbástya egyetlen összefüggő, játszható többjátékos térképen (`mp_budavar`).
- **Időjárás & 360° Panoráma:** Ragyogó nyári napos idő (`sky_toujane`, `sun/mp_budavar.sun`, 2×4 MB többoldalas raytraced napfény-lightmap). A pályahatárokon túl valósághű, 1943-as korhű budapesti körpanoráma:
  - **Kelet:** Duna (3D vízfelület + Lánchíd kőpilon), Széchenyi Lánchíd, Országház, Szent István-bazilika.
  - **Észak:** Víziváros, Margit híd, Margit-sziget.
  - **Dél:** Gellért-hegy és az 1943-as Habsburg Citadella (az 1947-es Szabadság-szobor nélkül).
  - **Nyugat:** Krisztinaváros, Vérmező, Budai-hegység (János-hegyi Erzsébet-kilátó).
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
| **0** | `budavar_world_builder.py` (Skybox, 360° panoráma, Duna, plateau) | 23 | 0 | 23 | 0 |
| **1** | `sector1_tarnok_detail.py` (Tárnok u. Hub, Polgárház, Nyugati házsor) | 111 | 1 512 | 1 623 | 0 |
| **2** | `sector2_halaszbastya_detail.py` (Halászbástya, Schulek-lépcső, Árkádok, Főtorony, Szt. István) | 40 | 1 228 | 1 268 | 0 |
| **3** | `sector3_matyas_detail.py` (Mátyás-templom, Mária-kapu, 12 támpillér, Oratórium, Harangtorony) | 28 | 527 | 555 | 0 |
| **4** | `sector4_rampart_habsburg_detail.py` (Dunai Bástyasétány, Turul-terasz, Habsburg-kapu & kerítés) | 8 | 368 | 376 | 0 |
| **5** | `sector5_palota_hunyadi_detail.py` (Hunyadi-udvar, Mátyás kútja, Oroszlános-kapu, Palota & Kupola) | 20 | 709 | 729 | 0 |
| **6** | `sector6_kazamata_detail.py` (Budavári Kazamata boltozat, tölgyfa dúcolás, 3×16 fokos lépcső) | 9 | 249 | 258 | 0 |
| **ÖSSZ.** | **`mp_budavar.map` (`44 532` sor)** | **239** | **4 593 (`95,1%`)** | **4 832** | **0** |

---

## 3. Archívum Könyvtárstruktúrája

- `build_ready/zzz_mp_budavar.iwd` — Közvetlenül a `Call of Duty 2/main/` mappába másolható kész pályacsomag (`3.73 MB`, 38 fájl).
- `map_source/mp_budavar.map` — CoD2 Radiant `iwmap 4` forrásfájl (`44 532` sor).
- `docs_and_previews/`
  - `mp_budavar_terv.md` — Eredeti tervezési dokumentum, térképi koordináták, művészeti/textúra kutatás.
  - `mp_budavar_kesz.md` — Befejezési összefoglaló, 6-szektoros statisztika, QA audit.
  - `budavar_blueprint.html` — Interaktív 2D taktikai alaprajz.
  - `budavar_3d_preview.html` — Önálló 3D WebGL pályabejáró (`765 KB`, valós backface-cullinggal, 10 kameranézet, `WASD`/`Q`/`E`/`1–0`/`R` irányítás, `75 774` vertex / `37 690` háromszög).
- `tools/`
  - `budavar_world_builder.py` — Fő pályafordító (összeállítja mind a 6 szektort, legenerálja a `.map`, `.d3dbsp`, `.gsc`, `_fx.gsc`, `.arena`, `.sun`, `.csv`, `mp_budavar_scene.json` és `zzz_mp_budavar.iwd` fájlokat).
  - `d3dbsp_compiler.py` — Natív CoD2 1.3 `IBSP v4` fordító (100% CW `LUMP_DRAWINDICES`, 4-csatornás DX9/DX7 többoldalas raytraced napfény lightmap, 49 989 pontos `LightGrid`, pontos `dP/du`/`dP/dv` tangent/binormal, KD-fa ütközés, `iwmap 4` export).
  - `sector1_tarnok_detail.py` … `sector6_kazamata_detail.py` — A 6 szektor moduláris Lego-geometria kódja.
  - `iwi_material_builder.py` — Egyedi `DXT5 IWi v5` (teljes mip-lánc) + bináris CoD2 material fordító (`samplerState=0x30` clamp, kétoldalas `cull_none` zászló, gyári CoD2 1.3 `infoParms` `SURF_*` hangzásbitek).
  - `pack_web_scene_b64.py` — Szinkronizálja a `web_preview/mp_budavar_scene.json` geometriát a `budavar_3d_preview.html` fájlba.
  - `cod2_qa_audit.py` — Teljes körű automatizált QA/UX/UI/textúra/CW-winding/LightGrid/Z-fight/spawn/runtime auditor.
  - `verify_cod2_engine.cpp` — Visszafejtett CoD2 1.3 `CM_LoadMapFromBsp` + `R_LoadWorldInternal` C++ bináris validátor forráskódja.
- `iwd_staging/` — A `.iwd` csomag kibontott fájljai (`maps/mp/*`, `mp/mp_budavar.arena`, `sun/mp_budavar.sun`, 16 db `materials/*`, 16 db `images/*.iwi`).
- `web_preview/` — `mp_budavar_scene.json` és a WebGL előnézet textúra-forrásai.
- `reference_data/` — Gyári CoD2 1.3 asset listák (`cod2_lists/materials.json`, `xmodel_list.json`, `fx_files.json`, `sun_presets.json`), visszafejtett CoD2 motorforrások (`r_bsp_load_obj.cpp`, `cm_load_obj.cpp`, `com_bsp_load_obj.cpp`, `lump.h`, `iwi_spec.cpp`), gyári GSC minták (`gsc_samples/`), gyári bináris material/IWi minták (`mat_samples/`), `budavar_asset_palette.json`, valamint a begyűjtött archív/valós budavári referenciafotók (`images/ref_01..06`).
- `art_and_textures_src/` — Minden elkészült concept art, töltőképernyő, textúra-mintalap, seamless építészeti forrástextúra, 1943-as magyar plakát, utcatábla, zászló és 360°-os budapesti panorámakép (JPG).

---

## 4. v1.1 Motor- és Textúrajavítások (CoD2 1.3 In-Game Teszt Alapján)

1. **Átlátszó padlók és falak fő oka javítva (`CCW` → `100% CW` háromszög-körüljárás):** A CoD2 1.3 `IBSP v4` `LUMP_DRAWINDICES` óramutató járásával megegyező (`CW`) körüljárást vár el `mtlCullFace = Back` (`0x8000`) mellett. Az összes `37 690` háromszög át lett fordítva `100% CW`-re (C++ oracle és Python QA audit által ellenőrizve).
2. **Érvényes lightmap minden `phong_replace` felületen:** A `LIGHTMAP_NONE (31)` kizárólag `sky_*` és `water_*` felületekre korlátozódik; a 4 budapesti körpanoráma, a Lánchíd-pilon, a völgyfüvesítés és a Mátyás-templom ólomüveg ablakai valódi, napfényesen beégetett lightmap-csempét kapnak (DX9 és DX7 kompatibilis).
3. **Pontos `dP/du` tangent / `dP/dv` binormal & 4-csatornás DX9/DX7 lightmap radiosity:** Az invertált binormál javítva és a 4 irány-báziscsatorna egységesítve (megszűnt a kifakult `A=255` bázishiba).
4. **Teljes CoD2 `IBSP v4` `LightGrid` generátor (`49 989` mérőpont, 4 paletta):** Megszünteti a hiányzó fényrács miatti hibás/szivárványos megvilágítást a játékosokon, fegyvereken és a 47 db `misc_model` elemen.
5. **Tömör kovácsoltvas (`v_ironfence01` → `duhoc_metal_bunkertrim`) & `samplerState=0x30` clamp:** A vékony 3D erkélyrácsok, Habsburg-kapu rudak, keresztek és esőcsatornák az alfa-lyukas kerítéstextúra helyett tömör, sötét gyári fémtextúrát kaptak; a plakátok, utcatáblák, zászlók (kétoldalas `cull_none`) és panorámák `0x30` (Clamp U/V) mintavételezéssel és pontos CoD2 `infoParms` hangzásbitekkel fordulnak.
6. **Gyári `mp_toujane` / `mp_burgundy` BSP-struktúra:** `indexCount <= 28 000 < 32 767` (signed `int16` védelem), `Leaf 0` nullázott sentinel + `Leaf 1` void, üres `LUMP_CULLGROUPS` (`cullGroupCount = 0`), 8 bájtos `LUMP_VISIBILITY` sorhossz.

---

## 5. Folytatás Másik Chatben — Gyors Újrafordítás & Validáció

```bash
# 1. C++ CoD2 1.3 Engine Oracle lefordítása
g++ -O2 tools/verify_cod2_engine.cpp -o tools/verify_cod2_engine

# 2. Teljes pálya (.map + .d3dbsp + .gsc + .iwd + scene.json) újrafordítása
/usr/bin/python3 tools/budavar_world_builder.py

# 3. 3D WebGL előnézet szinkronizálása
/usr/bin/python3 tools/pack_web_scene_b64.py

# 4. Teljes körű QA, CW-winding, LightGrid, Z-fighting, textúra, spawn, runtime & UX/UI audit
/usr/bin/python3 tools/cod2_qa_audit.py
```

**Jelenlegi validált állapot (v1.1):**
- `[ORACLE PASS]` CoD2 1.3 `CM_LoadMapFromBsp` + `R_LoadWorldInternal`
- `Materials: 67/1224` | `Lightmap pages: 2/31 (8 192 KB)` | `LightGrid: 49 989 pts (4 colors)` | `Planes: 101/65536` | `Collision Brushes: 1503/16384` | `Surfaces: 85` | `Vertices: 75 774/524288` | `Triangles: 37 690 (100% CW, 0 degenerate)` | `Static XModels: 47/65535` | `Server GEntities: 83/1024`
- `Z-Fights: 0` | `CCW Triangles: 0` | `Texture/IWi v5 Errors: 0` | `76 Spawns + 5 HQ Radios + 2 Flags + 13 Doorways: 0 Issues` | `WebGL Backface-Culled 10/10 Camera Presets Clear`
