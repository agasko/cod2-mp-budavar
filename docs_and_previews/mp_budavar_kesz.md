# Call of Duty 2 (Patch 1.3) – `mp_budavar` (`zzz_mp_budavar.iwd`) Elkészült Pályacsomag (v1.4)

## v1.4 – Lépcsők, kilépésgátlás, égbe olvadó 3D Budapest

| Terület | Változás |
| :--- | :--- |
| **Lépcsők (14/14)** | Mind a 14 lépcső újra `add_stairs(...)` alapokon: tömör test a fokok alatt (`solid_under`, nem lehet alá bebújni/kiesni), láthatatlan `clip_player` rámpa (sima feljutás, nem akad meg a fokon), ≥40–48u pihenők, lépcsőnyílás-korlátok. Érintett: Kazamata É + középső, Tárnok polgárház, Halászbástya Főtorony, Mátyás Oratórium, Palota díszlépcső + Stöckl-lépcső |
| **Kilépés a pályáról** | Új `clip_player` falak: Halászbástya pártázat/É-ablakok/kurtina, Szt. István-szobor, Rampart keleti mellvéd, Mátyás mesterlövész-ablakok, Kazamata É kijárat alatti caulk-tömítés |
| **Ég ↔ panoráma** | A 4 körpanoráma `phong_blend` (alfás) materiál lett: DXT5 alfa 255→0 lágy átmenet a horizont fölött, légköri párásítás (28% telítettségcsökkentés + köd felé húzás), így nincs „képkeret” él, az ég átlátszik |
| **3D térhatás** | Szektor 0 újraírva: domborzati heightfield (Várhegy, Gellért-hegy, Budai-hegyek), forgástest kupolák/tornyok, elforgatott háztömbök, szalag-rakpartok — **530 SmoothMesh** (~30k vertex, ~32k háromszög) valódi TriangleSoupként a BSP-ben, saját sütött lightmap-patch-ekkel; hengeres horizontgyűrű `R=4450` (64 szegmens) a szögletesség ellen |

> [!NOTE]
> Friss mérés (v1.4 build, ezen a gépen futtatva): IWD **5.73 MB / 88 fájl**, BSP **20.2 MB**, Surfaces **590**, Vertices **112 481**, Tris **72 868 (100% CW)**, Materials **45**, Lightmap **3/31** lap, Brushes **5 373** (95,4% detail), **0 Z-fight**, Stairs **14/14**, Doorways **13**, Spawns **76**, ORACLE PASS, QA: **100% PASS**.

> [!IMPORTANT]
> A lépcsők és clip-ek gépi audittal ellenőrzöttek; javasolt egy rövid játékbeli `/devmap mp_budavar` bejárás a végső visszaigazoláshoz.

---


> [!IMPORTANT]
> A pálya közvetlenül játszható **Call of Duty 2 v1.3** formátumban készült el ([zzz_mp_budavar.iwd](file:///home/antigravity/cod2_budavar/zzz_mp_budavar.iwd), **5.32 MB**, **88** csomagolt fájl) — nincs szükség CoD2 Mod Tools vagy Radiant fordításra. Mind a **7 szektor (0–6)** „Lego-szintű” 3D mikro-architektúrára és **4-rétegű 360°-os 3D budapesti körpanorámára** lett felújítva (**5 549** brush, **95,7% `detail` `[134217728]`**, **0 Z-fighting**, **0 hiányzó/számozott textúra**, **0 SP-only `misc_model`**).
>
> A **v1.3** kiadás **41 saját fejlesztésű, relief-baked `DXT5 IWi v5` textúrával és bináris `phong_replace` materiállal** váltja ki az összes gyári `.gdf`-függő brush-felületet (`0` külső textúra a brushokon, `0` `$default`/`case` számozott kocka), valamint valós 3D-ben építi fel a pályahatáron túli Budapestet a Duna-mederrel, a Lánchíddal, az Országházzal, a Bazilikával, a Gellért-heggyel (1943-as Citadella), a Budai-hegyekkel és a simán égbe olvadó `R = 4250` horizontgyűrűvel.

![mp_budavar töltőképernyő](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/loadscreen_mp_budavar.jpg)

---

## 1. Gyors Telepítés és Indítás (CoD2 1.3)

1. Másold a lefordított [zzz_mp_budavar.iwd](file:///home/antigravity/cod2_budavar/zzz_mp_budavar.iwd) fájlt a Call of Duty 2 telepítési könyvtárának `main/` mappájába:
   ```text
   Call of Duty 2/main/zzz_mp_budavar.iwd
   ```
   *(Ha korábbi verzió (`v1.0`–`v1.2`) van a `main/` mappában, írd felül az újrafordított fájllal, majd indítsd újra a CoD2 1.3 klienst.)*
2. Indítsd el a **Call of Duty 2 Multiplayer (1.3)** klienst:
   - **Menüből:** *Start New Server* → a pályalistában válaszd a **`Budai Var & Halaszbastya`** (`mp_budavar`) térképet.
   - **Konzolból (`~`):**
     ```text
     /g_gametype sd
     /map mp_budavar
     ```
     *(Szabad bejáráshoz / teszteléshez: `/devmap mp_budavar`, játékmódok: `sd`, `tdm`, `dm`, `ctf`, `hq`.)*

> [!TIP]
> A szerkeszthető CoD2 Radiant forrásfájl elérhető a [mp_budavar.map](file:///home/antigravity/cod2_budavar/map_source/mp_budavar.map) útvonalon, az interaktív 3D WebGL előnézet pedig megnyitható a [budavar_3d_preview.html](file:///home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_3d_preview.html) artifactban (`40` beágyazott egyedi WebP textúrával és teljes 3D-s külső körpanorámával).

---

## 2. 4-Rétegű Valós 360°-os 3D Budapesti Környezet (Pályahatáron Túl)

A pálya ragyogó nyári napsütésben (`sky_toujane` + `r_sun_fx_position "-53 118 0"` + 2×4 MB raytraced napfény-árnyéktérkép + `setExpFog(0.000050, 0.75, 0.84, 0.95, 0)`) játszódik. A lapos földszőnyeg és a 4 szögletes panorámalap helyett teljes **4 rétegű 3D dioráma** veszi körül a Budai Várat `±4608` unitig:

1. **1. réteg – Várhegy & Aljzat:** Többlépcsős dolomit sziklafalak (`budavar_cliff_rock`) a Halászbástya és a Bástyasétány alatt, keleti Várfok/Várkert Bazár árkádos teraszok, a Budavári Sikló sínpályája és állomásai, déli Nagy-Rondella bástyatorony, Víziváros (`Szent Anna-templom` ikertornyokkal), Tabán és Krisztinaváros utcahálózatai.
2. **2. réteg – Duna & 3D Hidak:** Fényvisszaverő Duna-víztükör (`budavar_danube_water`), budai és pesti kőrakpartok (`±4200`-ig), gőzhajó uszályokkal, a **Széchenyi Lánchíd** 4 pillérrel, kőpilonokkal, feszített catenary acélkábelekkel és függesztőrudakkal, északon a **Margit híd**, a **Margit-sziget** és a **Víztorony**, délen az **1943-as korhű Erzsébet-híd** fehér kábeltornyaival.
3. **3. réteg – Pesti Műemlékek & Budai-hegyek:** Teljes **3D Országház** (északi/déli szárnyak, neogótikus fiálék, 12-szögű főtömeg és huszártorony `Z=+336`-ig), **Szent István-bazilika** nagy kupolával és ikertornyokkal, **Pesti Dunakorzó** palotái és többsoros belvárosi 3D háztömbök, délen **3D Gellért-hegy** dolomitsziklái és az **1943-as Habsburg Citadella** (az 1947-es Szabadság-szobor nélkül), nyugaton **3 átlapolódó 3D budai hegygerinc** a **János-hegyi Erzsébet-kilátóval**.
4. **4. réteg – `R = 4250` 16-szögű Hengeres Horizontgyűrű:** A 4 égtáj panorámája `96px`-es ciklikus koszinuszos oldal-összemosással (`Kelet → Dél → Nyugat → Észak → Kelet`), a felső `28%` simán beleoldva a `sky_toujane` egének `RGB(184,212,242)` kékjébe, sarkok és kemény képkeret-élek nélkül.

````carousel
![Keleti panoráma: Duna, Széchenyi Lánchíd, Országház és Szent István-bazilika](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_vista_east.jpg)
<!-- slide -->
![Déli panoráma: Gellért-hegy dolomitsziklái és az 1943-as korhű Habsburg Citadella (az 1947-es szobor nélkül)](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_vista_south.jpg)
<!-- slide -->
![Északi panoráma: Víziváros, Margit híd és a Margit-sziget a Duna közepén](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_vista_north.jpg)
<!-- slide -->
![Nyugati panoráma: Krisztinaváros, Vérmező és a Budai-hegység a János-hegyi Erzsébet-kilátóval](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_vista_west.jpg)
````

---

## 3. Bejárható Ikonikus Épületbelsők (4 Épület + Föld Alatti Kazamata)

Minden fő építészeti látványosság belülről is teljesen feltérképezett, több irányból megközelíthető, lépcsőkkel és fedezékekkel ellátott harctér:

```mermaid
flowchart TD
    subgraph North["Északi Szektor (Allies Spawn & Bomba A)"]
        HB["1. Halászbástya Főtorony (Földszinti csarnok + lépcső + Emeleti kilátó)"]
        MT["2. Mátyás-templom (Mária-kapu, freskós főhajó, oltár + Királyi Oratórium karzat)"]
        SZI["Szentháromság tér & Szent István lovasszobor (Bomba A / CTF Allies)"]
    end

    subgraph Mid["Középső 3 Sávos Szektor"]
        RAMP["Keleti sáv: Dunai Bástyasétány & Turul-terasz (Z=+40)"]
        TARNOK["Középső sáv: 3. Tárnok u. Barokk Polgárház (Üzlettér + 2. emelet + 2 erkély)"]
        KAZ["Nyugati / Alsó sáv: Budavári Kazamata sziklaalagút (Z=-128, 3 lépcsőfeljáró)"]
    end

    subgraph South["Déli Szektor (Axis Spawn & Bomba B)"]
        PAL["4. Budavári Palota: Szent István-terem + Korinthoszi Oszlopos Loggia"]
        HUN["Habsburg-kapu, Hunyadi-udvar, Mátyás kútja (Bomba B) & Oroszlános-kapu"]
    end

    HB --> SZI
    MT --> SZI
    SZI -->|Schulek-lépcső| RAMP
    SZI -->|Tárnok utca| TARNOK
    MT -->|Északi lejárat| KAZ
    TARNOK -->|Pincelejárat| KAZ
    RAMP --> HUN
    TARNOK -->|Habsburg-kapu| HUN
    KAZ -->|Vízhordó feljáró| PAL
    PAL <--> HUN
```

| # | Bejárható Ikonikus Helyszín | Szintek & Kapcsolatok | Belső Részletek & Taktikai Fedezékek |
| :--- | :--- | :--- | :--- |
| **1.** | **Halászbástya Északi Főtorony** | Földszint (`Z=+64`) + Emeleti kilátó (`Z=+208`) | Sóskúti mészkő boltívek, belső lépcső, egyedi 3D tölgyfa bútorzat & bronz csillár, 360°-os kilátók a Dunára |
| **2.** | **Mátyás-templom (Nagyboldogasszony)** | Főhajó (`Z=+64`) + Királyi Oratórium (`Z=+176`) | Nyugati és déli Mária-kapu, Schulek-féle gótikus falikárpit-freskók, 3D tölgyfa padsorok (`budavar_dark_oak`), főoltár, 3D csillárok, mesterlövész karzat |
| **3.** | **Tárnok utcai Barokk Polgárház** *(Ruszwurm / Arany Sas Patika)* | Pincekapcsolat + Földszint (`Z=0`) + Emelet (`Z=+124`) + 2 Erkély | Boltíves üzlettér fa pulttal és 3D asztalokkal, belső lépcső a Kazamatába és a 2. emeleti polgárlakásba, északi és déli kovácsoltvas erkélyek |
| **4.** | **Budavári Palota – Szent István-terem & Loggia** | Díszterem (`Z=0`) + Korinthoszi Loggia (`Z=+140`) | Diófa és Zsolnay-kazettás falburkolat, vörös bársonyszőnyeg (`budavar_royal_carpet`), Zsolnay kandalló (`budavar_zsolnay_hearth`), kazettás mennyezet, belső díszlépcső + külső Stöckl-lépcső |
| **+1** | **Budavári Kazamata (Labirintus)** | Föld alatti boltozat (`Z=-128`) | 3 lépcsőház (Mátyás-templom előtér, Polgárház pince, Palota előtér), falilámpák, benzineshordók, ládák, fáklyafény és ködeffekt |

---

## 4. 41 Egyedi `DXT5 IWi v5` Textúra, 1943-as Plakátok & Zero-SP Kellékek

A CoD2 1.3 motor a `.gdf` nélküli külső shader-neveknél hibaként számozott `$default` (fekete/fehér számkockás) placeholder textúrát jelenít meg, ezért **mind a 47 korábbi gyári brush-anyagot lecseréltük 41 saját fejlesztésű, domborzatilag árnyékolt (Sobel + napfény relief-baked) egyedi `DXT5 IWi v5` + bináris `phong_replace` materiállal** (`iwi_material_builder.py`), és minden SP-specifikus `misc_model`-t kizárólag Core-MP hitelesített XModelre (`26` db) vagy egyedi 3D `detail`-brush szerkezetre (`3D csillárok`, `templomi padok`, `asztalok/székek`, `kovácsoltvas kapu`, `Flak 88 üteg`) cseréltünk.

````carousel
![1943-as magyar Légoltalmi Hirdetmény – Elsötétítés és Óvóhely iránymutató](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_poster_legoltalom.jpg)
<!-- slide -->
![1943-as Tungsram Orion Rádió és Kripton Lámpa plakát (Újpest)](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_poster_tungsram.jpg)
<!-- slide -->
![1943-as Stühmer Csokoládé és M. Kir. Operaház (Erkel: Bánk Bán) hirdetmény](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_poster_stuhmer.jpg)
<!-- slide -->
![Korabeli budapesti I. kerületi zománcozott utcatáblák (Szentháromság tér, Tárnok utca, Hunyadi udvar)](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_sign_utcatabla.jpg)
<!-- slide -->
![Erkélyekről és a Palota loggiájáról lelógó CoD2 tengelyhatalmi Wehrmacht zászló](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_banner_axis.jpg)
````

### Egyedi Seamless Építészeti `.iwi` Textúrák Válogatása (`41` db csomagolva a `.iwd`-ben)
````carousel
![Zsolnay mázas pirogránit tetőcserép (Mátyás-templom)](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/tex_zsolnay_roof_tiles_1796213371065.jpg)
<!-- slide -->
![Faragott sóskúti mészkő kváderfal (Halászbástya)](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/tex_soskut_limestone_1796213371110.jpg)
<!-- slide -->
![Mátyás-templom belső aranyozott neogótikus freskó](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/tex_matyas_fresco_1796213409763.jpg)
<!-- slide -->
![Szent István-terem diófa és Zsolnay falburkolat](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/tex_st_stephen_walnut_1796213443120.jpg)
````

---

## 5. Mind a 7 Szektor (0–6) 3D Mikro-Architektúra Összesítése

Minden szektorban a fő záró szerkezeti falak `structural` (`0`), míg az összes díszítő és építészeti mikro-elem `detail` (`134217728`, `caulk` érintkező hátoldalakkal) besorolást kapott — így elkerülhető a BSP-széttöredezés és a `MAX_MAP_VISIBILITY` hiba:

| Szektor | Terület & Főbb 3D Részletek | Structural (`0`) | Detail (`134217728`) | Összes Brush | Z-Fight |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Szektor 0** | `±4608` égbolt-héj, 4-rétegű 3D Budapest (Várhegy, Víziváros, Duna + 3 híd, Országház, Bazilika, Gellért-hegy/Citadella, Budai-hegyek, `R=4250` 16-szögű horizont) | 22 | 599 | **621** | **0** |
| **Szektor 1** | Tárnok utca központi hub, 2 szintes barokk polgárház + erkélyek, nyugati házsor, járdaszegélyek, 3D asztalok, plakátok | 111 | 1 517 | **1 628** | **0** |
| **Szektor 2** | Halászbástya terasz, Schulek-lépcső & harcos szobrok, 6 ikeroszlopos dunai árkádsor, 2 szintes Főtorony, 3D bútorok, Szent István lovasszobor (Bomba A) | 40 | 1 270 | **1 310** | **0** |
| **Szektor 3** | Mátyás-templom: 12 támpillér fiálékkal, 3 bélletes Mária-kapu, rózsa/csúcslándzsa ablakok, 3D padsorok & csillárok, 3 tornyú főoltár, Királyi Oratórium, 5 szintes Mátyás-torony | 28 | 552 | **580** | **0** |
| **Szektor 4** | Keleti Dunai Bástyasétány 7 pártázattal & 6 vízköpővel, Turul-terasz & 3D bronz Turul, 4 neobarokk Habsburg-kapu pillér + 3D kovácsoltvas kapu & kerítés | 8 | 376 | **384** | **0** |
| **Szektor 5** | Hunyadi-udvar, Hauszmann-pavilon, Mátyás kútja (Bomba B), Oroszlános-kapu, 3D Flak 88 üteg, Szent István-terem + Korinthoszi Loggia + 12 szögű Palotakupola | 20 | 739 | **759** | **0** |
| **Szektor 6** | Föld alatti Budavári Kazamata: 5 bordás téglaboltozat, tölgyfa dúcolás, 3D öntöttvas padlórács, 3D fali lámpások, 3×16 fokos lépcsőház | 9 | 258 | **267** | **0** |
| **ÖSSZESEN** | **Teljes `mp_budavar` (`51 000` soros `iwmap 4` `.map`)** | **238** | **5 311** (`95,7%`) | **5 549** | **0** |

---

## 6. Teljes Körű CoD2 1.3 Motor-, Textúra-, Játszhatósági és UX/UI Audit

A lefordított [mp_budavar.d3dbsp](file:///home/antigravity/cod2_budavar/iwd_staging/maps/mp/mp_budavar.d3dbsp) és [zzz_mp_budavar.iwd](file:///home/antigravity/cod2_budavar/zzz_mp_budavar.iwd) csomagot a visszafejtett Call of Duty 2 v1.3 C++ betöltőrutinokkal ([verify_cod2_engine.cpp](file:///home/antigravity/cod2_budavar/tools/verify_cod2_engine.cpp) — `CM_LoadMapFromBsp` + `CMod_PartionLeafBrushes_r` + `R_LoadWorldInternal` + `R_DetermineLightmapCoupling`) és a szigorított [cod2_qa_audit.py](file:///home/antigravity/cod2_budavar/tools/cod2_qa_audit.py) vizsgálórendszerrel validáltuk:

| Ellenőrzési Terület | Vizsgált Paraméterek & Eredmény | Státusz |
| :--- | :--- | :---: |
| **Kimeneti `.iwd` csomag** | [zzz_mp_budavar.iwd](file:///home/antigravity/cod2_budavar/zzz_mp_budavar.iwd) (`5.73 MB`, `88` fájl, hibátlan ZIP CRC, előre perjeles útvonalak) | **PASS** |
| **CoD2 1.3 C++ Oracle & Limitek** | `IBSP v4` (`20.2 MB`), Materials `45/1224`, Lightmap `3/31` (`12 288 KB`), **LightGrid `49 989` pont (`4` paletta)**, Planes `91/65536`, Brushes `1693/16384` (`Submodels=5`), Leafs `26`, LeafBrushNodes `1589`, Surfaces `590`, Vertices `112 481/524288`, Tris `72 868` (**`100% CW`**, `0` CCW, `0` degenerált), Static Models `26/65535` (100% Core-MP), Server GEntities `83/1024` | **PASS** |
| **Zero Z-Fighting & `.map` Szintaxis** | **0** átfedő látható sík mind a 7 szektorban (0–6); `51 000` soros `iwmap 4`, `1 468` structural + `32 178` detail + `11 131` caulk felület, `0` NaN/Inf | **PASS** |
| **Zero Számozott/Hiányzó Textúra & IWi v5** | `45` használt shader (`41` egyedi `budavar_*`/`loadscreen` bináris `phong_replace` material + `41` teljes mip-láncos, Pillow `bcn` által dekódolt & `Image_LoadDxtc` vérifikált `DXT5 IWi v5` textúra; + kizárólag `sky_toujane` és eszköz-shaderek), **`0` külső `.gdf` brush-material**, `0` `LIGHTMAP_NONE` non-sky felület | **PASS** |
| **Játszhatóság, 76 Spawn & 5 Mód** | `DM` (16), `TDM` (20), `SD` (20 + Bomba A/B + `bombtrigger`), `CTF` (20 + 2 zászló), `HQ` (5 rádió `level.radio[0..4]`) — mind a **76 spawn**, az **5 HQ rádió**, a **2 CTF zászló** és **13 kulcs-ajtó/átjáró** ütközés-, lebegés- és telefrag-mentes | **PASS** |
| **3D WebGL Előnézet UX/UI** | [budavar_3d_preview.html](file:///home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_3d_preview.html) (`1 021 KB`), `40` beágyazott WebP textúra, `88 896` vertex / `43 984` tri, valós `gl.enable(gl.CULL_FACE)`, 100% CSP-tiszta, **10/10** akadálymentes kameranézet (`±4050` repülési tér) | **PASS** |
