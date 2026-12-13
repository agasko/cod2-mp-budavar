# Call of Duty 2 (Patch 1.3) `IBSP v4` & Pályafejlesztési Tanulságok

Ez a dokumentum rögzíti a `mp_budavar` (`zzz_mp_budavar.iwd`) valós CoD2 1.3 kliensben történő tesztelése és a gyári CoD2 1.3 motorforrások (`cod2_lnxded`, `gfx_d3d_mp_x86_s.dll` / `r_bsp_load_obj.cpp`, `cm_load_obj.cpp`, `com_bsp_load_obj.cpp`) elemzése során feltárt összes kritikus szabályt és csapdát.

---

## 1. `LoadMap: funny lump offset` — Üres lumpok `fileofs >= 4` szabálya
- A gyári CoD2 1.3 `R_GetLumpElemCount()` **minden** lumpnál ellenőrzi `if (lump->fileofs < 4)` — **az üres (`filelen == 0`) lumpoknál is** (`10, 11, 17–21, 24, 38`)!
- **Szabály:** Soha ne írj `(0, 0)`-t üres lumpokhoz a 320 bájtos fejlécbe. Mind a **39 lump** kapja meg a futó, 4 bájtra igazított `cur_ofs` (`>= 320`, `<= fileSize`) offsetet.

## 2. Átlátszó padlók és falak — `100% CW` háromszög-körüljárás
- A CoD2 1.3 `LUMP_DRAWINDICES` minden háromszögnél **óramutató járásával megegyező (`CW`)** körüljárást követel meg `+normal` irányból nézve (`dot(cross(p1 - p0, p2 - p0), normal) < 0`), mivel minden tömör CoD2 material `mtlCullFace = Back` (`0x8000`) beállítással fut.
- A WebGL előnézet alapértelmezése `CCW`, ezért külön kell generálni a CoD2 (`CW`) és a WebGL (`CCW`) indexlistát, és a WebGL-ben **kötelező bekapcsolni a `gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK);` opciót**, hogy ne rejtsen el körüljárási hibát!

## 3. Lightmapok (`LUMP_LIGHTBYTES`), `LIGHTMAP_NONE (31)` és `dP/du` / `dP/dv`
- `LIGHTMAP_NONE (31)` **kizárólag `sky_*` és `water_*`** materialokon használható; minden `phong_replace` felületnek (panorámák, távoli hidak, völgy, ólomüveg) valódi `0..N-1` lightmap-csempe kell (napfényes `unlit` felületeknél `radiosity = 235`, `sun = 255` beégetéssel, DX9 + DX7 kompatibilisen).
- A 4 MB-os lightmap-oldalak 3× `512×512 A8R8G8B8` radiosity rétegében **mind a 4 csatornát** ki kell tölteni (a `255`-ön maradó 4. csatorna kifakítja a DX9 árnyékokat és belső tereket).
- A 68 bájtos `DiskGfxVertex` `+0x2c` (`tangent`) = `dP/du`, `+0x38` (`binormal`) = `dP/dv` (egységvektor, `normal`-ra merőleges). Planáris `v = -dot(p, b) / scale` vetítésnél `dP/dv = -b` (nem `+b`!).

## 4. `LightGrid` (Lump 2 & Lump 3) — Játékosok, fegyverek és `misc_model` fényei
- Üres `LightGrid` esetén a CoD2 1.3 hibás/szivárványos debug megvilágítást ad a modellekre.
- Natív rács: `32u × 32u × 64u`, 8 bájtos bejegyzések (`<IBBH`, `low` 1-es bitje kötelezően `0`), szigorúan növekvően rendezve `(key, low & 0xFE)` szerint a bináris kereséshez; 24 bájtos színrekordok (`u8 rgb[3][8]`, `0..3` alsó félgömb, `4..7` felső félgömb).

## 5. Gyári BSP-struktúra és Signed `int16` védelem
- A `R_LoadSurfaces` `(short)indexCount`-ra castol → minden `TriangleSoup` maradjon `vertexCount <= 10 000` és `indexCount <= 28 000` (`<= 32 767`) alatt.
- **Leaf 0** = csupa nulla sentinel, **Leaf 1** = void (`-1, -1, ..., -1`, `OUTSIDE_LEAF_REF = -2`).
- Üres `LUMP_CULLGROUPS` (`cullGroupCount = 0`) gyári `mp_toujane` / `mp_burgundy` kompatibilis (`fileofs >= 320`-szal!).
- `LUMP_VISIBILITY` sorhossz: `ceil(numClusters / 64) * 8` (1 klaszternél 8 bájt: `struct.pack("<iiQ", 1, 8, 0xFFFFFFFFFFFFFFFF)`).

## 6. Egyedi bináris materialok (`materials/<name>`) & `IWi v5`
- CoD2 1.3-ban **nincs `wc/` prefix** (`Material_Register(name, 9)` közvetlenül a `materials/<name>` fájlt tölti).
- `MaterialTextureDef` 4. bájtja a `samplerState`: `0x30` (Clamp U/V) minden plakátra, táblára, zászlóra, panorámára és töltőképernyőre; `0x00` a csempézett falakra/padlókra.
- Lelógó zászlókhoz `mtlCullFace = 0x4000` (None / kétoldalas); vékony 3D vasrudakhoz/erkélyrácsokhoz **soha** ne használjunk alfa-lyukas `v_ironfence01`-et, hanem tömör `duhoc_metal_bunkertrim`-et.
- Pontos CoD2 1.3 `infoParms` `SURF_*` hangzásbitek (`2<<20` brick, `4<<20` cloth, `13<<20` metal, `15<<20` paper, `16<<20` plaster, `17<<20` rock, `20<<20` water, `21<<20` wood, `22<<20` asphalt).

## 7. GSC, FX, Entitások, `.arena` & Kötelező Pre-Ship Audit
- `LUMP_ENTITIES`: tiszta ASCII, `\x00` lezárás, **`"classname"` mindig az első kulcs**.
- `misc_model` használja a `"xmodel/<név>"` prefixet; HQ rádiók kizárólag `maps/mp/<map>.gsc` `level.radio[0..N]` tömbből (ha `g_gametype == "hq"`).
- `loopfx` mindig 4 paraméteres (`fxPos2` orientációs ponttal); `.arena` szigorúan tiszta ASCII.
- Minden kiadás előtt kötelező a C++ bináris oracle (`verify_cod2_engine.cpp`) + Python QA audit (`cod2_qa_audit.py`): `fileofs >= 4` mind a 39 lumpon, `100% CW`, `0` Z-fight, rendezett `LightGrid`, `0` `LIGHTMAP_NONE` `phong_replace` felületen, `indexCount <= 32767`.

---

## 8. Számozott `$default` / `case` textúrák és SP-only `misc_model` csapda (`v1.3` in-game teszt)
- **Miért jelentek meg számok több falon, párkányon és fagerendán (`v1.2`)?**
  1. A Mod Tools `.gdf` / `materials.json` listából név alapján választott külső materialok jelentős része (`mtl_caen_trim_ext_church_01` – 3 858 felület!, `mtl_black_window`, `mtl_caen_column_stone_01`, `mtl_caen_church_altartablefront`, `v_fireplace01`) a gyári `.iwd` csomagokban vagy az **Infinity Ward számozott UV-kalibrációs (`case`) teszttextúráira** mutat, vagy nem létező/félbehagyott GDF-bejegyzés!
  2. Az egyjátékos (Singleplayer) pályákból származó materialok (`duhoc_wood_beam1` – 2 762 felület, `duhoc_metal_bunkertrim` – 1 510 felület, `duhoc_stone_wall`) sok MP-fókuszú vagy lokalizált CoD2 1.3 telepítésből teljesen hiányoznak → a `Material_Register()` hibaüzenet nélkül a **`Material_MakeDefault()` (`$default` számozott debug rács)** textúrára vált!
  3. Ugyanez igaz az SP-only `misc_model` modellekre is (`caen_churchpew_01`, `caen_fence_gate_1`, `furniture_duhoc_chair`, `furniture_duhoc_table`, `german_artillery_flak88_static`, `light_lampornate_on`, `prop_churchdome_intact`, `prop_lamp01_on`, `prop_streetlamp_on`, `vehicle_american_jeep_crash_static`).
- **Kötelező Null-Függőségű Szabály (`v1.3+`):**
  - **100% saját, `.iwd`-be csomagolt relief-beégetett `IWi v5` + bináris `phong_replace` material** minden renderelt pálya-brushon (kizárólag az ellenőrzött gyári MP `sky_toujane` égbolt és a láthatatlan `caulk`/`clip`/`trigger` toolok maradhatnak külsők). A QA audit kötelezően elutasít bármilyen külső `.gdf` materialt!
  - Minden `budavar_*` procedurális textúrára irányított napfény + Sobel normál- és AO-mélységégetés (`bake_relief`) kerül, így `$identitynormalmap` mellett is éles 3D fuga-, famintázat- és cserépdomborulatot ad.
  - A `misc_model` entitások szigorúan csak **ellenőrzött gyári MP modellek** lehetnek (`VERIFIED_CORE_MP_XMODELS`); minden egyedi/SP bútor, pad, csillár, fali lámpa, kovácsoltvas kapu és Flak 88 üteg **tiszta Zero-Z-Fight 3D `detail` brushokból** készül.

## 9. Pályán túli 360°-os 3D budapesti körpanoráma („Valóságos körélmény”)
- **Csapda:** Ha a játszható pálya széléhez közel (`±2710`) 4 derékszögben (`90°`) találkozó sík képlapot teszünk üres síkra, a sarkoknál megtörik a látkép, nincs térbeli parallaxis mozgás közben, és éles vonallal vágódik el az égbolttól.
- **4-Rétegű 3D Építészeti Megoldás (`sector0_budapest_3d_surroundings.py`):**
  - Bővített skybox (`±4608`, miközben a `LightGrid` a játszható téren marad), kizárólag **`collide=False`, `detail=True`, `casts_shadow=False`** elemekkel (nem növeli a szerver ütközési terhelést és nem vet hamis árnyékot a várra, mégis valódi napfény-`ndotl` árnyékolást kap, **0 Z-fighttal**).
  - **1. réteg (Várhegy & Alsóváros):** dolomit sziklafal, Várkert Bazár neoreneszánsz árkádsor és pavilonok, Budavári Sikló kocsikkal, Nagy-Rondella, Víziváros + kéttornyú Szent Anna-templom, Tabán és Krisztinaváros háztetői/templomai.
  - **2. réteg (3D Duna, Rakpartok & Hidak):** napfényes Duna-víztükör, pesti/budai kőrakpartok, gőzhajó, 3D Széchenyi Lánchíd ikerpilonokkal és 3D parabolikus lánckábelekkel/függesztőkkel, Margit híd + erdős Margit-sziget és Víztorony, 1943-as lánchidas Erzsébet híd.
  - **3. réteg (Pesti Műemlékek & Budai-hegyek):** teljes 3D Országház (szárnyak, neogótikus fiálék, 12-szögű kupola + huszártorony `Z=+336`-ig), Szent István-bazilika kupola és ikertornyok, Dunakorzó paloták és többsoros belvárosi 3D háztömbök, délen 3D Gellért-hegy dolomitszirt az 1943-as Citadellával (1947-es szobor nélkül), nyugaton 3 átlapolódó 3D budai hegygerinc a János-hegyi Erzsébet-kilátóval.
  - **4. réteg (`R = 4250` 16-szögű hengeres horizontgyűrű):** a 4 világtáj-panoráma `96px`-es ciklikus koszinuszos oldal-összemosással (`Kelet→Dél→Nyugat→Észak→Kelet`), a felső `28%` sima beleolvadásával a `sky_toujane` kékjébe (`RGB 184,212,242`), és ezzel összehangolt `setExpFog(0.000050, 0.75, 0.84, 0.95, 0)` távoli párával.


## 10. Lépcsőhibák: „nehéz felmenni” és „a lépcső alatt ki lehet lépni a mapról” (`v1.4`)
- **Gyökérokok (14 lépcső auditja):**
  1. A régi `add_stairs` lebegő, üreges fokokat épített → a fokok alatt üreg maradt, ahová be lehetett csúszni, és ahonnan ki lehetett jutni a pályáról.
  2. A `add_sloped_wedge` rámpák `caulk` (`CONTENTS_SOLID`) anyagot kaptak `clip_player` helyett, ráadásul a clip-lapok renderelődtek is.
  3. 4 belső lépcső első foka csak 2–8u-ra kezdődött a faltól, pihenő nélkül → a játékos a falnak ütközve nem tudott „ráfutni”, a 2. fok (+24u) meghaladta a 18u STEPSIZE-t.
  4. Bútor (könyvespolc, asztal, szék) állt a lépcső aljában/tetején; a Kazamata északi lépcsője zsákutcában (templomlábazat) végződött; a középső lépcső rossz tengelyen futott (nz 0.659 → csúszós), alatta zárás nélküli `Z=-128..-16` üreggel.
- **Kötelező szabályok (`v1.4+`):**
  - `add_stairs(solid_under=True, player_clip_ramp=True)`: minden fok alá tömör kitöltés, a fokok orrélein át láthatatlan `clip_player` (`0x10000`) rámpa + felső `clip_player` sapka → sima feljutás, a golyók a valódi fokokat találják.
  - Minden lépcső előtt és után **≥ 40–48u sík pihenő**; a födém-kivágás pontosan a lépcső alaprajzát kövesse; a mennyezet csak ott nyíljon, ahol `z_lépcső + 72 > födém alja`.
  - Rámpa-normál **`nz ≥ 0.72`** (≈ 44°), különben a CoD2 csúszósnak (nem járhatónak) veszi; ha kell, hosszabbítsd meg a lépcsőt (pl. Stöckl: 144u → 180u futás, nz 0.717 → 0.79).
  - A föld alatti üregeket (pl. `Z=-128..-16`) a lépcső alatt és mellett **hermetikusan le kell zárni**; a pihenő alatti üreget `caulk` tömbbel ki kell tölteni.
  - Perem-`clip_player` dobozok az alapkőzetig érjenek (`Z -192..640`); merlonok, mellvédek, lőrések, szobortalapzat tetejére láthatatlan `clip_player` (a golyót nem állítja meg).
  - QA: 14 lépcsős `PM_StepSlideMove` fel/le szimuláció waypointokkal, ajtónyílás-teszt, „sub-terrain seal” box teszt — a waypointok ne súrolják a szomszédos épületek lábazatát (32u széles hitbox!).

## 11. Ég + budapesti körkép egybeolvasztása, „ne legyen összevágott képek hatása” (`v1.4`)
- **CoD2 korlát:** saját skybox nem fordítható biztonságosan (az ég a `gameFlags & 8`-on múlik) → a gyári `sky_toujane` marad, a horizontgyűrű pedig **`phong_blend`** materialt kap (a gyári `a_training_target` 1:1 bájtjai: `+0x0c=(3,28,1,1)`, `+0x14=(0,2,32)`, `+0x18=4`, `stateBits=(0x28128965, 0x4)`, sampler `0x30`) → a sortKey 28 miatt az ég UTÁN rajzolódik, és a DXT5 alfa valódi átlátszóságot ad.
- **DXT5 alfa:** a gerinc alatt `alpha=255`, felette 14–22px koszinuszos átmenet `0`-ra; az `alpha=0` pixelek RGB-je a horizont párája (premultiplikált/alfa-súlyozott mipek, különben sötét szegély). **Csapda (`v1.4` közben):** a `build_entry` `.convert("RGB")`-vel eldobta az alfát — `world_blend`-nél RGBA-t kell megőrizni!
- **Egyetlen folytonos 360°-os, szemmagasságú (0° pitch) 4096×512 panoráma**, 4×1024×512 szeletre vágva, bitre azonos határoszlopokkal (0 px varrat); a Duna irányszögei egyezzenek a 3D Duna-mederrel (+50..+70° és −52..−70°).
- **Légköri perspektíva:** a ~4450u-ra lévő panorámát 28%-kal deszaturálni és 20%-kal a horizont párája felé húzni; `setExpFog(0.000090, 0.78, 0.85, 0.93)` a gyűrű színével egyezzen.
- **Szögletesség ellen `SmoothMesh`:** indexelt, simított normálú háromszöghálók (domborzat-heightfield, forgatott kupolák, tetszőleges szögben elforgatott háztömbök, ív-szalag hidak/rakpartok, 64-szegmenses hengeres horizontgyűrű `R=4450`, `Z −440..760`), saját K×K lightmap-folttal (csúcsfény-splat + lyukkitöltés), **CW** BSP indexekkel és **CCW** WebGL indexekkel, Gram–Schmidt-ortonormált tangens/binormál.
- **Csapda (`v1.4` közben):** a `SmoothMesh` lista feltöltése önmagában semmit sem ér — a `compile_d3dbsp`-nek ténylegesen TriangleSoupként ki kell írnia (anyag-regisztráció, lightmap-folt, `≤10000` csúcs / `≤28000` index darabolás). Ellenőrizd a BSP statisztikában (felületszám, csúcsszám) is!
- Minden diorama-geometria `R ≤ 4380 < 4450` (a gyűrű elé), a gyűrű alsó éle alatti völgytalaj kivételével; QA-kapu: „horizon pierce” csak `Z > −440` csúcsokra.

## 12. Organikus szobor (v1.5 – Szent István lovasszobor) tanulságai
- XModel helyett SDF-modellezés (ellipszoidok, kúpos kapszulák, smooth-union) → vektorizált Surface Nets → Taubin-simítás → visszavetítés az SDF felületre; SmoothMesh TriangleSoupként a BSP-be. Nincs külső eszköz/formátum-kockázat.
- Vékony héjak (palást) vastagsága legyen ≥ 2 voxel, különben lyukas lesz a háló.
- A felületre vetítés lépését korlátozni kell (max ~0.6 voxel / iteráció, túl messze került vertex visszaállítása), különben tüske-artefaktok keletkeznek.
- Minden háromszöget az SDF-normál szerint orientálni, és eldobni a szálkás (|cross|² < 4e-3) és a "hajtott" háromszögeket, ahol a geometriai normál BÁRMELY csúcsnormállal ellentétes — különben a QA (és a motor) CCW/degenerált háromszöget lát.
- Lightmap: a hálót 6 domináns-normál klaszterre bontani, mindegyik saját síkvetítéses KxK patch-et kap (az átfedő, azonos irányú felületek hasonló napfényt kapnak → elfogadható).
- Domborművek: generált relief-kép luminanciájából elmosott magasságtérkép → valódi elmozdított rács (max ~2.6u), szélein 0-ra lecsengetve, 0.35u-val a falsík előtt (nincs Z-fight), kerettel.
- Szobor nem ütközik; a clip_player burok fedje a legmagasabb pontot is (kereszt).
- Költség: ~26k tri szobor + 3×7k relief → össz. 120k tri / 140k vertex, bőven a limiteken belül.

## 13. Tudásbázis-alapú audit (v1.5.1) – KRITIKUS: brush-entitás origin dupla eltolás
- **Hiba (v1.0–v1.5 óta lappangott):** a `trigger_use_touch` (SD `bombzone` A/B, `bombtrigger`) és `trigger_multiple` (CTF `allied_flag`/`axis_flag`) entitások `"origin"` kulcsot kaptak (a doboz közepe / zászlótalp), a `*N` inline modell geometriája viszont **világkoordinátás** maradt. A motor (`SV_LinkEntity`: absmin = origin + model mins) az origint **még egyszer hozzáadja** → a triggerek a pályán kívülre kerültek (pl. bombzone A tényleges közepe `(688, 1776, 200)` a `(344, 888, 100)` helyett). Következmény: SD-ben nem lehetett telepíteni/hatástalanítani, CTF-ben nem lehetett zászlót felvenni/leadni.
- **Miért nem fogta meg a QA:** minden ellenőrzés a builder (világkoordinátás) adataiból dolgozott, nem a BSP `LUMP_MODELS` + entitás-origin kombinációjából.
- **Javítás:** a compiler a submodel brushokat (axiális határok és ferde síkok `d' = d − n·o`) és a modell-AABB-t az entitás origójához képest **lokálisan** írja (mint a `cod2map` origin brush esetén); a `.map` exportba 16u-s `origin` tool-brush kerül, hogy Radiant/`cod2map` újrafordítás is ugyanezt adja.
- **Új QA-kapu:** `BSP model bounds + entity origin == szándékolt világ-AABB` minden `*N` modellre (`cod2_qa_audit.py` 1b).
- **Szabály:** origin kulcs ⇔ lokális geometria. Origin nélkül a `.origin` (0,0,0) lenne (SD ikon a pálya közepén, KB III.7) — tehát origin kell, de akkor a geometriát el kell tolni.
- **Egyéb audit-eredmények:** material limit címke 1224 → **1024** (CoD2 globális ERR_FATAL); `fogbank_small_duhoc.efx` és `tank_fire_engine.efx` a gyári MP `mp_burgundy`-ban is szerepel → MP-biztos; a LightGrid csak 4 színt használ (kozmetikai: lapos játékos/fegyver-megvilágítás) – későbbi fejlesztés.
- **Tanulság:** minden „bináris” auditot a lefordított BSP-ből kell független szkripttel végezni (`kb_audit.py`), nem a generátor belső adataiból.

## 14. Nagy távoli műemlékek részletezése SmoothMesh + procedurális dombor-textúrákkal (v1.6 – Országház & Lánchíd)
- **Módszer:** a pálya határán kívüli (Sector 0) kiemelt műemlékeket nem brush-dobozokból érdemes felépíteni (mert az növeli a `.map` méretét és a koplanáris Z-fight kockázatot), hanem **irány- és AO-klaszterezett `SmoothMesh` TriangleSoupokból** (`0` ütköző brush, `0` BSP node többlet, simított csúcsnormálok + éles `>65°` párkánytörések) és célzott Sobel+AO dombor-textúrákból (`budavar_parl_gothic`, `budavar_parl_dome`, `budavar_bridge_pylon`, `budavar_bridge_truss`).
- **Áttört korlátok / merevítőrácsok CoD2 DX7+DX9 alatt:** alfa-kivágásos (alpha-test) rács helyett opák `world_opaque` (`phong_replace`) X-rács textúra mélyre árnyékolt sötét háttérrel és erős Sobel normál+AO kiemeléssel (`budavar_bridge_truss`) — távolról éles rácsszerkezetnek látszik, nincs mipmap-eltűnés vagy DX7/sortKey átlátszósági hiba.
- **Lightmap-atlasz összetett épületeknél:** egyetlen nagy épület (`SmoothMesh`) ellentétes fekvésű (napos vs. árnyékos, ill. mély árkád-AO) falait `4×4`-es irány+AO lightmap-alcellákba (`[0.06, 0.94]^2`) kell csomagolni, hogy a szomszédos lightmap-texelek ne vérezzenek át.
- **Tükrözött SDF szobrok (Lánchíd 4 Marschalkó-oroszlánja):** ha egy lokális SDF-ből generált hálót negatív determinánsú transzformációval tükrözünk (`det(R) < 0`, pl. Buda `+X` vs. Pest `-X`), a háromszög-indexeket meg kell fordítani (`[0, 2, 1]`), különben a körüljárás (`CW` vs. `CCW`) átfordul és a szobor kifordul!
- **Költség:** Országház (`17 778` tri) + 3 Duna-híd és 4 SDF oroszlán (`21 662` tri) együtt is csak `+1` lightmap-oldalt (`3 -> 4 / 31`) és `208 589 / 524 288` össz-vertexet igényel, `0` Z-fighttal és `0` extra ütköző brushsal.

## 15. Korlátokra, mellvédekre és szegélyekre felugrás fizikája CoD2 1.3-ban (v1.7)
- **Kritikus CoD2 fizikai szabály (`jump_height = 39.0`):** a CoD2 1.3 alap ugrásmagassága `39.0` egység, és a levegőben (`groundEntityNum == ENTITYNUM_NONE`) **nincs** `+18u` `STEPSIZE` felléptetés (a guggolás pedig a fejtetőt húzza `70 -> 50`-re, nem a talpat emeli!). Emiatt a klasszikus `42–44u`-s mellvédekre, erkélykorlátokra és `44–48u`-s láda/homokzsák clipekre **nem lehet felugrani**!
- **Kötelező felugorható korlát- és szegélyméretek:**
  1. Minden felugorhatónak szánt mellvéd, balusztrád, erkélykorlát, pult, láda és homokzsák ütköző teteje **`34–36u`** legyen a szomszédos padló felett (`collide=True` fedkő + pontosan a fedkőig érő `clip_player`), vagy legyen előtte `14–22u` magas, legalább `8–10u`-val kiálló ütköző lábazat (`plinth`), illetve járműveknél kétlépcsős (`32–34u` motorháztető -> `50–58u` tető) clip.
  2. **Beltéri lépcsőkorlátok belmagassága:** a korlát teteje és a mennyezet/gerendák alja között maradjon **`≥ 73–74u` szabad belmagasság** (pl. `104u` belmagasságú 2. emeleten `30u` magas korlát -> `74u > 72u`), különben álló ugráskor a játékos feje felütközik a plafonba.
  3. **Pályaszéli mellvédek (`map-escape` védelem láthatatlan tetőblokkolás nélkül):** a láthatatlan perem-`clip_player` fal SOHA ne a mellvéd tetején üljön, hanem a mellvéd **külső síkján** (`X = +960`, `Y = +1344`), így a játékos fel tud ugrani a `28–32u` széles kőmellvédre és lőrésekbe kilőni, miközben a külső síkon nem tud leesni a pályáról.
  4. **Kovácsoltvas kerítések kétoldali kőpárkánnyal:** `36u` magas, `28u` széles `collide=True` kő fedkő + középen vékony (`±1.5u`) vasrács-`clip_player` -> mindkét oldalon `12.5u` szabad kőperem marad, amire a `32×32`-es játékos ráugorhat és átlőhet a rácson.

## 16. Élethű Duna-víz, tömeges bejárható SDF szobrászat és neogótikus templombelső (v1.8)
- **Miért csúnya a szinusz-rácsos víz, és hogyan lesz fotorealisztikus DX7+DX9-ben (`budavar_danube_water`):**
  - Két merőleges szinuszhullám (`sin(x)+sin(y)`) + nagy fényű csúcs-csillanás (`+115*glint`) periodikus **pöttyös/sakktábla** ismétlődést okoz, főleg kis (`256u`) ismétlődési skálán.
  - **Megoldás:** `1024×1024`-es, **2-lépcsős domain-warped anizotróp fBm** textúra (folyásirányban megnyújtott szél- és áramláshullámokkal, lágy fresnel/szélcsíkokkal, `512u` világskálán, zéró szabályos csúcsráccsal) + ívelt folyómederhez igazított **`22×88`-as `SmoothMesh` vízfelszín**, görbe vonalú (curvilinear) folyásirányú UV-vel és vertex/lightmap-be sütött budai/pesti/Margit-szigeti partmenti sötétítéssel, Lánchíd/Margit híd/Erzsébet híd alatti árnyéksávokkal és középső napsugár-fénysávval.
- **Minden bejárható szobor Szent István-szintű SDF + Surface Nets hálóra cserélése (`playable_statues_sdf.py`):**
  - Egy archetipikus szobrot elég egyszer voxelizálni + Taubin-simítani + visszavetíteni, majd a többi példányhoz a már elkészült, `0` szálkás / `0` hajtott háromszögű lokális hálót gyorsítótárból klónozni (`det(R) < 0` tükrözéskor kötelező `[0, 2, 1]` indexfordítás!).
  - A bejárható zónán belüli szobrok (`Árpád-vezérek`, `Turul + Attila kardja + 3D címer`, `Habsburg-urnák`, `Oroszlános-kapu Fadrusz-oroszlánjai`, `Mátyás kútja` vadászcsoport, valamint a templombelső `5` főoltár-szentje és `III. Béla + Anna királyné` szarkofág-fekvőszobrai) `0` extra ütköző brushsal (`SmoothMesh`), külön pontosan méretezett `clip_player` burokkal készülnek, így a teljes pálya `372 534 / 524 288` vertexen és mindössze `4 / 31` lightmap-oldalon marad.
- **Neogótikus templombelső `SmoothMesh` akkumulátor & karzati szabadon-hagyási szabály (`church_matyas_interior.py`):**
  - Bordás csillag- és keresztboltozatok, zárókövek, kötegelt pillérek, főoltár-retabló, szószék, szarkofág, orgona, 3 kerékcsillár, 3D ablak-rózsa mérművek és padvégek egyetlen anyag- és normál-klaszterezett `SmoothMesh` akkumulátorba gyűjthetők (`0` Z-fight, `0` BSP csomópont-növekedés).
  - **Kritikus karzat-ütközési lecke:** szűk emeleti karzaton (pl. királyi oratórium `Y = 600..672`) a falra szerelt berendezések (orgona) és `clip_player` dobozaik mélységét mindig a `32×32`-es játékos-doboz fél-szélességéhez (`±16u`) kell méretezni a lépcsőkilépőhöz és a szemközti korlát ugrófelületéhez képest (`Y = 600..614 < 616.5`), különben a lépcső teteje vagy a mellvéd-ugrás beakad!

## 17. Kettős kompatibilitású DX9 Normal Mapek, 174-színű LightGrid, ólomüveg-fényfoltok és 1943-as élő város (v1.9)
- **Kettős kompatibilitású CoD2 1.3 DX9 DXT5 Normal Map (`RGBA = (nx, ny, nz, nx)`):**
  - Ha a tangent-space normáltérképet `R=nx, G=ny, B=nz, A=nx` csatornakiosztással kódoljuk DXT5 (`0x0D`, `semantic=3` a `MaterialTextureDef`-ben, egységvektorra újranormalizált mip-piramissal, mérsékelt `~0.38–0.48` amplitúdóval, `< 64` bájt útvonalhosszal), akkor **egyformán helyesen** dekódolja mind a CoD-féle DXT5nm (`tex.a, tex.g`), mind a szabványos RGB tangent-space shader, miközben DX7-ben az albedóba sütött Sobel-domborulat érintetlen marad!
- **174-színű irányfüggő LightGrid (`LUMP_LIGHTGRIDENTRIES` & `LUMP_LIGHTGRIDCOLORS`):**
  - A korábbi 4-színű statikus LightGrid (amely a KB-audit egyetlen `WARN` jelzése volt) k-means kvantálással **174 irányfüggő `u8 rgb[3][8]` színre** bővítve (valós napfény-sugárkövetés + pontfények távolságcsillapítása + zóna-specifikus felső/alsó félgömb-visszaverődés, szigorúan növekvő `(key, low & 0xFE)` sorrendben, `low & 2 == 0`) **0 WARN / 0 FAIL** eredményt adott a független tudásbázis-auditon (`56 PASS`), és valós fényátmenetet ad a fegyverekre és játékosokra kültér, templom és kazamata között.
- **Színes ólomüveg-fényfoltok és kontakt-AO a lightmapben (`LUMP_LIGHTBYTES`):**
  - A Mátyás-templom keleti és északi ólomüveg ablakainak kobalt/rubin/borostyán/smaragd fénypászmái + a fal-padló csatlakozásoknál alkalmazott enyhe `10–13%`-os kontakt-AO közvetlenül a lightmap mind a 4 csatornájába egyenletesen beégetve nulla extra draw-call költséggel (`5 / 31` lightmap oldal) működik DX7-ben és DX9-ben is.
- **Tömbösített, önellenőrzött `SmoothMesh` bővítőmodulok (`interiors_v19_sculpted.py`, `exterior_1943_living_city.py`, `danube_funicular_ships_v19.py`):**
  - 4 párhuzamos, diszjunkt fájltulajdonú alügynökkel, szigorú előzetes vertex-keretekkel és beépített `>= 56u` spawn/lépcső/ajtó/ugrókorlát szabadonhagyási önellenőrzéssel első futásra **`100% PASS`** (`444 982 / 524 288` vertex, `0` Z-fight, `14/14` lépcső, `29/29` ugrókorlát, `56 PASS / 0 WARN / 0 FAIL`) integráció érhető el.

## 18. 3D térbeli hangtér (Templomi Gregorián), `soundaliases/*.csv` és áttetsző 3D napfénypászmák (v2.0)
- **CoD2 1.3 3D térbeli hangok (`soundaliases/mp_budavar.csv` + `sound/budavar/*.wav`):**
  - A gyári CoD2 1.3 `soundaliases/<map>.csv` **kötelezően pontosan 24 oszlopos** fejlécet vár (`name,sequence,file,vol_min,vol_max,vol_mod,pitch_min,pitch_max,dist_min,dist_max,channel,type,probability,loop,masterslave,loadspec,subtitle,compression,secondaryaliasname,volumefalloffcurve,startdelay,speakermap,reverb,lfe percentage`), tiszta 7-bites ASCII-ban, `loadspec=all_mp`, `type=loaded`, `channel=auto`, `vol_mod=emitter`/`element`, és `0` gyári alias felülírással.
  - A 3D `playLoopSound(...)` és `playSound(...)` `script_origin` entitásokról **16-bites mono PCM 22050 Hz `.wav`** fájlokkal működik megbízhatóan (varratmentes loop-keresztátúsztatással); az időszakos harangszó szálát `thread budavar_church_bell_loop();` hívással kell indítani úgy, hogy `main()` maradjon `wait`-mentes, a szál `for (;;)` ciklusában pedig minden ágon legyen `wait` (`developer 1 + logfile 2` biztos!).
- **Áttetsző 3D napfénypászmák (`budavar_godray_beam`, `phong_blend`, DXT5):**
  - Ha a nulla-alfás (átlátszó) széleken fekete `(0,0,0)` RGB-t hagyunk, a bilineáris/mipmap szűrés sötét keretet húz a napsugár szélére! A `zero_alpha_rgb=(255, 238, 188)` meleg napsugár-szín megtartása minden 0-alfás pixelben + `4px` tiszta `alpha=0` perem + `clamp=True, cull_none=True` teljesen eltünteti az éles poligon-széleket DX7/DX9-ben és WebGL-ben is.
- **Vertex-keret menedzsment az 524 288-as határ közelében:**
  - A Sector 0 elavult placeholder blokkjainak (régi Clark Ádám tér domb, régi Bazilika, Gresham, Vigadó) eltávolításával a teljes `v2.0` pálya **491 140 / 524 288 vertexen** (`33 148` szabad tartalékkal), **`5 / 31`** lightmap-oldalon és **`56 PASS / 0 WARN / 0 FAIL`** tudásbázis-audittal zárt.

## 19. Nulla configstring-szivárgású `[F]` UX Easter Eggek & CoD2 1.3 HUD-szabályok (v2.1)
- **KRITIKUS CoD2 vs. CoD4 különbség (minitérkép):** a `maps\mp\_compass::setupMiniMap(...)` **CoD4/WaW funkció**, CoD2 1.3-ban NEM létezik (`unknown function` szerverhiba lenne!). CoD2 1.3-ban taktikai felülnézeti térképet **`kind="2d"` `precacheShader("budavar_tactical_map")` + `newClientHudElem(player)`** segítségével kell megjeleníteni (pl. az 1943-as tiszti térképasztalnál `[F]`-fel 6,5 mp-re nyitható, lövésre vagy újabb `[F]`-re azonnal bezáródó HUD-rétegként).
- **Nulla `CS_LOCALIZEDSTRINGS` configstring-szivárgás `[F]` promptoknál:**
  - Dinamikus `hudElem setText(...)` hívásokat SOHA ne használjunk tömegesen MP-ben (minden egyedi string véglegesen foglal egy configstring slotot).
  - Megoldás: egyetlen újrafelhasználható 2D HUD réztábla shader (`budavar_use_hint`, `256×64`, `2` `precacheShader` összesen `< 5` PAM-limit!) jelenik meg közelségre, a 12 műemlék történelmi felirata és a `7/7 Budavár Felfedező` visszajelzés pedig tiszta 7-bites ASCII `iprintln` / `iprintlnbold` hívással megy (`0` configstring-foglalás, nincs `ő/ű` üres-négyzet hiba angol CoD2 klienseken sem!).
- **Ütközésmentes `[F]` élmény SD-ben és többemeletes épületekben:**
  - Minden `[F]` pontnak külön `z_min..z_max` emelet-sávja, felfutó élű `useButtonPressed()` észlelése, cooldown-ja és explicit SD `bombzone` A/B kizárása van, így a bomba telepítése/hatástalanítása sosem ütközik szobor-vizsgálattal.
- **Lövésre konduló harang & holló (`trigger_damage`):** `m.add_trigger_box(..., classname="trigger_damage")` két origin-lokális `*6`/`*7` submodellel + `.map` `origin` brushsal (`0` extra vertex, `58 PASS / 0 WARN / 0 FAIL`!).




