# Call of Duty 2 (Patch 1.3) – `mp_budavar` (`zzz_mp_budavar.iwd`) Elkészült Pályacsomag

> [!IMPORTANT]
> A pálya közvetlenül játszható **Call of Duty 2 v1.3** formátumban készült el ([zzz_mp_budavar.iwd](file:///home/antigravity/cod2_budavar/zzz_mp_budavar.iwd), **3.73 MB**, 38 csomagolt fájl) — nincs szükség CoD2 Mod Tools vagy Radiant fordításra. Mind a **6 szektor** „Lego-szintű” 3D mikro-architektúrára lett felújítva (**4 832** brush, **95,1% `detail` `[134217728]`**, **0 Z-fighting**). A **v1.1** javítás tartalmazza a CoD2 1.3 natív **100% óramutató járásával megegyező (`CW`)** háromszög-körüljárást (teljes backface-culling javítás a padlókon/falakon), a **49 989 pontos `LightGrid`** dinamikus fényrácsot, a 4-csatornás DX9/DX7 lightmap + pontos `dP/du`/`dP/dv` normál-bázist, a tömör `duhoc_metal_bunkertrim` kovácsoltvas elemeket és a `samplerState=0x30` clampelt plakát/panoráma anyagokat.

![mp_budavar töltőképernyő](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/loadscreen_mp_budavar.jpg)

---

## 1. Gyors Telepítés és Indítás (CoD2 1.3)

1. Másold a lefordított [zzz_mp_budavar.iwd](file:///home/antigravity/cod2_budavar/zzz_mp_budavar.iwd) fájlt a Call of Duty 2 telepítési könyvtárának `main/` mappájába:
   ```text
   Call of Duty 2/main/zzz_mp_budavar.iwd
   ```
2. Indítsd el a **Call of Duty 2 Multiplayer (1.3)** klienst:
   - **Menüből:** *Start New Server* → a pályalistában válaszd a **`Budai Var & Halaszbastya`** (`mp_budavar`) térképet.
   - **Konzolból (`~`):**
     ```text
     /g_gametype sd
     /map mp_budavar
     ```
     *(Szabad bejáráshoz / teszteléshez: `/devmap mp_budavar`, játékmódok: `sd`, `tdm`, `dm`, `ctf`, `hq`.)*

> [!TIP]
> A szerkeszthető CoD2 Radiant forrásfájl is elérhető a munkakönyvtárban: [mp_budavar.map](file:///home/antigravity/cod2_budavar/map_source/mp_budavar.map), az interaktív 3D WebGL előnézet pedig megnyitható a [budavar_3d_preview.html](file:///home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_3d_preview.html) artifactban.

---

## 2. 360°-os Valós 1943-as Napos Budapesti Panoráma (Pályahatáron Túl)

A pálya ragyogó nyári napsütésben (`sky_toujane` + `r_sun_fx_position "-53 118 0"` + 4 MB raytraced napfény-árnyéktérkép) játszódik. A bástyákról, kilátókból és loggiákról kitekintve minden égtáj felé a valódi budapesti látkép tárul fel, előtte 3D-s Duna-víztükörrel és a Lánchíd budai kőpilonjával:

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
| **1.** | **Halászbástya Északi Főtorony** | Földszint (`Z=+64`) + Emeleti kilátó (`Z=+208`) | Sóskúti mészkő boltívek, belső lépcső, 360°-os lőrés-kilátók a Dunára és a Szentháromság térre |
| **2.** | **Mátyás-templom (Nagyboldogasszony)** | Főhajó (`Z=+64`) + Királyi Oratórium (`Z=+176`) | Nyugati és déli Mária-kapu, Schulek-féle gótikus falikárpit-freskók, tölgyfa padsorok (`furniture_churchpew`), főoltár, csillárok, mesterlövész karzat |
| **3.** | **Tárnok utcai Barokk Polgárház** *(Ruszwurm / Arany Sas Patika)* | Pincekapcsolat + Földszint (`Z=0`) + Emelet (`Z=+124`) + 2 Erkély | Boltíves üzlettér fa pulttal, belső lépcső a Kazamatába és a 2. emeleti polgárlakásba, északi és déli kiülős kovácsoltvas erkélyek |
| **4.** | **Budavári Palota – Szent István-terem & Loggia** | Díszterem (`Z=0`) + Korinthoszi Loggia (`Z=+140`) | Diófa és Zsolnay-kazettás falburkolat, vörös bársonyszőnyeg, Zsolnay kandalló, belső díszlépcső + külső Stöckl-lépcső a keleti oszlopcsarnokra |
| **+1** | **Budavári Kazamata (Labirintus)** | Föld alatti boltozat (`Z=-128`) | 3 lépcsőház (Mátyás-templom előtér, Polgárház pince, Palota előtér), benzineshordók, ládák, fáklyafény és ködeffekt |

---

## 4. 1943-as Magyar Utcai Plakátok, Erkélyzászlók és Egyedi Textúrák

A Tárnok utca házfalain, a Szentháromság téren és a Habsburg-kapun korhű **1943-as magyar hirdetmények** és I. kerületi zománcozott utcatáblák kaptak helyet, az erkélyekről és a Palota korinthoszi loggiájáról pedig CoD2-stílusú (Wehrmacht Balkenkreuz / Vaskereszt) tengelyhatalmi zászlók lógnak alá:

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

### Egyedi Seamless Építészeti `.iwi` Textúrák Válogatása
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

## 5. Mind a 6 Szektor „Lego-Szintű” Mikro-Architektúra Összesítése

Minden szektorban a fő záró szerkezeti falak `structural` (`0`), míg az összes díszítő és építészeti mikro-elem `detail` (`134217728`, `caulk` érintkező hátoldalakkal) besorolást kapott — így elkerülhető a BSP-széttöredezés és a `MAX_MAP_VISIBILITY` hiba:

| Szektor | Terület & Főbb 3D Részletek | Structural (`0`) | Detail (`134217728`) | Összes Brush | Z-Fight |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Szektor 0** | Zárt napos égbolt-héj, 360° budapesti panoráma, Duna & Lánchíd-pilon, alaplemez | 23 | 0 | **23** | **0** |
| **Szektor 1** | Tárnok utca központi hub, 2 szintes barokk polgárház + erkélyek, nyugati házsor, járdaszegélyek, plakátok | 111 | 1 512 | **1 623** | **0** |
| **Szektor 2** | Halászbástya terasz, Schulek-lépcső & harcos szobrok, 6 ikeroszlopos dunai árkádsor, 2 szintes Főtorony, Szent István lovasszobor (Bomba A) | 40 | 1 228 | **1 268** | **0** |
| **Szektor 3** | Mátyás-templom: 12 támpillér fiálékkal, 3 bélletes Mária-kapu, gótikus rózsa/csúcslándzsa ablakok, 6 kötegelt belső pillér, 3 tornyú főoltár, Királyi Oratórium, 5 szintes Mátyás-torony | 28 | 527 | **555** | **0** |
| **Szektor 4** | Keleti Dunai Bástyasétány 7 pártázattal & 6 vízköpővel, Turul-terasz & 3D kitárt szárnyú bronz Turul, 4 neobarokk Habsburg-kapu pillér vázákkal + 3D kovácsoltvas kerítés | 8 | 368 | **376** | **0** |
| **Szektor 5** | Hunyadi-udvar, Hauszmann-pavilon, Mátyás kútja (medence, korinthoszi oszlopok, 3D bronz vadászcsoport, Bomba B), Oroszlános-kapu iker oroszlánokkal, Szent István-terem + Korinthoszi Loggia + 12 szögű Palotakupola | 20 | 709 | **729** | **0** |
| **Szektor 6** | Föld alatti Budavári Kazamata: 5 bordás téglaboltozat zárókövekkel, tölgyfa dúcolás, 3D öntöttvas padlórács, lámpafülkék, 3×16 fokos lépcsőház kőmellvédekkel | 9 | 249 | **258** | **0** |
| **ÖSSZESEN** | **Teljes `mp_budavar` (`44 532` soros `iwmap 4` `.map`)** | **239** | **4 593** (`95,1%`) | **4 832** | **0** |

---

## 6. Teljes Körű CoD2 1.3 Motor-, Textúra-, Játszhatósági és UX/UI Audit

A lefordított [mp_budavar.d3dbsp](file:///home/antigravity/cod2_budavar/iwd_staging/maps/mp/mp_budavar.d3dbsp) és [zzz_mp_budavar.iwd](file:///home/antigravity/cod2_budavar/zzz_mp_budavar.iwd) csomagot a visszafejtett Call of Duty 2 v1.3 C++ betöltőrutinokkal ([verify_cod2_engine.cpp](file:///home/antigravity/cod2_budavar/tools/verify_cod2_engine.cpp) — `CM_LoadMapFromBsp` + `CMod_PartionLeafBrushes_r` + `R_LoadWorldInternal` + `R_DetermineLightmapCoupling`) és a teljes körű [cod2_qa_audit.py](file:///home/antigravity/cod2_budavar/tools/cod2_qa_audit.py) vizsgálórendszerrel validáltuk:

| Ellenőrzési Terület | Vizsgált Paraméterek & Eredmény | Státusz |
| :--- | :--- | :---: |
| **Kimeneti `.iwd` csomag** | [zzz_mp_budavar.iwd](file:///home/antigravity/cod2_budavar/zzz_mp_budavar.iwd) (`3.73 MB`, 38 fájl, hibátlan ZIP CRC, előre perjeles útvonalak) | **PASS** |
| **CoD2 1.3 C++ Oracle & Limitek** | `IBSP v4` (`13.62 MB`), Materials `67/1224`, Lightmap `2/31` (`8 192 KB`), **LightGrid `49 989` pont (`4` paletta, 8/8 saroktalálat)**, Planes `101/65536`, Brushes `1503/16384`, Surfaces `85` (`indexCount ≤ 28 000 < 32 767`), Vertices `75 774/524288`, Tris `37 690` (**`100% CW`**, `0` CCW, `0` degenerált), Static Models `47/65535`, Server GEntities `83/1024` | **PASS** |
| **Zero Z-Fighting & `.map` Szintaxis** | **0** átfedő látható sík az összes 7 szektorban (0–6); `44 532` soros `iwmap 4`, `1 474` structural + `27 708` detail + `9 833` caulk felület, `0` NaN/Inf | **PASS** |
| **Textúrák, Materialok & IWi v5** | `66` használt shader (`50` gyári CoD2 1.3, `0` `v_ironfence01`, tömör `duhoc_metal_bunkertrim` + `16` egyedi bináris material `samplerState=0x30` clamppel, kétoldalas `cull_none` zászlóval, pontos `infoParms` hangzásbitekkel + `16` `DXT5 IWi v5` teljes mip-lánccal), `0` `LIGHTMAP_NONE` `phong_replace` felületen, pontos `dP/du`/`dP/dv` tangent/binormal | **PASS** |
| **Játszhatóság, 76 Spawn & 5 Mód** | `DM` (16), `TDM` (20), `SD` (20 + Bomba A/B + `bombtrigger`), `CTF` (20 + 2 zászló), `HQ` (5 rádió `level.radio[0..4]`) — mind a **76 spawn**, az **5 HQ rádió**, a **2 CTF zászló** és **13 kulcs-ajtó/átjáró** ütközés-, lebegés- és telefrag-mentes | **PASS** |
| **GSC / FX / Sun / Arena Runtime** | `mp_budavar.gsc` gyári CoD2 `level.radio` HQ támogatás (nincs `xmodel/` prefixű `script_model` a BSP-ben), `mp_budavar_fx.gsc` 4-paraméteres `loopfx(..., fxPos2)`, `classname`-első entitássorrend, tiszta ASCII `.arena`, validált `sun`/`sun_flare` shaderek | **PASS** |
| **3D WebGL Előnézet UX/UI** | [budavar_3d_preview.html](file:///home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_3d_preview.html) (`765 KB`), valós **`gl.enable(gl.CULL_FACE)` backface-cullinggal**, 100% CSP-tiszta, `node --check` hibátlan, `Uint16` index-biztonság, **10/10** akadálymentes kameranézet | **PASS** |
