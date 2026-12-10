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
