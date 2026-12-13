# Call of Duty 2 (Patch 1.3) Custom Map Tervezési Fallpitek és Futást Akadályozó Hibák — Hitelesített Tudásbázis

Ez a tudásbázis az interneten elérhető Call of Duty 2 modding dokumentációk, fórumok, szerverüzemeltetési hibajegyek és nyílt forráskódú reverse-engineering projektek szisztematikus összegyűjtésével, valamint **minden egyes hibaleírás gyári CoD2 1.3 motor-kód elleni hitelesítésével** készült.

---

## 0. Hitelesítési Módszertan, Források és Besorolási Rendszer

A CoD2 pályakészítéssel kapcsolatos 2005–2026 közötti internetes leírások jelentős része keveri a **Quake 3 (`IBSP v46`)**, a **CoD1 / CoD:UO (`IBSP v59`)**, a **Wolfenstein: Enemy Territory**, illetve a **Call of Duty 4 (`IW3` / `IBSP v22`)** szabályait a valódi **Call of Duty 2 (`IW2` / `IBSP v4`, Patch 1.3)** motor működésével. Emiatt minden összegyűjtött hibát elsődleges bináris és dekompilált referenciaforrások alapján ellenőriztünk:

### Elsődleges Hitelesítési Források
1. **`7894752/cod2map`** (https://github.com/7894752/cod2map) — Az eredeti 2005-ös CoD2 Mod Tools `cod2map.exe` fordító mind a 15 gyári MP és 39 SP pályán **bit-azonos** `.d3dbsp` / `.d3dprt` kimenetet adó C forrásrekonstrukciója.
2. **`voron00/CoD2rev_Server`** (https://github.com/voron00/CoD2rev_Server) — A gyári CoD2 Patch 1.3 Linux dedikált szerver (`cod2_lnxded`) teljes C++ dekompilációja (`Com_LoadBsp`, `CM_LoadMapFromBsp`, `G_InitGame`, `G_Spawn`, GSC VM, `com_files.cpp`, `sv_client_mp.cpp`).
3. **`callofduty2x/CoD2x`** (https://github.com/callofduty2x/CoD2x) — A gyári CoD2 1.3 kliens (`CoD2MP_s.exe`, `gfx_d3d_mp_x86_s.dll`, valamint a DWARF-szimbólumos `Call_of_Duty_2_Multiplayer_MAC_1.3.c`) forrás- és szimbólumtáblái.
4. **`opencod2/opencod2`** (https://github.com/opencod2/opencod2) — A CoD2 1.3 `gfx_d3d_mp_x86_s.dll` renderer és a `cod2rad.exe` fényfordító (`lightgrid.c`, `rb_light.c`) C rekonstrukciója.
5. **`skowronmateusz/OpenIW2`** (https://github.com/skowronmateusz/OpenIW2) — A Windows `CoD2MP_s.exe` 1.3 kliens gépi kódú specifikációi (hálózati gamestate, inline brush entitások, `.efx` parser, `soundaliases` CSV betöltő).
6. **`janost/vcod`** (https://github.com/janost/vcod/blob/main/docs/research/cod2-d3dbsp-format.md és `cod2-materials.md`) — A 15 gyári CoD2 MP pálya, a 77 DX9 `.techset` és a 70 DX7 `.techset` teljes bináris cenzusa.
7. **`Grimm1/cod2scripts_stock`**, **`eyza-cod2/zpam3`**, **`ibuddieat/zk_libcod`** (https://github.com/Grimm1/cod2scripts_stock, https://github.com/eyza-cod2/zpam3, https://github.com/ibuddieat/zk_libcod) — Vanilla CoD2 1.3 és kompetitív ligaszerver GSC/motor referenciák, valamint a helyi referenciafájlok ([com_bsp_load_obj.cpp](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/com_bsp_load_obj.cpp), [cm_load_obj.cpp](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/cm_load_obj.cpp), [cm_local.h](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/cm_local.h), [lump.h](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/lump.h), [verify_cod2_engine.cpp](file:///home/antigravity/agasko/cod2-mp-budavar/tools/verify_cod2_engine.cpp)).

### Hitelességi Minősítések
- **`[MOTOR-KÓDDAL IGAZOLT]`**: A retail CoD2 1.3 kliens vagy szerver binárisában konkrét C/C++ feltétellel, memóriakorláttal vagy `Com_Error` / `R_Error` (`ERR_DROP` / `ERR_FATAL`) hívással 100%-ban bizonyított.
- **`[MOD TOOLS / GSC KÓDDAL IGAZOLT]`**: A gyári `cod2map.exe`, `cod2rad.exe` vagy a gyári multiplayer `.gsc` játékmód-szkriptek kódjában bizonyított.
- **`[RÉSZBEN IGAZ / KONTEXTUSFÜGGŐ]`**: Valós hibajelenség, de a közkézen forgó leírások pontatlan okot jelölnek meg, vagy csak meghatározott környezetben (`1.0/1.2` vs. `1.3`, `+set logfile 1`, külső vs. belső `detail` falak) áll fenn.
- **`[TÉVHIT / MÁS MOTORBÓL ÁTVETT MÍTOSZ]`**: Más motorból (Q3, CoD1, RTCW/ET, Source, CoD4) származó téves szabály, amely CoD2 1.3-ban nem igaz — sőt, betartása sokszor *maga* idézi elő a pálya összeomlását.

```mermaid
flowchart TD
    A["Radiant .map & Egyedi Assetek"] --> B["1. Fordítás: cod2map & cod2rad"]
    B -->|"Leak / Portal T-Junction / MAX_MAP_NODES (32767)"| X1["Fordítási Hiba vagy Hibás .d3dbsp"]
    B --> C["2. Csomagolás: .iwd (ZIP Deflate) & FastDL"]
    C -->|"Nagybetűs fájlnév / ZIP64 / Stock GSC felülírás / >8KB CS_SYSTEMINFO"| X2["Linux File Not Found / Végtelen FastDL Loop / Impure Client"]
    C --> D["3. Szerver Betöltés: Com_LoadBsp, CM_LoadMapFromBsp, G_Spawn"]
    D -->|"IBSP != 4 / Degenerált AABB / bad model name / G_Spawn > 1022"| X3["Szerver ERR_DROP Betöltéskor"]
    D --> E["4. Szerver GSC & Gamestate: G_InitGame"]
    E -->|"logfile 1 + undefined / wait-mentes végtelen ciklus / Configstring & 16KB limit"| X4["100% CPU Szerverfagyás / ERR_SCRIPT_DROP / Gamestate Overflow"]
    E --> F["5. Kliens Betöltés & DX7/DX9 Render: R_LoadWorld"]
    F -->|"fileofs < 4 üres lumpon / int16 indexCount > 32767 / IWi != v5 / >1024 Material"| X5["Kliens LoadMap ERR_DROP vagy Heap CTD"]
    F -->|"LIGHTMAP_NONE phong felületen / CCW körüljárás / Hiányzó mp_global_intermission"| X6["Render-idejű ERR_FATAL / Átlátszó Falak / (0,0,0) Fekete Képernyő"]
```

---

## I. Radiant, `cod2map` / `cod2rad` Fordítási és Pályatervezési Fallpitek

### I.1. Klasszikus BSP Pályaszivárgás (`******* leaked *******`)
- **Hitelesség:** **`[MOD TOOLS / GSC KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet / Tünet:**
  - `cod2map`: `******* leaked *******`, `entity reached from outside -- no filling`, `WROTE BSP LEAKFILE: <map>.lin`.
  - Következmény: Nem íródik ki a `.d3dprt` portálfájl (`if (!leaked) WritePortalFile(tree);`), a `-vis` fázis `LoadPortals: couldn't read <map>.d3dprt` hibával leáll, PVS nélkül az egész pálya egyszerre terheli a hálózatot/renderert, a `cod2rad` égbolt- és `LightGrid`-mintavételezése pedig szétesik.
- **Motor-igazolás:** `7894752/cod2map/cod2src/bsp.c:124-135` (`EmitWorldBSP`), `portals.c:1866-1915` (`FloodEntities`), `leakfile.c:23-85`. A `FloodEntities` minden belső entitás `origin + (0, 0, 1.0f)` pontjából elindítja a portál-áradást; ha bármely résen át elérhető a `tree->outside_node`, a pálya szivárog.
- **Megoldás:** A külső határoló héj (padló alatti zárófödém, külső falak, skybox tető) **100%-ban rácson (`grid`) záródó `structural` brushokból** álljon. Radiantban a *File -> Pointfile* (`.lin`) piros vonala pontosan megmutatja a rést.

### I.2. A „`.lin` Fájl Nélküli Leak” Rejtély (`no entities in open -- no filling`)
- **Hitelesség:** **`[MOD TOOLS / GSC KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet / Tünet:** A `cod2map` kiírja a `******* leaked *******` hibát, de **nem hoz létre `.lin` pointfile-t**, így Radiantban látszólag lehetetlen megtalálni a hibát.
- **Motor-igazolás:** `7894752/cod2map/cod2src/portals.c:1881-1907` és `leakfile.c:29`. A `FloodEntities()` explicit átugorja a pontosan `(0, 0, 0)` koordinátájú entitásokat (`if (origin[0] == 0.0 && origin[1] == 0.0 && origin[2] == 0.0) continue;`), a többinél pedig `origin[2] += 1.0f` eltolással keresi a BSP-levelet. Ha a pályán egyetlen teszt-entitás van és az `(0,0,0)`-n áll, vagy minden entitás `origin + (0,0,1)` pontja `structural` tömör brushba esik, akkor `inside == 0` ÉS `outside_node.occupied == 0` — a fordító `leaked`-et jelent, de a `LeakFile()` azonnal visszatér fájlírás nélkül!
- **Megoldás:** Soha ne hagyd az egyetlen entitást `(0, 0, 0)`-n, és ügyelj rá, hogy a spawnpontok/fények ne érjenek bele `structural` falba vagy padlóba.

### I.3. `Detail` / `Translucent` Brushok, `Terrain` Patchek és a „Caulk a Detail Mögé” Szabály
- **Hitelesség:** **`[RÉSZBEN IGAZ / KONTEXTUSFÜGGŐ]`**
- **Pontos hibaüzenet / Tünet:** Vizualitásában teljesen zárt pálya `******* leaked *******` hibát dob, vagy `Backwards tree volume. This usually means there are no structural brushes.` / `no cells in map`.
- **Motor-igazolás:** `7894752/cod2map/cod2src/map.c:56-108` (`SetBrushContents`) és `bsp.c:103-145`:
  1. **`Detail` brushok (`CONTENTS_DETAIL = 0x08000000`)**: Csak a leak-teszt *utáni* `FilterDetailBrushesIntoBspTree` lépésben kerülnek a fába — **soha nem zárják a voidot**.
  2. **Átlátszó brushok (`CONTENTS_TRANSLUCENT = 0x20000000` — üveg, víz, drótkerítés, decal)**: A `SetBrushContents` automatikusan `detail`-lé minősíti őket (`contentFlags |= CONTENTS_DETAIL`) — **ablaküveg vagy víz soha nem zárja a pályát**.
  3. **Curve patchek és Terrain meshek (`patchDef2` / `mesh`)**: Egyáltalán nem építenek BSP-síkokat, **100%-ban átengedik a voidot**.
  4. **Miért „részben igaz” a fórumos „minden detail mögé `caulk` kell” szabály?**
     - **Külső határon (terep alatt, külső tetők/díszfalak mögött)**: **100%-ban kötelező** egy összefüggő *structural* `caulk` / `sky_*` záróhéj, különben a pálya szivárog.
     - **Zárt belső térben lévő `detail` díszítőelemeknél (oszlopok, párkányok, lépcsők, bútorok)**: Mögéjük *nem* kell külön structural `caulk` fal, viszont a detail brushok **falhoz/padlóhoz simuló, nem látható oldalait** `caulk`-ra kell állítani a koplanáris Z-fighting és a felesleges lightmap-foglalás megelőzésére.

### I.4. A „Lusta Óriás Üreges Skybox Doboz” Anti-Pattern
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Tünet:** Óriási fordítási idő, `cod2rad` `couldn't allocate %.2f MB for the light grid points` memóriakifutás, elmosódott eső/hó tetőmaszkolás (`$outdoor`), leeséskor végtelen zuhanás, alacsony FPS.
- **Motor-igazolás:** Ha a mapper leak-javítás helyett egy hatalmas üreges `sky_*` dobozt húz a pálya **alá** is: (1) a padló alatti üres tér tele lesz felesleges BSP-portálokkal és `32×32×64`-es `LightGrid` pontokkal (`opencod2/cod2rad/src/lightgrid.c`); (2) az `R_RegisterOutdoorImage` (`janost/vcod` `cod2-materials.md` §9) egy fix `512×512` pixeles magasságtérképet feszít ki a pálya XY befoglaló téglalapjára, így a feleslegesen túllógó geometria lerontja a csapadék-ütközés felbontását.
- **Megoldás:** A pálya alját közvetlenül a járószint/terep alatt zárd le `structural` `caulk` födémmel; a pályán túli 3D látképet (diorámát) `detail` + `non-colliding` flaggel építsd, a `LightGrid`-et pedig szűkítsd a játszható harctérre.

### I.5. Cella-Portál (`portal` / `portal_nodraw`) Hibák és a Végzetes `portal t-junction`
- **Hitelesség:** **`[MOD TOOLS / GSC KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:**
  - `WARNING: portal at (...) has the same cell on both sides, portal ignored` + `WROTE PORTAL LEAKFILE: <map>.lin`
  - **`WARNING: portal at (...) sees into two cells (aka portal t-junction)` -> `aborting due to %i bad portals`** (fatális `Com_Error` leállás!)
- **Motor-igazolás:** `7894752/cod2map/cod2src/portals.c:588-825, 1388-1418`. Egy DPVS portál-brushnak pontosan 1 oldalán lehet `portal`, a másik 5 oldalán `portal_nodraw` kell legyen. Ha egyetlen `portal` brusht végighúznak egy elválasztó fal T-csomópontján (úgy, hogy egyik oldalán 1 szoba, a másikon 2 külön lezárt cella van), a `GetLeafBrushes` végzetes `portal t-junction` hibával megszakítja a fordítást.

### I.6. Nem-Konvex Brushok, Microbrushok (`BrushVolume < 1.0`) és Koplanáris Túlcsordulás
- **Hitelesség:** **`[MOD TOOLS / GSC KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenetek:**
  - `FloatPlane: bad normal` / `degenerate plane` / `mirrored plane` (`map.c:130-241`)
  - `WARNING: node without a volume` / `couldn't determine plane for portal` (`portals.c:1299, 1789`)
  - `MAX_COINCIDENT_WINDINGS (%i) exceeded. Too many polys overlap at %g %g %g.` (`tris_coalesce.c`) / `code bug: triangulation failed!` (`tris_tesselate.c`)
- **Motor-igazolás:** A BSP brush síkok metszete, így csak **konvex** lehet; a konkávra rángatott vertexű brushokat a `BrushToPoints` (`brush.c:1220`) csendben eldobja vagy csonkolja. A `SnapPlaneIntersection` `0.25` egységre kerekíti a csúcsokat (`cod2map.h:99`), a `SplitBrush` (`brush.c:534`) pedig **`BrushVolume(b) < 1.0` alatt megsemmisíti a brush-darabot** — ha ez egy vékony `structural` fal volt, váratlan leaket vagy 0 térfogatú BSP-levelet okoz!
- **Megoldás:***Vertex Edit* helyett *Clipper* eszközt használj, `structural` brushok vastagsága legyen `>= 8` egység egész rácson, és tarts fenn **0 koplanáris Z-fightot**.

### I.7. Rejtett `cod2map` Bug: A Radiant `Non-Colliding` Flag Hatástalan `solid` Curve / Terrain Patcheken!
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Tünet & Hibaüzenetek:**
  1. Radiantban `Non-Colliding`-ra jelölt ívelt boltív/ponyva/terep (`patchDef2`) játékban **mégis láthatatlan falként megfogja a játékost és a lövedékeket**!
  2. Fejjel lefelé álló terrain patchen a játékos felülről átesik, alulról viszont beszorul.
  3. Túl nagy egybefüggő terrainnél: `terrain mesh exceeded maximum lightmap splits (%i > 32)` vagy `ParsePatch: bad size %i x %i` (`> 32×32`).
- **Motor-igazolás:** `7894752/cod2map/cod2src/patch.c:461-469` és `collision.c:1202`! Brushoknál a `SetBrushContents` a `CONTENTS_NONCOLLIDING (0x4)` láttán kihagyja a brusht a Lump 6-ból. Patcheknél viszont a `ParsePatch` csak bitenkénti VAGY művelettel hozzáteszi a `0x4`-et a material `0x1` (`CONTENTS_SOLID`) bitjéhez (`0x5`), a `CollisionAddTriangle` pedig **csak `if (!ds->surfaceFlags)` (`== 0`) esetén hagyja ki az ütközést** — így a `0x1` bit megmarad a Lump 29–34 AABB-fában! A `CM_TraceThroughAabbTree_r` pedig egyoldalas (`+normal` irányból ütközik).
- **Megoldás:** Nem-ütköző patchhez `nonsolid` (`contentFlags == 0`) materialt kell használni; nagy terepet több `<= 15×15`-ös terrain patchre kell bontani helyes (`+Z`) normálissal.

### I.8. Óriáspálya `32,767` BSP Node Limit és a `DEFAULT_BLOCK_SIZE = 1024` Csapda
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:**
  - `cod2map`: `numnodes is %d, exceeds limit of 32767. Blocksize is a possible cause, try increasing it (0 will set it as large as possible). Also, you might try making geometry detail.` (`bspfile.c:802`)
  - Runtime: `CMod_LoadNodes: children exceeded` ([cm_load_obj.cpp:1009-1012](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/cm_load_obj.cpp#L1009-L1012)) vagy `Leaf with too many portals` (`> 128`, `vis.c:559`).
- **Motor-igazolás:** A `cNode_t::children[2]` előjeles **`int16_t`** ([cm_local.h:105](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/cm_local.h#L105)), ahol a negatív értékek a leveleket indexelik (`-(leaf + 1)`), ezért a motor maximum `32,767` BSP csomópontot és `32,768` levelet tud megcímezni. A `cod2map` alapértelmezésben `1024×1024` egységes rácsonként automatikusan felszeleteli a világot (`blocksize`).
- **Megoldás:** Minden díszítő geometriát állíts `detail`-re, nagy kiterjedésű pályánál pedig használd a `-blocksize 0` kapcsolót.

### I.9. `origin` Brush Fordítási Hibák
- **Hitelesség:** **`[MOD TOOLS / GSC KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** `Map %s, Entity %i, Brush 0, Origin %f %f %f: Model is an origin brush only` (`map.c:997`, fatális hiba) és `Entity 0, Brush %i: origin brushes not allowed in world` (`map.c:607`).
- **Megoldás:** `origin` tool-brusht soha ne hagyj `worldspawn`-ban vagy önmagában; mindig legalább egy valódi brushsal együtt csoportosítsd `script_brushmodel` vagy `trigger_*` entitásba.

### I.10. Singleplayer vs. Multiplayer PVS (`LUMP_VISIBILITY`) Inkompatibilitás
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** Singleplayerben `ERR_DROP: In single player, do not compile the bsp with visibility` ([cm_load_obj.cpp:1325](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/cm_load_obj.cpp#L1325)). Ha pedig a Lump 36 hossza `1..7` bájt közé esik: `len - 8` előjel nélküli alulcsordulás -> azonnali **SIGSEGV memóriahiba** ([cm_load_obj.cpp:1265-1270](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/cm_load_obj.cpp#L1265-L1270))!
- **Megoldás:** MP pályát mindig érvényes PVS-sel (`len == 0` vagy `len == 8 + numClusters * ceil(numClusters / 64) * 8`) fordíts; SP pályánál viszont kötelező a `-novis` (`LUMP_VISIBILITY` `filelen = 0, fileofs >= 320`).

---

## II. `IBSP v4` (`.d3dbsp`) Bináris Betöltési, Ütközési és Render Végzetes Hibák

### II.1. `EXE_ERR_WRONG_MAP_VERSION_NUM` (`IBSP v4` vs. CoD1 `v59` / CoD4 `v22`)
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** `EXE_ERR_WRONG_MAP_VERSION_NUM\x15maps/mp/<map>.d3dbsp` vagy `< 320` bájtos fájlnál `EXE_ERR_COULDNT_LOAD\x15...`.
- **Motor-igazolás:** [com_bsp_load_obj.cpp:113-137](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/com_bsp_load_obj.cpp#L113-L137). A CoD2 kizárólag `magic = "IBSP"`, `version = 4`, 39 lumpos, `{ uint32 filelen; uint32 fileofs; }` (hossz ELŐBB, offset UTÁNA — fordítva, mint Quake 3-ban!) fejlécű `.d3dbsp` fájlt fogad el.

### II.2. `LoadMap: funny lump offset in %s` — Az Üres Lump `(0, 0)` Kliens-Halálcsapda!
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** `\x15LoadMap: funny lump offset in maps/mp/<map>.d3dbsp` (minden Windows és Mac CoD2 1.3 kliensen, **miközben a `cod2_lnxded` dedikált szerver hiba nélkül betölti a pályát!**).
- **Motor-igazolás:** A szerver [`Com_ValidateBspLumpData`](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/com_bsp_load_obj.cpp#L70) `if (length == 0)` esetén `NULL`-t ad vissza `fileofs` vizsgálata nélkül. A kliens renderer `R_GetLumpElemCount` (`Call_of_Duty_2_Multiplayer_MAC_1.3.c:216341`, 20 különböző lumpra beinline-olva, köztük az üresen hagyható `CULLGROUPS`, `PORTALS`, `OCCLUDERS` lumpokra!) viszont **feltétel nélkül, `filelen == 0` esetén is** lefuttatja:
  ```cpp
  if (lump->fileofs <= 3)
      R_Error(ERR_DROP, "\x15LoadMap: funny lump offset in %s", s_world.name);
  ```
- **Megoldás:** Egyedi BSP-fordítóban SOHA ne írj `(0, 0)`-t üres lumphoz; mind a 39 lump kapja meg a futó, 4 bájtra igazított `cur_ofs` (`>= 320`, `<= fileSize`) offsetet (ahogy a gyári `cod2map` `AddLump` teszi a `bspfile.c:774`-ben).

### II.3. `LoadMap: funny lump size in %s` — Rekordméret ÉS a Rejtett Lightmap Oldalszám-Egyezés
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** Kliensen `\x15LoadMap: funny lump size in %s` / `lump extends past end of file`; szerveren `CM_LoadMap: lump %i has funny size`.
- **Motor-igazolás:** `Call_of_Duty_2_Multiplayer_MAC_1.3.c:216344, 216415-216441`. Két esetben dobja:
  1. Ha bármely lump `filelen` bájtja nem osztható maradék nélkül a rekordmérettel (pl. Lump 1 Lightmap = **`0x400000` (4 MiB)**, Lump 8 DrawVert = **`68` bájt**).
  2. **Rejtett csapda**: Ha a `LUMP_LIGHTBYTES` oldalszáma (`filelen / 0x400000`) nem egyezik meg pontosan a `LUMP_TRIANGLES` felületeken hivatkozott `max(lightmapIndex != 31) + 1` értékkel (`diskLmapCount != origLmapCount`)! Ráadásul ha `lightmapIndex > 31`, az túlírja a veremben lévő `int coupling[31][31]` tömböt!

### II.4. `TriangleSoup.indexCount > 32,767` Előjeles 16-bites (`int16`) Heap-Túlcsordulás (Azonnali CTD)
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Tünet:** A pálya betöltése közben a CoD2 kliens hibaüzenet nélkül azonnal összeomlik az asztalra (Access Violation / Hunk Heap Corruption).
- **Motor-igazolás:** `Call_of_Duty_2_Multiplayer_MAC_1.3.c:217026-217060`. Bár a `DiskTriangleSoup.indexCount` a fájlspecifikációban `uint16_t`, a kliens memória-allokáló előmenete **`*(signed __int16 *)(soup + 10)` előjeles `int16`-ként** olvassa ki! `32,768..65,535` között az érték **negatívvá** válik, így a `Hunk_AllocInternal` kevesebb memóriát foglal, majd a másoló ciklus `uint16_t`-ként akár `131,070` bájttal túlírja a Hunk puffert! (A gyári `cod2map` `tris.c:3034` ezért vág `MAX_SOUP_INDICES_HARD = 32704` és `MAX_SOUP_VERTS = 5450` határnál.)
- **Megoldás:** Minden `TriangleSoup` felületnél kényszerítsd ki: `indexCount <= 28,000` (`<= 32,767`) és `vertexCount <= 10,000` (`cod2map` gyári érték: `5,450`).

### II.5. `LIGHTMAP_NONE (31)` `phong_replace` Felületen — Render-Idejű `ERR_FATAL` Időzített Bomba!
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** **`R_Error(ERR_FATAL): Material '%s' tried to use a lightmap but doesn't have one set.`** (teljes kliens-folyamat kilépés!).
- **Motor-igazolás:** `Call_of_Duty_2_Multiplayer_MAC_1.3.c:228703-228715` (`RB_GetCodeTexture`). Szemben a CoD4-gyel (amely már betöltéskor eldobja), a **CoD2 1.3 betöltéskor NEM ellenőrzi ezt** — a pálya látszólag elindul, majd **abban a pillanatban, amikor a játékos kamerája ránéz az érintett felületre**, a pixel shader a `8..11`-es lightmap samplert kéri, és a játék azonnal `ERR_FATAL`-lal összeomlik!
- **Megoldás:** `lightmapIndex = 31` kizárólag `sky_*` (és valódi nem-lightmapelt `water_*` / `unlit`) shaderre adható. Minden `phong_replace` világfelületnek valódi `0..30` lightmap-oldalt kell címeznie!

### II.6. `CCW` vs. `CW` Háromszög-Körüljárás (Átlátszó Falak/Padlók) és DX9 Lightmap Alfa Kifakulás
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Tünet:** (1) Minden fal, padló és tető elölről 100%-ban átlátszó; (2) DX9 módban minden árnyék és belső tér tejfehéren kifakul (miközben DX7 módban jónak látszik).
- **Motor-igazolás:**
  1. A CoD2 `PlaneFromPoints` `CrossProduct(p2 - p0, p1 - p0)` szorzatot használ (`com_math.c:1215`), és minden tömör világ-material `mtlCullFace = 0x8000` (`Back`) D3D9 hátlap-eldobással fut. OpenGL/WebGL `CCW` körüljárás esetén minden előlap eldobásra kerül — a `LUMP_DRAWINDICES`-nek `+normal` felől nézve **100%-ban `CW` (óramutató járásával megegyező)** körüljárásúnak kell lennie!
  2. A 4 MiB-os lightmap oldal három `512×512 A8R8G8B8` textúrájában a DX7 ág (`mac13.c:216773`) csak az RGB átlagot nézi, a DX9 HLSL pixel shader viszont **mind a 4 csatornát (az `A` bájtot is!)** bázissúlyként szorozza össze — ha a 4. bájt `255`-ön marad, a DX9 árnyékok kiégnek!

### II.7. Üres vagy Rendezetlen `LightGrid` — Rikító Szivárványszínű / Sötét Fegyverek és Játékosok
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Tünet:** A játékosok, az első személyű fegyver és a `misc_model` tárgyak piros-zöld-kék-cián-sárga szivárványszínben világítanak, vagy lépésközben feketére villognak.
- **Motor-igazolás:** `opencod2/src/PC/gfx_d3d/rb_light.c:462-665` és `mac13.c:221986-222340` (`RB_GetLightingAtPoint`). Üres Lump 2 (`entryCount == 0`) esetén a motor szándékosan egy **szivárvány debug-bázist** tölt be. Nem-üres Lump 2 esetén bináris keresést futtat `(xyzHighBits, xyzLowBits & 0xFE)` kulcson — ha a tömb nincs szigorúan növekvőbe rendezve, vagy a `low` bájt 1-es bitje nem `0` (`low & 2 != 0`), a bináris keresés elvéti a mintapontokat!

### II.8. `CM_LoadMapFromBsp` és `CMod_PartionLeafBrushes_r` Ütközési K-D Fa Összeomlások
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenetek:** `CMod_PartionLeafBrushes_r: child exceeded` (`> 65535` k-d csomópont egy levélben), `leafBrushCount exceeded` (`> 32767`), `CMod_LoadBrushes: brush has less than 6 sides`, illetve degenerált ütközési fa (`assert(min <= *dist)` / `assert(node->contents)`).
- **Motor-igazolás:** [cm_load_obj.cpp:43-128, 407-652](file:///home/antigravity/agasko/cod2-mp-budavar/reference_data/cm_load_obj.cpp#L407-L652). Minden Lump 6 brush első 6 `dbrushside_t` rekordja kötelezően axiális IEEE-754 `float` határ (`xmin < xmax, ymin < ymax, zmin < zmax`), és a maszkolt `contentFlags & ~(CONTENTS_TRANSLUCENT | CONTENTS_NONCOLLIDING)` értéknek `!= 0`-nak kell lennie!

---

## III. GSC Szkriptelés, Entitások, Játékmódok és Dedicated Server Runtime Blokkolók

### III.1. A 20 Éves Szerver-Rejtély: A `+set logfile 1` Titokban Bekapcsolja a Fatális Betöltési Script-Ellenőrzést!
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet / Tünet:** A custom map a készítő saját gépén (`developer 0`, `logfile 0`) tökéletesen elindul, de **az éles publikus és klán dedikált szerverek 99%-án (`developer 0`, de B3/statisztika miatt `+set logfile 1` vagy `logfile 2`!) betöltéskor azonnal `ERR_DROP` (`script runtime error`) hibával összeomlik**!
- **Motor-igazolás:** `voron00/CoD2rev_Server/src/qcommon/common.cpp:151` és `src/script/scr_vm.cpp:1909`!
  ```cpp
  // common.cpp:151 — logfile != 0 BEKAPCSOLJA a scrVarPub.developer flaget!
  Scr_Settings(
      com_developer->current.integer || com_logfile->current.integer,
      com_developer_script->current.boolean,
      com_developer->current.integer
  );
  // scr_vm.cpp:1909 — Pályabetöltés alatt (1. frame előtt) ez FATÁLIS terminal_error-t okoz!
  if ( scrVarPub.developer && scrVmGlob.loading )
      scrVmPub.terminal_error = true;
  ```
  `developer 0 + logfile 0` mellett a `RuntimeError()` (`scr_parser.cpp:703`) némán elnyeli az `undefined` hibákat (pl. `if (!level.some_mod_var)` -> `cannot cast undefined to bool`, vagy több azonos `targetname`-re hívott `getent()`). Amint azonban `logfile 1` aktív a dedikált szerveren, az 1. szerver-frame előtti bármilyen `undefined` művelet azonnal ledobja a pályát!
- **Megoldás:** Minden pályát kötelező **`+set developer 1 +set developer_script 1 +set logfile 2`** mellett letesztelni mind az 5 játékmódban (`dm`, `tdm`, `sd`, `hq`, `ctf`), és minden külső/mod változót `if (isdefined(x) && ...)` alakban védeni!

### III.2. `wait` Nélküli Végtelen Ciklus (`while(1)`) Pályabetöltéskor = Örök 100% CPU Szerverfagyás!
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:**
  - Betöltés közben (`scrVmGlob.loading == true`): 5 másodpercenként `script runtime warning: potential infinite loop in script.` — **és a dedikált szerver SOHA nem lép tovább, 100% CPU-n örökre befagy!**
  - Játék közben: 5 mp teljes szerverfagyás (`Connection Interrupted`), majd `developer 1`-en `ERR_SCRIPT_DROP`, `developer 0`-n `killing thread`.
- **Motor-igazolás:** `voron00/CoD2rev_Server/src/script/scr_vm.cpp:4433` (`OP_jumpback`). Amíg az első `SV_RunFrame()` le nem zárul (`Scr_SetLoading(false)`), a watchdog nem öli le a szálat, hanem `Scr_ResetTimeout()`-tal a végtelenségig újraindítja az 5000 ms-os számlálót!
- **Megoldás:** Minden ciklus minden lehetséges ágán (a `continue` utasítások előtt is!) legyen legalább `wait 0.05;`.

### III.3. `G_InitGame` Hívási Sorrend és `level.initializing` Precache Zárolás
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** `precacheModel / precacheShader / precacheItem / precacheString / loadFx must be called before any wait statements in the gametype or level script`.
- **Motor-igazolás:** `voron00/CoD2rev_Server/src/game/g_main_mp.cpp:904-1043`. A `G_InitGame` szinkronban futtatja: `<gametype>::main()` -> `maps/mp/<map>::main()` -> `CodeCallback_StartGameType()` -> `level.initializing = qfalse`.
  1. Ha a `<map>.gsc::main()`-ben bármilyen `wait` szerepel a `precache*`/`loadfx` vagy a `game["allies"]` / `game["axis"]` beállítása előtt, a játékmód rossz nemzetiséggel indul, a `wait` utáni `precache*` pedig `ERR_DROP`-pal elszáll!
  2. A `maps\mp\<map>_fx::main()` hívásnak **meg kell előznie** a `maps\mp\_load::main()` hívást (különben a `level._effect = []` felülírhatja a `_load` effektjeit).

### III.4. Hiányzó Játékmód-Spawnok és a Végtelen `AbortLevel()` Szerver-Hurok
- **Hitelesség:** **`[MOD TOOLS / GSC KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet / Tünet:** `Aborting level - gametype '<gt>' is not supported` -> `Restarting to DM gametype...`. Ha `mp_dm_spawn` is hiányzik: **végtelen pályabetöltési hurok (`Awaiting Gamestate...`)**!
- **Motor-igazolás:** `Grimm1/cod2scripts_stock/maps/mp/gametypes/` és `zpam3/.../_callbacksetup.gsc`. Kötelező entitások:
  - DM: `mp_dm_spawn`
  - TDM **és HQ**: `mp_tdm_spawn` (a HQ a TDM spawnpontokat használja!)
  - SD: `mp_sd_spawn_attacker` + `mp_sd_spawn_defender`
  - CTF: `mp_ctf_spawn_allied` + `mp_ctf_spawn_axis`
  *(Pontosítás: a Quake 3-as `"Couldn't find spawnpoint"` C++ `ERR_DROP` CoD2-ben már nem létezik — ha minden spawn foglalt, a `_spawnlogic.gsc` a `spawnpoints[0]`-ra rakja a játékost és telefrageli az ott állót.)*

### III.5. Hiányzó `mp_global_intermission` -> Néma `(0, 0, 0)` Spectator Lock / Fekete Képernyő
- **Hitelesség:** **`[MOD TOOLS / GSC KÓDDAL IGAZOLT]`**
- **Tünet:** A szerver elindul, de minden felcsatlakozó játékos csapatválasztás előtt **fekete képernyőbe / a pálya `(0, 0, 0)` origójában lévő falba szorul**, és nem tud mozogni a nézői kamerával.
- **Motor-igazolás:** `Grimm1/cod2scripts_stock/maps/mp/gametypes/dm.gsc` (`spawnSpectator`). Induláskor semmi sem ellenőrzi az `mp_global_intermission` meglétét, csatlakozáskor viszont hiány esetén a `maps\mp\_utility::error()` normál szerveren (`developer_script 0`) nem csinál semmit, a `self spawn(origin, angles)` kimarad, és a kliens `(0,0,0)`-n ragad!

### III.6. Falba Érő vagy `Detail` Padló Feletti Spawnpontok (`GScr_PlaceSpawnPoint`)
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet / Tünet:** `WARNING: Spawn point entity %i is in solid at (%i, %i, %i)` -> a játékos mozdulatlanul falba szorul, vagy a pálya alatti skybox fenekére zuhan!
- **Motor-igazolás:** `voron00/CoD2rev_Server/src/game/g_scr_main_mp.cpp:5609` (`GScr_PlaceSpawnPoint`). A motor `(-15,-15,0)..(15,15,70)` kapszulával előbb `+128` egységet felfelé, majd `-262144` egységet lefelé trace-el. Ha a spawn `16` egységnél közelebb van falhoz/oszlophoz, `allsolid` ragadást okoz; ha alatta nem-ütköző `detail` padló van, lerántja a spawnt a pálya alá; ha alacsony boltív alatt van, felrakhatja a tetőre!

### III.7. SD `bombtrigger` / `bombzone` és CTF Zászlók `origin` Brush Nélkül = Hatástalaníthatatlan Bomba!
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Tünet:** SD módban az A és B bomba ikonja is a pálya `(0, 0, 0)` középpontján jelenik meg, **az élesített bombát pedig senki sem tudja hatástalanítani (defuse)**!
- **Motor-igazolás:** `skowronmateusz/OpenIW2/docs/spec/entities.md#brush-model-positions` és `sd.gsc`. Az inline `*N` brush-entitások (`trigger_use_touch`) `.origin` mezője közvetlenül a `LUMP_ENTITIES` `"origin"` kulcsát olvassa (amit Radiantban a mellé csoportosított `origin` tool-brush generál lokális koordináta-eltolással), NEM a befoglaló AABB közepét! `origin` brush nélkül a `bombtrigger.origin` `(0,0,0)` marad, és amikor a `sd.gsc` élesítéskor kiadja a `bombtrigger.origin = plantedbomb.origin;` parancsot, a világkoordinátás trigger-geometria dupla eltolással kirepül a pályán kívülre!

### III.8. BSP-be Égetett HQ Rádiók -> A `_gameobjects::main` Kitörli Őket Induláskor!
- **Hitelesség:** **`[MOD TOOLS / GSC KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** `^1Less than 3 entities found with "targetname" "hqradio"` (zPAM-ban `AbortLevel()`, vanilla szerveren 0 pontos végtelen meccs rádiók nélkül).
- **Motor-igazolás:** `hq.gsc` (`Grimm1/cod2scripts_stock` & `eyza-cod2/zpam3`). A `hq.gsc` az `allowed[0] = "tdm"; _gameobjects::main(allowed);` szűrést futtatja le a rádiókeresés **előtt**! Ha a mapper a BSP-be rakja a rádiókat `"script_gameobjectname" "hq"` címkével, a `_gameobjects::main` azonnal törli mindet!
- **Megoldás:** Ahogy a gyári `mp_burgundy.gsc` és `mp_carentan.gsc` teszi, a `level.radio[0..N]` (`>= 5` db) `script_model` entitásokat kizárólag a `maps/mp/<map>.gsc`-ben, `if (getcvar("g_gametype") == "hq")` blokkban szabad létrehozni!

### III.9. `MAX_GAMESTATE_CHARS` (`16,000` Bájt) vs. Patch 1.3 Configstring Rész-Tábla Túlcsordulások (PAM / zPAM / Modok Mellett)
- **Hitelesség:** **`[RÉSZBEN IGAZ / KONTEXTUSFÜGGŐ]`** (verziófüggő) + **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenetek:**
  - CoD2 1.0 / 1.2 klienseken (és `1.0–1.3` multi-protokoll `libcod` szervereken): `ERR_DROP: MAX_GAMESTATE_CHARS exceeded` (`16,000` bájt).
  - Tiszta CoD2 Patch 1.3 szerveren (zPAM / modok + túl sok precache mellett):
    - `ERR_DROP: G_FindConfigstringIndex: overflow (846): <efx>` (**`MAX_EFFECT_NAMES = 64`**)
    - `ERR_DROP: G_FindConfigstringIndex: overflow (1566): <shader>` (**`MAX_SHADERS = 128`**)
    - `ERR_DROP: G_ModelIndex: overflow` (**`MAX_MODELS = 256`**)
    - `ERR_DROP: G_FindConfigstringIndex: overflow (1310): <str>` (**`MAX_LOCALIZED_STRINGS = 256`**)
- **Motor-igazolás:** `OpenIW2/docs/spec/net.md:170`, `CoD2rev_Server/src/game/g_shared.h:10-32, 1229-1261` és `zk_libcod/doc/added_dvars.md`. Patch 1.3-ban (protocol 118) az Infinity Ward `16,000`-ről **`131,072` bájtra (`0x20000`)** emelte a gamestate puffert, azonban a `2048` elemű configstring tábla **fix rész-táblái változatlanok maradtak**! Mivel a zPAM3 önmagában elhasznál ~100 HUD shadert (a 127-ből) és ~180 karakter/fegyver XModelt (a 255-ből), egy túl sok `loadfx`-et, `precacheShader`-t vagy egyedi XModelt használó custom map azonnal `overflow` `ERR_DROP`-ot okoz!

### III.10. `G_Spawn: no free entities` (`1022`), Bent Felejtett SP `node_pathnode`-ok és a `misc_model` Rejtett `CS_MODELS` Fogyasztása!
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenetek:** `ERR_DROP: G_Spawn: no free entities` (`MAX_GENTITIES = 1024`, `ENTITYNUM_WORLD = 1022`), `G_SpawnTurret: max number of turrets (32) exceeded`, `G_ModelIndex: overflow`.
- **Motor-igazolás:** `voron00/CoD2rev_Server/src/game/g_spawn_mp.cpp:749-770` és `g_utils_mp.cpp:951`:
  1. **SP `node_pathnode` / `actor_*` maradványok**: MP-ben nincsenek a `spawns[]` táblában, ezért *nem* hibával állnak meg, hanem mindegyik belefut a `ent = G_Spawn(); G_ParseEntityFields(ent);` fallback ágba, **örökre elszivárogtatva 1-1 élő `gentity_t` slotot** (500+ pathnode azonnal kimeríti a szerver entitáskeretét!).
  2. **Rejtett `misc_model` -> `CS_MODELS` csapda**: Bár az `SP_misc_model` felszabadítja a `gentity_t` slotot (`0` élő entitás), a `G_CallSpawn` (`g_spawn_mp.cpp:764-769`) **`s->spawn != G_FreeEntity` miatt előbb meghívja a `G_ParseEntityFields(ent)` -> `G_ModelIndex("xmodel/...")` láncot**, így **minden egyedi `misc_model` XModel-név lefoglal 1 slotot a 255 (`MAX_MODELS = 256`) szerveroldali `CS_MODELS` helyből**!
  3. Minden `loopfx` és `soundfx` hívás is 1-1 állandó `gentity_t`-t foglal. Tartsd az állandó szerver-entitások számát `< 400`, az egyedi XModel-típusok számát pedig `< 35–40` alatt!

### III.11. `LUMP_ENTITIES` UTF-8 / Okos Idézőjel Robbanás, Kis-/Nagybetűs `"classname"` és `loopfx` 4. Paraméter
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenetek:**
  - `G_ParseSpawnVars: closing brace without data` / `EOF without closing brace`
  - `\x15R_LoadEntities: entity without a classname`
  - `playLoopedFx called with (0 0 0) forward direction`
- **Motor-igazolás:**
  1. **UTF-8 / BOM / `“”` hiba**: A `SkipWhitespace` (`q_parse.cpp:406`) előjeles `char`-t hasonlít össze (`while ((c = *data) <= ' ')`), így x86-on minden `0x80..0xFF` bájt negatív (`<= 32`), azaz whitespace-ként törlődik és szétrobbantja a kulcs-érték párokat!
  2. **Case-sensitive `"classname"`**: A kliens `R_LoadEntities` (`mac13.c:217850`) kis-/nagybetű érzékeny `strcmp(token, "classname")` hívást használ (`"Classname"` -> fatális `ERR_DROP`)! És a `0.` entitásnak kötelezően `"worldspawn"`-nak kell lennie (`SP_worldspawn: The first entity isn't 'worldspawn'`), entitásonként `< 64` kulccsal (`MAX_SPAWN_VARS`).
  3. **`loopfx` 4. paraméter (`fxPos2`)**: A `_fx.gsc:178` `vectorNormalize(ent.org2 - ent.org)` képlettel számol, tehát a 4. paraméter **nem irányvektor, hanem egy második világpont** (helyesen: `fxPos + (0, 0, 10)`). Ha `fxPos2 == fxPos`, `(0,0,0)` irányvektor miatt `Scr_Error` crasht dob!

---

## IV. Egyedi Assetek (`IWi v5`, Materialok, DX7/DX9, XModel, Sound) és `.iwd` / `sv_pure` / Linux FastDL Csapdák

### IV.1. Globális `1,024` Egyedi Material Limit (`ERR_FATAL` — Nem a CoD4-es `1,224`!)
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** **`R_Error(ERR_FATAL): Too many unique materials (1024 or more)`** (teljes játék-összeomlás).
- **Motor-igazolás:** `Call_of_Duty_2_Multiplayer_MAC_1.3.c:206305-206306` (`Material_Register`) és `7894752/cod2map/cod2src/cod2map.h:303`. A `1,024`-es limit **közös** a BSP világ-materialok, a HUD/UI, a fegyverek, a karaktermodellek és az FX-ek között (a pálya számára biztonságosan ~600–700 egyedi material használható, figyelembe véve, hogy az eltérő `contentFlags` kombinációk külön Lump 0 bejegyzést generálnak).

### IV.2. DirectX 7 (`r_rendererPreference dx7`) vs. DirectX 9 Material Inkompatibilitás
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Tünet:** A pálya a fejlesztő DX9 gépén hibátlan, de a kompetitív CoD2 játékosok többségénél (akik 250/333 FPS és tiszta láthatóság miatt **DirectX 7 módban** játszanak!) egyes falak/objektumok számozott `$default` textúrára váltanak vagy nem renderelődnek.
- **Motor-igazolás:** `janost/vcod` `cod2-materials.md` §3 & §7 (`gfx_d3d_mp_x86_s.dll` `0x10194b1c` vs. `0x10194b40`). DX9 módban a motor a `materials/techniquesets/%s.techset` (77 gyári techset), míg DX7 módban (`r_rendererInUse == 2`) a **`materials_dx7/techniquesets/%s.techset`** (csak **70** gyári techset!) fájlt tölti be. Ha egy egyedi material olyan techsetre hivatkozik, amelynek nincs párja a `materials_dx7/` alatt, DX7 klienseken elbukik a material betöltése!
- **Megoldás:** Egyedi világ-materialoknál mindig olyan szabványos gyári techset nevet használj, amely mind DX9-ben, mind DX7-ben létezik (`phong_replace`, `2d`, `unlit` család).

### IV.3. `IWi v5` Textúra Betöltési `ERR_DROP` Hibák (`failed to load image '%s'`)
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** **`R_Error(ERR_DROP): failed to load image '%s'`** (konzolban: `image '%s' is missing` / `is version %i but should be version 5` / `filename '%s' too long`).
- **Motor-igazolás:** `Call_of_Duty_2_Multiplayer_MAC_1.3.c:218698-218700, 233678-233988`. Míg egy *hiányzó material* némán `$default`-ra vált, egy **megtalált bináris materialból hiányzó vagy hibás `.iwi` kép azonnal `ERR_DROP`-pal ledobja a pályát**! Kötelező szabályok:
  1. Pontosan `magic = "IWi"` és **`version = 5`** (a CoD4 `version = 6` elhasal!).
  2. `"images/<név>.iwi"` teljes elérési út **`< 64` bájt** (`Com_sprintf` `0x40` puffer!).
  3. Kettő-hatvány (`2^n`) szélesség és magasság, érvényes formátumkód (`1..13`, pl. `DXT5 = 13`), mipmap lánc **legkisebbtől (`1×1`) a legnagyobbig (`W×H`)** tárolva, `mipOfs[0] == fileSize` értékkel!

### IV.4. Számozott `$default` / `case` Textúrák, Hiányzó SP-Only Assetek és `modelscale 0` Crash
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Tünet & Hiba:**
  1. Falakon, gerendákon és párkányokon színes, számozott négyzetháló jelenik meg.
  2. `misc_model` tereptárgyak hiányoznak (`^1bad static model '%s'`), vagy `modelscale 0` esetén: **`ERR_DROP: Static model [%s] has x/y/z scale of 0.0`**.
- **Motor-igazolás:** `mac13.c:206313` (`Material_Duplicate($default)`), `mac13.c:215599` és `CoD2rev_Server` `cm_staticmodel_load_obj.cpp:39-47`. A Mod Tools `.gdf` listáiban szereplő nevek egy része (`mtl_caen_trim_ext_church_01`, `v_fireplace01`, stb.) az IW belső UV-kalibrációs `case` teszttextúráira mutat, az egyjátékos (`duhoc_*`, `caen_churchpew_01`, stb.) materialok és XModellek pedig hiányoznak az MP-fókuszú vagy lokalizált telepítésekből!
- **Megoldás:** Minden egyedi/renderelt pálya-textúrát saját `IWi v5` + bináris materialként csomagolj az `.iwd`-be, `misc_model`-ként pedig kizárólag a 15 gyári MP pályán ellenőrzött XModelleket használd, `modelscale > 0` mellett.

### IV.5. `.iwd` Névtér-Szennyezés („Stock Map Pollution”) és `Impure client detected!`
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Pontos hibaüzenet:** `EXE_UNPURECLIENTDETECTED` (`Impure client detected. Invalid .IWD files referenced!`), illetve a szerveren lévő **összes gyári pálya (`mp_toujane`, `mp_burgundy`) elromlása**, miután felkerült egy rosszul csomagolt custom map `.iwd`-je!
- **Motor-igazolás:** `voron00/CoD2rev_Server/src/universal/com_files.cpp:850, 1114-1221`. A CoD2 a `main/` mappában lévő összes `.iwd` fájlt ábécésorrendben (a `z_*.iwd` / `zzz_*.iwd` fájlokat legfelül, a gyári `iw_00..iw_15.iwd` elé!) fűzi fel egyetlen globális virtuális fájlrendszerre. Ha egy custom map `.iwd`-jébe belecsomagolnak egy módosított gyári fájlt (`maps/mp/_load.gsc`, `maps/mp/_fx.gsc`, `weapons/mp/...`, `materials/$default`, vagy túl általános materialnevet), az **minden más pályán felülírja a gyári fájlt**, és `sv_pure 1` alatt azonnal `referenced`-dé teszi az `.iwd`-t olyan kliensek ellen is, akiknek csak gyári pályához csatlakoznának!
- **Megoldás:** Az `.iwd` kizárólag egyedi előtaggal (`mp_<mapnév>`, `<mapnév>_*`) ellátott fájlokat tartalmazhat — **tilos** bármilyen gyári `_*.gsc`, fegyver, menü vagy stock material fájlt belecsomagolni!

### IV.6. `.iwd` ZIP Tömörítési Módszer és az `sv_pure 1` ~35–45 `.iwd` Limit Valódi Oka (`CS_SYSTEMINFO` 8 KB Overflow!)
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`** (a fórumos „32 IWD tömb limit” indoklás **`[TÉVHIT]`**, a jelenség maga **`[MOTOR-KÓDDAL IGAZOLT]`**!)
- **Pontos hibaüzenet:**
  1. Rossz tömörítésnél: a CoD2 észrevétlenül átugorja az `.iwd`-t (`EXE_ERR_COULDNT_LOAD`).
  2. Sok `.iwd` fájlnál `sv_pure 1` szerveren: `Info_SetValueForKey: oversize infostring` -> `ERR_DROP: Info_ValueForKey: oversize infostring` / `ERR_FATAL: iwd sum/name mismatch` / senki sem tud csatlakozni!
- **Motor-igazolás:**
  1. A CoD2 beépített `zlib/minizip` (`unzOpenCurrentFile`) olvasója kizárólag szabványos **ZIP `Deflate` (method 8) vagy `Store` (method 0)** archívumot támogat (RAR átnevezve `.iwd`-re, 7z, LZMA, BZip2, Deflate64 vagy ZIP64 kiterjesztés **nem olvasható**!).
  2. `voron00/CoD2rev_Server/src/universal/com_files.h:5` bizonyítja, hogy `MAX_IWDFILES = 1024` (nem 32!). A valódi szűk keresztmetszet a **`BIG_INFO_STRING = 8192` bájtos `CS_SYSTEMINFO`** (`q_shared.cpp:1063-1075`): az `sv_iwds`, `sv_iwdNames`, `sv_referencedIwds` és `sv_referencedIwdNames` mind `DVAR_SYSTEMINFO` változók, így ~35–45 db hosszú nevű `.iwd` a szerver `main/` mappájában túllépi a 8192 bájtot és csonkolja a `CS_SYSTEMINFO`-t!
- **Megoldás:** Szabványos 32-bites ZIP Deflate tömörítést és rövid, tiszta kisbetűs `.iwd` fájlnevet (pl. `mp_budavar.iwd` vagy `z_mp_budavar.iwd`) használj; szerveroldalon a pályacsomagokat érdemes külön `fs_game` mod-mappába vagy összevont map-pack `.iwd`-be rendezni.

### IV.7. Nagybetűk és Szóközök a Fájlnévben: Linux `cod2_lnxded` Hiba és Végtelen `sv_wwwDownload` FastDL Hurok!
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Tünet:** Windows szerveren működik a letöltés és a pálya, Linux dedikált szerveren (`cod2_lnxded`) + Nginx/Apache HTTP FastDL mellett viszont `EXE_ERR_COULDNT_LOAD\x15maps/mp/mp_MyMap.d3dbsp` hibát dob, vagy a kliens letölti az `.iwd`-t, újracsatlakozik, és **végtelen ciklusban újra és újra letölti ugyanazt a fájlt** (`WARNING: client reports that the redirect download for '%s' had wrong checksum`)!
- **Motor-igazolás:** `voron00/CoD2rev_Server/src/server/sv_client_mp.cpp:1050-1077, 2142`. Linuxon mind az `ext4` fájlrendszer, mind az HTTP webszerver URL-je (`va("%s/%s", sv_wwwBaseURL, cl->downloadName)`) **kis-/nagybetű érzékeny (case-sensitive)**! Ha a fájlnév `MP_MyMap.iwd` (vagy szóközt tartalmaz), az HTTP szerver `404 HTML` oldalt vagy eltérő fájlt adhat, illetve a `/map mp_mymap` parancs nem találja a `maps/mp/mp_MyMap.d3dbsp` fájlt.
- **Megoldás:** Az `.iwd` fájlnév, a `.d3dbsp`, a `.gsc`, a `.arena`, a `.sun`, valamint minden `materials/` és `images/` fájlnév **100%-ban kisbetűs angol ASCII (`a-z`, `0-9`, `_`)** legyen, szóközök nélkül!

### IV.8. `soundaliases/*.csv`, `.arena` és `.sun` Specifikus Hibák
- **Hitelesség:** **`[MOTOR-KÓDDAL IGAZOLT]`**
- **Motor-igazolás:** `OpenIW2/docs/spec/sound.md` (`CoD2MP_s.exe` `0x59b934`, `0x442e47`, `0x428c2c`) és `mac13.c:232439`:
  1. **`all_sp` loadspec némaság**: Az MP kliens csak az `all_mp` (vagy az adott `mp_<map>`) CSV sorokat tölti be; SP-ből másolt `all_sp` sorokat némán eldobja!
  2. **`ambientPlay` kényszer**: Az ambient hangnak kötelezően `type = streamed` és 2D csatornásnak (`local` / `auto2d`) kell lennie (`loaded` WAV elbukik!), a `loaded` hangeffektek pedig kizárólag **16-bit PCM WAV** formátumúak lehetnek. Ismeretlen `vol_mod` csoportnév `0.0`-ra némítja a hangerőt!
  3. **`.arena` és `.sun`**: A CoD2 bitmap betűtípusa nem UTF-8 kódolású (ékezetes UTF-8 bájtok mojibake szimbólumokat okoznak a pályaválasztóban -> tiszta ASCII használandó), a `.sun` fájlban megadott nap-korona/flare shadereknek pedig létezniük kell a gyári MP `iw_*.iwd` csomagokban.

---

## V. Leleplezett Internetes Tévhitek és Más Motorokból Átszivárgott Mítoszok

Az alábbi állítások rendszeresen felbukkannak régi fórumokon és vegyes CoD1/CoD2/CoD4 tutorialokban, de a CoD2 1.3 bináris kódja alapján **hamisak**:

| # | Elterjedt Internetes Állítás / Mítosz | Eredet (Más Motor) | Hitelességi Ítélet és Valódi CoD2 1.3 Motor-Viselkedés |
| :--- | :--- | :--- | :--- |
| **1** | *„CoD2-ben a `script_model` és a `precacheModel()` NEM használhat `"xmodel/"` előtagot, csak a `misc_model`!”* | **Call of Duty 4 (`IW3`)** | **`[TÉVHIT — CRASHT OKOZ!]`** CoD4 törölte el a prefixet (`Com_IsLegacyXModelName`). **CoD2 1.3 szerveren** (`CoD2rev_Server` `sv_game_mp.cpp:237`, `xmodel.cpp:33`) a `Com_ValidXModelName` **MINDEN** `script_model`, `misc_model`, `precacheModel` és `setModel` hívásnál megköveteli az `"xmodel/"` előtagot — elhagyása azonnali **`ERR_DROP: bad model name`** (vagy `misc_model`-nél elvesző ütközés)! |
| **2** | *„A világ-materialokat `materials/wc/<név>` alá kell csomagolni, vagy `.ff` FastFile-t kell fordítani.”* | **Call of Duty 4 (`IW3`)** | **`[TÉVHIT]`** CoD2 1.3-ban nincs `.ff` FastFile és nincs `wc/` mappa (`Material_LoadFile` közvetlenül `materials/<név>` alól tölt az `.iwd` ZIP-ből). |
| **3** | *„Az üres BSP lumpok fejléce `(filelen=0, fileofs=0)` lehet, hiszen a Linux szerver betölti.”* | **Quake 3 / Source / CoD4** | **`[TÉVHIT — KLIENS CRASH!]`** Csak a szerver `Com_ValidateBspLumpData` engedi át; a kliens `R_GetLumpElemCount` (`mac13.c:216341`) `filelen == 0` mellett is azonnal **`LoadMap: funny lump offset`** hibával dobja ki a játékost, ha `fileofs < 4`! |
| **4** | *„CoD2-ben van 3D `_skybox` / `sky_camera` portál-entitás, és kettő lerakása `Multiple sky portals` hibát dob.”* | **RTCW / Wolf:ET / Source** | **`[TÉVHIT]`** CoD2 `IBSP v4`-ben nincs külön 3D skybox-kamera entitás (a 3D dioráma a fő világtérben épül). A valódi CoD2 hiba két különböző `sky_*` cubemap shader használatakor lép fel: **`map has at least two different skies`**. |
| **5** | *„A lightmap nélküli felület `lightmapIndex` értéke `-1` (`65535` / `0xFFFF`).”* | **Quake 3 / CoD1 (`IBSP v59`)** | **`[TÉVHIT — STACK OVERFLOW / ERR_DROP!]`** CoD2 `IBSP v4`-ben `LIGHTMAP_NONE = 31` (`0x1F`). `> 31` érték `LoadMap: lightmap index out of range` hibát és `coupling[31][31]` veremtúlcsordulást okoz! |
| **6** | *„A Radiant `Non-Colliding` jelölőnégyzet kikapcsolja a `curve` és `terrain` patchek ütközését is.”* | **Radiant UI feltételezés** | **`[TÉVHIT — `cod2map` BUG!]`** Csak brushokon működik! Patcheknél a `CollisionAddTriangle` (`collision.c:1202`) csak `contentFlags == 0` esetén hagyja ki a háromszöget; `solid` (`0x1 | 0x4 = 0x5`) materialnál az ütközés bent marad! |
| **7** | *„Ha a `LUMP_CULLGROUPS` (10, 11) vagy a `LUMP_PORTALS` (24) üres, nem jelenik meg a pálya.”* | **Korai BSP RE jegyzetek** | **`[TÉVHIT]`** A renderer a `cell->aabbTree` (`LUMP_AABBTREES`, 22) alapján rajzol (`mac13.c:225075`). A 15 gyári CoD2 MP pályából **9 darab** (`mp_toujane`, `mp_burgundy`, stb.) `0` cullGrouppal jelent meg, és az 1 cellás (`0` portálos) MP pálya is 100%-ig legális. |
| **8** | *„CoD2-ben max `1,224` material használható, és max `65,535` vertex lehet egy pályán a 16-bites indexek miatt.”* | **CoD4 limit / Q3 félreértés** | **`[TÉVHIT]`** A CoD2 globális material limitje **`1,024`** (`ERR_FATAL`). A pályaszintű vertexszám viszont **`524,288`** lehet, mert a `firstVertex` 32-bites és a 16-bites indexek bázis-relatívak — **egyetlen `TriangleSoup`-on belül** viszont az `indexCount` nem lépheti túl a **`32,767`**-et (signed `int16` cast)! |
| **9** | *„Az `sv_pure 1` szerver azért hal meg ~35 `.iwd` felett, mert 32 elemű az IWD tömb a motorban.”* | **Régi hosting fórumok** | **`[TÉVHIT — MÁS A GYÖKÉROK!]`** `MAX_IWDFILES = 1024` (`com_files.h:5`). A valódi ok a **`BIG_INFO_STRING = 8192` bájtos `CS_SYSTEMINFO`** string betelése az `.iwd` checksumoktól és fájlnevektől (`oversize infostring`). |
| **10** | *„Ne kapcsold be a `developer 1`-et teszteléshez, mert hamis hibákra crashel; ha `developer 0`-n fut, jó a script.”* | **Fórumos félreértés** | **`[TÉVHIT — VESZÉLYES!]`** `developer 0 + logfile 0` csak elnémítja a hibás kifejezéseket; éles dedikált szerveren a **`logfile 1`** bekapcsolja a `scrVarPub.developer = true` módot, ami betöltéskor azonnal `ERR_DROP`-ra viszi a teszteletlen `undefined` hibákat! |

---

## VI. Hitelesített CoD2 1.3 Motor-Limitek Összesítő Táblázata

| Alrendszer / Erőforrás | `cod2map` / `cod2rad` Fordítási Limit | CoD2 1.3 Szerver / Kliens Runtime Limit | Túlcsordulási Hibaüzenet / Következmény |
| :--- | :--- | :--- | :--- |
| **IBSP Verzió & Fejléc** | `IBSP` `v4`, 39 lump (`320` bájt) | `ident == "IBSP"`, `version == 4`, kliens `fileofs >= 4` | `EXE_ERR_WRONG_MAP_VERSION_NUM` / `LoadMap: funny lump offset` |
| **Egyedi Materialok (Globális)** | `MAX_MAP_MATERIALS = 1,024` | **`1,024` összesen** (pálya + HUD + fegyver + modell) | `ERR_FATAL: Too many unique materials (1024 or more)` |
| **Lightmap Oldalak (`4 MiB/db`)** | `31` oldal (`124 MiB`, `0x7C00000`) | **`31` oldal (`0..30`)**, `31 = LIGHTMAP_NONE`, `count == max+1` | `LoadMap: funny lump size` / `lightmap index out of range` |
| **LightGrid Pontok & Színek** | `524,288` pont / **`65,535` szín** | Rendezett `(key, low & 0xFE)`, `low & 2 == 0`, `u16 colorIdx` | Szivárvány debug színek vagy sötét/villogó modellek |
| **Collision Brushok (Lump 6)** | `MAX_MAP_BRUSHES = 32,768` | **`65,535`** (`uint16_t cm.numBrushes` + 1 box brush) | `CMod_LoadBrushes: cm.numBrushes exceeded` |
| **BSP Csomópontok (Lump 25)** | `32,767` (`SHRT_MAX`) | **`32,767` node / `32,768` leaf** (`int16_t children[2]`) | `CMod_LoadNodes: children exceeded` |
| **Inline Submodelek (`*1..*N`)** | `MAX_MAP_MODELS = 1,023` | **`1,023`** (`1023`-as index a `BOX_MODEL_HANDLE`) | `MAX_SUBMODELS exceeded` |
| **Világ Vertexek (Lump 8)** | `MAX_MAP_DRAW_VERTS = 524,288` | `uint32 firstVertex` (`68` bájt/vertex, D3D9 VB limit) | `LoadMap: funny lump size` / `DirectX didn't create VB` |
| **Egyetlen `TriangleSoup` Indexei** | `32,704` index / `5,450` vertex | **`indexCount <= 32,767`** (signed `int16` allokáció!) | **Hunk Heap Buffer Overflow -> Azonnali Kliens CTD** |
| **Élő Szerver Entitások (`gentity_t`)** | `MAX_MAP_ENTITIES = 32,768` (szöveges) | **`1,022`** (`MAX_GENTITIES = 1024`, `0..63` kliens, `64..71` hulla) | `ERR_DROP: G_Spawn: no free entities` |
| **Entitás Kulcs-Érték Párok** | `64` pár / entitás | **`MAX_SPAWN_VARS = 64`** pár, `2,048` bájt / entitás | `R_LoadEntities` / `G_ParseSpawnVars: MAX_SPAWN_VARS` |
| **Configstring XModellek (`CS_MODELS`)** | — | **`255`** (`MAX_MODELS = 256`, karakter+fegyver+`misc_model`!) | `ERR_DROP: G_ModelIndex: overflow` |
| **Configstring Effektek (`loadfx`)** | — | **`63`** (`MAX_EFFECT_NAMES = 64`, fegyver+gránát+pálya!) | `ERR_DROP: G_FindConfigstringIndex: overflow (846)` |
| **Configstring Shaderek (`precacheShader`)** | — | **`127`** (`MAX_SHADERS = 128`, mod/zPAM HUD + pálya!) | `ERR_DROP: G_FindConfigstringIndex: overflow (1566)` |
| **Lokalizált HUD Stringek** | — | **`255`** (`MAX_LOCALIZED_STRINGS = 256`) | `ERR_DROP: G_FindConfigstringIndex: overflow (1310)` |
| **Gamestate Csomagméret** | — | **`16,000` B** (`1.0/1.2` kliens) / **`131,072` B** (`1.3` kliens) | `ERR_DROP: MAX_GAMESTATE_CHARS exceeded` |
| **`sv_pure` `CS_SYSTEMINFO` String** | — | **`8,192` bájt** (`BIG_INFO_STRING`, ~35–45 `.iwd` fájl) | `oversize infostring` / `Impure client detected!` |

---

## VII. Kötelező Kiadás Előtti (Pre-Release) Ellenőrzőlista CoD2 Pályákhoz

1. **Geometria & BSP Integritás:** Zárt `structural` külső héj (`0` leak), minden díszítőelem `detail` (`caulk` a takart hátlapokon, `0` koplanáris Z-fight), mind a 39 lumpon `fileofs >= 320` és `fileofs % 4 == 0`, `100% CW` háromszög-körüljárás, minden `TriangleSoup`-on `indexCount <= 28,000`, `0` db `LIGHTMAP_NONE (31)` `phong_replace` felületen, rendezett `32×32×64`-es `LightGrid` és 4-csatornás lightmap.
2. **Játékmódok & Entitások:** Tiszta 7-bites ASCII `LUMP_ENTITIES` (`Entity 0 == worldspawn`, kisbetűs `"classname"`), `mp_dm_spawn` + `mp_tdm_spawn` + `mp_sd_spawn_attacker`/`defender` + `mp_ctf_spawn_allied`/`axis` + **`mp_global_intermission`** szabadon elhelyezve; SD `bombzone` (A, B) + `bombtrigger` és CTF zászlók **saját `origin` brushsal**; HQ rádiók (`>= 5` db) **kizárólag GSC-ben**; `0` db SP `actor_*` / `node_*`; minden XModel hivatkozáson (`misc_model`, `script_model`, `precacheModel`) kötelező `"xmodel/..."` előtag.
3. **GSC & Szerver Limitek:** `wait`-mentes `<map>.gsc::main()` (`_fx::main()` -> `_load::main()`), minden ciklusban `wait 0.05;`, **`+set developer 1 +set developer_script 1 +set logfile 2`** alatt mind az 5 játékmódban `0` runtime hiba, `< 400` élő `gentity_t`, `< 10` egyedi `loadfx`, `0` módosított gyári GSC fájl.
4. **Assetek, DX7 & `.iwd` Terjesztés:** Minden egyedi textúra `IWi v5` (`< 64` karakteres útvonal, `2^n` méret, helyes mip-lánc), DX9 + DX7 kompatibilis `phong_replace`/`2d` techset, `0` nem-ellenőrzött `.gdf` vagy SP-only modell, szabványos 32-bites **ZIP Deflate** `.iwd` **100%-ban kisbetűs** fájlnevekkel Linux `cod2_lnxded` és HTTP FastDL kompatibilitáshoz.
