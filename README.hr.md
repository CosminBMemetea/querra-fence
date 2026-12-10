# Querra Fence · Gardian X500

[English](README.md) · [Polski](README.pl.md) · [Română](README.ro.md) · [Português](README.pt.md) · [Deutsch](README.de.md) · [Español](README.es.md) · **Hrvatski** · [Български](README.bg.md) · [Dansk](README.da.md)

<img src="docs/assets/icon.svg" width="72" align="right" alt="Ikona Querra Fence">

**Sigurna ograda: zaštitite svoje životinje od grabežljivaca.** Stranica projekta sa senzorima i planom razvoja:
**[cosminbmemetea.github.io/querra-fence](https://cosminbmemetea.github.io/querra-fence/?lang=hr)**

Autonomni pregled električne ograde dronom PX4 **Holybro X500**, u potpunosti simuliran u **Gazebo Harmonic**.
Dron sam leti uz liniju ograde, pronalazi kvarove (prekinuta žica, srušeni stup, grana koja kratko spaja žice), mjeri
gdje ograda gubi napon, uočava životinje koje su izašle iz obora, slijeće i piše izvješće s GPS koordinatama svakog
nalaza.

Detaljna dokumentacija u `docs/` je na engleskom.

[![Demo uživo, 2 min 42 s: Foxglove s detekcijama Jetsona lijevo, chat gore desno, dron u Gazebu dolje desno](docs/media/live-demo-poster.jpg)](https://cosminbmemetea.github.io/querra-fence/media/live-demo.mp4)

**Demo uživo, 2 min 42 s, sa zvukom, na engleskom** (kliknite sliku). Dron leti iznad simulirane farme na Macu. Pravi
NVIDIA Jetson, povezan preko interneta, pokreće detektor, potvrđuje kvarove, preuzima upravljanje dronom da svaki
provjeri izbliza i odgovara na pitanja u chatu na temelju ROS 2 tema uživo. Glas koji čita odgovore chata dodan je u
montaži, riječ po riječ.

## U 60 sekundi: što je stvarno, a što simulirano

| Stanje | Što obuhvaća |
|---|---|
| **Stvarno** | PX4 kod leta: misija pregleda i ponovni let izbliza, koji Jetson izvodi u načinu OFFBOARD. NVIDIA Jetson Orin Nano Super i sve što radi na njemu: ROS 2 Humble, detektor YOLO11n kao TensorRT FP16 engine (oko 15 slika u sekundi), potvrda upozorenja i chat. Veza između Maca i Jetsona, preko interneta (Tailscale). Senzori na radnom stolu (dvije kamere, GPS, radar LD2450) kao ROS 2 teme. |
| **Simulirano** | Dron, farma, ograda s kvarovima i slike kamere: Gazebo Harmonic s PX4 SITL. Podaci za treniranje detektora: samo sintetičke farme. Napon ograde. |
| **Ne tvrdimo** | Nijedan fizički dron još nije letio. Nema validacije na terenu. Nema otkrivanja grabežljivaca. Svi rezultati detekcije (preciznost, odziv) dolaze iz simulacije; jedine dosad testirane stvarne slike su fotografije dalekovoda ispod, na lažne alarme. |

**Dosadašnji rezultati**

- **Šest letova uživo** 29. studenoga 2026., s Jetsonom povezanim preko interneta: svaki put 3 upozorenja, sva za
  stvarne kvarove, i sva 3 provjerena izbliza svaki put ([zapisi letova](ml/runs/model-v0.5/live/flights.json)).
- **Jedna slika nikad nije upozorenje:** 5 od zadnjih 8 slika mora smjestiti isti kvar unutar 5 m na tlu.
- **Stvarne fotografije, lažni alarmi:** na 1242 fotografijama dalekovoda snimljenima dronom, bez ograde farme na njima,
  2 slike imale su lažni okvir kvara s pouzdanošću 0,7 ili više ([model-v0.5](ml/runs/model-v0.5/README.md#real-photos-power-lines-ttpla)).
- **Poznati nedostaci:** na tankoj stvarnoj žici (čelik od 2,5 mm, poližica od 3 mm) gledanoj s 12 m model ne pronalazi
  nijednu prekinutu žicu. Klase životinja ne rade na stvarnim slikama (lažna krava na 25% tih fotografija); nijedno
  upozorenje ih ne koristi. Sljedeći dokaz: stvarne snimke ograda na kojima nije treniran nijedan model.

Detalji: [Simulacija naspram stvarnosti](#simulacija-naspram-stvarnosti) i [ml/README.md](ml/README.md) (na engleskom).

![Pašnjak nakon leta pregleda: žuta ruta, narančaste zrake na kvarovima, crvene na odbjeglim životinjama](docs/media/result-overview.jpg)

<p>
  <img src="docs/media/dronecam.gif" width="49%" alt="Kamera za pregled prolazi pokraj prekinute žice, odbjegle krave su označene">
  <img src="docs/media/takeoff.gif" width="49%" alt="X500 polijeće sa svoje platforme pokraj ograde">
</p>

## Terenska upravljačka ploča

Jetson pokreće web ploču na portu 8080 (`http://<jetson>.local:8080`) za mobitel na hotspotu ili laptop. Prikazuje
obje kamere uživo, ciljeve radara LD2450 i GPS fix te pokreće i zaustavlja prikupljanje podataka s detektorom ograde
v0.3. Radi bez interneta, na engleskom ili poljskom. Kod i arhitektura su u [`jetson/panel/`](jetson/panel/). Kartica
radara ima toplinsku kartu zauzetosti koja blijedi (uklj./isklj. i Očisti), a kartica ROS 2 pokreće i zaustavlja ROS 2,
prikazuje frekvencije topica i snima bagove.

<img src="docs/img/panel-demo.gif" width="960" alt="Ploča QUERRA: kamere uživo, toplinska karta radara, GPS (zamućen položaj), pokretanje i zaustavljanje prikupljanja, kartica ROS 2, s engleskog na poljski">

<img src="docs/img/panel-demo-phone.gif" width="300" alt="Ploča QUERRA na mobitelu"> <img src="docs/img/panel-desktop.png" width="560" alt="Ploča QUERRA na računalu">

GPS koordinate na ovim snimkama su zamućene.

Pokretač na radnoj površini: `sudo apt install ./querra-fence-panel_0.6.0_arm64.deb` dodaje u dock Jetsona ikonu
**Querra Fence** koja ponovno otvara ploču (i pokreće je ako treba). Vidi [packaging/deb/](packaging/deb/).

## ROS 2 (faze 1–3)

Senzori Jetsona su i ROS 2 Humble topici. Čvorovi rade u Dockeru na SSD-u i klijenti su usluga koje upravljaju
hardverom: kamere iz huba ploče, GPS iz gpsd-a, radar iz usluge ld2450-radar. Objavljuju slike `sensor_msgs`,
`NavSatFix`, ciljeve radara, `PointCloud2` i oznake. Snimke su rosbag2 MCAP datoteke, a Foxglove se spaja na
`ws://localhost:8765` kroz SSH tunel do Jetsona. Koristite karticu ROS 2 na ploči ili `ros2/ros.sh`. Detalji su u [docs/ros2.md](docs/ros2.md).

Faza 2 pokreće detektor ograde u ROS 2: `fence_detector` izvodi TensorRT FP16 mehanizam modela YOLO11n v0.3 na GPU-u
Jetsona (oko 15 Hz, 20–30 ms po slici od JPEG-a do okvira) i objavljuje `vision_msgs/Detection2DArray` te označenu
sliku. `alert_confirm` pretvara detekcije u `/fence/alerts` samo kad se 5 od posljednjih 8 slika složi unutar 5 m na
tlu. `./ros.sh demo` (ili **Demo** na ploči) reproducira snimljenu Gazebo misiju kroz cijeli lanac;
`./ros.sh demo tcp://<mac>:5601` koristi simulaciju uživo. Raspored za Foxglove:
[`ros2/foxglove/querra-layout.json`](ros2/foxglove/querra-layout.json).

Faza 3 spaja sam PX4: `./ros.sh demo tcp://<mac>:5601 px4:=true` pokreće micro-ROS agenta na UDP 8888. uXRCE-DDS
klijent u PX4 mu objavljuje `/fmu/out/*`, a `px4_pose` pretvara vlastiti položaj i smjer drona u `/px4/telemetry`,
prema kojem se zatim smještaju upozorenja. Na Macu `tools/uxrce_relay.py <jetson>` prosljeđuje klijent PX4 SITL-a na
Jetson, pa se u PX4 ništa ne mijenja. U jednom simuliranom letu položaj iz PX4 slagao se s telemetrijom simulatora
unutar 0,6 m (medijan), a tri stvarna kvara javljena su 2,4 m, 3,0 m i 4,2 m od svojih pravih položaja.
S `refly:=true` Jetson zatim preuzima upravljanje nakon kruga pregleda: prebacuje PX4 u OFFBOARD, nisko preleti svaki
potvrđeni kvar da ga pogleda izbliza i vraća upravljanje naredbom Return. U SITL-u je cijeli let uspio: 8 preleta, zatim
povratak i slijetanje. Provjera izbliza još nije pouzdana jer je detektor učen na 12 m, a ne na 6 m. Detalji i iskreni
brojevi: [docs/ros2.md](docs/ros2.md#phase-3-px4-over-uxrce-dds).

```mermaid
flowchart LR
  subgraph HW["Sensors on the Jetson"]
    USB["USB Arducam"]
    CSI["CSI IMX219"]
    GNSS["u-blox GPS"]
    LD["LD2450 radar<br/>/dev/ttyUSB0"]
  end
  subgraph SIM["Simulation (Mac)"]
    GZ["PX4 SITL + Gazebo<br/>cam_stream.py :5601"]
    REC["recorded mission<br/>/ssd/querra/sim/m1"]
  end
  subgraph OWN["Device owners (host)"]
    HUB["QUERRA panel + hub<br/>:8080 MJPEG · :5602 QFC1"]
    GPSD["gpsd :2947"]
    RAD["ld2450-radar :8077<br/>SSE /events"]
  end
  subgraph ROS["ROS 2 Humble · Docker querra-ros (host network, /ssd)"]
    CAM["hub_camera ×2"]
    GPSN["gpsd_gps"]
    LDN["ld2450"]
    SIMC["sim_camera"]
    DET["fence_detector<br/>YOLO11n v0.5 TensorRT FP16"]
    CONF["alert_confirm<br/>5 of 8 frames · 5 m · conf 0.7"]
    ST["querra_stats"]
    XRCE["micro-ROS agent<br/>UDP 8888 (px4:=true)"]
    PXP["px4_pose"]
    REF["fence_refly<br/>(refly:=true)"]
  end
  subgraph TOP["Topics"]
    T1["/camera/{usb,csi}/image_raw[/compressed]"]
    T2["/gps/fix · /gps/info"]
    T3["/radar/targets · /radar/points · /radar/markers"]
    TS["/sim/camera/image_raw/compressed<br/>/sim/telemetry · /sim/gps/fix"]
    T4["/detections · /detections/image<br/>/detections/latency_ms"]
    T5["/fence/alerts · /fence/alerts/updates<br/>/fence/alerts/fix · /fence/alerts/count"]
    T6["/fmu/out/* · /fmu/in/*"]
  end
  USB --> HUB
  CSI --> HUB
  GNSS --> GPSD
  LD --> RAD
  HUB --> CAM --> T1
  GPSD --> GPSN --> T2
  RAD --> LDN --> T3
  GZ -- "QFC1 JPEG + telemetry" --> SIMC
  REC --> SIMC
  SIMC --> TS
  TS -- "detector:=sim" --> DET
  T1 -. "detector:=usb" .-> DET
  DET --> T4 --> CONF
  TS -- "telemetry" --> CONF
  CONF --> T5
  PX4["PX4 flight controller<br/>(TELEM / SITL UDP 8888)"] <--> XRCE <--> T6
  T6 --> PXP -- "/px4/telemetry" --> CONF
  T5 --> REF -- "OFFBOARD setpoints" --> T6
  T1 & T2 & T3 & TS & T4 & T5 --> BAG["rosbag2 MCAP<br/>/ssd/querra/bags"]
  T1 & T2 & T3 & TS & T4 & T5 --> FOX["foxglove_bridge<br/>127.0.0.1:8765, SSH tunnel"]
  ST -. "stats.json" .-> HUB
```

## Što radi jedan let

| Korak | Što se događa |
|---|---|
| Plan | Poligon ograde iz `fence.json` postaje izglađena ruta 2,5 m izvan žice, s 56 točaka |
| Let | PX4 polijeće na 12 m, preleti 414 m ograde brzinom 5 m/s, vraća se i slijeće (oko 2,5 min) |
| Otkrivanje | Nagnuta kamera za pregled i simulirani EM senzor javljaju kvarove, gubitak napona i životinje izvan poligona |
| Izvješće | `reports/raport_*.json` za programe, `raport_*.html` s kartom, tablicama i profilom napona |

Rezultat primjernog leta u [`docs/sample-report`](docs/sample-report/sample-report.html):
pronađena **3 od 3 kvara** i **3 od 3 odbjegle životinje**, napon izgubljen na gornjoj žici odmah iza prekida,
izbrojano **9 od 24 životinje** (prelet po obodu vidi samo 10 do 15 m u obor).

## Demo

**Kamera za pregled.** Što dron vidi s 12 m, s detekcijama nacrtanima na slici.

<p>
  <img src="docs/media/dronecam-F1.jpg" width="49%" alt="Prekinuta gornja žica viđena iz drona">
  <img src="docs/media/dronecam-S10.jpg" width="49%" alt="Srušeni stup i odbjegla ovca izvan ograde">
</p>

**Tri kvara na tlu.**

![Prekinuta gornja žica, srušeni stup, grana na žicama](docs/media/faults.jpg)

**Prije polijetanja.** X500 na svojoj platformi i električni pastir na početku ograde.

<p>
  <img src="docs/media/x500-on-pad.jpg" width="49%" alt="X500 na platformi za slijetanje">
  <img src="docs/media/fence-energizer.jpg" width="49%" alt="Električni pastir i prvi stupovi ograde">
</p>

**Izvješće.** Otvara se na jeziku na kojem je let izveden i ima izbornik s devet jezika: EN, RO, PL, PT, DE, ES, HR,
BG, DA.

<img src="docs/media/report.png" width="640" alt="Izvješće o pregledu s kartom, tablicom kvarova, odbjeglim životinjama i grafom napona">

## Brzi početak

Testirano na Macu s Apple Siliconom (M2, 8 GB) s PX4 `main` (v1.18 beta) i Gazebo Harmonic 8.10.

1. Jednom izgradite PX4 za simulaciju, s PX4-ovom vlastitom postavom za Gazebo:

   ```bash
   git clone --recursive https://github.com/PX4/PX4-Autopilot.git ~/PX4-Autopilot
   cd ~/PX4-Autopilot
   ./Tools/setup/macos.sh --sim-tools
   source .venv/bin/activate
   make px4_sitl
   ```

2. Pokrenite pregled:

   ```bash
   git clone https://github.com/CosminBMemetea/querra-fence.git
   cd querra-fence
   ./start.sh
   ```

   Otvara se Gazebo, dron leti, detekcije se pojavljuju u terminalu, a izvješće se otvara u pregledniku.
   **Enter** za novi let, **Ctrl+C** zatvara sve.

| Naredba | Što radi |
|---|---|
| `./start.sh` | Potpuno automatski let pregleda i izvješće (zadano) |
| `./start.sh manual` | Samo simulacija; PX4 konzola (`pxh>`) ostaje u terminalu za vaše naredbe |
| `./start.sh headless` | Kao zadano, ali bez prozora Gazeba; najlakše za laptop |
| `./start.sh mission` | Samo let pregleda, na simulaciji koja već radi |
| `./start.sh demo` | Snimljeni let koji ponovno stvara sve u `docs/media` |
| `./start.sh guard` | Tlo + zrak: zemaljska stanica na vratima (RGB, termalna, iToF, monitor ograde) šalje dron kad uoči problem; njezine kamere su RTSP tokovi ([detalji](docs/ground-station.md)) |
| `./stop.sh` | Zaustavlja sve procese, uključujući ostatke srušenog pokretanja |
| `tools/install_launcher.sh` | Dodaje na radnu površinu `Gardian Sim.command` koji se pokreće dvostrukim klikom |

Dodajte `--lang <kod>` bilo kojem načinu (ili postavite `GARDIAN_LANG`) da terminal i izvješće budu na drugom jeziku:
`en` (zadano), `ro`, `pl`, `pt`, `de`, `es`, `hr`, `bg` ili `da`. Jezik izvješća može se promijeniti i naknadno.
PX4 na drugom mjestu: `PX4_DIR=/putanja/do/PX4-Autopilot ./start.sh`. U stablu PX4 ništa se ne mijenja.

## Zemaljska stanica + dron

`./start.sh guard` dodaje zemaljsku stanicu u stilu Jetsona na stupu kod vrata: RGB i termalnu kameru na jarbolu, iToF
senzor dubine na stupu vrata i monitor ograde na drugom kraju žice. Stalno nadzire i šalje dron kad životinja izađe
kroz vrata ili padne napon ograde. Njezine kamere objavljuju se kao RTSP tokovi, pa pravi Jetson može pokretati svoje
modele na simulaciji prije odlaska na teren. Vidi [docs/ground-station.md](docs/ground-station.md).

**Pitajte Jetson što vidi.** `brain/server.py` radi na Jetsonu: uzima RTSP slike i stanje uživo
(`sim/state_server.py`), odgovara na upisana pitanja lokalnim modelom za vid i jezik (Ollama) utemeljenim na podacima
sa senzora i izgovara odgovor (Piper). Postavljanje i scenarij: [docs/jetson-brain.md](docs/jetson-brain.md).

![Simulirani tokovi zemaljske stanice](docs/media/ground-cameras.png)

## Pravi senzor: radar LD2450 na Jetsonu

Prvi pravi hardver zemaljske stanice je HiLink LD2450, mmWave radar od 24 GHz koji prati do 3 cilja.
Na Jetson se spaja preko USB-serijskog adaptera CH340.
`radar/` ga čita i poslužuje stranicu radara uživo:
- ciljevi na lepezi od ±60°, s glatkim kretanjem, tragovima i toplinskom kartom;
- udaljenost, kut, brzina i vrsta kretanja svakog cilja;
- graf udaljenosti od 60 sekundi i dnevnik aktivnosti.

Zapakiran je kao Debian paket koji radi kao sistemska usluga i dodaje ikonu aplikacije na radnu površinu:

```bash
sudo apt install ./ld2450-radar_1.0.1_all.deb     # sa stranice izdanja (releases)
# zatim otvorite "LD2450 Radar" ili http://<jetson>:8077 s bilo kojeg uređaja u mreži
```

Detalji, spajanje i JSON/SSE API su u [radar/README.md](radar/README.md).

![Radar LD2450 radi na Jetsonu](docs/media/ld2450-radar.png)

## Kako radi

```mermaid
flowchart LR
  cfg[fence.json] --> gen[gen_world.py]
  gen --> world[Gazebo world<br/>pasture.sdf]
  px4[PX4 SITL<br/>X500] <-->|gz_bridge| world
  mission[mission.py<br/>route · arming · detector] <-->|MAVLink| px4
  mission --> events[(events.jsonl)]
  events --> director[director.py<br/>animals · camera · markers]
  director <-->|gz-transport| world
  mission --> report[report JSON + HTML]
```

| Putanja | Uloga |
|---|---|
| `fence.json` | Jedini izvor istine: poligon ograde, stupovi, kvarovi, stado, odbjegle životinje, postavke leta i kamere |
| `sim/gen_world.py` | Stvara Gazebo svijet: ogradu s dvije žice, izoliranim vratima i električnim pastirom, kvarove, drveće, gospodarsko dvorište, stado; izgled „rich” (nebo, teksturirana trava, brežuljci) ili izvorni „classic” |
| `models/x500_fence` | X500 iz PX4 plus kamera za pregled 640×400 pri 15 fps, nagnuta 55° prema dolje, lakša od standardne 1280×960 |
| `sim/mission.py` | pymavlink: PX4 parametri za mirni let, učitavanje misije, aktiviranje kao GCS, detektor, izvješće |
| `sim/director.py` | Python za Gazebo: životinje koje pasu i lutaju, kamera koja prati, planirana ruta i oznake detekcija |
| `sim/geo.py` | Zajednička geometrija: stupovi, mjesta kvarova, vanjska ruta, točka u poligonu, lokalno ⇄ GPS, model napona |
| `sim/report.py` | HTML izvješće s SVG kartom, profilom napona i izbornikom jezika (devet jezika) |
| `sim/i18n.py` | Svaka poruka koju čovjek čita, na devet jezika (EN, RO, PL, PT, DE, ES, HR, BG, DA) |
| `tools/` | Snimanje demonstracije, generator medija, snimač scenarija, pokretač na radnoj površini, teksture trave (`make_textures.py`), statične slike (`snap_world.sh`) |
| `ground/`, `brain/` | Simulirani čvor zemaljske stanice; Jetsonov mozak koji odgovara na pitanja o onome što vidi |
| `radar/` | mmWave radar LD2450 na Jetsonu: web prikaz uživo i Debian paket |

## Konfiguracija

Cijeli scenarij nalazi se u `fence.json`. Promijenite ga i ponovno pokrenite; svijet se ponovno stvara.
Zadani izgled „rich” dodaje nebo, nisko sunce, teksturiranu travu, brežuljke i gospodarsko dvorište, a obor ostaje
ravan. `"look": "classic"` u `fence.json` (ili `GARDIAN_LOOK=classic`) vraća izvorni ravni, zeleni svijet, koji
podaci za učenje detektora i dalje koriste.

```json
"fence":   { "polygon": [[10, 6], [70, -4], [128, 14], ...], "post_spacing_m": 6.0, "strand_heights_m": [0.55, 1.0] },
"faults":  [{ "id": "F1", "type": "wire_break", "segment": 22, "strand": 1 }, ...],
"herd":    { "cows": 14, "sheep": 10 },
"mission": { "altitude_m": 12.0, "speed_ms": 5.0, "offset_outside_m": 2.5, "camera_pitch_deg": 55 }
```

Koordinate su u lokalnim metrima (x prema istoku, y prema sjeveru) oko `origin`, koji određuje GPS položaj pašnjaka.

## Detektor ograde na Jetsonu (YOLO11n)

Simulacija sada uči pravu percepciju drona. `tools/make_dataset.py` stvara nasumične farme u Gazebu i označava svaku
sliku iz poznate 3D geometrije: 7 klasa, bez ručnog označavanja. YOLO11n učen na tim slikama radi kao TensorRT FP16
mehanizam na Jetsonu Orin Nano. Jetson čita simuliranu kameru drona preko lokalne mreže (`tools/cam_stream.py`) dok
PX4 leti misiju i bilježi svaku detekciju s GPS-om.

| Model | Val mAP50 | Na Jetsonu (simulirana misija) | Izdanje |
|---|---|---|---|
| v0.1 · checkpoint iz epohe 2 | 0.72 | pronađena prekinuta žica F1 (0.78); slab na srušenom stupu | `model-v0.1` |
| v0.2 · 25 epoha | 0.921 | 13.3 fps; F1, F2, F3 svi pronađeni (0.94 / 0.96 / 0.84); 385 slika s lažnom prekinutom žicom | `model-v0.2` |
| v0.3 · dodatno učen na ciljanim podacima | 0.916 (odvojeni test 0.912) | `wire_break` test mAP50 0.58 → 0.68; s GPS potvrdom 5 od 8 lažna upozorenja 33 → 6, svi kvarovi pronađeni | `model-v0.3` |
| v0.4 · oba izgleda svijeta | 0.956 (odvojeni test 0.938 classic, 0.938 rich) | svijet rich: 3 od 3 kvara (v0.3: 1 od 3); misija classic: 13 lažnih upozorenja (v0.3: 5), pa se koristi samo za letove uživo u Gazebu | `model-v0.4` |
| v0.5 · poze iz leta, JPEG streama | 0.952 (odvojeni test 0.937 classic, 0.937 rich) | učen na slikama u pozama iz leta, komprimiranima kao stream kamere: 3 od 3 kvara i 0 lažnih upozorenja u oba leta uživo (v0.4: 13 classic, 6 rich); zadani model | `model-v0.5` |

![v0.2 na Jetsonu: prekinuta žica, srušeni stup, grana i lažna prekinuta žica koju v0.3 smanjuje](docs/img/v0.2-jetson-faults.jpg)

- [Dnevnik učenja](docs/retraining-log.md): što je koja verzija promašila i što se promijenilo.
- [Kartica modela](docs/model-card.md): podaci, metrike, ograničenja i kako ponoviti rezultate.
- [Modeli i podaci](ml/README.md): registar svih modela i skupova podataka, zapisi učenja i sha256 datoteka modela.
- [Integracija s Jetsonom](docs/jetson-integration.md): izvor kamere `sim:`, detektor i terenski način u querra-scout.

## Zemaljski robot pod krošnjama (simulacija, faza 0)

Pod krošnjama dron ne vidi ogradu i ne može sigurno letjeti, a GNSS griješi za nekoliko metara. Ondje može
patrolirati mali zemaljski robot: ograđeni pašnjak u šumi, park za jelene, nastamba u zoološkom vrtu. Faza 0 radi
u Gazebu: 500 m ograde kroz proceduralno generiranu šumu s pet kvarova, skid-steer robot s LiDAR-om od 16 zraka,
kamerom, IMU-om i GNSS-om koji slabi pod krošnjama, a „mozak” patrole radi u ROS 2 na Jetsonu.

![Pojas šume u LiDAR-u zemaljskog robota: debla s narančastim pojasom gdje sijeku sloj koji koristi SLAM, žica ograde kao narančasta linija, krošnje iznad, prijeđena putanja bijelom bojom](docs/media/ugv-lidar-forest.jpg)

- **Teach and repeat sa slam_toolboxom:** robot jednom prijeđe petlju i izgradi kartu, a zatim se u svakoj patroli
  lokalizira na njoj. Dovršio je petlju u 10 od 10 patrola, 0,18 m od rute (95. percentil), s položajem iz SLAM-a
  0,26 m od stvarnog (medijan) i uvijek ispod 1 m. Pod krošnjama je GNSS griješio 4,3 m (medijan), a samo na
  odometriji kotača robot je zapeo nakon otprilike 100 m.
- **Na Orin Nanu** cijeli stog zemaljskog robota troši oko 1,2 od 6 jezgri.
- **Kvarovi sa zemlje:** detektor pogleda sa zemlje ground-v0.3 radi na bočnoj kameri robota, na Jetsonu. U 10 patrola
  uživo svaki je put pronašao svih 5 kvarova, 50 od 50, bez ijedne lažne uzbune, a isto i s ogradom od tanke čelične
  žice, gdje je ground-v0.2 propustio svaku prekinutu žicu.

Pokretanje: `./ugv.sh` na Macu i `./ros.sh ugv tcp://<mac>:5611 pose:=slam slam:=localization detect:=true` na Jetsonu. Detalji, slike i rezultati: [docs/ugv.md](docs/ugv.md).

## Simulacija naspram stvarnosti

Let je pravi PX4 kod: ista misija, isti parametri i iste MAVLink naredbe upravljale bi fizičkim X500.
Percepcija još nije prava, a okviri na demonstracijskim slikama to i kažu:

- **Otkrivanje** u `sim/mission.py` i dalje koristi stvarne položaje iz Gazeba da pokaže što bi kamera javila.
  Model vida koji ga zamjenjuje već radi na Jetsonu (vidi [Detektor ograde](#detektor-ograde-na-jetsonu-yolo11n)).
- **Napon ograde** dolazi iz jednostavnog modela strujnog kruga duž ograde. Prava verzija treba senzor koji iz zraka
  hvata impulse električnog pastira ili fiksne monitore napona na ogradi.
- **Pokrivenost**: s 12 m kamera vidi oko 10 do 15 m na svaku stranu. Za brojanje cijelog stada treba dodatni let po mreži.

## Plan razvoja

1. Učiti detektor na toku kamere iz Gazeba, zatim na pravim fotografijama ograda (prekinuta žica, nagnuti stup,
   vegetacija, goveda, ovce)
2. Uvoz ograde iz GPS obilaska ili datoteke KML/GeoJSON umjesto lokalnih metara
3. Gimbal i termalna kamera za noćne preglede
4. Let po mreži za brojanje cijelog stada
5. Upozorenja na mobitel i karta otvorenih kvarova
6. Radar LD2450 kao pravi brojač na vratima u načinu straže, umjesto simuliranog iToF senzora
7. Hardver: X500 V2, Pixhawk, Raspberry Pi 5 ili Jetson kao računalo na letjelici, s istim MAVLink kodom misije
8. Stvarno i simulirano jedno uz drugo: stvarna snimka drona uz simulirani let na istoj visini, istom brzinom i pod istim kutom kamere, s okvirima istog detektora na obje strane, da se vidi razlika između simulacije i stvarnosti i kako je svaki novi model smanjuje

Noćni nadzor grabežljivaca (termalna kamera i radar na vratima) je u planu; vidi
[stranicu projekta](https://cosminbmemetea.github.io/querra-fence/?lang=hr#roadmap).

## Napomene

- Simulacija govori devet jezika (`--lang pl`, `--lang de`, …). Dnevnici su uvijek na engleskom. U JSON podacima tekst
  koji čita čovjek sprema se na svim jezicima.
- Linux još nije testiran. Skripte očekuju PX4-ovo Gazebo okruženje za macOS (`Tools/setup/macos/.pixi`) i otvaraju
  izvješće naredbom `open`.
- Dnevnici svakog pokretanja nalaze se u `run/`: `mission.log`, `px4.log`, `gz_server.log`, `director.log`.
  Dvije pogreške „Unable to load Ogre Plugin” u `gz_server.log` normalne su na macOS-u; kamera svejedno prikazuje sliku.

## Licenca

QUERRA Fence je slobodan softver otvorenog koda pod licencom **GNU Affero General Public License v3.0 ili novijom**
([LICENSE](LICENSE)). Možete ga koristiti, proučavati, mijenjati i dijeliti, i u komercijalne svrhe. Ako dijelite
izmijenjenu verziju ili je pokrećete kao uslugu kojom se drugi koriste putem mreže, morate im ponuditi njezin izvorni
kod pod istom licencom.

- Istrenirani modeli ograde u [izdanjima](https://github.com/CosminBMemetea/querra-fence/releases) objavljeni su pod istom licencom (trenirani su s Ultralytics YOLO11,
  koji je također AGPL-3.0).
- `ros2/src/px4_msgs` sadrži definicije poruka kopirane iz PX4 i zadržava PX4-ovu licencu BSD-3-Clause
  ([njezin LICENSE](ros2/src/px4_msgs/LICENSE)).
