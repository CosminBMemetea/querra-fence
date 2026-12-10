# Querra Fence · Gardian X500

[English](README.md) · **Polski** · [Română](README.ro.md) · [Português](README.pt.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Hrvatski](README.hr.md) · [Български](README.bg.md) · [Dansk](README.da.md)

<img src="docs/assets/icon.svg" width="72" align="right" alt="Ikona Querra Fence">

**Bezpieczne ogrodzenie: chroń swoje zwierzęta przed drapieżnikami.** Strona projektu z czujnikami i planem rozwoju:
**[cosminbmemetea.github.io/querra-fence](https://cosminbmemetea.github.io/querra-fence/?lang=pl)**

Autonomiczna inspekcja ogrodzenia elektrycznego dronem PX4 **Holybro X500**, w pełni symulowana w **Gazebo Harmonic**.
Dron sam przelatuje wzdłuż ogrodzenia, znajduje usterki (zerwany drut, przewrócony słupek, gałąź zwierająca przewody),
mierzy, w którym miejscu ogrodzenie traci napięcie, wykrywa zwierzęta, które wydostały się z pastwiska, ląduje i pisze
raport ze współrzędnymi GPS każdego znaleziska.

Szczegółowa dokumentacja w `docs/` jest po angielsku.

[![Demo na żywo, 2 min 42 s: Foxglove z detekcjami Jetsona po lewej, czat w prawym górnym rogu, dron w Gazebo w prawym dolnym rogu](docs/media/live-demo-poster.jpg)](https://cosminbmemetea.github.io/querra-fence/media/live-demo.mp4)

**Demo na żywo, 2 min 42 s, z dźwiękiem, po angielsku** (kliknij obraz). Dron lata nad symulowaną farmą na Macu.
Prawdziwy NVIDIA Jetson, połączony przez internet, uruchamia detektor, potwierdza usterki, przejmuje sterowanie dronem,
by sprawdzić każdą z nich z bliska, i odpowiada na pytania na czacie na podstawie bieżących tematów ROS 2. Głos
czytający odpowiedzi czatu dodano w montażu, słowo w słowo.

## W 60 sekund: co jest prawdziwe, a co symulowane

| Stan | Co obejmuje |
|---|---|
| **Prawdziwe** | Kod lotu PX4: misja inspekcyjna i ponowny przelot z bliska, który Jetson wykonuje w trybie OFFBOARD. NVIDIA Jetson Orin Nano Super i wszystko, co na nim działa: ROS 2 Humble, detektor YOLO11n jako silnik TensorRT FP16 (około 15 klatek na sekundę), potwierdzanie alertów i czat. Połączenie między Makiem a Jetsonem, przez internet (Tailscale). Czujniki na stanowisku testowym (dwie kamery, GPS, radar LD2450) jako tematy ROS 2. |
| **Symulowane** | Dron, farma, ogrodzenie z usterkami i obrazy z kamery: Gazebo Harmonic z PX4 SITL. Dane treningowe detektora: wyłącznie syntetyczne farmy. Napięcie w ogrodzeniu. |
| **Nie twierdzimy** | Żaden fizyczny dron jeszcze nie latał. Brak walidacji w terenie. Brak wykrywania drapieżników. Wszystkie wyniki wykrywania (precyzja, czułość) pochodzą z symulacji; jedyne prawdziwe obrazy sprawdzone do tej pory to zdjęcia linii energetycznych poniżej, pod kątem fałszywych alarmów. |

**Wyniki do tej pory**

- **Sześć przelotów na żywo** 29 listopada 2026, z Jetsonem połączonym przez internet: za każdym razem 3 alerty,
  wszystkie to prawdziwe usterki, i wszystkie 3 sprawdzone z bliska ([zapisy przelotów](ml/runs/model-v0.5/live/flights.json)).
- **Jedna klatka nigdy nie jest alertem:** 5 z ostatnich 8 klatek musi umieścić tę samą usterkę w promieniu 5 m na
  ziemi.
- **Prawdziwe zdjęcia, fałszywe alarmy:** na 1 242 zdjęciach linii energetycznych z drona, bez ogrodzenia farmy,
  2 klatki miały fałszywą ramkę usterki przy pewności 0.7 lub wyższej ([model-v0.5](ml/runs/model-v0.5/README.md#real-photos-power-lines-ttpla)).
- **Znane braki:** na cienkim prawdziwym drucie (stalowy 2.5 mm, linka 3 mm) widzianym z 12 m model nie znajduje
  żadnego zerwanego drutu. Klasy zwierząt nie działają na prawdziwych obrazach (fałszywa krowa na 25% tych zdjęć);
  żaden alert z nich nie korzysta. Następny dowód: prawdziwe nagrania ogrodzenia, na których nie trenował żaden model.

Szczegóły: [Symulacja a rzeczywistość](#symulacja-a-rzeczywistość) i [ml/README.md](ml/README.md) (po angielsku).

![Pastwisko po locie inspekcyjnym: żółta trasa, pomarańczowe promienie nad usterkami, czerwone nad zbiegłymi zwierzętami](docs/media/result-overview.jpg)

<p>
  <img src="docs/media/dronecam.gif" width="49%" alt="Kamera inspekcyjna mija zerwany drut, zbiegłe krowy są zaznaczone ramkami">
  <img src="docs/media/takeoff.gif" width="49%" alt="X500 startuje z lądowiska obok ogrodzenia">
</p>

## Panel sterowania w terenie

Jetson uruchamia panel webowy na porcie 8080 (`http://<jetson>.local:8080`) dla telefonu w hotspocie albo laptopa.
Pokazuje obraz na żywo z obu kamer, cele radaru LD2450 i fix GPS, a także uruchamia i zatrzymuje zbieranie danych
z detektorem ogrodzenia v0.3. Działa offline, po angielsku lub po polsku. Kod i architektura są w
[`jetson/panel/`](jetson/panel/). Karta radaru ma zanikającą mapę cieplną obecności (wł./wył. i Wyczyść), a karta ROS 2
uruchamia i zatrzymuje ROS 2, pokazuje częstotliwości tematów i nagrywa bagi.

<img src="docs/img/panel-demo.gif" width="960" alt="Panel QUERRA: kamery na żywo, mapa cieplna radaru, GPS (pozycja rozmyta), start i stop zbierania danych, karta ROS 2, przełączenie z angielskiego na polski">

<img src="docs/img/panel-demo-phone.gif" width="300" alt="Panel QUERRA na telefonie"> <img src="docs/img/panel-desktop.png" width="560" alt="Panel QUERRA na komputerze">

Współrzędne GPS na tych nagraniach są rozmyte.

Aplikacja na pulpit: `sudo apt install ./querra-fence-panel_0.6.0_arm64.deb` dodaje ikonę **Querra Fence** do docka
Jetsona. Ikona otwiera panel (i w razie potrzeby go uruchamia). Zobacz [packaging/deb/](packaging/deb/).

## ROS 2 (fazy 1–3)

Czujniki Jetsona są też tematami ROS 2 Humble. Węzły działają w Dockerze na dysku SSD i są klientami usług, które
obsługują sprzęt: kamery z huba panelu, GPS z gpsd, radar z usługi ld2450-radar. Publikują obrazy `sensor_msgs`,
`NavSatFix`, cele radaru, `PointCloud2` i znaczniki. Nagrania to pliki rosbag2 MCAP, a Foxglove łączy się z
`ws://localhost:8765` przez tunel SSH do Jetsona. Użyj karty ROS 2 w panelu albo `ros2/ros.sh`. Szczegóły i plan fazy 3:
[docs/ros2.md](docs/ros2.md).

Faza 2 uruchamia detektor ogrodzenia w ROS 2: `fence_detector` wykonuje silnik TensorRT FP16 modelu YOLO11n v0.3 na GPU
Jetsona (około 15 Hz, 20–30 ms na klatkę od JPEG do ramek) i publikuje `vision_msgs/Detection2DArray` oraz obraz
z zaznaczeniami. `alert_confirm` zamienia wykrycia w `/fence/alerts` tylko wtedy, gdy 5 z ostatnich 8 klatek zgadza się
co do miejsca na ziemi w promieniu 5 m. `./ros.sh demo` (albo **Demo** w panelu) odtwarza nagraną misję z Gazebo przez
cały łańcuch; `./ros.sh demo tcp://<mac>:5601` używa symulacji na żywo. Układ Foxglove:
[`ros2/foxglove/querra-layout.json`](ros2/foxglove/querra-layout.json).

Faza 3 podłącza samo PX4: `./ros.sh demo tcp://<mac>:5601 px4:=true` uruchamia agenta micro-ROS na UDP 8888. Klient
uXRCE-DDS w PX4 publikuje do niego `/fmu/out/*`, a `px4_pose` zamienia własną pozycję i kurs drona w `/px4/telemetry`,
na podstawie którego umieszczane są alerty. Na Macu `tools/uxrce_relay.py <jetson>` przekazuje klienta PX4 SITL do
Jetsona, więc w PX4 nic się nie zmienia. W jednym symulowanym locie pozycja z PX4 zgadzała się z telemetrią symulatora
z dokładnością 0,6 m (mediana), a trzy prawdziwe usterki zostały zgłoszone 2,4 m, 3,0 m i 4,2 m od ich prawdziwych
pozycji. Z `refly:=true` Jetson przejmuje sterowanie po okrążeniu inspekcyjnym. Przełącza PX4 w tryb OFFBOARD, przelatuje
nisko nad każdą potwierdzoną usterką, aby obejrzeć ją z bliska, i oddaje sterowanie poleceniem Return. W SITL cały
lot zadziałał: 8 przelotów, potem powrót i lądowanie. Sprawdzenie z bliska nie jest jeszcze wiarygodne, bo detektor
był trenowany na wysokości 12 m, a nie 6 m. Szczegóły i uczciwe liczby:
[docs/ros2.md](docs/ros2.md#phase-3-px4-over-uxrce-dds).

```mermaid
flowchart LR
  subgraph HW["Czujniki na Jetsonie"]
    USB["USB Arducam"]
    CSI["CSI IMX219"]
    GNSS["u-blox GPS"]
    LD["Radar LD2450<br/>/dev/ttyUSB0"]
  end
  subgraph SIM["Symulacja (Mac)"]
    GZ["PX4 SITL + Gazebo<br/>cam_stream.py :5601"]
    REC["nagrana misja<br/>/ssd/querra/sim/m1"]
  end
  subgraph OWN["Właściciele urządzeń (host)"]
    HUB["Panel QUERRA + hub<br/>:8080 MJPEG · :5602 QFC1"]
    GPSD["gpsd :2947"]
    RAD["ld2450-radar :8077<br/>SSE /events"]
  end
  subgraph ROS["ROS 2 Humble · Docker querra-ros (sieć hosta, /ssd)"]
    CAM["hub_camera ×2"]
    GPSN["gpsd_gps"]
    LDN["ld2450"]
    SIMC["sim_camera"]
    DET["fence_detector<br/>YOLO11n v0.5 TensorRT FP16"]
    CONF["alert_confirm<br/>5 z 8 klatek · 5 m · conf 0.7"]
    ST["querra_stats"]
    XRCE["agent micro-ROS<br/>UDP 8888 (px4:=true)"]
    PXP["px4_pose"]
    REF["fence_refly<br/>(refly:=true)"]
  end
  subgraph TOP["Tematy"]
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
  GZ -- "QFC1 JPEG + telemetria" --> SIMC
  REC --> SIMC
  SIMC --> TS
  TS -- "detector:=sim" --> DET
  T1 -. "detector:=usb" .-> DET
  DET --> T4 --> CONF
  TS -- "telemetria" --> CONF
  CONF --> T5
  PX4["Kontroler lotu PX4<br/>(TELEM / SITL UDP 8888)"] <--> XRCE <--> T6
  T6 --> PXP -- "/px4/telemetry" --> CONF
  T5 --> REF -- "punkty zadane OFFBOARD" --> T6
  T1 & T2 & T3 & TS & T4 & T5 --> BAG["rosbag2 MCAP<br/>/ssd/querra/bags"]
  T1 & T2 & T3 & TS & T4 & T5 --> FOX["foxglove_bridge<br/>127.0.0.1:8765, SSH tunnel"]
  ST -. "stats.json" .-> HUB
```


## Co robi jeden lot

| Krok | Co się dzieje |
|---|---|
| Plan | Wielokąt ogrodzenia z `fence.json` zamienia się w wygładzoną trasę 2,5 m na zewnątrz drutu, 56 punktów |
| Lot | PX4 wznosi się na 12 m, okrąża 414 m ogrodzenia z prędkością 5 m/s, wraca i ląduje (około 2,5 min) |
| Wykrywanie | Pochylona kamera inspekcyjna i symulowany czujnik EM zgłaszają usterki, spadki napięcia i zwierzęta poza wielokątem |
| Raport | `reports/raport_*.json` dla programów, `raport_*.html` z mapą, tabelami i profilem napięcia |

Wynik przykładowego lotu w [`docs/sample-report`](docs/sample-report/sample-report.html):
znalezione **3 z 3 usterek** i **3 z 3 zbiegłych zwierząt**, utrata napięcia na górnym drucie tuż za zerwaniem,
policzone **9 z 24 zwierząt** (przelot po obwodzie widzi tylko 10–15 m w głąb pastwiska).

## Demo

**Kamera inspekcyjna.** Co widzi dron z wysokości 12 m, z wykryciami narysowanymi na klatce.

<p>
  <img src="docs/media/dronecam-F1.jpg" width="49%" alt="Zerwany górny drut widziany z drona">
  <img src="docs/media/dronecam-S10.jpg" width="49%" alt="Przewrócony słupek i zbiegła owca poza ogrodzeniem">
</p>

**Trzy usterki na ziemi.**

![Zerwany górny drut, przewrócony słupek, gałąź na przewodach](docs/media/faults.jpg)

**Przed startem.** X500 na lądowisku i elektryzator na początku ogrodzenia.

<p>
  <img src="docs/media/x500-on-pad.jpg" width="49%" alt="X500 na lądowisku">
  <img src="docs/media/fence-energizer.jpg" width="49%" alt="Elektryzator i pierwsze słupki ogrodzenia">
</p>

**Raport.** Otwiera się w języku, w którym odbył się lot, i ma menu z dziewięcioma językami: EN, RO, PL, PT, DE,
ES, HR, BG, DA.

<img src="docs/media/report.png" width="640" alt="Raport z inspekcji: mapa, tabela usterek, zbiegłe zwierzęta i wykres napięcia">

## Szybki start

Testowane na Macu z Apple Silicon (M2, 8 GB) z PX4 `main` (v1.18 beta) i Gazebo Harmonic 8.10.

1. Zbuduj raz PX4 do symulacji, z własną konfiguracją Gazebo od PX4:

   ```bash
   git clone --recursive https://github.com/PX4/PX4-Autopilot.git ~/PX4-Autopilot
   cd ~/PX4-Autopilot
   ./Tools/setup/macos.sh --sim-tools
   source .venv/bin/activate
   make px4_sitl
   ```

2. Uruchom inspekcję:

   ```bash
   git clone https://github.com/CosminBMemetea/querra-fence.git
   cd querra-fence
   ./start.sh
   ```

   Otwiera się Gazebo, dron leci, wykrycia pojawiają się w terminalu, a raport otwiera się w przeglądarce.
   **Enter** uruchamia kolejny lot, **Ctrl+C** zamyka wszystko.

| Polecenie | Co robi |
|---|---|
| `./start.sh` | Pełny automatyczny lot inspekcyjny i raport (domyślnie) |
| `./start.sh manual` | Tylko symulacja; konsola PX4 (`pxh>`) zostaje w terminalu na własne polecenia |
| `./start.sh headless` | Jak domyślnie, ale bez okna Gazebo; najlżejsze na laptopie |
| `./start.sh mission` | Tylko lot inspekcyjny, w już działającej symulacji |
| `./start.sh demo` | Nagrany lot, który na nowo generuje wszystko w `docs/media` |
| `./start.sh guard` | Ziemia + powietrze: stacja naziemna przy bramie (RGB, termowizja, iToF, monitor ogrodzenia) wysyła drona, gdy zauważy problem; jej kamery są dostępne jako strumienie RTSP ([szczegóły](docs/ground-station.md)) |
| `./stop.sh` | Zatrzymuje wszystkie procesy, także pozostałości po przerwanym uruchomieniu |
| `tools/install_launcher.sh` | Dodaje na pulpit `Gardian Sim.command` do uruchamiania dwuklikiem |

Dodaj `--lang <kod>` do dowolnego trybu (albo ustaw `GARDIAN_LANG`), aby terminal i raport były w innym języku: `en`
(domyślnie), `ro`, `pl`, `pt`, `de`, `es`, `hr`, `bg` lub `da`. Język raportu można też zmienić później. PX4 w innym miejscu: `PX4_DIR=/sciezka/do/PX4-Autopilot ./start.sh`. Nic w drzewie PX4 nie jest
zmieniane.

## Stacja naziemna + dron

`./start.sh guard` dodaje stację naziemną w stylu Jetsona na słupie przy bramie: kamery RGB i termowizyjną na maszcie,
czujnik głębi iToF na słupku bramy i monitor ogrodzenia na drugim końcu drutu. Stacja obserwuje cały czas i wysyła
drona, gdy zwierzę wyjdzie przez bramę albo spadnie napięcie w ogrodzeniu. Jej kamery są publikowane jako strumienie
RTSP, więc prawdziwy Jetson może uruchamiać swoje modele na symulacji, zanim trafi w teren.
Zobacz [docs/ground-station.md](docs/ground-station.md).

**Zapytaj Jetsona, co widzi.** `brain/server.py` działa na Jetsonie: bierze klatki RTSP i bieżący stan
(`sim/state_server.py`), odpowiada na wpisane pytania lokalnym modelem wizyjno-językowym (Ollama) opartym na faktach
z czujników i wypowiada odpowiedź (Piper). Instalacja i scenariusz: [docs/jetson-brain.md](docs/jetson-brain.md).

![Symulowane strumienie stacji naziemnej](docs/media/ground-cameras.png)

## Prawdziwy czujnik: radar LD2450 na Jetsonie

Pierwszy prawdziwy sprzęt stacji naziemnej to HiLink LD2450, radar mmWave 24 GHz śledzący do 3 celów.
Łączy się z Jetsonem przez adapter USB-serial CH340.
`radar/` odczytuje go i udostępnia stronę radaru na żywo:
- cele na wachlarzu ±60°, z płynnym ruchem, śladami i mapą cieplną;
- odległość, kąt, prędkość i rodzaj ruchu każdego celu;
- 60-sekundowy wykres odległości i dziennik zdarzeń.

Jest spakowany jako pakiet Debiana, który działa jako usługa systemowa i dodaje ikonę aplikacji na pulpit:

```bash
sudo apt install ./ld2450-radar_1.0.1_all.deb     # ze strony wydań (releases)
# potem otwórz "LD2450 Radar" albo http://<jetson>:8077 z dowolnego urządzenia w sieci
```

Szczegóły, podłączenie i API JSON/SSE są w [radar/README.md](radar/README.md).

![Radar LD2450 działający na Jetsonie](docs/media/ld2450-radar.png)

## Jak to działa

```mermaid
flowchart LR
  cfg[fence.json] --> gen[gen_world.py]
  gen --> world[Świat Gazebo<br/>pasture.sdf]
  px4[PX4 SITL<br/>X500] <-->|gz_bridge| world
  mission[mission.py<br/>trasa · uzbrajanie · detektor] <-->|MAVLink| px4
  mission --> events[(events.jsonl)]
  events --> director[director.py<br/>zwierzęta · kamera · znaczniki]
  director <-->|gz-transport| world
  mission --> report[raport JSON + HTML]
```

| Ścieżka | Rola |
|---|---|
| `fence.json` | Jedno źródło prawdy: wielokąt ogrodzenia, słupki, usterki, stado, zbiegłe zwierzęta, ustawienia lotu i kamery |
| `sim/gen_world.py` | Generuje świat Gazebo: ogrodzenie dwużyłowe z izolowaną bramą i elektryzatorem, usterki, drzewa, zagroda, stado; wygląd „rich” (niebo, teksturowana trawa, wzgórza) albo pierwotny „classic” |
| `models/x500_fence` | X500 od PX4 plus kamera inspekcyjna 640×400, 15 kl./s, pochylona 55° w dół; lżejsza niż fabryczna 1280×960 |
| `sim/mission.py` | pymavlink: parametry PX4 do płynnego lotu, wgranie misji, uzbrajanie jako GCS, detektor, raport |
| `sim/director.py` | Python dla Gazebo: pasące się i wędrujące zwierzęta, kamera śledząca, zaplanowana trasa i znaczniki wykryć |
| `sim/geo.py` | Wspólna geometria: słupki, miejsca usterek, trasa na zewnątrz, punkt w wielokącie, lokalne ⇄ GPS, model napięcia |
| `sim/report.py` | Raport HTML z mapą SVG, profilem napięcia i menu języków (dziewięć języków) |
| `sim/i18n.py` | Każdy komunikat czytany przez człowieka, w dziewięciu językach (EN, RO, PL, PT, DE, ES, HR, BG, DA) |
| `tools/` | Nagrywanie demo, generator mediów, rejestrator scenariuszy, skrót na pulpit, tekstury trawy (`make_textures.py`), zdjęcia sceny (`snap_world.sh`) |
| `ground/`, `brain/` | Symulowany węzeł stacji naziemnej; „mózg” Jetsona, który odpowiada na pytania o to, co widzi |
| `radar/` | Radar mmWave LD2450 na Jetsonie: podgląd w przeglądarce i pakiet Debiana |

## Konfiguracja

Cały scenariusz jest w `fence.json`. Zmień go i uruchom ponownie; świat wygeneruje się od nowa.
Domyślny wygląd „rich” dodaje niebo, nisko stojące słońce, teksturowaną trawę, wzgórza i zagrodę, a pastwisko
zostaje płaskie. `"look": "classic"` w `fence.json` (albo `GARDIAN_LOOK=classic`) przywraca pierwotny płaski,
zielony świat, którego nadal używają dane treningowe detektora.

```json
"fence":   { "polygon": [[10, 6], [70, -4], [128, 14], ...], "post_spacing_m": 6.0, "strand_heights_m": [0.55, 1.0] },
"faults":  [{ "id": "F1", "type": "wire_break", "segment": 22, "strand": 1 }, ...],
"herd":    { "cows": 14, "sheep": 10 },
"mission": { "altitude_m": 12.0, "speed_ms": 5.0, "offset_outside_m": 2.5, "camera_pitch_deg": 55 }
```

Współrzędne są w lokalnych metrach (x na wschód, y na północ) wokół `origin`, który ustala pozycję GPS pastwiska.

## Detektor ogrodzenia na Jetsonie (YOLO11n)

Symulacja trenuje teraz prawdziwą percepcję drona. `tools/make_dataset.py` renderuje losowe farmy w Gazebo i etykietuje
każdą klatkę na podstawie znanej geometrii 3D: 7 klas, bez ręcznego etykietowania. YOLO11n wytrenowany na tych
klatkach działa jako silnik TensorRT FP16 na Jetsonie Orin Nano. Jetson odbiera obraz z symulowanej kamery drona przez
sieć LAN (`tools/cam_stream.py`), gdy PX4 wykonuje misję, i zapisuje każde wykrycie z pozycją GPS.

| Model | Val mAP50 | Na Jetsonie (symulowana misja) | Wydanie |
|---|---|---|---|
| v0.1 · punkt kontrolny z epoki 2 | 0.72 | znaleziony zerwany drut F1 (0.78); słabo na przewróconym słupku | `model-v0.1` |
| v0.2 · 25 epok | 0.921 | 13.3 kl./s; F1, F2, F3 znalezione (0.94 / 0.96 / 0.84); 385 klatek z fałszywym zerwanym drutem | `model-v0.2` |
| v0.3 · dostrojony na celowanych danych | 0.916 (zbiór testowy 0.912) | `wire_break` test mAP50 0.58 → 0.68; z potwierdzeniem GPS 5 z 8 fałszywe alarmy 33 → 6, wszystkie usterki znalezione | `model-v0.3` |
| v0.4 · oba wyglądy świata | 0.956 (zbiór testowy 0.938 classic, 0.938 rich) | świat rich: 3 z 3 usterek (v0.3: 1 z 3); misja classic: 13 fałszywych alarmów (v0.3: 5), więc służy tylko do lotów na żywo w Gazebo | `model-v0.4` |
| v0.5 · pozy z lotu, JPEG strumienia | 0.952 (zbiór testowy 0.937 classic, 0.937 rich) | uczony na klatkach ustawionych jak w locie i skompresowanych jak strumień kamery: 3 z 3 usterek i 0 fałszywych alarmów w obu lotach na żywo (v0.4: 13 classic, 6 rich); model domyślny | `model-v0.5` |

![v0.2 na Jetsonie: zerwany drut, przewrócony słupek, gałąź i fałszywy zerwany drut, który v0.3 ogranicza](docs/img/v0.2-jetson-faults.jpg)

- [Dziennik trenowania](docs/retraining-log.md): czego brakowało każdej wersji i co zmieniono.
- [Karta modelu](docs/model-card.md): dane, metryki, ograniczenia i jak odtworzyć wyniki.
- [Modele i dane](ml/README.md): rejestr wszystkich modeli i zbiorów danych, zapisy przebiegów treningu i sha256 plików modeli.
- [Integracja z Jetsonem](docs/jetson-integration.md): źródło kamery `sim:`, detektor i tryb terenowy w querra-scout.

## Robot naziemny pod drzewami (symulacja, faza 0)

Pod koronami drzew dron nie widzi ogrodzenia ani nie może bezpiecznie latać, a GNSS myli się o kilka metrów. Tam
może patrolować mały robot naziemny: ogrodzony wybieg w lesie, zagroda dla jeleni, wybieg w zoo. Faza 0 działa
w Gazebo: 500 m ogrodzenia przez proceduralnie generowany las z pięcioma usterkami, robot z napędem typu skid-steer,
16-wiązkowym LiDAR-em, kamerą, IMU i GNSS, które słabnie pod koronami, a „mózg” patrolu działa w ROS 2 na Jetsonie.

![Pas lasu w LiDAR-ze robota naziemnego: pnie drzew z pomarańczowym pasem tam, gdzie przecinają warstwę używaną przez SLAM, drut ogrodzenia jako pomarańczowa linia, korony u góry, przejechana trasa na biało](docs/media/ugv-lidar-forest.jpg)

- **Teach and repeat ze slam_toolbox:** robot raz przejeżdża pętlę i buduje mapę, a potem w każdym patrolu lokalizuje
  się względem niej. Ukończył pętlę w 10 z 10 patroli, 0,18 m od trasy (95. percentyl), a pozycja z SLAM była 0,26 m
  od rzeczywistej (mediana) i przez cały czas poniżej 1 m. Pod drzewami GNSS mylił się o 4,3 m (mediana), a na samej
  odometrii kół robot utknął po około 100 m.
- **Na Orin Nano** cały stos robota naziemnego zużywa około 1,2 z 6 rdzeni.
- **Usterki z ziemi:** detektor widoku z ziemi ground-v0.3 działa na bocznej kamerze robota, na Jetsonie. W 10
  patrolach na żywo za każdym razem znalazł wszystkie 5 usterek, 50 z 50, bez fałszywego alarmu, i tak samo przy
  ogrodzeniu z cienkiego drutu stalowego, gdzie ground-v0.2 przeoczył każdy zerwany drut.

Uruchomienie: `./ugv.sh` na Macu i `./ros.sh ugv tcp://<mac>:5611 pose:=slam slam:=localization detect:=true` na Jetsonie. Szczegóły, wykresy i wyniki: [docs/ugv.md](docs/ugv.md).

## Symulacja a rzeczywistość

Lot to prawdziwy kod PX4: ta sama misja, parametry i polecenia MAVLink sterowałyby fizycznym X500.
Wykrywanie nie jest jeszcze prawdziwe i ramki na obrazach demo to zaznaczają:

- **Wykrywanie** w `sim/mission.py` nadal używa prawdziwych pozycji z Gazebo, aby pokazać, co zgłosiłaby kamera.
  Model wizyjny, który je zastąpi, już działa na Jetsonie (zobacz [Detektor ogrodzenia](#detektor-ogrodzenia-na-jetsonie-yolo11n)).
- **Napięcie w ogrodzeniu** pochodzi z prostego modelu obwodu wzdłuż ogrodzenia. Wersja rzeczywista wymaga czujnika,
  który odbiera impulsy elektryzatora z powietrza, albo stałych monitorów napięcia na ogrodzeniu.
- **Pokrycie**: z 12 m kamera widzi około 10–15 m w każdą stronę. Policzenie całego stada wymaga dodatkowego lotu
  po siatce.

## Plan rozwoju

1. Wytrenować detektor na obrazie z kamery w Gazebo, a potem na prawdziwych zdjęciach ogrodzeń (zerwany drut,
   pochylony słupek, roślinność, bydło, owce)
2. Import ogrodzenia z przejścia z GPS albo z pliku KML/GeoJSON zamiast lokalnych metrów
3. Gimbal i kamera termowizyjna do inspekcji nocnych
4. Lot po siatce, aby policzyć całe stado
5. Alerty na telefon i mapa otwartych usterek
6. Radar LD2450 jako prawdziwy licznik przy bramie w trybie guard, zamiast symulowanego czujnika iToF
7. Sprzęt: X500 V2, Pixhawk, Raspberry Pi 5 albo Jetson jako komputer pokładowy, ten sam kod misji MAVLink
8. Rzeczywistość i symulacja obok siebie: prawdziwe nagranie z drona obok symulowanego lotu na tej samej wysokości, z tą samą prędkością i pod tym samym kątem kamery, z ramkami tego samego detektora po obu stronach, by pokazać różnicę między symulacją a rzeczywistością i to, jak każdy nowy model ją zmniejsza

Ochrona przed drapieżnikami w nocy (kamera termowizyjna i radar przy bramie) jest planowana; zobacz
[stronę projektu](https://cosminbmemetea.github.io/querra-fence/?lang=pl#roadmap).

## Uwagi

- Symulacja mówi w dziewięciu językach (`--lang pl`, `--lang de`, …). Logi są zawsze po angielsku. W danych JSON
  tekst czytany przez człowieka jest zapisany we wszystkich językach.
- Linux nie jest jeszcze testowany. Skrypty oczekują środowiska Gazebo od PX4 dla macOS (`Tools/setup/macos/.pixi`)
  i otwierają raport poleceniem `open`.
- Logi każdego uruchomienia są w `run/`: `mission.log`, `px4.log`, `gz_server.log`, `director.log`.
  Dwa błędy „Unable to load Ogre Plugin” w `gz_server.log` są na macOS normalne; kamera i tak renderuje obraz.

## Licencja

QUERRA Fence jest wolnym i otwartym oprogramowaniem na licencji **GNU Affero General Public License v3.0 lub nowszej**
([LICENSE](LICENSE)). Możesz go używać, analizować, zmieniać i udostępniać, także komercyjnie. Jeśli udostępniasz
zmienioną wersję albo uruchamiasz ją jako usługę, z której inni korzystają przez sieć, musisz udostępnić im jej kod
źródłowy na tej samej licencji.

- Wytrenowane modele ogrodzenia w [wydaniach](https://github.com/CosminBMemetea/querra-fence/releases) są publikowane na tej samej licencji (są trenowane z Ultralytics
  YOLO11, które również jest na licencji AGPL-3.0).
- `ros2/src/px4_msgs` zawiera definicje wiadomości skopiowane z PX4 i zachowuje licencję PX4 BSD-3-Clause
  ([jej LICENSE](ros2/src/px4_msgs/LICENSE)).
