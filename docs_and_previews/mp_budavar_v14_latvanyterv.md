# `mp_budavar` v1.4 — Multi-Agent Hibadiagnózis, CoD2 3D Látványterv & Implementációs Terv

> [!IMPORTANT]
> Ez a dokumentum a **3 párhuzamos subagent** (*3D Budapesti Környezet & Terrain Építész*, *CoD2 Égbolt & Bináris Material Kutató*, *Lépcső & Pályahatár Ütközési Auditor*) vizsgálatára épülő **implementáció előtti látvány- és mérnöki terv**. Egyetlen pályafájlt sem módosítottunk még — jóváhagyásod (**Proceed**) után ugyanez a multi-agent csapat hajtja végre és validálja a `v1.4` fordítást.

---

## 1. CoD2 Motoron Belüli `v1.4` Látványterv (3 Fő Kilátási Irány)

Az alábbi látványtervek a `v1.4`-ben megépítendő **valódi CoD2 (`mp_rhine` / `mp_toujane` / `mp_breakout`) stílusú, többrétegű 3D környezetet** mutatják: simított csúcsnormálú (`SmoothMesh`) hegygerincekkel, ívelt 24-bordás kupolákkal, utcaívre forgatott házsorokkal, exponenciális távolsági párával és **100%-ban varratmentes (`DXT5 alpha → 0`) égbolt-összeolvadással**:

````carousel
![Keleti kilátás a Halászbástyáról: sziklás-füves Várhegy-lejtő, Budai Váralagút kapuzat, ívelt Duna gőzhajóval és íves Lánchíd-pilonokkal, arányos 24-bordás Országház és Bazilika kupola a ferde tetős pesti háztenger felett, varrat nélkül az égbe olvadó horizonttal](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/v14_latvanyterv_east_danube_1796981482883.jpg)
<!-- slide -->
![Déli kilátás a Palota bástyájáról: kör alakú középkori Nagy-Rondella ágyúbástya, ferde utcasoros Tabán, 1943-as fehér Erzsébet-híd, közvetlenül a Dunába szakadó dolomitsziklás, simított 3D Gellért-hegy és a félköríves rondellákkal épült 1943-as Habsburg Citadella](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/v14_latvanyterv_south_gellert_1796981491842.jpg)
<!-- slide -->
![Észak–északnyugati kilátás a Halászbástya főtornyából: udvaros vízivárosi tömbök és a Szent Anna-templom barokk ikertornyai, a 150°-ban megtört, 6 acélíves Margit híd a csepp alakú, lombkoronás Margit-szigettel és nyolcszögű Víztoronnyal, nyugaton 3 egymás mögé rétegződő, kék légköri párába olvadó simított Budai-hegység gerinccel](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5851d506-215e-4ad8-b17d-62ad3fadbb2f/v14_latvanyterv_northwest_hills_1796981489632.jpg)
````

---

## 2. Miért tűnt a `v1.3` háttér „összevágott képeknek” és „szögletesnek”? (Pontos Okok & `v1.4` Megoldás)

### A. Az égbolt és a budapesti körkép szétválásának 4 mért technikai oka
1. **Irányfüggő napfény-túlexponálás (`shd_pages = 255`) a panorámafalon** ([d3dbsp_compiler.py](file:///home/antigravity/cod2_budavar/tools/d3dbsp_compiler.py#L906-L910)):
   - Az `unlit=True` felületek `shd = 255` (`sunVis = 1.0`) és `rad = 235` (`0.922`) lightmapet kaptak. A CoD2 DX9 `phong_replace` shadere emiatt hozzáadta az `1.0 * max(0, N·L) * sunColor` napsütést a napsütötte keleti–déli panelekhez (`1.44×` vakító fehér `[255,255,255]`), míg az árnyékos nyugati–északi panelek `0.92×` (`[169,195,223]`) sötétek maradtak — **27%-os függőleges fényerő-törést** okozva minden `22.5°`-os sokszög-élen!
   - **`v1.4` javítás:** `shd_pages = 0` (`sunVis = 0.0`) és `rad = [255,255,255,255]` (`1.000×`) beégetése a horizontgyűrűre → **matematikailag irányfüggetlen, 100% egységes fényerő** minden panelen.
2. **Tömör `phong_replace` felső képkeret a 3D `sky_toujane` cubemap előtt** ([iwi_material_builder.py](file:///home/antigravity/cod2_budavar/tools/iwi_material_builder.py#L361-L375)):
   - Egyetlen fix `RGB(184,212,242)` szín sem tud minden nézőszögből beleolvadni a 3D-s `sky_toujane` felhőibe és napfény-gradiensébe (`Z=+960` merev egyenes vonalként vágta el az eget).
   - **`v1.4` javítás (gyári Infinity Ward `mtl_backdrop_toujane_*` / `a_training_target` módszer):** A [reference_data/mat_samples/a_training_target](file:///home/antigravity/cod2_budavar/reference_data/mat_samples/a_training_target) mintájára bájtpontos **`phong_blend` (`sortKey = 28`, `+0x14 = (0,2,32)`, `+0x18 = 4`, `stateBits = (0x28128965, 0x00000004)`)** bináris materialt és **8 bites `DXT5` alfa-csatornát** fordítunk! A távoli hegy- és várossziluetten felül `alpha → 0`, így a motor közvetlenül a valódi `sky_toujane` égboltot rajzolja ki:
     $$C_{\text{out}} = \alpha \cdot C_{\text{horizont}} + (1 - \alpha) \cdot C_{\text{sky\_toujane}} \xrightarrow{\alpha = 0} C_{\text{sky\_toujane}}$$
     **`0.000` RGB eltérés** minden szögből, minden felhőnél és bármilyen `setExpFog` mellett!
3. **4 eltérő nézőpontú (`-45°` drónfotó) és `2.62×` széthúzott háttérkép + duplikált műemlékek:**
   - A 4 nyers JPEG-ben meredeken lefelé fotózott, **függőleges falként az égbe meredő kék folyók**, a 3D Lánchíd/Országház mögé festett **második 2D Lánchíd és Országház**, rossz égtájra (`±90°` a valós `±53°..±69°` helyett) eső Duna, és a `96px`-es átfedésben **felhőkben lebegő szellemképes Citadella** szerepelt.
   - **`v1.4` javítás:** A 4 összevágott drónfotót lecseréljük egy **egyetlen összefüggő, `360°`-os, vízszintes szemmagasságú (`0°` pitch, `1:1` világ-képarányú) festői CoD2 távoli horizont-panorámára** (`64`-szögű sima henger `R = 4450u` sugáron), amelyen kizárólag a 3D előtérhez hajszálpontosan (`±53°..±69°` Duna-kanyar, külső-pesti háztenger, Gödöllői-, Tétényi- és Pilis/Budai-hegyek) csatlakozó távoli sziluett és légköri pára szerepel.
4. **A 3D pesti háztömbök és alaplemezek fizikailag átszúrták az `R = 4250` panorámafalat!** ([sector0_budapest_3d_surroundings.py](file:///home/antigravity/cod2_budavar/tools/sector0_budapest_3d_surroundings.py#L216-L232)):
   - `45°`-os átlóban a sík alaplemezek és a Duna `R = 4868u`-ig, 3 pesti háztömb pedig `R = 4685u`-ig nyúlt ki, **kettévágva a 2D panorámaképet**!
   - **`v1.4` javítás:** Külső skybox `±4864u`, `64`-szegmenses horizontgyűrű `R = 4450u`, és **minden 3D terep/folyó/épület sugárirányban `R <= 4380u` belülre vágva (`0` átszúrás!)**.

---

### B. A 3D budapesti környezet „szögletességének” megszüntetése (`SmoothMesh` + CoD2 Térhatás)

A [d3dbsp_compiler.py](file:///home/antigravity/cod2_budavar/tools/d3dbsp_compiler.py) `LUMP_TRIANGLESOUPS` motorját kibővítjük az indexelt, **területsúlyozott simított csúcsnormálú (`SmoothMesh`)** és **összefüggő `K×K` lightmap-patch** építőkkel (`collide=False`, `+0` ütközési többlet, változatlan `2` db `8 MiB` lightmap oldal!):

| Budapesti Elem | `v1.3` (Szögletes AABB / Kúp) | `v1.4` (Organikus CoD2 `SmoothMesh` & Görbült Építészet) |
| :--- | :--- | :--- |
| **Gellért-hegy & Tabán** | 3 egymásra rakott téglalap doboz, sarkaiban **24 db függőleges 90°-os vágással**, `500u`-val a Duna előtt elvágva | Egyetlen összefüggő `44×36`-os simított 3D hegy-mesh, amely a Tabán-nyeregből indul és **meredek fehér dolomit sziklafallal közvetlenül a Dunába (`X≈1475`) szakad** az Erzsébet-hídnál |
| **Budai-hegység (Nyugat–Észak)** | 6 különálló, lapos tetejű téglalap „bunker” függőleges résekkel | **3 egymás mögé rétegződő, hullámzó erdős hegygerinc** (Sas-hegy → Svábhegy/János-hegy → Rózsadomb/Hármashatár-hegy) fokozatos `0% → 24% → 52%` kék légköri párával |
| **Várhegy-sziklafal & Váralagút** | 4 vonalzó-egyenes téglalap fal; Váralagút hiányzik | Organikusan hullámzó dolomit sziklaszirt + füves rézsűszoknya + **Clark Ádám tér és a klasszicista Budai Váralagút kapuzata** a Lánchíd tengelyében |
| **Országház & Bazilika kupolák** | 12-szögű egyenes „boszorkánysüveg” kúpok négyzetes dobozokon (`752u` túlzó magasság) | Valódi **24-szegmenses parabolikus/félgömb bordázott 3D kupolák** kör alakú oszlopos tamburon, hiteles `96 m`-es szemmagasság-arányra kalibrálva |
| **Citadella, Nagy-Rondella, Kilátó, Víztorony** | 90°-os téglalap és négyzet dobozokból rakva | **Kör alakú (`20-seg`) középkori Nagy-Rondella**, **D-alakú (`18-seg` félköríves rondellás) 1943-as Citadella**, koncentrikus kör alakú **Erzsébet-kilátó** és nyolcszögű **Víztorony** |
| **Duna, Margit-sziget & 3 Duna-híd** | Egyenes csatorna; téglalap uszály-sziget 2 zöld dobozzal; lapos Margit híd; lépcsős „vonalkód” láncok | Enyhe **S-kanyarú Duna**, **csepp alakú Margit-sziget-csúcs** dús 3D lombkorona-mesh-sel, **`150°`-ban megtört, 6 acélíves Margit híd**, boltíves Lánchíd-pilonok és folytonos parabolikus láncszalagok |
| **Víziváros, Tabán, Krisztinaváros & Pest** | Csak `0°`/`90°`-os cipősdobozok egyforma nyeregtetővel (`60` tömb) | **`120+` utcaívre forgatott (`-32°..+28°`) bérháztömb** kontyolt, manzárd és **belső udvaros** tetőkkel (Gresham-palota, MTA, Vigadó, sugárutak) + `setExpFog(0.000095, 0.78, 0.85, 0.93, 0)` mélységi térhatás |

---

## 3. Lépcső-Járhatósági és Pályáról-Kilépési Audit Eredménye (Mind a 14 Lépcső Vizsgálva)

A `stair_clip_auditor` subagent a teljes pályán lefuttatta a CoD2 `PM_StepSlideMove` (`32×32×72` álló, `32×32×48` guggoló, `STEPSIZE = 18u`, `MIN_WALK_NORMAL = 0.700`) és `38 260` állapotú 3D flood-fill szimulációt. **Mindkét jelzett hibát pontos koordinátával megtaláltuk:**

```mermaid
flowchart LR
    subgraph BugEscape["1. Pályáról kilépés a lépcső alatt (MEGTALÁLVA)"]
        A["Nyugati Tárnok sikátor (-288,-48,0) vagy Kazamata (-432,-64,-128)"] --> B["S6_Kazamata_Mid lépcső alatti nyitott keleti fal (X = -224, Z = -128..-16)"]
        B --> C["112u magas lezáratlan föld alatti üreg a teljes keleti város alatt"]
        C --> D["Átsétálás a Z=0-tól induló külső clip_player fal ALATT (976,-96,-640 OOB!)"]
    end
```

> [!WARNING]
> **Megtalált kritikus pályáról-kilépési útvonal (`S6_Kazamata_Mid`):** A Tárnok utcai polgárház nyugati pincelépcsőjénél ([sector6_kazamata_detail.py](file:///home/antigravity/cod2_budavar/tools/sector6_kazamata_detail.py#L193)) `X = -224.0`-nál (`Z = -128..-16`) hiányzott a keleti zárófal a `Z = -128` alapkőzet és a `Z = -16..0` fő utcafödém között, a külső `clip_player` határfalak ([budavar_world_builder.py](file:///home/antigravity/cod2_budavar/tools/budavar_world_builder.py#L64-L67)) pedig csak `Z = 0`-tól felfelé zártak! Így a lépcső alá/mellé lépve a játékos besétálhatott a város alatti `112u` magas üregbe, majd `X = +960`-nál kisétált a pályáról a `Z = -640`-es külső térbe! Emellett az [`add_stairs`](file:///home/antigravity/cod2_budavar/tools/d3dbsp_compiler.py#L700-L766) lebegő `8u` vastag fokokat épített, így **8 lépcső alatt** bebújható üreg (`caulk` alsó lappal) maradt.

### Az összes feltárt lépcső- és ütközési hiba javítási jegyzéke (`v1.4`)

| Kategória / Helyszín | Feltárt Hiba (Pontos Ok) | `v1.4` Mérnöki Javítás |
| :--- | :--- | :--- |
| **Fordító (`d3dbsp_compiler.py`)**<br>[`add_stairs`](file:///home/antigravity/cod2_budavar/tools/d3dbsp_compiler.py#L700-L766) & [`add_sloped_wedge`](file:///home/antigravity/cod2_budavar/tools/d3dbsp_compiler.py#L439-L526) | 1. Lebegő `8u` lépcsőfokok (alattuk üres tér + `caulk`).<br>2. A `2u` lépcsőorr-kiállásokon nincs sima `clip_player` rámpa.<br>3. `add_sloped_wedge` `pz="caulk"` miatt `CONTENTS_SOLID` (golyót/gránátot megfogó) volt `CONTENTS_PLAYERCLIP` (`0x10000`) helyett, és `render=False` hiányzott. | **100% tömör lépcsőtest (`solid_under=True`, `0` Z-fight)** + minden lépcsőfok orrára fekvő, **láthatatlan `clip_player` ferde siklórámpa** (`render=False`, valódi `0x10000` player-clip: a játékos vajpuhán felsétál, a lövedékek/gránátok viszont a valódi 3D fokokon pattannak!). |
| **1. `S6_Kazamata_Mid` (Polgárház pince)**<br>[sector6_kazamata_detail.py](file:///home/antigravity/cod2_budavar/tools/sector6_kazamata_detail.py#L193) | **Pályáról kilépés `X=-224` felé**; rossz irányba (`+y` a `+x` helyett, `0.659 < 0.700` túl meredek lejtővel) épült; a polgárház nyugati ajtaján kilépve `120u` mély gödörbe esett a játékos; `8u×192u` nyitott födémrések. | Hermetikus téglafal-zárás `X=-280..-224, Z=-128..-16` között + külső `clip_player` falak lehúzása `Z=-192`-ig; `56u` széles biztonságos `Z=0` pihenő a nyugati ajtó előtt; **`+x` irányú, `9.5u` belépőjű (`nz=0.765`) lépcső** `X[-432..-280]` között, 3 oldalas `42u` kőmellvéddel. |
| **2. `S6_Kazamata_North` (Északi kijárat)**<br>[sector6_kazamata_detail.py](file:///home/antigravity/cod2_budavar/tools/sector6_kazamata_detail.py#L189) | A lépcső teteje (`Y=544`) **100%-os zsákutcába** futott a Mátyás-templom `64u` magas pódiumfala (`Y=560`) és a két `50u` magas sarokpillér (`Y=545..561`) között (`16u < 32u` játékos-szélesség). | A födémkivágás és a lépcső tetejének visszahúzása `Y=496`-ra (`Y=352..496`, `nz=0.747`), létrehozva egy **`64u` mély, teljesen szabad kijárati teraszt** (`Y=496..560`) a templom előtt. |
| **3. `S1_Baroque_Int` (Polgárház belső)**<br>[sector1_tarnok_detail.py](file:///home/antigravity/cod2_budavar/tools/sector1_tarnok_detail.py#L731) | Csak `2u` távolság a nyugati faltól (**`0` alsó forduló-pihenő** → oldalról érkezve a `32×32` játékos a 2. fokba `+23.6u > 18u` ütközik) + `46u` faoszlop az alsó belépőben + **`furniture_bookshelves1` könyvespolc a 0–2. lépcsőfokon** + `12u` felső födémrés. | `48×68u` szabad alsó pihenő (`X[-192..-144]`), a könyvespolc áthelyezése a DNy-i falhoz `(-176,-216,2)`, `1:1` résmentes emeleti födémkivágás `X[-144..+48], Y[128..192]` és ütköző mellvédkorlát. |
| **4. `S2_Tower_Int` (Halászbástya Főtorony)**<br>[sector2_halaszbastya_detail.py](file:///home/antigravity/cod2_budavar/tools/sector2_halaszbastya_detail.py#L775) | Csak `2u` a nyugati toronyfaltól (`0` alsó pihenő → oldalról `+24u` ütközés a 2. fokba, ugrás nélkül járhatatlan) + `4u` födémrések. | `40×64u` tiszta alsó pihenő (`X[608..648]`), lépcső `X[648..864]`, a földszinti kávézóasztal áthelyezése a DK-i sarokba `(878,1128,64)`, `1:1` résmentes födémkivágás. |
| **5. `S3_Oratory_Int` (Mátyás-templom karzat)**<br>[sector3_matyas_detail.py](file:///home/antigravity/cod2_budavar/tools/sector3_matyas_detail.py#L453) | Csak `4u` a nyugati templomfaltól (`0` alsó pihenő → oldalról `+24u` ütközés a 2. fokba) + `4u` rés a déli faltól látható `caulk` oldallal. | `40×64u` alsó pihenő (`X[-952..-912]`), déli falhoz (`Y=600`) résmentesen simuló lépcső `X[-912..-744]` (`12u` belépő, `8u` emelkedés) és kő mellvédszegély. |
| **6. `S5_Palace_Int` & `S5_Stockl_Ext` (Palota)**<br>[sector5_palota_hunyadi_detail.py](file:///home/antigravity/cod2_budavar/tools/sector5_palota_hunyadi_detail.py#L374) | Belső lépcsőnél csak `1.56u` fal-súroló rés és **`16u×96u` nyitott lyuk** a felső födémen (`X[-720..-704]`); külső Stöckl-lépcső túl meredek (`8u/7.78u`, `nz=0.717`). | Belső lépcső előtt `48×96u` alsó pihenő (`X[-976..-928]`) + `1:1` zárt födém (`X[-928..-676]`); külső Stöckl-lépcső meghosszabbítása `Y=-636`-ig (`10u` kényelmes belépő, `nz=0.789`). |
| **7. Külső mellvédek, ablakok & szobor-parkour** | Felugrás a külső pályaél-pártázatokra (`Z=250..272`), bebújás a Főtorony és az Oratórium ablakbélleteibe / külső támpillérekre, felugrás Szent István lovának hátára (`Z=248`). | Átlőhető, láthatatlan `clip_player` síkok a pályaél-pártázatok felett, a külső ablaknyílásokban és a lovasszobor felső talapzata körül (a Bomba A telepítőzóna `100%` szabadon hagyásával). |

---

## 4. Multi-Agent Végrehajtási Ütemterv (Jóváhagyás Után)

1. **Compiler & Collision Engine Upgrade ([d3dbsp_compiler.py](file:///home/antigravity/cod2_budavar/tools/d3dbsp_compiler.py), [iwi_material_builder.py](file:///home/antigravity/cod2_budavar/tools/iwi_material_builder.py)):**
   - `SmoothMesh` + összefüggő `K×K` simított lightmap-patch + `shd=0, rad=255` irányfüggetlen horizont-lightmap.
   - Bájtpontos `phong_blend` (`a_training_target`) + `DXT5 RGBA` (`alpha → 0`) égbolt-összemosás + egységes `360°`-os szemmagasságú CoD2 horizont-panoráma.
   - Tömör `add_stairs` (`solid_under=True`) + valódi `CONTENTS_PLAYERCLIP` (`0x10000`, `render=False`) lépcsőorr-siklórámpák.
2. **Párhuzamos Szektor-Implementáció:**
   - **Agent A (Szektor 1–6 Lépcső & Határzár Javítás):** Mind a 14 lépcső, a `S6_Kazamata_Mid` föld alatti szökési rés, a `S6_Kazamata_North` kijárat, a 4 belső L-lépcső pihenője/födémkivágása és a `clip_player` pártázat/ablak védősíkok beépítése.
   - **Agent B (Szektor 0 Organikus 3D Budapest):** `SmoothMesh` Gellért-hegy, 3 rétegű Budai-hegység, Várhegy-sziklafal + Váralagút, 24-szegmenses Országház & Bazilika kupolák, kör alakú Nagy-Rondella & Citadella rondellák, S-kanyarú Duna, csepp alakú Margit-sziget, 6 íves `150°`-os Margit híd, `120+` utcaívre forgatott udvaros/manzárd háztömb és `64`-szögű `R=4450` horizontgyűrű + `sun_toujane` / `setExpFog` hangolás.
3. **Teljes Körű Automatizált CoD2 1.3 QA + `PM_StepSlideMove` Szimulációs Kapu ([cod2_qa_audit.py](file:///home/antigravity/cod2_budavar/tools/cod2_qa_audit.py), [verify_cod2_engine.cpp](file:///home/antigravity/cod2_budavar/tools/verify_cod2_engine.cpp)):**
   - Beépítjük az auditba a **14/14 lépcső automatikus `32×32×72` fel- és lesétálási tesztjét**, a **`0` födémrés / `0` lépcső alatti üreg / `0` OOB szökési útvonal flood-fill tesztet**, a **`0` horizont-átszúrás (`R <= 4380 < 4450`) tesztet**, a C++ Engine Oracle-t, a WebGL 3D előnézet frissítését, a tanulságok mentését és a GitHub `v1.4` feltöltést.
