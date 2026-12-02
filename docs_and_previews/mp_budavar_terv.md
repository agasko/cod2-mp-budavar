# `mp_budavar` – Budai Vár és Halászbástya (CoD2 v1.3 Pályaterv)

> [!IMPORTANT]
> **Célcsomag:** Közvetlenül a `Call of Duty 2/main/` mappába másolható **`zzz_mp_budavar.iwd`** (Patch 1.3 kompatibilis IBSP v4 `.d3dbsp` binárissal, `.gsc` / `_fx.gsc` scriptekkel, `.arena`, `.sun` és betöltőképernyő fájlokkal – **Mod Tools telepítése nélkül**).

---

## 1. Vizuális Koncepció és Begyűjtött Referenciagaléria

Az alábbi galéria összefogja a helyszíni és archív (Fortepan 1934 / Hauszmann-rekonstrukció) építészeti mintaképeket, valamint a CoD2 (IW 2.0 DirectX 9 motor, *Carentan / Burgundy* világítási profil) hangulatára szabott látvány- és textúramintákat:

````carousel
![CoD2 1.3 motor-stílusú látványterv: rálátás a Szent István lovasszobor udvaráról és a Halászbástya tornyaitól a Tárnok utcán és a Habsburg-kapun át a Budavári Palota kupolájára](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_cod2_concept_1796212124145.jpg)
<!-- slide -->
![1944-es stílusú katonai felderítő térkép (CoD2 loadscreen_mp_budavar koncepció)](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_recon_loadscreen_1796212128182.jpg)
<!-- slide -->
![Helyszíni referencia – Halászbástya: neoromán hármas árkádok, fiálék, kúpos főtorony kilátóerkéllyel és középkori bástyamellvéd](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/ref_01_halaszbastya.jpg)
<!-- slide -->
![Archív Fortepan (1934) referencia – Budai Vár, Hunyadi-udvar: korinthoszi oszlopsor, Mátyás kútja, Oroszlános-kapu és a Királyi Palota kupolája](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/ref_03_hunyadi_udvar_1934_fortepan.jpg)
<!-- slide -->
![Helyszíni referencia – Stróbl Alajos Mátyás kútja (1904) a Hunyadi-udvar falikút-fülkéjében](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/ref_02_matyas_kut.jpg)
<!-- slide -->
![Építészeti 3D madártávlati referencia (Nemzeti Hauszmann Program) – A Budavári Palota, Habsburg-kapu, Hunyadi-udvar, Oroszlános-udvar és a Cortina-fal/Rondella tömegkapcsolata](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/ref_05_budai_var_panorama.jpg)
<!-- slide -->
![Helyszíni referencia – Főőrség és Stöckl-lépcső / Hunyadi-udvar szintkülönbségek, mészkő mellvédek és kandeláberek](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/ref_04_foorsegi_es_lovarda_budai_var.jpg)
<!-- slide -->
![Begyűjtött és összeállított 8-elemű felületi referencia-paletta: sóskúti/caeni fehér mészkő, Zsolnay mázas tetőcserép, legyezőmintás macskakő, sérült barokk vakolat, kazamata téglaboltozat, kváderkő, kovácsoltvas kapu és korhű I. kerületi utcatábla](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/budavar_texture_board_1796212125689.jpg)
````

---

## 2. Valós Geodéziai Lokációk és Térbeli Kompresszió (8–10 főre)

A valóságban a Várhegy északi csúcsán álló **Halászbástya** és a déli **Budavári Királyi Palota** között ~650–750 méter a távolság a Tárnok utca – Dísz tér – Szent György tér tengelyen. Egy **8–10 fős (4v4 / 5v5)** CoD2 pályán az ideális harctér mérete az *mp_carentan* és *mp_burgundy* arányait követve **~52 × 68 méter** (**`2048 × 2688` CoD2 unit**, ahol `1 unit = 2.54 cm`, a játékos magassága `72u`, szemmagassága `60u`).

Ezért **„Tömörített Várhegy-metszetet”** alkalmazunk: a két ikonikus műemlékcsoportot a Tárnok utca legjellegzetesebb barokk polgárház-szorosával, a keleti Duna-parti bástyasétánnyal és a földalatti Budavári Kazamatával közvetlenül kapcsoljuk össze:

| Térképi Zóna | Valós Budapesti Lokáció (GPS & Magasság) | Valós Méret / Arány | CoD2 Pályaméret (`X × Y`, `Z` szint) | Taktikai Szerep |
| :--- | :--- | :--- | :--- | :--- |
| **1. Északi Szektor** | **Halászbástya déli udvar, Főtorony & Schulek-lépcső** (`47.5021° N, 19.0347° E`, ~168 m tszf.) | 40 m déli szárny + 35 m középső mellvéd, 8 m széles lépcső | `2048 × 832u` (`Z = +64u .. +192u`) | **Allies (US) Spawn**, **SD „A” bombahely**, **US CTF zászló** |
| **1/B. ÉNy-i Perem** | **Mátyás-templom (Szentháromság tér 2.)** (`47.5019° N, 19.0342° E`, 80 m-es torony) | Gótikus támpilléres déli-keleti fal, Zsolnay pirogránit tető | Nyugati zárófal (`Z = +64u .. +512u` díszlet) | Hangulati és vizuális tájékozódási pont, mesterlövész-árnyékoló |
| **2/A. Keleti Sáv** | **Dunai Bástyasétány & Turul-párkány** (`47.4980° N, 19.0391° E`, ~165 m tszf.) | Keskeny kőmellvédes panorámasétány a Duna felett | `448 × 1024u` (`Z = +32u .. +96u`) | **Keleti sáv**: íves kilátó-lőrések, MG42 homokzsák-állás, közepes/hosszú lőtáv |
| **2/B. Középső Sáv** | **Tárnok utca & Barokk Sarokház** (`47.5004° N, 19.0355° E`, ~163 m tszf.) | Macskaköves polgárvárosi utca boltíves kapualjakkal | `896 × 1024u` (`Z = 0u .. +112u`) | **Középső sáv**: 2 szintes bejárható polgárház emeleti ablak-párbajjal, kiégett Kübelwagen |
| **2/C. Nyugati / Alsó Sáv** | **Budavári Kazamata / Várbarlang** (`47.5001° N, 19.0340° E`, ~158 m tszf.) | Téglaboltozatos középkori-török kori pince- és kazamatarendszer | `384 × 1152u` (`Z = -128u .. 0u`) | **Földalatti CQB sáv**: 3 lépcsős feljáró (Templomkert, Polgárház pince, Hunyadi-udvar), SMG/gránát flank |
| **3. Déli Szektor** | **Habsburg-kapu, Hunyadi-udvar, Mátyás kútja & Oroszlános-kapu** (`47.4966° N, 19.0393° E`, ~161 m tszf.) | Jungfer kovácsoltvas kapu, Stróbl falikútja, korinthoszi Főőrség-loggia, Kupola | `2048 × 832u` (`Z = 0u .. +128u`, Kupola `+384u`) | **Axis (Német) Spawn**, **SD „B” bombahely**, **Német CTF zászló** |

---

## 3. Útvonal-topológia és Magassági Kapcsolatok

```mermaid
flowchart LR
    subgraph NORTH["ÉSZAK: Halászbástya (Z: +64..+192u)"]
        US["Allies Spawn (Északi árkád)"]
        T1["Főtorony Kilátó (+192u)"]
        STEPHEN["Szent István szobor / A-Bomba (+64u)"]
        SCHULEK["Schulek-lépcső (+32..+64u)"]
        US --> T1
        US --> STEPHEN
        STEPHEN --> SCHULEK
    end

    subgraph MID["KÖZÉP: Várnegyed Átkötés (3 Sáv)"]
        RAMPART["Keleti sáv: Dunai Bástyasétány (+32..+64u)"]
        STREET["Középső sáv: Tárnok utca (0u)"]
        HOUSE["2 szintes Barokk Polgárház (0u / +112u)"]
        CELLAR["Nyugati sáv: Budavári Kazamata (-128u)"]
        STREET <--> HOUSE
        CELLAR <-->|"Pincefeljáró"| HOUSE
    end

    subgraph SOUTH["DÉL: Budai Vár Palota (Z: 0..+128u)"]
        HABSBURG["Habsburg-kapu (0u)"]
        TURUL["Turul-párkány (+48u)"]
        HUNYADI["Hunyadi-udvar & Mátyás kútja / B-Bomba (0u)"]
        LOGGIA["Főőrség Oszlopos Erkély (+128u)"]
        LION["Oroszlános-kapu / Axis Spawn (0u)"]
        HABSBURG --> HUNYADI
        TURUL --> HUNYADI
        HUNYADI --> LOGGIA
        LION --> HUNYADI
        LION --> LOGGIA
    end

    SCHULEK --> RAMPART
    STEPHEN --> STREET
    STEPHEN -->|"Jezsuita lejáró"| CELLAR
    RAMPART --> TURUL
    HOUSE --> HABSBURG
    STREET --> HABSBURG
    CELLAR -->|"Vízhordó feljáró"| HUNYADI
```

### Kidolgozandó építészeti és játékmeneti apró részletek
1. **Halászbástya Főtorony és Árkádsor:**
   - A torony alsó szintje fedett átjáró, csigalépcső-jellegű kőlépcsővel a `+192u` kilátószintre; a mellvéd magassága pontosan **`42 unit`** (állva átlátni és lőni felette, guggolva `48u` fejmagasságnál védett fedezéket ad).
   - A neoromán hármas ívsorok oszlopközei `64–80u` nyílásúak, így nem lehet belőlük az egész pályát belőni, de kiváló szög-tartási pozíciók.
2. **Szent István lovasszobor udvara („A” Bombahely):**
   - A középső lépcsős mészkő talapzat (`192 × 144u`, talapzatmagasság `96u`, szobortömb `+176u`) 360°-ban körbejárható, megtöri a Tárnok utcából érkező tüzet, és mellette lőszeresládák (`crate01`, `crate02`) adják a bomba-telepítési fedezéket.
3. **Tárnok utcai kétszintes Barokk Polgárház:**
   - Földszinten boltíves kocsiút-kapualj, oldalt konyha/üzlethelyiség, hátul lejárat a **Budavári Kazamatába** (`Z = -128u`), emeleten (`Z = +112u`) fapadlós szoba két kitört ablakkal (`caen_window_brown_broken_1`) – észak felé a Szent István udvarra, dél felé a Habsburg-kapura nézve.
4. **Habsburg-kapu, Mátyás kútja és Oroszlános-kapu („B” Bombahely):**
   - A **Habsburg-kapu** két faragott barokk kőpillére között `v_ironfence01` és `caen_fence_gate_1` kovácsoltvas kapuszárnyak félig nyitva állnak.
   - A **Hunyadi-udvar** keleti-déli falán a **Mátyás kútja** lépcsős medencéje és sziklás-oszlopos falfülkéje adja a „B” bombahely közvetlen hátterét, szemben a Főőrség/Palota oszlopos loggiájával (`+128u`), míg a tető fölött a Királyi Palota **neobarokk kupolája** (`prop_churchdome_intact`) uralja az égboltot.

---

## 4. Hitelesített CoD2 1.3 Textúra- és XModel-Katalógus

Minden alábbi textúra és modell **ellenőrzötten szerepel** az alap Call of Duty 2 v1.3 (`iw_00.iwd` – `iw_14.iwd`) állományaiban (a teljes szűrt paletta elmentve itt: [budavar_asset_palette.json](file:///home/antigravity/cod2_budavar/reference_data/budavar_asset_palette.json), a gyári adatbázisok pedig itt: [materials.json](file:///home/antigravity/cod2_budavar/reference_data/cod2_lists/materials.json) és [xmodel_list.json](file:///home/antigravity/cod2_budavar/reference_data/cod2_lists/xmodel_list.json)).

### 4.1. Alap (Stock) CoD2 1.3 World Brush Textúrák & Surface Flagek

| Építészeti Elem | Hitelesített CoD2 1.3 Material Nevek | Surface / Content Flag (`dmaterial_t`) | Hang- és Lövedékhatás |
| :--- | :--- | :--- | :--- |
| **Halászbástya fehér faragott mészkő & oszlopok** | `mtl_caen_wall_churchstone_01`, `mtl_caen_wall_churchstone_02`, `mtl_caen_column_stone_01`, `mtl_caen_trim_ext_church_01` | `0x01200000` / `0x00000001` (`rock` / `solid`) | Kő lépéshang, kőpor becsapódás |
| **Halászbástya kúpos toronysisakok & Schulek-lépcső** | `mtl_caen_roof_slatebluegray_01`, `mtl_caen_stair_rise_ext_01`, `mtl_caen_stair_run_ext_01`, `mtl_caen_floor_ext_01` | `0x00600000` / `0x00000001` (`concrete` / `solid`) | Kemény kőlépcső lépéshang |
| **Mátyás-templom gótikus fal & ólomüveg ablakok** | `mtl_caen_wall_ext_church_01`, `mtl_caen_window_ext_stainglass_01`, `mtl_caen_window_ext_stainglass_02`, `mtl_caen_roof_clay_red_01` | `0x00a00000` (`glass` ablakon) / `0x01200000` (`rock`) | Üvegszilánk / kő becsapódás |
| **Tárnok utca macskakő, járda & barokk vakolat** | `mtl_caen_road_cobblestone_01`, `toujane_cobblestone1`, `mtl_caen_sidewalk_01`, `mtl_caen_wall_ext_plaster_01`, `dawnville2_plaster_wall03` | `0x01100000` (`plaster`) / `0x00100000` (`asphalt`/kőút) | Vakolatporzás, macskakő futáshang |
| **Polgárház belső fapadló, gerendák & lépcső** | `mtl_caen_floor_wood_01`, `mtl_caen_ceiling_wood_01`, `v_wood_step_rise01`, `v_wood_step_top01` | `0x01500000` / `0x00000001` (`wood` / `solid`) | Recsegő fa lépéshang, átlőhető peremek |
| **Budavári Kazamata téglaboltozat** | `mtl_caen_wall_brickred_01`, `egypt_brick_red_arch1`, `dawnville2_wartorn_brick03`, `mtl_caen_floor_int_stone_01` | `0x00300000` / `0x00000001` (`brick` / `solid`) | Visszhangos tégla/kő pincehatás |
| **Budai Vár Palota kváderkő, Habsburg-kapu & Cortina-fal** | `mtl_caen_wall_512tile_stone_01`, `v_stonewall01`, `v_stonetrim01`, `mtl_caen_trim_int_pillar_01`, `v_ironfence01`, `duhoc_stone_wall` | `0x01200000` (`rock`) / `0x00e00000` (`metal` rácson) | Fémes csengés a kapun, kő a falakon |
| **Égbolt (Duna-völgy ködös európai panoráma) & Tool-ok** | `sky_rhinecrossing`, `caulk`, `clip_player`, `clip_missile`, `ladder`, `nodraw` | `0x00000004` / `0x00000800` (`sky`) | Végtelenített horizont + napfény irány |

### 4.2. Egyedi Magyar Részletek az `.iwd` Csomagban (`.iwi` + `.material`)
A gyári CoD2 1.3 textúrák mellé az `.iwd` archívumba közvetlenül becsomagolható egyedi (IWi v5 formátumú) kiegészítők:
- **`loadscreen_mp_budavar`**: Az 1944-es szövetséges légifelderítő térkép stílusú egyedi betöltőképernyő (`maps/mp/mp_budavar.csv` + `materials/loadscreen_mp_budavar` + `images/loadscreen_mp_budavar.iwi`).
- **Egyedi Zsolnay pirogránit rombuszmintás tetőtextúra & korhű budapesti zománcozott utcatáblák** (*„I. SZENTHÁROMSÁG TÉR”*, *„TÁRNOK UTCA”*, *„HUNYADI UDVAR”*).

### 4.3. Hitelesített 3D Modellek (`misc_model` XModels) és Effektek (`_fx.gsc`)
- **Építészet és utcabútor:** `prop_churchdome_intact` (a Budavári Palota kupolája!), `caen_fence_1`, `caen_fence_gate_1`, `caen_fence_post_1`, `prop_door_wood_arched`, `caen_window_white_clean_1`, `caen_window_brown_broken_1`, `prop_streetlamp_on`, `light_lampornate_on`, `prop_lamp01_on` (kazamata lámpások), `prop_bench_d`.
- **II. világháborús ostrom-fedezékek:** `static_vehicle_german_kubelwagen` (Tárnok utca), `vehicle_american_jeep_crash_static` (Szentháromság tér szegély), `german_artillery_flak88_static` (Dunai terasz díszlet), `military_sandbag_curvedsection`, `military_sandbag_longsection`, `crate01`, `crate02`, `prop_barrel_benzin`, `prop_rubble_rock_01`.
- **Atmoszféra, napfény és effektek:** `ambientPlay("ambient_france")`, `mp_rhine` / `mp_burgundy` alapú enyhén párás dunai reggeli fény (`setExpFog(0.00012, 0.68, 0.74, 0.80, 0)`), `fx/misc/fogbank_small_duhoc.efx` (Duna felőli pára és kazamata-köd), `fx/fire/tank_fire_engine.efx` (füstölő Kübelwagen).

---

## 5. Összes Játékmód (`DM`, `TDM`, `SD`, `CTF`, `HQ`) Entitás-Kiosztása

A hivatalos CoD2 1.3 `maps/mp/gametypes/*.gsc` scriptek alapján minden játékmód hibátlanul, külön dedikált entitásokkal indul:

| Játékmód | Kötelező CoD2 1.3 Entitások | Darabszám & Elhelyezés `mp_budavar`-on |
| :--- | :--- | :--- |
| **Deathmatch (`dm`)** | `mp_dm_spawn` | **16 db** egyenletesen elosztva (Halászbástya, Schulek-lépcső, Tárnok utca, Polgárház, Kazamata, Bástyasétány, Hunyadi-udvar) |
| **Team Deathmatch (`tdm`)** | `mp_tdm_spawn` | **20 db** (10 északon a Halászbástya / Mátyás-templom ívében, 10 délen a Hunyadi- és Oroszlános-udvarban) |
| **Search & Destroy (`sd`)** | `mp_sd_spawn_attacker`, `mp_sd_spawn_defender`, 2× `bombzone` (`trigger_use_touch`, `script_label` `"A"` / `"B"`, `script_bombmode_original` `"1"`), 1× `bombtrigger` | **10 US támadó** (Északi bástya / Szentháromság tér) · **10 Német védő** (Oroszlános-kapu) · **„A” bomba:** Szent István szobor lábánál · **„B” bomba:** Mátyás kútja előtti lőszerdepó |
| **Capture the Flag (`ctf`)** | `mp_ctf_spawn_allied`, `mp_ctf_spawn_axis`, `allied_flag` (`trigger_multiple`), `axis_flag` (`trigger_multiple`) | **US zászló:** Halászbástya északi árkádudvar · **Német zászló:** Oroszlános-kapu előtere · **10 + 10** védett csapat-spawnpont |
| **Headquarters (`hq`)** | `mp_tdm_spawn` + `level.radio[0..4]` (`hqradio` `script_model` pozíciók a `mp_budavar.gsc`-ben) | **5 rotáló rádió:** (1) Szent István szobor, (2) Dunai bástyasétány közepe, (3) Barokk polgárház földszint, (4) Kazamata központi terem, (5) Hunyadi-udvar közepe |
| **Közös kamera** | `mp_global_intermission` | Panoráma-kamera a Főtorony mellől rálátással a Szent István szoborra, Tárnok utcára és a Budavári Palota kupolájára |

---

## 6. Kivitelezési Ütemterv (Jóváhagyás Után)

> [!TIP]
> Ha elégedett vagy a fenti elrendezéssel és anyagválasztással, kattints a **Proceed** gombra (vagy írd meg, min módosítsunk), és azonnal elkészítem a teljes csomagot:

1. **Parametrikus Geometria- és CSG-Építő (`build_budavar.py`):** Felépíti a teljes `mp_budavar` világot (Halászbástya tornyok és árkádok, Szent István talapzat, Schulek-lépcső, Mátyás-templom fal, Tárnok utca + 2 szintes bejárható polgárház, Budavári Kazamata, Habsburg-kapu, Hunyadi-udvar, Mátyás kútja, Főőrség loggia, Oroszlános-kapu, Kupola), és exportálja mind a Radiant `.map` forrást, mind a bináris CoD2 1.3 **IBSP v4 `.d3dbsp`** fájlt (mind a 39 lumppal, BSP-fával, ütközési AABB-kkel, vertex-fényekkel és lightmappel).
2. **CoD2 1.3 Scriptek, Egyedi Loadscreen & `.iwd` Csomagolás:** Legenerálja a `maps/mp/mp_budavar.gsc`, `maps/mp/mp_budavar_fx.gsc`, `mp/mp_budavar.arena`, `sun/mp_budavar.sun`, `maps/mp/mp_budavar.csv` és `loadscreen_mp_budavar.iwi` fájlokat, majd szabványos **`zzz_mp_budavar.iwd`** archívumba csomagolja.
3. **Bináris Validáció & Interaktív 3D Bejárható Előnézet:** A kész `.d3dbsp` fájlt automatikus struktúra- és ütközés-tesztnek vetjük alá a CoD2 1.3 `CM_LoadMap` szabályai szerint, plusz kapsz egy böngészőben körbejárható 3D előnézetet is a kész pályáról!
